# -*- coding: utf-8 -*-
"""core.export.txt

职责
    TXT 落盘：把章节列表写成合并本或分章文件，统一 UTF-8 与换行。
不负责
    不决定章节结构、不改正文。
依赖
    仅标准库 os；被 core.aio 的协程版包装。
公开符号
    save_txt
维护提示
    分章模式的文件名来自 export.naming，改命名规则不需要动这里。
"""

import os
import re


def save_txt(chapters, path, merge=True):
    """把章节列表落成 TXT：合并本写一个文件，分章本写一个目录。

    chapters   [(标题, 正文)]，正文里的换行原样保留（已由清洗/分章处理过）。
    path       merge=True 时是「文件路径」，直接覆盖写；merge=False 时是
               「目录前缀」，实际目录取它的去扩展名部分（`书名.epub` → `书名/`）。
    merge      True=合并成一整本；False=每章一个 `0001_标题.txt`。
    返回       merge=True 返回写入的文件路径；False 返回建好的目录路径。
    副作用     写盘（UTF-8 / LF）；分章模式会 makedirs，已存在时静默复用。
    """
    if merge:
        parts = []
        for title, body in chapters:
            parts.append(title)
            parts.append(body)
        data = "\n\n".join(p for p in parts if p) + "\n"
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(data)
        return path
    base = os.path.splitext(path)[0]
    os.makedirs(base, exist_ok=True)
    width = max(4, len(str(len(chapters))))
    for i, (title, body) in enumerate(chapters, 1):
        safe = re.sub(r'[\\/:*?"<>|]', "_", title)[:60] or ("第%04d章" % i)
        fp = os.path.join(base, "%0*d_%s.txt" % (width, i, safe))
        with open(fp, "w", encoding="utf-8", newline="\n") as f:
            f.write(title + "\n\n" + body + "\n")
    return base
