# -*- coding: utf-8 -*-
"""core.cover

职责
    封面生成：十种内置风格的绘制、自动选图与裁切、网络封面下载落地。
不负责
    不打包 EPUB（用 core.export.epub）、不渲染主题预览。
依赖
    依赖 PIL（可选，缺失时降级）、core.images.net 抓网络封面、export.naming 定文件名。
公开符号
    COVER_SIZE、COVER_STYLES、DEFAULT_COVER_STYLE、find_cover_image、cover_style_ids、cover_style_name、cover_style_id、make_cover、cover_for_book、download_cover_image
维护提示
    字体缓存 _cover_font_cache 是模块级可变状态（省重复加载字体）；CoLOr/版式常量与 web 版画布实现同版式，改版式两端一起改。
"""

import io
import os
import re
import tempfile
from .images.codec import prepare_cover_image
from .images.download import _download_image
from .images.net import IMG_DL_TIMEOUT


COVER_SIZE = (600, 800)              # 3:4，与常见阅读器缩略图比例一致


_COVER_IMG_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif")


_COVER_FONTS = {
    "kai": (
        "C:/Windows/Fonts/simkai.ttf",        # 楷体
        "C:/Windows/Fonts/STKAITI.TTF",       # 华文楷体
        "C:/Windows/Fonts/msyh.ttc",          # 微软雅黑
        "C:/Windows/Fonts/simhei.ttf",        # 黑体
        "C:/Windows/Fonts/simsun.ttc",        # 宋体
        "/System/Library/Fonts/Supplemental/Songti.ttc",
        "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
        "/usr/share/fonts/truetype/arphic/uming.ttc",
    ),
    "hei": (
        "C:/Windows/Fonts/simhei.ttf",        # 黑体
        "C:/Windows/Fonts/msyh.ttc",          # 微软雅黑
        "C:/Windows/Fonts/STXIHEI.TTF",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/arphic/uming.ttc",
    ),
    "song": (
        "C:/Windows/Fonts/simsun.ttc",        # 宋体
        "C:/Windows/Fonts/STSONG.TTF",        # 华文宋体
        "C:/Windows/Fonts/msyh.ttc",
        "/System/Library/Fonts/Supplemental/Songti.ttc",
        "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
        "/usr/share/fonts/truetype/arphic/uming.ttc",
    ),
}


_cover_font_cache = {}


def _load_font(size, kind="kai"):
    """按风格加载中文字体，返回 PIL 字体对象；都不可用返回 None。"""
    key = (kind, size)
    if key in _cover_font_cache:
        return _cover_font_cache[key]
    font = None
    try:
        from PIL import ImageFont
    except Exception:
        _cover_font_cache[key] = None
        return None
    for path in _COVER_FONTS.get(kind) or _COVER_FONTS["kai"]:
        try:
            if not os.path.exists(path):
                continue
            font = ImageFont.truetype(path, size)
            break
        except Exception:
            continue
    _cover_font_cache[key] = font
    return font


def _book_stem(path):
    base = os.path.basename(path or "")
    base = re.sub(r"(?:\.(?:txt|text))+$", "", base, flags=re.I)
    return base.strip()


def _cover_images_in(folder):
    """目录里的图片 → {小写主名: 路径}，专供按主名回找封面用。"""
    try:
        names = os.listdir(folder)
    except OSError:
        return {}
    imgs = {}
    for n in names:
        stem, ext = os.path.splitext(n)
        if ext.lower() in _COVER_IMG_EXTS and stem.strip():
            imgs.setdefault(stem.strip().lower(), os.path.join(folder, n))
    return imgs


def find_cover_image(txt_path, title="", outdir=""):
    """找这本书同名的图片当封面（就是用户说的「当前目录下的同名图片」）。

    扫两处：书籍所在目录、导出目录（设置了才有）。同名图两处都存在时以
    书籍目录为准 —— 导出目录多半放的是「下载网络封面」下来的图，
    用户自己在书旁边放的图才是最准的那张。
    只认同名：<主名>.jpg / <主名>.cover.jpg / <书名>.jpg。
    不拿目录里随便一张 cover.jpg 兜底 —— 一个目录几十本书时会被全串成同一张。
    """
    keys = []
    for cand in (_book_stem(txt_path), (title or "").strip()):
        cand = cand.strip().lower()
        if not cand:
            continue
        keys += [cand, cand + ".cover", cand + "-cover", cand + "_cover"]
    if not keys:
        return None
    folders = []
    for folder in (os.path.dirname(os.path.abspath(txt_path or ".")), outdir):
        folder = os.path.abspath(folder) if folder else ""
        if not folder or not os.path.isdir(folder):
            continue
        # 导出目录就是书籍目录时不必再扫一遍
        if any(os.path.normcase(folder) == os.path.normcase(f) for f in folders):
            continue
        folders.append(folder)
    for folder in folders:
        imgs = _cover_images_in(folder)
        for k in keys:
            hit = imgs.get(k)
            if hit:
                return hit
    return None


COVER_STYLES = (
    ("sujian", "素笺", "Paper"),
    ("indigo", "靛蓝", "Indigo"),
    ("cinnabar", "朱印", "Vermilion"),
    ("ink", "墨韵", "Ink"),
    ("minimal", "极简", "Minimal"),
    ("rose", "玫瑰笺", "Rose"),
    ("seachart", "海图", "Sea Chart"),
    ("lemon", "柠檬印刷", "Lemon Press"),
    ("bamboo", "竹简", "Bamboo Slip"),
    ("terminal", "终端绿", "Terminal"),
)


DEFAULT_COVER_STYLE = COVER_STYLES[0][0]


def cover_style_ids():
    """全部内置风格的 id，顺序与界面下拉框一致。"""
    return [s[0] for s in COVER_STYLES]


def cover_style_name(style_id, lang="zh"):
    """风格 id → 界面显示名；认不出的 id 按默认风格显示。"""
    en = str(lang or "").lower().startswith("en")
    for sid, cn, en_name in COVER_STYLES:
        if sid == style_id:
            return en_name if en else cn
    return cover_style_name(DEFAULT_COVER_STYLE, lang)


def cover_style_id(name, lang="zh"):
    """界面显示名 → 风格 id（下拉框回读用）；认不出就返回默认 id。"""
    for sid in cover_style_ids():
        if cover_style_name(sid, lang) == name:
            return sid
    return DEFAULT_COVER_STYLE


def _draw_vcol(d, text, cx, y0, font, fill, lh=1.15):
    """竖排一列：逐字水平居中地往下画，返回下一行的 y。"""
    y = y0
    size = font.size
    for ch in text:
        try:
            tw = d.textlength(ch, font=font)
        except Exception:
            tw = size
        d.text((cx - tw / 2.0, y), ch, font=font, fill=fill)
        y += size * lh
    return y


def _vlayout(text, box_w, box_h, hi=112, lo=22, lh=1.15, ratio=1.35):
    """竖排字号与列数：短书名一列到底（别拆成 3+1），一列放不下才从右往左折。"""
    n = max(1, len(text))
    for s in range(hi, lo, -2):
        if n * s * lh <= box_h and s * ratio <= box_w:
            return s, n, 1
    for s in range(hi, lo, -2):
        per = max(1, int(box_h / (s * lh)))
        cols = -(-n // per)
        if cols * s * ratio <= box_w:
            return s, per, cols
    per = max(1, int(box_h / (lo * lh)))
    return lo, per, -(-n // per)


def _draw_vtitle(d, text, box, fill, kind="kai", hi=112, lh=1.15, ratio=1.35,
                 right_edge=None):
    """在 box=(左, 上, 右, 下) 里竖排书名，返回排版信息（没字体时返回 None）。

    right_edge 给了就靠右排（书名整体贴右边，左侧留白给作者/界栏），
    否则在 box 里水平居中。
    """
    left, top, right, bottom = box
    size, per, cols = _vlayout(text, right - left, bottom - top,
                               hi=hi, lh=lh, ratio=ratio)
    font = _load_font(size, kind)
    if font is None:
        return None
    col_w = size * ratio
    if right_edge is None:
        total = cols * col_w - (col_w - size)
        x_right = (left + right) / 2.0 + total / 2.0 - size / 2.0
    else:
        x_right = right_edge - size / 2.0
        need = x_right - (cols - 1) * col_w - size / 2.0
        if need < left + 12:                 # 折列时别把最左一列挤出画面
            x_right += left + 12 - need
    block_h = min(per, len(text)) * size * lh
    y0 = top + ((bottom - top) - block_h) / 2.0
    for ci in range(cols):
        chunk = text[ci * per:(ci + 1) * per]
        if chunk:
            _draw_vcol(d, chunk, x_right - ci * col_w, y0, font, fill, lh)
    return {"size": size, "font": font, "per": per, "cols": cols,
            "x_right": x_right, "y0": y0, "block_h": block_h}


def _hwidth(d, text, font, track=0):
    """横排整行宽度（含字间距），算不出来就按字号估。"""
    try:
        return (sum(d.textlength(c, font=font) for c in text)
                + track * (len(text) - 1))
    except Exception:
        return len(text) * (font.size + track)


def _draw_htext(d, text, cx, y, font, fill, track=0):
    """横排画一行并水平居中，track 是字间距（极简风格的疏排）。"""
    x = cx - _hwidth(d, text, font, track) / 2.0
    for ch in text:
        d.text((x, y), ch, font=font, fill=fill)
        try:
            x += d.textlength(ch, font=font) + track
        except Exception:
            x += font.size + track


def _fit_hfont(d, text, max_w, kind="kai", hi=34, lo=15, track=0):
    """横排文字：在 max_w 内找最大字号，返回字体（没字体返回 None）。"""
    for s in range(hi, max(lo, 8) - 1, -1):
        f = _load_font(s, kind)
        if f is None:
            return None
        if _hwidth(d, text, f, track) <= max_w:
            return f
    return _load_font(lo, kind)


def _draw_author(d, text, cx, y, max_w, fill, kind="kai", hi=32, lo=16, track=0):
    """横排作者名：超宽自动缩字号，居中画在 y 行。"""
    font = _fit_hfont(d, text, max_w, kind, hi, lo, track)
    if font is not None:
        _draw_htext(d, text, cx, y, font, fill, track)


def _vgradient(size, top, bottom):
    """竖向渐变底：逐行画线，600x800 也就几毫秒，不必引第三方库。"""
    from PIL import Image, ImageDraw
    w, h = size
    im = Image.new("RGB", size, top)
    d = ImageDraw.Draw(im)
    steps = float(max(1, h - 1))
    for y in range(h):
        t = y / steps
        d.line([0, y, w, y], fill=(
            int(top[0] + (bottom[0] - top[0]) * t),
            int(top[1] + (bottom[1] - top[1]) * t),
            int(top[2] + (bottom[2] - top[2]) * t)))
    return im


def _cover_sujian(text, author, size):
    """素笺：宣纸底 + 双层旧金细框 + 竖排楷体书名，书名上下各一道鱼尾金线。"""
    from PIL import Image, ImageDraw
    W, H = size
    PAPER, INK = (246, 241, 228), (47, 42, 36)
    GOLD, GRAY = (198, 180, 148), (120, 110, 96)
    im = Image.new("RGB", size, PAPER)
    d = ImageDraw.Draw(im)
    d.rectangle([18, 18, W - 19, H - 19], outline=GOLD, width=2)
    d.rectangle([30, 30, W - 31, H - 31], outline=GOLD, width=1)

    # 书名区上留 150、下留 190：作者行在 H-128，下方的鱼尾线不能压到它
    info = _draw_vtitle(d, text, (130, 150, W - 130, H - 190), INK, "kai", hi=112)
    if info:
        px_ = info["size"]
        half = px_ * 0.62
        cx = info["x_right"]
        d.line([cx - half, info["y0"] - px_ * 0.55,
                cx + half, info["y0"] - px_ * 0.55], fill=GOLD, width=2)
        d.line([cx - half, info["y0"] + info["block_h"] + px_ * 0.38,
                cx + half, info["y0"] + info["block_h"] + px_ * 0.38],
               fill=GOLD, width=2)
    if author:
        _draw_author(d, author, W / 2.0, H - 128, W - 150, GRAY)
    return im


def _cover_indigo(text, author, size):
    """靛蓝：深靛蓝渐变 + 冷灰细框 + 米白竖排书名，左侧一道竖金线当界栏。"""
    from PIL import ImageDraw
    W, H = size
    im = _vgradient(size, (34, 50, 78), (13, 20, 34))
    d = ImageDraw.Draw(im)
    d.rectangle([34, 34, W - 35, H - 35], outline=(92, 112, 146), width=1)
    d.rectangle([44, 44, W - 45, H - 45], outline=(64, 80, 110), width=1)

    info = _draw_vtitle(d, text, (0, 96, W, H - 200), (240, 232, 214),
                        "kai", hi=100, right_edge=W - 88)
    if info:
        px_ = info["size"]
        x = info["x_right"] - px_ * 0.95
        d.line([x, info["y0"] - px_ * 0.26, x,
                info["y0"] + info["block_h"] + px_ * 0.26],
               fill=(146, 122, 84), width=2)
        if author:
            font = _load_font(30, "kai")
            if font is not None:
                _draw_vcol(d, author, 108, info["y0"] + px_ * 1.9,
                           font, (150, 164, 188))
    return im


def _cover_cinnabar(text, author, size):
    """朱印：米色纸面，右侧朱红色条内竖排反白书名，左侧竖排作者加「著」。"""
    from PIL import Image, ImageDraw
    W, H = size
    im = Image.new("RGB", size, (243, 236, 224))
    d = ImageDraw.Draw(im)
    bx0, bx1 = W - 224, W - 58
    d.rectangle([bx0, 58, bx1, H - 58], fill=(152, 52, 42))

    _draw_vtitle(d, text, (bx0 + 12, 84, bx1 - 12, H - 84),
                 (246, 238, 226), "kai", hi=74)
    if author:
        font = _load_font(34, "kai")
        if font is not None:
            y = _draw_vcol(d, author, 112, 130, font, (56, 46, 38))
            small = _load_font(22, "kai")
            if small is not None:
                _draw_vcol(d, "著", 112, y + 14, small, (154, 140, 120))
    return im


def _cover_ink(text, author, size):
    """墨韵：近黑渐变 + 模糊墨晕 + 极暗细框 + 暖白竖排书名。"""
    from PIL import Image, ImageDraw, ImageFilter
    W, H = size
    im = _vgradient(size, (36, 35, 33), (11, 11, 12))
    wash = Image.new("L", size, 0)
    wd = ImageDraw.Draw(wash)
    wd.ellipse([-W * 0.25, H * 0.18, W * 0.85, H * 1.05], fill=110)
    wd.ellipse([W * 0.45, -H * 0.12, W * 1.25, H * 0.55], fill=70)
    wash = wash.filter(ImageFilter.GaussianBlur(90))
    im = Image.composite(Image.new("RGB", size, (58, 55, 50)), im, wash)

    d = ImageDraw.Draw(im)
    d.rectangle([42, 42, W - 43, H - 43], outline=(78, 73, 64), width=1)
    info = _draw_vtitle(d, text, (0, 96, W, H - 200), (230, 224, 211),
                        "kai", hi=104, right_edge=W - 106)
    if info:
        px_ = info["size"]
        cx, half = info["x_right"], px_ * 0.34
        d.line([cx - half, info["y0"] - px_ * 0.28,
                cx + half, info["y0"] - px_ * 0.28],
               fill=(150, 126, 86), width=2)
        y_bot = info["y0"] + info["block_h"] + px_ * 0.16
        d.line([cx - half, y_bot, cx + half, y_bot],
               fill=(150, 126, 86), width=2)
    if author:
        _draw_author(d, author, W / 2.0, H - 132, W - 150,
                     (138, 130, 118), track=6)
    return im


def _cover_minimal(text, author, size):
    """极简：米白底 + 黑体疏排横书书名，下面一行小字作者。"""
    from PIL import Image, ImageDraw
    W, H = size
    im = Image.new("RGB", size, (247, 246, 243))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W - 1, H - 1], outline=(228, 226, 220), width=1)

    # 字距按字号比例算，所以字号得连字距一起试，不能先定字号再排
    size_px, font = 96, None
    while size_px > 22:
        font = _load_font(size_px, "hei")
        if font is None:
            break
        if _hwidth(d, text, font, size_px * 0.12) <= W - 200:
            break
        size_px -= 4
    if font is not None:
        cy = H * 0.46
        _draw_htext(d, text, W / 2.0, cy - size_px / 2.0, font,
                    (32, 31, 30), size_px * 0.12)
        if author:
            _draw_author(d, author, W / 2.0, cy + size_px * 0.92, W - 240,
                         (122, 118, 112), "hei", hi=26, lo=14, track=8)
    return im


def _dashed_rect(d, box, fill, width=1, dash=10, gap=6):
    """画虚线框：横竖两条边分别虚线化，纯 PIL 实现，不依赖额外绘图库。"""
    x0, y0, x1, y1 = box
    for x in range(x0, x1, dash + gap):
        d.line([x, y0, min(x + dash, x1), y0], fill=fill, width=width)
        d.line([x, y1, min(x + dash, x1), y1], fill=fill, width=width)
    for y in range(y0, y1, dash + gap):
        d.line([x0, y, x0, min(y + dash, y1)], fill=fill, width=width)
        d.line([x1, y, x1, min(y + dash, y1)], fill=fill, width=width)


def _cover_rose(text, author, size):
    """玫瑰笺：浅玫瑰纸面 + 梅紫双线框 + 横排压印书名与菱形角饰。"""
    from PIL import Image, ImageDraw
    W, H = size
    PAPER, PLUM = (250, 239, 242), (106, 56, 80)
    LINE, MUTED = (214, 170, 188), (150, 98, 122)
    im = Image.new("RGB", size, PAPER)
    d = ImageDraw.Draw(im)
    d.rectangle([26, 26, W - 27, H - 27], outline=LINE, width=2)
    d.rectangle([36, 36, W - 37, H - 37], outline=LINE, width=1)
    for x, y in ((26, 26), (W - 27, 26), (26, H - 27), (W - 27, H - 27)):
        d.rectangle([x - 4, y - 4, x + 4, y + 4], fill=PLUM)

    font = _fit_hfont(d, text, W - 190, "kai", hi=76, lo=28, track=6)
    if font is not None:
        y = H * 0.34
        _draw_htext(d, text, W / 2.0, y, font, PLUM, 6)
        d.line([W / 2.0 - 90, y + font.size + 34,
                W / 2.0 + 90, y + font.size + 34], fill=LINE, width=2)
        d.rectangle([W / 2.0 - 5, y + font.size + 29,
                     W / 2.0 + 5, y + font.size + 39], fill=PLUM)
    if author:
        _draw_author(d, author, W / 2.0, H * 0.52, W - 220, MUTED,
                     "kai", hi=30, lo=16, track=4)
    return im


def _cover_seachart(text, author, size):
    """海图：海青纸面 + 虚线海图框与罗盘标 + 蓝绿横排书名。"""
    from PIL import Image, ImageDraw
    W, H = size
    PAPER, INK = (236, 247, 247), (27, 62, 68)
    ACCENT, LINE = (32, 118, 126), (123, 174, 180)
    im = Image.new("RGB", size, PAPER)
    d = ImageDraw.Draw(im)
    d.rectangle([18, 18, W - 19, H - 19], fill=(248, 253, 253),
                outline=LINE, width=2)
    _dashed_rect(d, (30, 30, W - 31, H - 31), ACCENT, width=1, dash=12, gap=7)
    d.ellipse([52, 52, 94, 94], outline=ACCENT, width=2)
    d.line([73, 58, 73, 88], fill=ACCENT, width=2)
    d.line([58, 73, 88, 73], fill=ACCENT, width=2)

    font = _fit_hfont(d, text, W - 190, "hei", hi=74, lo=26, track=4)
    if font is not None:
        y = H * 0.38
        _draw_htext(d, text, W / 2.0, y, font, INK, 4)
        d.line([W / 2.0 - 110, y + font.size + 30,
                W / 2.0 + 110, y + font.size + 30], fill=ACCENT, width=2)
    if author:
        _draw_author(d, author, W / 2.0, H * 0.57, W - 230, LINE,
                     "hei", hi=26, lo=14, track=3)
    return im


def _cover_lemon(text, author, size):
    """柠檬印刷：亮黄与纯黑强对比，标题黄底黑框带黑投影，作者反白黑条。"""
    from PIL import Image, ImageDraw
    W, H = size
    PAPER, YELLOW, BLACK = (255, 251, 230), (242, 213, 46), (23, 23, 15)
    im = Image.new("RGB", size, PAPER)
    d = ImageDraw.Draw(im)
    d.rectangle([46, 118, W - 46, 272], fill=BLACK)
    d.rectangle([38, 110, W - 54, 264], fill=YELLOW, outline=BLACK, width=3)
    for i in range(3):
        d.rectangle([W - 96, 70 + i * 12, W - 32, 76 + i * 12], fill=BLACK)

    font = _fit_hfont(d, text, W - 140, "hei", hi=68, lo=26, track=2)
    if font is not None:
        _draw_htext(d, text, W / 2.0, 110 + (154 - font.size) / 2.0,
                    font, BLACK, 2)
    d.rectangle([72, H - 214, W - 72, H - 158], fill=BLACK)
    if author:
        _draw_author(d, author, W / 2.0, H - 207, W - 180, YELLOW,
                     "hei", hi=28, lo=15, track=3)
    return im


def _cover_bamboo(text, author, size):
    """竹简：淡竹纹底 + 深竹绿书签 + 米白竖排书名，古典但不沿用旧金框。"""
    from PIL import Image, ImageDraw
    W, H = size
    PAPER, STRIPE = (232, 220, 195), (222, 208, 179)
    GREEN, CREAM = (70, 84, 59), (245, 240, 223)
    im = Image.new("RGB", size, PAPER)
    d = ImageDraw.Draw(im)
    for x in range(0, W, 22):
        d.line([x, 0, x, H], fill=STRIPE, width=1)
    d.rectangle([44, 72, W - 45, H - 72], fill=GREEN,
                outline=(139, 154, 108), width=2)

    info = _draw_vtitle(d, text, (110, 120, W - 110, H - 180),
                        CREAM, "kai", hi=92)
    if info:
        px_ = info["size"]
        cx, half = info["x_right"], px_ * 0.5
        d.line([cx - half, info["y0"] - px_ * 0.4,
                cx + half, info["y0"] - px_ * 0.4],
               fill=(180, 196, 140), width=2)
        d.line([cx - half, info["y0"] + info["block_h"] + px_ * 0.28,
                cx + half, info["y0"] + info["block_h"] + px_ * 0.28],
               fill=(180, 196, 140), width=2)
    if author:
        _draw_author(d, author, W / 2.0, H - 150, W - 180, (88, 104, 72),
                     "kai", hi=28, lo=15, track=4)
    return im


def _cover_terminal(text, author, size):
    """终端绿：近黑底 + 细网格 + 荧光绿命令式书名，科幻技术感。"""
    from PIL import Image, ImageDraw
    W, H = size
    BG, GRID = (11, 18, 14), (22, 44, 30)
    GREEN, DIM = (125, 255, 155), (63, 143, 83)
    im = Image.new("RGB", size, BG)
    d = ImageDraw.Draw(im)
    for y in range(60, H, 24):
        d.line([36, y, W - 36, y], fill=GRID, width=1)
    d.rectangle([28, 44, W - 29, H - 45], outline=DIM, width=1)
    d.rectangle([28, 44, W - 29, 84], fill=(16, 34, 22))

    prompt = "> " + text
    font = _fit_hfont(d, prompt, W - 150, "hei", hi=58, lo=22, track=1)
    if font is not None:
        y = H * 0.34
        _draw_htext(d, prompt, W / 2.0, y, font, GREEN, 1)
        d.line([W / 2.0 - 120, y + font.size + 26,
                W / 2.0 + 120, y + font.size + 26], fill=DIM, width=1)
    if author:
        _draw_author(d, "// " + author, W / 2.0, H * 0.55, W - 180, DIM,
                     "hei", hi=26, lo=14, track=2)
    return im


_COVER_DRAW = {
    "sujian": _cover_sujian,
    "indigo": _cover_indigo,
    "cinnabar": _cover_cinnabar,
    "ink": _cover_ink,
    "minimal": _cover_minimal,
    "rose": _cover_rose,
    "seachart": _cover_seachart,
    "lemon": _cover_lemon,
    "bamboo": _cover_bamboo,
    "terminal": _cover_terminal,
}


def make_cover(title, author="", size=COVER_SIZE, style=DEFAULT_COVER_STYLE):
    """按风格画一张内置封面（默认「素笺」：宣纸底 + 旧金细框 + 竖排楷体书名）。

    style: COVER_STYLES 里的 id；认不出（旧配置、手改过的值）就画默认风格。
    返回 (data, "cover.jpg", "image/jpeg", w, h)；PIL 不可用返回 None
    （该 epub 就不带封面，与旧版行为一致，不抛异常）。
    """
    try:
        from PIL import Image                # noqa: F401  （只用来探活）
    except Exception:
        return None
    text = (title or "未命名").strip() or "未命名"
    author = (author or "").strip()
    draw = _COVER_DRAW.get(style) or _COVER_DRAW[DEFAULT_COVER_STYLE]
    im = draw(text, author, size)
    if im is None:
        return None
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90, optimize=True)
    return buf.getvalue(), "cover.jpg", "image/jpeg", size[0], size[1]


def cover_for_book(txt_path, title, author="", mode="auto", outdir="",
                   style=DEFAULT_COVER_STYLE):
    """按模式为这本书准备封面，返回 (data, name, mime, w, h) 或 None。

    mode: "none" 不带封面 / "default" 只生成内置封面 /
          "auto"（默认）先找同名图片，找不到再按 style 生成内置封面
    outdir: 导出目录；给了就一起扫同名图（书籍目录优先，见 find_cover_image）
    style: 内置封面风格 id（见 COVER_STYLES），只影响「找不到同名图」那一步
    """
    if mode == "none":
        return None
    if mode != "default":
        found = find_cover_image(txt_path, title, outdir)
        if found:
            got = prepare_cover_image(found)
            if got:
                return got
    return make_cover(title, author, style=style)


def download_cover_image(url, dest_path, timeout=IMG_DL_TIMEOUT):
    """下载一张网络封面：转成 JPEG 后写到 dest_path。

    返回 prepare_cover_image 的元组 (data, name, mime, w, h)；下载失败、
    链接返回的不是图片、写盘失败一律返回 None，由界面提示用户重试。
    请求走插图下载同一套逻辑（超时、体积上限、按文件头认格式）。
    """
    data, ext, _ctype = _download_image(url, timeout)
    if not data:
        return None
    tmp = None
    got = None
    try:
        fd, tmp = tempfile.mkstemp(suffix=ext or ".jpg")
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        got = prepare_cover_image(tmp)
    except Exception:
        got = None
    finally:
        if tmp:
            try:
                os.remove(tmp)
            except OSError:
                pass
    if not got:
        return None
    folder = os.path.dirname(dest_path)
    try:
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(dest_path, "wb") as f:
            f.write(got[0])
    except OSError:
        return None
    return got
