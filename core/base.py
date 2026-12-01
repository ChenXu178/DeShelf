# -*- coding: utf-8 -*-
"""core.base

职责
    应用标识、路径常量与跨模块通用小工具。
不负责
    不做任何文本清洗、不读写索引、不联网。
依赖
    只 import 标准库；被 core 内几乎所有模块与 jzui 层引用。
公开符号
    APP_CN、APP_EN、APP_VER、INDEX_NAME、CONFIG_PATH、human_size、clean_skip_lines
维护提示
    这里的函数必须与业务无关：一旦发现某个小工具只服务一个子系统，就该搬回去。
"""

import os
import re


APP_CN = "卷帙"


APP_EN = "DeShelf"


APP_VER = "v1.6.1M"


INDEX_NAME = ".deshelf_index.json"


CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".deshelf_config.json")


_LITERAL_ESC = re.compile(r"\\[rn]")


def clean_skip_lines(entries):
    """把「排除清洗」的行号记录规整成升序的 1 基整数列表。

    索引是纯文本，可能被手改、也可能是旧版本写的：字符串、负数、重复项、
    别的东西一律只留正整数并去重升序，坏数据直接丢掉，不让它把清洗带崩。
    没有记录（字段缺失 / 文件不存在）时返回空列表，等于不排除任何行。
    """
    got = set()
    for x in entries or ():
        if isinstance(x, bool):          # True/False 不是行号，别被 int() 收成 1/0
            continue
        try:
            n = int(x)
        except (TypeError, ValueError):
            continue
        if n > 0:
            got.add(n)
    return sorted(got)


def _esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _esc_attr(s):
    """属性值转义：除了 & < >，引号也要转，否则 alt 里的引号会把标签截断。"""
    return _esc(s or "").replace('"', "&quot;")


def human_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return "%.0f %s" % (n, unit) if unit == "B" else "%.1f %s" % (n, unit)
        n /= 1024.0
    return "%.1f GB" % n


def _chunks(seq, size):
    """把序列切成每块 size 个，用于「一批并发、批间串行」。"""
    size = max(1, int(size or 1))
    for start in range(0, len(seq), size):
        yield seq[start:start + size]


def _write_bytes(path, data):
    """写二进制文件：单独成函数，方便整段丢进线程池。"""
    with open(path, "wb") as f:
        f.write(data)
    return True


def _write_text_file(path, text):
    """写成 UTF-8 / LF 的文本（与 open(..., newline="\\n") 同义）。"""
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return True


def _write_text_crlf(path, text):
    """写成 UTF-8 / CRLF 的文本：章节树导出沿用 Windows 记事本习惯。"""
    with open(path, "w", encoding="utf-8", newline="\r\n") as f:
        f.write(text)
    return True
