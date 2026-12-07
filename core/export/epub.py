# -*- coding: utf-8 -*-
"""core.export.epub

职责
    EPUB 打包：容器与 OPF/NCX、章节 XHTML、插图段落回填与图注、目录。
不负责
    不画封面（用 core.cover）、不校验章节层级（用 chapters.check）。
依赖
    依赖 chapters.check 的目录节点、chapters.numbering 的 chapter_number_spans、
    images.links 的 image_key、core.base._esc 转义。
公开符号
    CONTAINER、write_epub
维护提示
    图片占位符用 \x00N\x00 形式在转义前后穿梭，改转义顺序会破坏 <img> 回填，测试里对 EPUB 内部文件逐字节比对过。
"""

import os
import re
import time
import uuid
import zipfile
from ..base import _LITERAL_ESC, _esc, _esc_attr
from ..chapters.check import _nav_list, _ncx_points, chapter_toc_nodes
from ..chapters.numbering import chapter_number_spans
from ..cleaning.para import _slim
from ..cleaning.rules import HTML_TAG_RE, URL_BODY_RE, URL_RE
from ..images.codec import image_mime
from ..images.download import IMG_HREF_DIR
from ..images.links import _IMG_TAG_RE, image_key, tag_attr
from ..images.net import _IMG_TRAIL
from ..theme import DEFAULT_THEME, theme_css


CONTAINER = """<?xml version='1.0' encoding='utf-8'?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles>
    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>
"""


_COVER_EXT_BY_MIME = {"image/png": ".png", "image/gif": ".gif",
                      "image/webp": ".webp", "image/bmp": ".bmp"}


_COVER_PAGE = """<?xml version='1.0' encoding='utf-8'?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="zh-CN">
<head>
  <meta charset="utf-8"/>
  <title>封面</title>
  <style type="text/css">html,body{margin:0;padding:0;height:100%;}
div.cover{height:100%;text-align:center;}
div.cover img{max-width:100%;max-height:100%;}</style>
</head>
<body>
  <div class="cover"><img src="__COVER_SRC__" alt="封面"/></div>
</body>
</html>
"""


def _img_tag_html(href, alt=""):
    return '<img class="pic" src="%s" alt="%s"/>' % (href, _esc_attr(alt))


_PH_RE = re.compile(r"\x00\d+\x00")


def _put_back(esc, slots):
    """把占位符换回 <img> 标签。占位符里带 \x00，_esc 不会动它。

    slots 是 [(本地路径, alt)]：夹在正文里的插图只把 alt 留在 alt 属性上，
    图注另起一段会把一句话割断。
    """
    for i, (href, alt) in enumerate(slots):
        esc = esc.replace("\x00%d\x00" % i, _img_tag_html(href, alt))
    return esc


def _pic_block(slots):
    """插图独占一段：图在上，HTML 写法里的 alt 当图注显示在图下方。"""
    parts = []
    for href, alt in slots:
        cap = '<p class="cap">%s</p>' % _esc(alt) if alt else ""
        parts.append('    <div class="pic">%s%s</div>' % (_img_tag_html(href, alt), cap))
    return "\n".join(parts)


def _drop_url_tags(s):
    """删掉仍然含网址的 HTML 残标签：插图换成本地文件后，外层 <a href> 已无意义。"""
    def rep(m):
        return "" if URL_RE.search(m.group(0)) else m.group(0)
    return HTML_TAG_RE.sub(rep, s)


def _para_with_images(line, images):
    """一行正文 → epub 里的 html，插图链接已换成 images/xxx。

    两种写法都认：`<img src="https://…/a.jpg" alt="…">` 整串标签换成本地插图
    （alt 原样保留，独占一段时还会当图注显示在图下方），以及粘在正文里或独占一行
    的裸链接。行内没有已下载的插图时返回 None，调用方按普通段落输出 ——
    这样不开「下载插图链接」时 epub 与旧版逐字节相同。
    """
    if not images:
        return None
    slots = []

    def put(url, alt=""):
        href = images.get(image_key(url))
        if not href:
            return None
        slots.append((href, alt))
        return "\x00%d\x00" % (len(slots) - 1)

    def rep_tag(m):
        tag = m.group(0)
        url = tag_attr(tag, "src")
        if not url:
            return tag
        got = put(url, tag_attr(tag, "alt"))
        return tag if got is None else got

    s = _IMG_TAG_RE.sub(rep_tag, line)
    # <a href="原链接"><img …></a> 这类包装：图已经换成本地文件，那个指着原网址的
    # 标签留着只会被转义成源码。必须在处理裸链接之前删，否则 href 会被再换成一张图。
    s = _drop_url_tags(s)
    out = []
    pos = 0
    for m in URL_BODY_RE.finditer(s):
        url = m.group(0).rstrip(_IMG_TRAIL)
        got = put(url)
        if got is None:
            continue
        out.append(s[pos:m.start()])
        out.append(got)
        pos = m.start() + len(url)
    if pos:
        out.append(s[pos:])
        s = "".join(out)
    if not slots:
        return None
    # 去掉插图后这行只剩「图片：」这类标签文字时，让插图独占一段
    plain = _PH_RE.sub("", HTML_TAG_RE.sub("", s))
    if _slim(plain) == 0:
        return _pic_block(slots)
    return "    <p>%s</p>" % _put_back(_esc(s), slots)


_EPUB_LABEL = {
    "zh": {"empty": "（本章无正文）"},
    "en": {"empty": "(No text in this chapter)"},
}


def _chapter_heading_html(title):
    """章节标题渲染成 h2：序号与标题文本各占一个 span，供主题单独设置样式。

    序号位置取自 chapter_number_spans；一行多级序号（「第一部 第二卷 第三章」）
    整段算序号，剩余文字算标题。没有序号或只有序号没有标题文字时只输出一个
    span，老主题的单行显示方式不会因此改变。
    """
    s = _LITERAL_ESC.sub("", title or "").strip()
    spans = chapter_number_spans(s)
    if not spans:
        return '<h2><span class="chapter-title">%s</span></h2>' % _esc(s)
    start, end = spans[0][0], spans[-1][1]
    number = s[start:end].strip()
    text = (s[:start] + s[end:]).strip()
    if not text:
        return '<h2><span class="chapter-number">%s</span></h2>' % _esc(number)
    return ('<h2><span class="chapter-number">%s</span>'
            '<span class="chapter-title">%s</span></h2>') % (_esc(number), _esc(text))


def write_epub(path, title, author, chapters, cover=None, theme=DEFAULT_THEME,
               images=None, lang="zh"):
    """用标准库 zipfile 手写 EPUB 3（nav 导航文档 + NCX 双份，兼容旧阅读器）。

    目录按源文档的章节树逐级嵌套：nav.xhtml 写多层 <ol>，toc.ncx 写嵌套
    navPoint，阅读器侧边栏可一层层展开；层级取自 chapter_toc_nodes，与
    「导出章节树」用的是同一套判断。

    lang: 界面语言（"zh"/"en"），只影响书里写死的提示文案，比如空白章那句
          「本章无正文」在英文界面下写成英文

    cover: cover_for_book / make_cover / prepare_cover_image 的返回值，
           None 表示不带封面（与旧版输出一致）；epub 内部文件名按 MIME
           统一成 cover.jpg / cover.png，与传进来的 name 无关
    theme: assets/styles 下的 CSS 文件名（主题 id），只影响 style.css；
           文件不存在时退回默认主题 01-minimal.css
    images: download_images 的返回值 {链接键: 本地图片路径}；None / 空表示不带插图，
           给了就把正文里的插图链接换成 images/xxx 并把图片一起打进 epub
    """
    uid = "urn:uuid:" + str(uuid.uuid4())
    # EPUB3 的 metadata 必须带 dcterms:modified（格式固定为 UTC 的 ISO 8601）
    modified = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    title = title or "未命名"
    author = author or "佚名"
    L = _EPUB_LABEL.get(lang) or _EPUB_LABEL["zh"]
    # 先把图片读进内存：读失败的直接不算，正文里那条链接就保持原样
    img_files = []                 # [(epub 内文件名, mime, 字节)]
    img_map = {}                   # 链接键 -> epub 内 href
    for key, local in (images or {}).items():
        try:
            with open(local, "rb") as f:
                data = f.read()
        except (OSError, TypeError):
            continue
        name = os.path.basename(str(local))
        if not data or not name:
            continue
        img_files.append((name, image_mime(name), data))
        img_map[key] = IMG_HREF_DIR + name
    pages = []
    for i, (ctitle, body) in enumerate(chapters, 1):
        paras = []
        for p in body.splitlines():
            p = p.strip()
            if p:
                paras.append(_para_with_images(p, img_map)
                             or ("    <p>%s</p>" % _esc(p)))
        pages.append((i, ctitle, "\n".join(paras) or "    <p>%s</p>" % L["empty"]))

    manifest = []
    spine = []
    for i, _ctitle, _ in pages:
        manifest.append('    <item id="c%d" href="c%04d.xhtml" media-type="application/xhtml+xml"/>' % (i, i))
        spine.append('    <itemref idref="c%d"/>' % i)
    # 目录树：nav（EPUB3）与 NCX（EPUB2）都按它逐级嵌套
    toc_nodes = chapter_toc_nodes([ctitle for _i, ctitle, _ in pages])
    for k, (iname, imime, _data) in enumerate(img_files, 1):
        manifest.append('    <item id="im%d" href="%s%s" media-type="%s"/>'
                        % (k, IMG_HREF_DIR, iname, imime))

    has_cover = bool(cover and cover[0])
    cover_name = ""
    cover_meta = ""
    spine_cover = ""
    guide = ""
    if has_cover:
        cdata = cover[0]
        cmime = (cover[2] if len(cover) > 2 else "") or "image/jpeg"
        cover_name = "cover" + _COVER_EXT_BY_MIME.get(cmime, ".jpg")
        # EPUB2 认 <meta name="cover">；EPUB3 认 properties="cover-image"，
        # 两个都写，老阅读器和新阅读器都能取到缩略图。
        cover_meta = '    <meta name="cover" content="cover-img"/>\n'
        manifest.insert(0, '    <item id="cover-img" href="%s" media-type="%s" '
                           'properties="cover-image"/>' % (cover_name, cmime))
        manifest.insert(1, '    <item id="cover" href="cover.xhtml" '
                           'media-type="application/xhtml+xml"/>')
        spine_cover = '    <itemref idref="cover"/>\n'
        guide = ('  <guide>\n'
                 '    <reference type="cover" title="封面" href="cover.xhtml"/>\n'
                 '  </guide>\n')

    opf = (
        "<?xml version='1.0' encoding='utf-8'?>\n"
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="BookId">\n'
        '  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/" '
        'xmlns:opf="http://www.idpf.org/2007/opf">\n'
        "    <dc:title>%s</dc:title>\n"
        "    <dc:creator opf:role=\"aut\">%s</dc:creator>\n"
        "    <dc:language>zh-CN</dc:language>\n"
        "    <dc:identifier id=\"BookId\">%s</dc:identifier>\n"
        '    <meta property="dcterms:modified">%s</meta>\n'
        "%s"
        "  </metadata>\n"
        "  <manifest>\n"
        '    <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" '
        'properties="nav"/>\n'
        '    <item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>\n'
        '    <item id="css" href="style.css" media-type="text/css"/>\n'
        "%s\n"
        "  </manifest>\n"
        '  <spine toc="ncx">\n%s%s\n  </spine>\n'
        "%s"
        "</package>\n"
    ) % (_esc(title), _esc(author), uid, modified, cover_meta,
         "\n".join(manifest), spine_cover, "\n".join(spine), guide)

    ncx = (
        "<?xml version='1.0' encoding='utf-8'?>\n"
        '<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-01-01">\n'
        "  <head><meta name=\"dtb:uid\" content=\"%s\"/></head>\n"
        "  <docTitle><text>%s</text></docTitle>\n"
        "  <navMap>\n%s\n  </navMap>\n</ncx>\n"
    ) % (uid, _esc(title), "\n".join(_ncx_points(toc_nodes, 2, [0])))

    # EPUB3 导航文档：目录本身就是一棵 <ol> 嵌套树，阅读器侧边栏据此逐级展开
    nav = (
        "<?xml version='1.0' encoding='utf-8'?>\n"
        "<!DOCTYPE html>\n"
        '<html xmlns="http://www.w3.org/1999/xhtml" '
        'xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="zh-CN">\n'
        "<head>\n  <meta charset=\"utf-8\"/>\n  <title>目录</title>\n</head>\n"
        "<body>\n"
        '  <nav epub:type="toc" id="toc">\n'
        "    <h1>目录</h1>\n"
        "%s\n"
        "  </nav>\n"
        "</body>\n</html>\n"
    ) % "\n".join(_nav_list(toc_nodes, 2))

    with zipfile.ZipFile(path, "w") as z:
        info = zipfile.ZipInfo("mimetype")
        info.compress_type = zipfile.ZIP_STORED
        z.writestr(info, "application/epub+zip")
        z.writestr("META-INF/container.xml", CONTAINER, zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/content.opf", opf, zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/toc.ncx", ncx, zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/nav.xhtml", nav, zipfile.ZIP_DEFLATED)
        css = theme_css(theme)
        if img_files:
            # 主题自己写了插图规则就一字不动，只给没写的补最小兜底：
            # 通用的图注/卡片样式会盖掉各主题调过的版面。
            if "img.pic" not in css:
                css += "\nimg.pic{max-width:100%;height:auto;}\n"
            if "div.pic" not in css:
                css += "div.pic{margin:1em 0;text-align:center;}\n"
            if "p.cap" not in css:
                css += ("p.cap{font-size:.85em;color:#666666;margin:.3em 0 0;"
                        "text-indent:0;}\n")
        z.writestr("OEBPS/style.css", css, zipfile.ZIP_DEFLATED)
        if has_cover:
            z.writestr("OEBPS/" + cover_name, cdata, zipfile.ZIP_DEFLATED)
            z.writestr("OEBPS/cover.xhtml",
                       _COVER_PAGE.replace("__COVER_SRC__", cover_name),
                       zipfile.ZIP_DEFLATED)
        for iname, _imime, idata in img_files:
            z.writestr("OEBPS/" + IMG_HREF_DIR + iname, idata, zipfile.ZIP_DEFLATED)
        for i, ctitle, html_body in pages:
            page = (
                "<?xml version='1.0' encoding='utf-8'?>\n"
                '<!DOCTYPE html>\n'
                '<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="zh-CN">\n'
                "<head>\n  <meta charset=\"utf-8\"/>\n"
                "  <title>%s</title>\n"
                '  <link rel="stylesheet" type="text/css" href="style.css"/>\n'
                "</head>\n<body>\n  %s\n%s\n</body>\n</html>\n"
            ) % (_esc(ctitle), _chapter_heading_html(ctitle), html_body)
            z.writestr("OEBPS/c%04d.xhtml" % i, page, zipfile.ZIP_DEFLATED)
    return path
