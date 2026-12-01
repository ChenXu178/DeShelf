# -*- coding: utf-8 -*-
"""core.textio

职责
    把磁盘上的字节变成可处理的行：编码探测、整本读取、字数统计、md5、目录枚举。
不负责
    不猜书名作者（用 core.meta / core.scan）、不解析正文、不建索引。
依赖
    仅标准库（os/io/hashlib/codecs）；core.meta 与 core.scan 依赖它。
公开符号
    detect_bytes、decode、count_chars、load_text、file_md5、text_files_under
维护提示
    全部函数都是阻塞 IO；界面层必须经 core.aio 丢线程池，禁止在事件循环线程直接调用。
"""

import hashlib
import os


def detect_bytes(data):
    """根据字节内容猜测编码，返回可传给 decode 的名称。"""
    if data[:3] == b"\xef\xbb\xbf":
        return "utf-8-sig"
    if data[:2] == b"\xff\xfe":
        return "utf-16-le"
    if data[:2] == b"\xfe\xff":
        return "utf-16-be"
    if b"\x00" in data[:2000]:
        return "utf-16-le"
    try:
        data.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        pass
    return "gbk"


def decode(data, enc):
    try:
        return data.decode(enc, errors="replace")
    except (UnicodeError, LookupError):
        return data.decode("utf-8", errors="replace")


def count_chars(text):
    """统计非空白字符数（比逐字符循环快得多）。"""
    return len(text) - sum(text.count(c) for c in "\n\r\t 　\xa0")


def load_text(path):
    """按需读取全文。批量场景下不要长期持有返回值，避免内存堆积。"""
    with open(path, "rb") as f:
        data = f.read()
    return decode(data, detect_bytes(data))


def file_md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def text_files_under(root):
    """递归列出目录下所有 .txt/.text 文件，排序后返回（同步实现）。"""
    files = []
    for dp, _dn, fn in os.walk(root):
        for f in fn:
            if f.lower().endswith((".txt", ".text")):
                files.append(os.path.join(dp, f))
    files.sort()
    return files
