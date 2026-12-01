# -*- coding: utf-8 -*-
"""jzui.uiutil

职责
    界面通用工具：DPI 感知、像素换算、文字省略与换行、窗口居中、文件名安全化。
不负责
    不建界面、不持有的业务状态。
依赖
    只依赖标准库与 tkinter；被界面各模块使用。
公开符号
    px、safe_name
维护提示
    _SCALE 是模块级可变全局（由 _init_metrics 按屏幕 DPI 写入一次，px() 全程读它）；_set_dpi_aware 必须在创建 Tk 根窗口之前调用，否则 Windows 上会得到模糊的位图缩放。
"""

import tkinter as tk
import os
try:
    import ctypes
except ImportError:  # 非 Windows / 精简解释器：DPI 调用自动降级
    ctypes = None

def safe_name(s, maxlen=60, fallback="未命名"):
    s = (s or "").strip()
    s = "".join(c for c in s if c not in '\\/:*?"<>|\r\n\t')
    s = s.strip(" .")
    return (s or fallback)[:maxlen]


_SCALE = 1.0  # 96 DPI 逻辑像素 → 当前 DPI 物理像素的倍率（125% = 1.25）


def px(v):
    """96 DPI 下的逻辑像素 → 当前 DPI 下的物理像素。

    界面里所有写死的像素尺寸（窗口大小、行高、列宽、内边距、画布坐标）
    都必须经过这里换算，否则开启系统缩放后只有字号变大、布局不变。
    """
    return int(round(v * _SCALE))


def _wrap_label(e):
    """Label 的 wraplength 跟随自身宽度：窗口变窄时自动折行，而不是被切掉。

    用法：lab.bind("<Configure>", _wrap_label)；不需要时给 lab 一个
    wraplength 常量即可，别指望 pack 会自动换行。
    """
    e.widget.configure(wraplength=max(px(120), e.width - px(8)))


def _ellipsize(text, font, max_px):
    """把 text 截到 max_px 像素以内，放不下就用「…」收尾（始终单行）。

    按真实字体逐字量（font.measure），中英文混排、全角标点都不会算歪；
    二分找「连同省略号仍放得下」的最长前缀。max_px 连一个省略号都放不下时
    返回空串，免得挤出一个残缺的符号。
    """
    if not text or max_px <= 0:
        return ""
    try:
        if font.measure(text) <= max_px:
            return text
        dot = font.measure("…")
        if dot > max_px:
            return ""
        lo, hi = 0, len(text)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if font.measure(text[:mid]) + dot <= max_px:
                lo = mid
            else:
                hi = mid - 1
    except tk.TclError:
        return text
    cut = text[:lo].rstrip()
    return (cut + "…") if cut else ""


def _set_dpi_aware():
    """声明进程 DPI 感知。**必须**在 tk.Tk() 之前调用。

    Tk 只在初始化时按当时的屏幕 DPI 计算一次 tk scaling 并缓存；
    若像旧代码那样在 Tk() 之后才 SetProcessDpiAwareness(1)，进程此时已
    变为 DPI 感知（窗口不再被系统位图放大），而 Tk 仍按 96 DPI 出图，
    于是 125%/150% 下文字与控件全部偏小。

    这里选 System DPI Aware 而非 Per-Monitor：Tk 8.6 不处理
    WM_DPICHANGED，声明 Per-Monitor 后把窗口拖到另一块不同 DPI 的屏幕
    会停留在旧的缩放倍率上，反而更糟。
    """
    if ctypes is None or os.name != "nt":
        return
    try:
        if ctypes.windll.shcore.SetProcessDpiAwareness(1) == 0:  # S_OK
            return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def _init_metrics(root):
    """读取真实 DPI，校准点字号（tk scaling）与像素尺寸（px）的倍率。

    点字号由 tk scaling 缩放、像素尺寸由 px() 缩放，两者用同一个 DPI
    基准，所以字体与控件保持设计稿的相对比例，不会互相挤压。
    """
    global _SCALE
    try:
        dpi = float(root.winfo_fpixels("1i"))
    except Exception:
        dpi = 0.0
    if not (60.0 <= dpi <= 480.0):  # 取值异常时退回 96 DPI
        dpi = 96.0
    # 只放大不缩小：84 DPI 之类的老屏 / 非 Windows 平台保持设计尺寸，
    # 免得为了「适配」反而把界面整体压小。
    _SCALE = max(1.0, dpi / 96.0)
    try:
        root.tk.call("tk", "scaling", dpi / 72.0)  # 1 point = dpi/72 px
    except Exception:
        pass
    return _SCALE


def _work_area():
    """主显示器工作区（物理像素，已剔除任务栏）；失败返回 None。"""
    if ctypes is None or os.name != "nt":
        return None
    try:
        class _RECT(ctypes.Structure):
            _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                        ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

        r = _RECT()
        # SPI_GETWORKAREA = 0x0030
        if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(r), 0):
            if r.right > r.left and r.bottom > r.top:
                return r.right - r.left, r.bottom - r.top, r.left, r.top
    except Exception:
        pass
    return None


def _center_win(win, w, h):
    """把窗口严格居中到主显示器工作区（水平 + 垂直）。

    w/h 以 96 DPI 逻辑像素传入，内部按 DPR 换算并按工作区夹取：
    · 不再有硬编码的 -12 偏移，所以是真正的几何居中；
    · 用工作区而不是整屏，任务栏不会把视觉中心顶高。

    这里**只算几何、不处理任何事件**：旧版开头调用了 update_idletasks()，
    而 Tk 在第一次空闲处理时就会把顶层窗口映射到屏幕，于是窗口先以窗口
    管理器的默认位置出现在左上（屏幕中央偏上）再被 geometry() 挪到中间，
    用户就能看到一次明显的跳动。首次显示前要居中的窗口应由调用方先
    withdraw()，居中的几何落定后再 deiconify()（见 main()）。
    """
    W, H = px(w), px(h)
    area = _work_area()
    if area:
        aw, ah, ax, ay = area
    else:
        try:
            aw, ah, ax, ay = win.winfo_screenwidth(), win.winfo_screenheight(), 0, 0
        except Exception:
            return None
    W = max(1, min(W, aw - px(24)))  # 小屏 + 高缩放时别超出可见区域
    H = max(1, min(H, ah - px(24)))
    x = ax + (aw - W) // 2
    y = ay + (ah - H) // 2
    win.geometry("%dx%d+%d+%d" % (W, H, x, y))
    return W, H
