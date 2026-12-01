# -*- coding: utf-8 -*-
"""卷帙 DeShelf 启动入口。

职责
    只做两件事：把项目根目录放进 sys.path（保证 `import core` / `import jzui`
    能找到同目录下的包，而不是被同名第三方包遮蔽），然后把控制权交给
    jzui.entry.main()。

不负责
    不初始化界面、不解析参数、不做任何业务判断；这些都在 jzui.entry 里。
    本文件刻意保持极薄，目的是让打包入口（卷帙.spec 的 Analysis 第一个参数）
    与源码入口始终是同一个文件。

依赖
    jzui.entry.main；jzui 内部再依赖 core 与 jzasync。

公开符号
    main（与 jzui.entry.main 是同一个函数对象，便于测试直接调用）。


维护提示
    新增命令行参数请加在 main() 之前并显式传给 jzui.entry.main，不要在下面
    直接读 sys.argv：打包成 windowed EXE 后 argv 与源码运行并不总是一致。
"""

import os
import sys

# 源码运行时本文件就在项目根目录；打包后 sys.path[0] 是临时解包目录，
# 两种情况下把本文件所在目录放到最前面都是安全的（先命中项目内的包）。
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from jzui.entry import main  # noqa: E402  —— 必须在 sys.path 调整之后导入

__all__ = ["main"]


if __name__ == "__main__":
    main()
