# -*- coding: utf-8 -*-
"""App 组装：把七个 mixin 拼成唯一的窗口应用类。

职责
    只做多继承组装与 MRO 说明，不含任何逻辑。
不负责
    不定义字段与方法（分别在各 mixin 里）。
依赖
    依赖 app 包内全部 mixin；被 jzui.entry 实例化。
公开符号
    App。
维护提示
    新增页面请新建 mixin 并加进基类列表；方法名必须全局唯一，否则 MRO 会静默选择靠前的那个实现。
"""

from .base import AppBase
from .layout import LayoutMixin
from .library import LibraryMixin
from .clean import CleanMixin
from .chapter import ChapterMixin
from .export import ExportMixin
from .update import UpdateMixin


class App(AppBase, LayoutMixin, LibraryMixin, CleanMixin, ChapterMixin,
          ExportMixin, UpdateMixin):
    """主窗口应用。

    七个 mixin 的方法名互不重叠，因此 MRO 顺序不影响行为；共享状态只在 AppBase.__init__ 里建立。
    """
