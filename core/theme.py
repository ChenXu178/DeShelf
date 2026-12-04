# -*- coding: utf-8 -*-
"""core.theme

职责
    EPUB 版面主题的数据层：CSS 位置解析、内置/自定义主题枚举、主题 CSS 读取与视口换算常量。
不负责
    不渲染预览图（用 core.theme_preview）。
依赖
    仅标准库 os/re；被 theme_preview、cover 与界面层使用。
公开符号
    STYLE_SUBDIR、DEFAULT_THEME、CUSTOM_PREFIX、THEME_PREVIEW_SIZE、THEME_THUMB_SUFFIX、CSS_DPI、THEME_PREVIEW_PPI、THEME_PPI_MIN、THEME_PPI_MAX、app_root、styles_dir、parse_theme、read_css、custom_theme_id、is_custom_theme、custom_theme_path、load_theme、theme_thumb_path、list_themes、theme_css
维护提示
    主题目录结构（styles/<id>/<id>.css）与打包后的路径回退见 app_root，改布局要同时改 spec 的 datas。
"""

import os
import re
import sys


STYLE_SUBDIR = os.path.join("styles")


DEFAULT_THEME = "01-minimal.css"


CUSTOM_PREFIX = "custom:"


THEME_PREVIEW_SIZE = (824 , 1648)


THEME_THUMB_SUFFIX = ".webp"       # 预览图与 CSS 同名：01-minimal.css -> 01-minimal.webp


CSS_DPI = 96


THEME_PREVIEW_PPI = 160


THEME_PPI_MIN, THEME_PPI_MAX = 48, 1200


_THEME_META_RE = re.compile(r"@(?:theme-)?([A-Za-z]+)\s*:\s*([^\r\n*]+)")


def app_root():
    """程序根目录：源码运行时是项目根，PyInstaller 运行时是解包目录。

    本文件在 core/ 子包内，`__file__` 的目录比项目根深一层，所以向上取一级；
    若将来把 core 摊平到根目录（没有 core 这一层）也能正确返回根目录。
    """
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return meipass
    here = os.path.dirname(os.path.abspath(__file__))
    if os.path.basename(here) == "core":
        return os.path.dirname(here)
    return here


def styles_dir():
    """styles 的绝对路径（不保证存在）。

    优先 EXE 同级的 styles：主题是纯数据，用户想自己加一套 CSS
    直接放进去即可；其次才用打包进程序里的内置副本。
    """
    roots = []
    if getattr(sys, "frozen", False):
        roots.append(os.path.dirname(os.path.abspath(sys.executable)))
    roots.append(app_root())
    for r in roots:
        d = os.path.join(r, STYLE_SUBDIR)
        if os.path.isdir(d):
            return d
    return os.path.join(roots[0], STYLE_SUBDIR)


def parse_theme(css, fid=""):
    """从 CSS 头部注释读出主题信息，返回 {id, name, version, desc, css, named}。

    读不到 @theme-name 时退回文件名，保证任何合法 CSS 都能当主题用；
    named 标记有没有真的读到名字（自定义 CSS 靠它决定显不显示「自定义CSS」）。
    """
    meta = {}
    for key, val in _THEME_META_RE.findall(css or ""):
        meta.setdefault(key.lower(), val.strip())
    name = meta.get("name")
    if not name:
        # 自定义主题的 id 是 custom:<路径>，退回文件名而不是整串 id
        base = fid[len(CUSTOM_PREFIX):] if fid.startswith(CUSTOM_PREFIX) else fid
        name = os.path.splitext(os.path.basename(base))[0] if base else fid
    return {
        "id": fid,
        "name": name,
        "named": bool(meta.get("name")),
        "version": meta.get("version") or "",
        "desc": meta.get("description") or "",
        "css": css or "",
    }


def read_css(path):
    """读一个 CSS 文件；UTF-8（含 BOM）读不通就按 GBK 再试一次。读不到返回 None。"""
    for enc in ("utf-8-sig", "gbk"):
        try:
            with open(path, "r", encoding=enc) as f:
                return f.read()
        except (OSError, UnicodeError):
            continue
    return None


def custom_theme_id(path):
    """自定义 CSS 的主题 id：路径前面加个前缀，和内置主题（纯文件名）区分开。"""
    return CUSTOM_PREFIX + os.path.abspath(path)


def is_custom_theme(tid):
    return str(tid or "").startswith(CUSTOM_PREFIX)


def custom_theme_path(tid):
    return str(tid)[len(CUSTOM_PREFIX):]


def load_theme(tid):
    """按 id 取主题（内置 = styles 下的文件名，自定义 = custom:<路径>）。

    找不到 / 文件读不出来返回 None。
    """
    if is_custom_theme(tid):
        path = custom_theme_path(tid)
        css = read_css(path)
        if css is None:
            return None
        t = parse_theme(css, tid)
        t["path"] = path
        t["preview"] = ""
        t["stale"] = False
        t["custom"] = True
        return t
    for t in list_themes():
        if t["id"] == tid:
            return t
    return None


def theme_thumb_path(css_path):
    """CSS 对应的同名预览图路径：01-minimal.css -> 01-minimal.webp。"""
    return os.path.splitext(css_path)[0] + THEME_THUMB_SUFFIX


def list_themes():
    """扫描 styles 目录，按文件名排序返回主题列表；目录不存在返回空列表。

    每个主题额外带上：
      path       CSS 绝对路径
      preview    同名 WebP 预览图的绝对路径；旧版 PNG 暂作回退，没有图时是空串
      stale      有图但图比 CSS 旧（改过 CSS 没重新生成）
    """
    d = styles_dir()
    try:
        names = sorted(n for n in os.listdir(d)
                       if n.lower().endswith(".css")
                       and os.path.isfile(os.path.join(d, n)))
    except OSError:
        return []
    out = []
    for n in names:
        path = os.path.join(d, n)
        css = read_css(path)
        if css is None:
            continue
        t = parse_theme(css, n)
        t["path"] = path
        thumb = theme_thumb_path(path)
        legacy = os.path.splitext(path)[0] + ".png"
        preview = thumb if os.path.isfile(thumb) else (
            legacy if os.path.isfile(legacy) else "")
        if preview:
            t["preview"] = preview
            t["stale"] = _older_than(preview, path)
        else:
            t["preview"] = ""
            t["stale"] = False
        out.append(t)
    return out


def _older_than(a, b):
    """a 的修改时间早于 b（读不到时间就当没旧）。"""
    try:
        return os.path.getmtime(a) < os.path.getmtime(b)
    except OSError:
        return False


def theme_css(tid):
    """按 id 读取主题的 CSS 正文；找不到就退回默认主题，再不行给一个空样式。

    自定义 CSS（custom:<路径>）直接读那个文件，导出 EPUB 时原样打进 style.css。
    """
    if is_custom_theme(tid):
        css = read_css(custom_theme_path(tid))
        if css is not None:
            return css
    d = styles_dir()
    for name in (os.path.basename(str(tid or "")), DEFAULT_THEME):
        if not name:
            continue
        css = read_css(os.path.join(d, name))
        if css is not None:
            return css
    return '@charset "utf-8";\n'
