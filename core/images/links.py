# -*- coding: utf-8 -*-
"""core.images.links

职责
    插图链接的识别与规范化：后缀表、URL 补全、值不值得试、正文里的图链扫描、<img> 解析。
不负责
    不发请求（除 _img_content_type 这类薄封装）、不存图。
依赖
    依赖 core.images.net 抓取、core.cleaning.rules 的 HTML 标签正则。
公开符号
    IMG_EXTS、IMG_MIMES、find_image_links、tag_attr、image_key、html_image_sources、image_links_in_text
维护提示
    image_key 是全流程的关联键（预取字典、落盘映射、EPUB 回填都用它），改算法等于让旧缓存失效。
"""

import os
import re
import urllib.parse
from ..cleaning.rules import URL_BODY_RE
from .codec import _IMG_EXT_BY_MIME, _IMG_KNOWN_EXT, _sniff_image_ext
from .net import IMG_MAX_BYTES, IMG_TIMEOUT, _IMG_TRAIL, _img_fetch, _img_full_url


IMG_EXTS = ("jpg", "jpeg", "png", "webp", "gif")


IMG_MIMES = ("image/jpeg", "image/png", "image/gif", "image/webp")


_IMG_SUFFIX = re.compile(r"\.(?:jpe?g|png|webp|gif)$", re.I)


def _img_suffix(url):
    """链接路径的后缀是不是常用图片格式（查询串、锚点不参与）。"""
    path = re.split(r"[?#]", url or "", 1)[0].rstrip("/")
    return bool(_IMG_SUFFIX.search(path))


_IMG_PAGE_EXT = (".htm", ".html", ".shtml", ".xhtml", ".php", ".asp", ".aspx",
                 ".jsp", ".jspx", ".do", ".action", ".cgi", ".pl", ".txt", ".exe")


def _img_worth_trying(url):
    """本地粗筛：明显不可能是图片的链接就别发请求了。

    一本书的正文里常有整篇的站点地址（https://www.xxxxx.com/、/book/1234/
    这种域名或目录首页），以前每条都要 HEAD/GET 一次，几百条能把导出拖很久。
    这里只拦「一眼假」的三种：
      ① 补不出完整地址的（相对路径）；
      ② 域名首页、目录页 —— 域名后面既没有文件名也没有查询参数；
      ③ 带网页后缀且没有参数的（index.html、book.php?id= 这种有参数的照试）。
    图床常见的不带图片后缀写法（/images?q=tbn:…、/showimg.php?id=9、
    /image/12345）都有参数或非网页后缀，一律放行 —— 宁可多请求一次，
    也不能把真插图漏掉。
    """
    full = _img_full_url(url)
    if not full:
        return False
    try:
        parts = urllib.parse.urlsplit(full)
    except ValueError:
        return False
    path = parts.path or ""
    if _IMG_SUFFIX.search(path):
        return True                     # 带图片后缀：候选
    if parts.query:
        return True                     # 有查询参数：图床常这么写，放行
    if not path or path.endswith("/"):
        return False                    # 域名首页 / 目录页：www.xxxxx.com/、/book/
    ext = os.path.splitext(path.rsplit("/", 1)[-1])[1].lower()
    return ext not in _IMG_PAGE_EXT    # 认不出的路径照旧试一次（可能是 /image/12345）


def _img_content_type(url, timeout=IMG_TIMEOUT):
    """请求一次，返回归一化的 Content-Type；链接失效、超时、非 http 一律返回 ""。"""
    return _img_fetch(url, timeout)[0]


def _is_image_url(url, timeout=IMG_TIMEOUT):
    """请求一次看响应头，判断是不是插图（「插图链接校验」的判定）。"""
    return _img_content_type(url, timeout) in IMG_MIMES


def _line_links(s):
    """一行里的所有链接，返回 [(起, 止, 网址)]；网址去掉粘在末尾的标点。"""
    out = []
    for m in URL_BODY_RE.finditer(s or ""):
        url = m.group(0).rstrip(_IMG_TRAIL)
        if url:
            out.append((m.start(), m.end(), url))
    return out


def find_image_links(s, verify=False, timeout=IMG_TIMEOUT, cache=None):
    """找出一行里的插图链接，返回 [(起, 止, 网址)]。

    verify=False：只看后缀（jpg/jpeg/png/webp/gif），不发任何请求；
    verify=True ：行内每个链接（含没有图片后缀的）都请求一次，响应头 Content-Type
                  是 image/jpeg、image/png、image/gif、image/webp 才算插图；
                  返回网页的、失效的都不算 —— 顺带完成失效检测。
                  域名首页/目录页（www.xxxxx.com/、/book/）本地就判掉，不发请求。
    cache 传入 dict 可让同一条链接只判一次：键是 image_key(url)，值是布尔；
           verify_cache(prefetch_images(...)) 的结果可以直接传进来复用。
    """
    out = []
    for start, end, url in _line_links(s):
        if verify:
            key = image_key(url)
            hit = cache.get(key) if cache is not None else None
            if hit is None:
                # 首页/目录页一眼不是图，先本地拦掉再联网（同 prefetch_images）
                hit = _img_worth_trying(url) and _is_image_url(url, timeout)
                if cache is not None:
                    cache[key] = hit
            ok = hit
        else:
            ok = _img_suffix(url)
        if ok:
            out.append((start, end, url))
    return out


_IMG_TAG_RE = re.compile(r"<img\b[^<>]*>", re.I)


def tag_attr(tag, name):
    """取标签里某个属性的值：双引号、单引号、不带引号三种写法都认。"""
    m = re.search(name + r"""\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'<>]+))""",
                  tag or "", re.I)
    return ((m.group(1) or m.group(2) or m.group(3) or "").strip()) if m else ""


def image_key(url):
    """链接归一化成映射键：补全协议、去掉正文里粘上的尾随标点，方便原样回找。"""
    return _img_full_url(url) or (url or "").strip().rstrip(_IMG_TRAIL)


def html_image_sources(s):
    """取出一行里 <img src="…"> 的链接。

    这类链接不看后缀：站内图片常写成 showimg.php?id=123，按后缀永远认不出。
    """
    out = []
    for tag in _IMG_TAG_RE.findall(s or ""):
        url = tag_attr(tag, "src")
        if url:
            out.append(url)
    return out


def image_links_in_text(text):
    """按出现顺序返回整篇正文里的全部链接（去重），作为插图下载的候选。

    这里不按后缀挑：图床常写 /images?q=tbn:… 这种没有后缀的地址，后缀永远认不出。
    是不是图由下载时的响应头 / 文件头判（见 _download_image），认不出的自然被丢掉。
    <img src> 里的链接也算候选 —— 它常不带后缀，且不一定出现在正文文字里。
    """
    seen = set()
    out = []
    for line in (text or "").splitlines():
        found = [u for _s, _e, u in _line_links(line)]
        found.extend(html_image_sources(line))
        for u in found:
            k = image_key(u)
            if k and k not in seen:
                seen.add(k)
                out.append(u)
    return out


def _image_ext(url, ctype, data):
    """确认这次响应确实是图，并给出后缀；不是图返回 ""。

    先看文件头（最可靠），再看响应头，最后才看链接后缀。
    """
    if not data or len(data) > IMG_MAX_BYTES:
        return ""
    ext = _sniff_image_ext(data)
    if ext:
        return ext
    # 文件头认不出时只信 Content-Type：返回网页、防盗链提示的都按失败处理
    if not ctype.startswith("image/"):
        return ""
    ext = _IMG_EXT_BY_MIME.get(ctype, "")
    if ext:
        return ext
    full = _img_full_url(url)
    ext = os.path.splitext(re.split(r"[?#]", full, 1)[0])[1].lower()
    return ext if ext in _IMG_KNOWN_EXT else ""
