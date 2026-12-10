# -*- coding: utf-8 -*-
"""jzui.uiutil

职责
    界面通用工具：DPI 感知、像素换算、文字省略与换行、窗口居中、文件名安全化。
不负责
    不建界面、不持有的业务状态。
依赖
    只依赖标准库与 tkinter；被界面各模块使用。
公开符号
    px、safe_name、apply_theme_defaults、apply_window_theme、apply_theme_to_toplevels、install_titlebar_theme
维护提示
    _SCALE 是模块级可变全局（由 _init_metrics 按屏幕 DPI 写入一次，px() 全程读它）；_set_dpi_aware 必须在创建 Tk 根窗口之前调用，否则 Windows 上会得到模糊的位图缩放。标题栏深色由 DWM 属性控制，与 ttk 色板无关，切主题时要重新应用。
"""

import tkinter as tk
import os
try:
    import ctypes
except ImportError:  # 非 Windows / 精简解释器：DPI 调用自动降级
    ctypes = None


_TITLEBAR_PATCHED = False


def apply_theme_defaults(root):
    """把当前主题写进 Tk option 数据库，让新建控件「出生即深色」。

    很多弹窗在 configure(bg=...) 之前就已经把控件建出来；如果只靠逐个控件
    事后设色，隐藏窗口一旦被 update_idletasks 提前映射，就会露出一帧系统
    默认白底。option 数据库是全局默认值，覆盖 Toplevel/Frame/Label/Text/
    Entry/Canvas/Menu/Scrollbar 等全部原生控件；ttk 控件仍由 Style 管理。
    """
    from .palette import (
        BG, BLUE, BTN_BG, CARD, DISABLED_FG, FIELD, INK, LINE, MUTED, ON_GO,
        SCROLL_BG, SELECT_BG, TROUGH,
    )

    defaults = {
        "*Toplevel.background": BG,
        "*Frame.background": BG,
        "*Label.background": BG,
        "*Label.foreground": INK,
        "*Canvas.background": BG,
        "*Text.background": FIELD,
        "*Text.foreground": INK,
        "*Entry.background": FIELD,
        "*Entry.foreground": INK,
        "*Spinbox.background": FIELD,
        "*Spinbox.foreground": INK,
        "*Listbox.background": FIELD,
        "*Listbox.foreground": INK,
        "*Listbox.selectBackground": SELECT_BG,
        "*Listbox.selectForeground": INK,
        "*Menu.background": CARD,
        "*Menu.foreground": INK,
        "*Menu.activeBackground": BLUE,
        "*Menu.activeForeground": ON_GO,
        "*Menu.disabledForeground": MUTED,
        "*Menu.selectColor": BLUE,
        "*Button.background": BTN_BG,
        "*Button.foreground": INK,
        "*Button.activeBackground": BTN_BG,
        "*Button.activeForeground": INK,
        "*Button.disabledForeground": DISABLED_FG,
        "*Checkbutton.background": BG,
        "*Checkbutton.foreground": INK,
        "*Radiobutton.background": BG,
        "*Radiobutton.foreground": INK,
        "*Radiobutton.selectColor": BLUE,
        "*Scrollbar.background": SCROLL_BG,
        "*Scrollbar.troughColor": TROUGH,
        "*Scrollbar.activeBackground": SCROLL_BG,
        "*Separator.background": LINE,
    }
    try:
        root.option_clear()
    except tk.TclError:
        pass
    for pattern, color in defaults.items():
        try:
            root.option_add(pattern, str(color))
        except tk.TclError:
            pass


def apply_window_theme(win, dark):
    """把窗口原生标题栏切成深色/浅色（Windows 10 1809+ 的 DWM 属性）。

    Tk 画不了标题栏，只能交给 DWM；属性 20 是 Win10 1903+ 的正式值，
    19 是 1809 的旧值。两者都失败就保持系统默认，绝不让界面因主题切换崩掉。
    """
    if ctypes is None or os.name != "nt":
        return
    try:
        hwnd = int(win.winfo_id())
        # Tk 在 Windows 上给的可能是内部子窗口句柄，DWM 只认最外层根窗口。
        get_ancestor = ctypes.windll.user32.GetAncestor
        get_ancestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        get_ancestor.restype = ctypes.c_void_p
        ancestor = get_ancestor(ctypes.c_void_p(hwnd), 2)  # GA_ROOT
        if ancestor:
            hwnd = int(ancestor)
    except Exception:
        return
    try:
        fn = ctypes.windll.dwmapi.DwmSetWindowAttribute
        fn.argtypes = [ctypes.c_void_p, ctypes.c_uint,
                       ctypes.c_void_p, ctypes.c_uint]
        fn.restype = ctypes.c_long
        value = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):  # 20: 1903+；19: 1809 早期版本
            if fn(ctypes.c_void_p(hwnd), attr, ctypes.byref(value),
                  ctypes.sizeof(value)) == 0:
                break
    except Exception:
        pass


def apply_theme_to_toplevels(root, dark):
    """重建主界面后，把所有仍开着的弹窗标题栏一起刷成新主题。"""
    def _walk(w):
        if isinstance(w, tk.Toplevel):
            apply_window_theme(w, dark)
        for child in w.winfo_children():
            _walk(child)

    try:
        _walk(root)
    except Exception:
        pass


def install_titlebar_theme():
    """之后创建的 Toplevel 自动套用当前主题标题栏；重复调用无副作用。"""
    global _TITLEBAR_PATCHED
    if _TITLEBAR_PATCHED:
        return
    original = tk.Toplevel.__init__

    def _themed_init(self, *args, **kw):
        original(self, *args, **kw)

        def _on_map(_event=None):
            try:
                from .palette import THEME_DARK, current_theme
                apply_window_theme(self, current_theme() == THEME_DARK)
            except Exception:
                pass

        self.bind("<Map>", _on_map, add="+")
        try:
            # 先藏起来再设置 DWM 属性：否则窗口会先按系统浅色画一帧标题栏，
            # 再被我们刷成深色，看到的就是「先白后深」的闪烁。
            self.withdraw()
            self.update_idletasks()
            _on_map()
            # after(1) 是定时器而不是 idle：调用方中途的 update_idletasks()
            # 不会提前把窗口放出来；等它建完控件、geometry 落定再显示。
            self.after(1, self.deiconify)
        except Exception:
            pass

    tk.Toplevel.__init__ = _themed_init
    _TITLEBAR_PATCHED = True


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
