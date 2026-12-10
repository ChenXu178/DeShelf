# -*- coding: utf-8 -*-
"""jzui.entry

职责
    进程入口：DPI 初始化、根窗口、应用图标与主循环。
不负责
    不实现任何业务或界面布局（那些在 jzui.app）。
依赖
    依赖 jzui.uiutil 的 DPI 工具、jzui.app 的 App 类、core 的配置读取。
公开符号
    main
维护提示
    调用顺序是硬约束：_set_dpi_aware → 建 Tk → _init_metrics → App；顺序颠倒会让所有 px() 换算按 96 DPI 算，高分屏上整体偏小。
"""

import tkinter as tk
import core
import os
from . import palette as pal
from .palette import THEME_DARK
from .app import App
from .uiutil import (
    _center_win, _init_metrics, _set_dpi_aware, apply_window_theme,
)

def _boot(root):
    App(root)
    _center_win(root, 1080, 760)


def _set_app_icon(root):
    """标题栏与任务栏图标。

    EXE 的文件图标由 卷帙.spec 的 EXE(icon=...) 负责，但 Tk 窗口不会自动继承，
    这里显式设一次（default= 一并管到后续弹出的 Toplevel）。.ico 是 Windows
    专有格式，换平台会抛 TclError，忽略即可。
    """
    path = os.path.join(core.app_root(), "assets", "deshelf.ico")
    if not os.path.isfile(path):
        return
    try:
        root.iconbitmap(default=path)
    except tk.TclError:
        pass


def main():
    _set_dpi_aware()  # 必须在 tk.Tk() 之前：Tk 只初始化一次缩放
    root = tk.Tk()
    _set_app_icon(root)
    # 先撤窗再建界面：Tk 在第一次空闲处理时就会把主窗映射到屏幕，而建控件的
    # 过程中本来就有 update_idletasks()（规则滚动区、主题按钮量宽等都会调），
    # 所以不撤窗的话窗口会先按窗口管理器的默认位置露一次面，再被 _center_win()
    # 挪到中间——这就是「启动时先显示、再移动到居中」的来源。
    # 撤窗期间照常建控件和布局（都不要求窗口已映射），居中几何算好后 deiconify()，
    # 窗口第一次出现在屏幕上时尺寸与位置已经落定，不会再有可见位移。
    root.withdraw()
    _init_metrics(root)  # 必须在任何控件/画布创建之前
    _boot(root)  # 直接进入主界面：不再有开屏等待
    root.deiconify()  # 建完再露面：首次显示即为最终居中位置
    apply_window_theme(root, pal.current_theme() == THEME_DARK)  # 映射后再刷一次
    root.mainloop()
