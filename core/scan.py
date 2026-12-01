# -*- coding: utf-8 -*-
"""core.scan

职责
    扫描单个文本文件，产出书库索引条目（元信息 + 字数 + 编码 + md5）。
不负责
    不遍历目录（用 core.textio.text_files_under）、不写索引文件（用 core.store）。
依赖
    依赖 core.textio 读文本与 md5、core.meta 猜书名作者；被 core.aio 包成协程版。
公开符号
    scan_file
维护提示
    单独成模块是为了让 textio 保持“只有字节与行”的底层地位：若把 scan_file 留在 textio，textio 就要反向依赖 meta，形成环。
"""

import hashlib
import os
from .meta import guess_meta
from .textio import count_chars, decode, detect_bytes


def scan_file(path, with_text=False):
    """读取一个文件的元信息（默认不保留全文，避免几百本撑爆内存）。

    一次读入同时得到 md5 / 体积 / 编码 / 字数，不重复 IO。
    """
    with open(path, "rb") as f:
        data = f.read()
    enc = detect_bytes(data)
    text = decode(data, enc)
    info = {
        "path": path,
        "name": os.path.basename(path),
        "size": len(data),
        "md5": hashlib.md5(data).hexdigest(),
        "enc": enc,
        "chars": count_chars(text),
        "mtime": os.path.getmtime(path),
        "chapters": -1,
        "sel": True,
    }
    title, author = guess_meta(path, text)
    info["title"] = title
    info["author"] = author
    if with_text:
        info["text"] = text
    return info
