# -*- coding: utf-8 -*-
"""卷帙 DeShelf 界面层（jzui）—— Juanzhi_Desktop.py 的功能化拆分。

职责
    Tkinter 界面、窗口生命周期、界面与 core 的桥接（后台任务 + 队列）。
不负责
    任何清洗/分章/导出判据（全部在 core）；本包不 import jzcore，也不改原文件。
依赖
    core 与 jzasync；向下单向依赖，core 不得反向 import 本包。
入口
    打包与源码运行都走 main.py → jzui.entry.main。
维护提示
    界面模块之间的横向调用一律经 self（mixin 组装成单个 App），不要在模块级别互相 import 类。
"""
