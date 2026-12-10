# -*- coding: utf-8 -*-
"""jzui.dialog

职责
    替换 tkinter.messagebox 的四个常用弹窗为跟随主题的自建窗口。
不负责
    业务判断、文件路径处理；只负责显示消息并返回按钮结果。
依赖
    palette 色板、i18n 文案、uiutil 的居中与 DPI 换算。
公开符号
    install_themed_messagebox
维护提示
    必须在创建 Tk 根窗口之后、业务弹窗之前安装。安装后全进程内的
    showinfo/showwarning/showerror/askyesno 都走自建窗口，包括后台线程经
    ui_call 回主线程调用的那些；其他 messagebox 变体暂未使用，不做替换。
"""

import tkinter as tk
from tkinter import messagebox, ttk

from .i18n import TEXTS, pick_lang
from .palette import BG, BLUE, CARD, FONT, FONT_B, INK, LINE, RED, WARN
from .uiutil import _SCALE, _center_win, px

_INSTALLED = False


def _show(title, message, kind, parent=None, yesno=False):
    """显示一条主题化消息；askyesno 返回 True/False，其余返回 None。"""
    root = parent or tk._default_root
    if root is None:
        return False if yesno else None
    S = TEXTS[pick_lang()]
    state = {"value": False if yesno else None, "done": False}

    def _finish(value):
        if state["done"]:
            return
        state["done"] = True
        state["value"] = value
        w.destroy()

    w = tk.Toplevel(root)
    w.title(title)
    w.configure(bg=BG)
    w.transient(root)
    w.resizable(False, False)
    w.withdraw()
    w.protocol("WM_DELETE_WINDOW", lambda: _finish(False if yesno else None))
    w.bind("<Escape>", lambda _e: _finish(False if yesno else None))

    card = tk.Frame(w, bg=CARD, highlightthickness=1, highlightbackground=LINE)
    card.pack(fill="both", expand=True, padx=px(12), pady=px(12))
    icon_text, icon_color = {
        "info": ("i", BLUE),
        "warning": ("!", WARN),
        "error": ("×", RED),
        "question": ("?", BLUE),
    }[kind]
    tk.Label(card, text=icon_text, bg=CARD, fg=icon_color, font=FONT_B,
             width=2).pack(side="left", anchor="n",
                           padx=(px(12), px(4)), pady=px(14))
    ttk.Label(card, text=str(message), background=CARD, foreground=INK,
              font=FONT, justify="left", anchor="w",
              wraplength=px(420)).pack(side="left", fill="both", expand=True,
                                       padx=(0, px(12)), pady=px(14))

    bar = ttk.Frame(w)
    bar.pack(side="bottom", fill="x", padx=px(12), pady=(0, px(12)))
    if yesno:
        ttk.Button(bar, text=S["d_cancel"], style="Soft.TButton",
                   command=lambda: _finish(False)).pack(side="right")
        ttk.Button(bar, text=S["d_ok"], style="Accent.TButton",
                   command=lambda: _finish(True)).pack(side="right",
                                                      padx=(0, px(6)))
    else:
        ttk.Button(bar, text=S["d_ok"], style="Accent.TButton",
                   command=lambda: _finish(None)).pack(side="right")

    w.update_idletasks()
    width = max(320, int(round(w.winfo_reqwidth() / max(_SCALE, 0.01))))
    height = max(120, int(round(w.winfo_reqheight() / max(_SCALE, 0.01))))
    _center_win(w, width, height)
    w.deiconify()
    w.grab_set()
    w.focus_set()
    try:
        root.wait_window(w)
    except tk.TclError:
        pass
    return state["value"]


def install_themed_messagebox():
    """把常用 messagebox 函数替换成主题化版本；重复调用无副作用。"""
    global _INSTALLED
    if _INSTALLED:
        return
    messagebox.showinfo = lambda title, message, **kw: _show(
        title, message, "info", kw.get("parent"))
    messagebox.showwarning = lambda title, message, **kw: _show(
        title, message, "warning", kw.get("parent"))
    messagebox.showerror = lambda title, message, **kw: _show(
        title, message, "error", kw.get("parent"))

    def _askyesno(title, message, **kw):
        return _show(title, message, "question", kw.get("parent"), yesno=True)

    messagebox.askyesno = _askyesno
    _INSTALLED = True
