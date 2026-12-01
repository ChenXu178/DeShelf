# -*- coding: utf-8 -*-
"""jzui.palette

职责
    界面配色、字体与品牌常量：所有颜色值的唯一出处。
不负责
    不建控件、不画样式（ttk 样式表在 jzui/app/layout.py）。
依赖
    只依赖 core 的应用标识；被 jzui 全部界面模块读取。
公开符号
    APP_CN、APP_EN、APP_VER、AUTHOR、BG、CARD、LINE、MAT_BG、MAT_LINE、INK、MUTED、BLUE、BLUE_D、GREEN、GREEN_D、GREEN_BTN、GREEN_BTN_D、RED、HOVER、PRESS、FONT、FONT_S、FONT_B、MONO
维护提示
    颜色都刻意往白里调：tkinter 画不出圆角和阴影，底色一深就成了白块贴在灰板上。改色值请保持 GREEN 与 GREEN_BTN 的对比度差异（后者专用于实心按钮）。
"""

import core

APP_CN = core.APP_CN


APP_EN = core.APP_EN


APP_VER = core.APP_VER


AUTHOR = "© 永远的兰兰 · Lanlan Eternal"


BG = "#F5F6F8"


CARD = "#FFFFFF"


LINE = "#D3D8DE"  # 细线：太白的分组框在白底上看不出来


MAT_BG = "#E4E8ED"


MAT_LINE = "#AEB7C2"


INK = "#232629"


MUTED = "#5F6670"


BLUE = "#2F6FB0"


BLUE_D = "#24598F"


GREEN = "#2E8B57"


GREEN_D = "#237043"


GREEN_BTN = "#2A804F"


GREEN_BTN_D = "#22703F"


RED = "#C0392B"


HOVER = "#E8EBEF"


PRESS = "#DDE2E7"


FONT = ("Microsoft YaHei UI", 9)


FONT_S = ("Microsoft YaHei UI", 8)


FONT_B = ("Microsoft YaHei UI", 9, "bold")


MONO = ("Consolas", 9)
