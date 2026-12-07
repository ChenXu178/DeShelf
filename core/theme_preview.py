# -*- coding: utf-8 -*-
"""core.theme_preview

职责
    主题预览图：拼预览 HTML、调无头浏览器截图、按 PPI 折算视口、生成缩略图。
不负责
    不解析主题 CSS（用 core.theme）、不画封面。
依赖
    依赖 core.theme 的视口常量、core.export.epub 的章节标题结构；
    html2image 为延迟导入的可选依赖。
公开符号
    clamp_ppi、theme_viewport、theme_preview_html、NoBrowser、RenderFailed、make_renderer、render_png、render_theme_thumb
维护提示
    截图失败必须抛 RenderFailed 并写清原因（浏览器被单实例接管时 html2image 会返回不存在的路径）；无头 profile 目录走 atexit 清理。
"""

import atexit
import html
import os
import shutil
import tempfile
from .export.epub import _chapter_heading_html
from .theme import (
    CSS_DPI, THEME_PPI_MAX, THEME_PPI_MIN, THEME_PREVIEW_PPI,
    THEME_PREVIEW_SIZE, theme_thumb_path,
)


_PREVIEW_IMG = ("data:image/svg+xml;charset=utf-8,"
                "%3Csvg xmlns='http://www.w3.org/2000/svg' width='720' height='460'%3E"
                "%3Crect width='720' height='460' fill='%23c9d2da'/%3E"
                "%3Ccircle cx='556' cy='118' r='56' fill='%23e7ecf0'/%3E"
                "%3Cpath d='M0 372 L196 236 L384 306 L556 198 L720 322 L720 460 L0 460 Z'"
                " fill='%23a7b5c1'/%3E"
                "%3C/svg%3E")


_PREVIEW_BODY = """  <p>黄昏时山道上起了雾，挑担的人把担子换到另一边肩头，一级一级往下走。石阶被雨水浸得发暗，鞋底踩上去，能听见细小的水声。</p>
  <p>溪水从石缝里穿出来，声音不大，却盖过了远处的雷。树下有人歇脚，把斗笠摘下来搁在膝上，帽檐还在一滴一滴地落水。</p>
  <p>“再走半个时辰就到镇上了。”他说，“这雨最多下到掌灯时分。”</p>
  <div class="pic"><img class="pic" src="%s" alt=""/></div>
  <p class="cap">图一 · 山道、溪桥与雨中的石阶</p>
  <p>雾一路漫上来，把山下的屋脊、田埂和那条浅溪都收拢在里头。等到掌灯时分，镇上的人家亮起第一盏灯，顺着石阶往下看，像一粒落进灰白里的琥珀。</p>""" % _PREVIEW_IMG


_PREVIEW_BODY_LONG = """  <p>黄昏时山道上起了雾，挑担的人把担子换到另一边肩头，一级一级往下走。石阶被雨水浸得发暗，鞋底踩上去，能听见细小的水声。</p>
  <p>溪水从石缝里穿出来，声音不大，却盖过了远处的雷。树下有人歇脚，把斗笠摘下来搁在膝上，帽檐还在一滴一滴地落水。</p>
  <p>“再走半个时辰就到镇上了。”他说，“这雨最多下到掌灯时分。”</p>
  <div class="pic"><img class="pic" src="%s" alt=""/></div>
  <p class="cap">图一 · 山道、溪桥与雨中的石阶</p>
  <p>雾一路漫上来，把山下的屋脊、田埂和那条浅溪都收拢在里头。等到掌灯时分，镇上的人家亮起第一盏灯，顺着石阶往下看，像一粒落进灰白里的琥珀。</p>
  <p>桥是老石桥，桥面的石板被磨得中间凹下去，雨天里积着浅浅一线水。过桥时他放轻了脚步，怕担子晃，也怕踩滑了。</p>
  <p>桥头有一间茶棚，竹帘半卷。掌柜的正往炉子里添炭，见他进来也不多话，只把一碗热茶推过来，茶面上浮着两片碎叶。</p>
  <p>“今年的雨来得早。”掌柜的说。</p>
  <p>“早。”他把斗笠靠在门边，“田里的稻子还差半个月。”</p>
  <p>雨声在竹帘外面铺开，像有人在远处筛豆子。棚角堆着半旧的箩筐，绳索上挂着一串晒干的红辣椒，颜色在昏灯下显得沉。</p>
  <p>喝完茶，雨果然小了。他重新挑起担子走出茶棚，石阶尽头是镇子的灯，一盏接一盏，把水洼照亮。</p>
  <p>后来他常想起那一晚：山道、溪桥、半碗剩茶，还有雨里那盏始终没有熄的灯。</p>""" % _PREVIEW_IMG


def clamp_ppi(ppi):
    """把 PPI 夹到可用区间；非法值（0 / 文字）退回默认值 THEME_PREVIEW_PPI。

    界面输入与默认常量都走这里，两条路才会得到同一个数。
    """
    try:
        val = float(ppi)
    except (TypeError, ValueError):
        return float(THEME_PREVIEW_PPI)
    if val <= 0 or val != val:  # <=0 或 NaN
        return float(THEME_PREVIEW_PPI)
    return max(float(THEME_PPI_MIN), min(float(THEME_PPI_MAX), val))


def theme_viewport(size, ppi=None):
    """目标像素尺寸 + PPI → (CSS 视口宽高, 设备像素比)。

    截图按「CSS 视口（DIP）× 设备像素比」出图，所以视口 = 像素尺寸 / dpr，
    dpr = ppi / CSS_DPI（CSS 的 px/inch 基准固定是 96）。ppi = 96 时两者相等，
    与旧行为一致；ppi 省略时取默认值 THEME_PREVIEW_PPI。

    注意分母是 CSS_DPI 而不是 THEME_PREVIEW_PPI：后者只是默认值，
    改它不能改变换算关系，否则「改常量」与「在界面上输入同一个数」会出两张图。
    """
    if ppi is None:
        ppi = THEME_PREVIEW_PPI
    dpr = clamp_ppi(ppi) / float(CSS_DPI)
    w, h = int(size[0]), int(size[1])
    vw, vh = int(round(w / dpr)), int(round(h / dpr))
    return (max(1, vw), max(1, vh)), dpr


def theme_preview_html(css, width, full=False):
    """把一套 CSS 套进与 write_epub 相同的页面结构，供截图预览。

    full=True 用长正文（左侧大图），否则用短正文（列表缩略图）。
    width 是 CSS 视口宽度（DIP，由 theme_viewport 按 PPI 折算），不是截图像素宽。
    末尾补一条预览专用规则：无头浏览器的排版视口是默认宽度（不是截图宽度），
    不把 html 宽度定死，正文就会按更宽的行长排版、右边被截掉。
    """
    fix = "html{width:%dpx !important;overflow-x:hidden;}" % int(width)
    return (
        "<!DOCTYPE html>\n"
        '<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="zh-CN">\n'
        "<head>\n"
        '  <meta charset="utf-8"/>\n'
        "  <title>版面主题预览</title>\n"
        "  <style>\n%s\n%s\n  </style>\n"
        "</head>\n"
        "<body>\n"
        "  %s\n"
        "%s\n"
        "</body>\n"
        "</html>\n"
    ) % (css, fix, _chapter_heading_html("第一章 山雨"),
         _PREVIEW_BODY_LONG if full else _PREVIEW_BODY)


class NoBrowser(Exception):
    """本机找不到可用的浏览器，没法把 HTML 渲成图。"""


class RenderFailed(Exception):
    """浏览器找到了，但它没吐出截图（被策略拦、profile 被接管、目录不可写…）。"""


_RENDER_PROFILE = None


def _render_profile():
    """给无头浏览器一个**独立**的 profile 目录。

    Chrome/Edge 本来就在跑的时候，同一个 profile 会被单实例机制接管：新起的
    `--headless --screenshot` 进程把活儿甩给已有实例就退出，截图文件压根不生成，
    html2image 却照样返回一个路径 —— 表现就是「无法渲染」。
    给每次进程一个临时 profile，才能保证真的起了一个无头实例。
    """
    global _RENDER_PROFILE
    if _RENDER_PROFILE is None or not os.path.isdir(_RENDER_PROFILE):
        _RENDER_PROFILE = tempfile.mkdtemp(prefix="deshelf-render-")
        atexit.register(shutil.rmtree, _RENDER_PROFILE, True)   # 退出时清掉
    return _RENDER_PROFILE


def make_renderer(outdir):
    """建一个 html2image 实例：Chrome / Edge / Chromium 依次尝试。

    每次 screenshot 都会新起一次无头浏览器（一张约 2~3 秒），所以能省的启动
    步骤都省掉；outdir 是截图落地目录，save_as 只给文件名即可。
    三个都找不到时抛 NoBrowser；html2image 本身没打进包时也归到这一类
    （打包漏模块同样是「没法渲染」，提示语里会写清楚）。
    """
    try:
        from html2image import Html2Image
    except Exception as e:                      # 模块没打包进来 / 依赖缺失
        raise NoBrowser("html2image 不可用：%s" % e)
    flags = ["--no-sandbox", "--disable-gpu", "--hide-scrollbars",
             # 基准值：render_png 每张图按 PPI 改写这一条（96 PPI = 1:1）
             "--force-device-scale-factor=1",
             "--default-background-color=FFFFFFFF",
             "--no-first-run", "--no-default-browser-check",
             "--disable-extensions", "--disable-sync",
             "--disable-background-networking", "--disable-component-update",
             "--disable-features=Translate,BackForwardCache",
             "--user-data-dir=" + _render_profile()]
    err = None
    for browser in ("chrome", "edge", "chromium"):
        try:
            return Html2Image(output_path=outdir, browser=browser,
                              custom_flags=list(flags), disable_logging=True)
        except Exception as e:                  # 没装这个浏览器 -> 换下一个
            err = e
    raise NoBrowser(str(err) or "no browser found")


def _set_scale_factor(hti, dpr):
    """让截图按 dpr 出图：就地改写实例上的 --force-device-scale-factor。

    html2image 把 flags 挂在浏览器对象上（构造一次、反复截图），而那些 flags
    每张图都要用，所以这里只替换这一条，不为了换个 PPI 就重新探测一遍浏览器。
    拿不到 flags（测试里的假渲染器）就安静跳过。
    """
    flag = "--force-device-scale-factor=%s" % round(float(dpr), 4)
    flags = getattr(getattr(hti, "browser", None), "flags", None)
    if not isinstance(flags, list):
        return
    for i, f in enumerate(flags):
        if str(f).startswith("--force-device-scale-factor"):
            flags[i] = flag
            return
    flags.append(flag)


def render_png(hti, html, out_path, size, ppi=None):
    """渲一张图，并确认它**真的落盘**，返回图片路径。

    size 是想要的截图像素尺寸，ppi 决定渲染密度（省略时取 THEME_PREVIEW_PPI）：
    浏览器按 theme_viewport() 折出来的 CSS 视口排版、再按 dpr 出图，所以同一块
    「屏幕」在 PPI 更高时正文相对更大，与真机一致（ppi=96 时与旧行为完全相同）。

    html2image 的 screenshot 只返回「计划写的路径」，浏览器没出图（headless
    被策略拦住、被已运行的实例接管、输出目录不可写、启动就崩）也照样返回，
    调用方拿着这个不存在的路径去贴图，就会炸成一个跟原因毫无关系的错。
    这里提前验一下，失败时抛 RenderFailed 并写清路径，便于用户/日志排查。
    """
    out_path = os.path.abspath(out_path)
    name = os.path.basename(out_path)
    dip, dpr = theme_viewport(size, ppi)
    _set_scale_factor(hti, dpr)
    try:
        got = hti.screenshot(html_str=html, save_as=name, size=dip)
    except Exception as e:
        raise RenderFailed("浏览器启动失败：%s" % e)
    path = (got or [out_path])[0]
    if not os.path.isfile(path) or os.path.getsize(path) <= 0:
        raise RenderFailed("浏览器没有输出截图：%s" % path)
    return path


def render_theme_thumb(theme, size=None, renderer=None, ppi=None,
                       raw_path=None):
    """把一套主题渲成预览图，返回截图路径。

    theme 是 list_themes() 的一项；size 默认 THEME_PREVIEW_SIZE；
    renderer 传上一次的实例可省掉重新探测浏览器的开销；
    ppi 与界面上的预览 PPI 同义，省略时取默认值 THEME_PREVIEW_PPI。
    raw_path 给定时截图写到那里（生成脚本先出 PNG 再转 WebP），否则仍写
    主题的同名预览图路径。
    """
    w, h = size or THEME_PREVIEW_SIZE
    dip, _dpr = theme_viewport((w, h), ppi)
    css_path = theme["path"]
    out = raw_path or theme_thumb_path(css_path)
    r = renderer or make_renderer(os.path.dirname(css_path))
    return render_png(r, theme_preview_html(theme["css"], dip[0]), out,
                      (w, h), ppi)
