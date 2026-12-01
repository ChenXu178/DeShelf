# -*- coding: utf-8 -*-
"""core.export.naming

职责
    导出文件名模板：书名占位符替换、非法字符处理、模板合法性校验。
不负责
    不写文件、不决定目录结构。
依赖
    仅标准库 re；被界面「文件名格式」页与 core.export.txt/epub 使用。
公开符号
    NAME_ILLEGAL、has_book_token、name_fmt_bad_chars、apply_name_format
维护提示
    模板必须含 book 占位符，这是界面的硬约束；改动要与界面提示文案同步。
"""

import re


_NAME_TOKEN = re.compile(r"(?<![A-Za-z0-9_])(book|author)(?![A-Za-z0-9_])")


def has_book_token(fmt):
    """格式里是否含 book 占位符（自定义格式必须含，否则命名里没有书名）。"""
    return any(m.group(1) == "book" for m in _NAME_TOKEN.finditer(fmt or ""))


NAME_ILLEGAL = '\\/:*?"<>|'


def name_fmt_bad_chars(fmt):
    """格式里出现的非法文件名字符（去重、按出现顺序），空列表表示没问题。"""
    bad = []
    for c in fmt or "":
        if c in NAME_ILLEGAL and c not in bad:
            bad.append(c)
    return bad


_NAME_EDGE = r"[\s\-—_·|,，.。:：]"


_NAME_LABEL = r"(?:作者|著者|著|by)?"


def _drop_empty_token(fmt, token):
    """把取值为空的占位符连同它的装饰整体删掉，不留「[ ] 书名」「- 书名」「《书名》作者」。

    只删占位符自己那一小段：用户写的多个空格是格式的一部分，不能在全文里压缩。
    """
    pat = (r"%(e)s*%(lab)s%(e)s*[\[【《(（]?%(e)s*"
           r"(?<![A-Za-z0-9_])%(tok)s(?![A-Za-z0-9_])"
           r"%(e)s*[\]】》）)]?%(e)s*"
           % {"e": _NAME_EDGE, "lab": _NAME_LABEL, "tok": token})
    return re.sub(pat, "", fmt, flags=re.I)


def apply_name_format(fmt, title, author, fallback="未命名"):
    """把 book/author 换成书名/作者名，返回可直接当文件（夹）名的字符串。

    用户写的空格原样保留（连续空格也得留着）；只有占位符取值为空时，才把它周围的
    空括号、「作者：」标签与分隔符摘掉，免得出现「[ ] 书名」「- 书名」这种半句。
    """
    t = (title or "").strip()
    a = (author or "").strip()
    fmt = fmt or ""
    if not a:
        fmt = _drop_empty_token(fmt, "author")
    if not t:
        fmt = _drop_empty_token(fmt, "book")
    out = _NAME_TOKEN.sub(lambda m: t if m.group(1) == "book" else a, fmt)
    out = re.sub(r"\[\s*\]|【\s*】|《\s*》|\(\s*\)|（\s*）", "", out)   # 兜底：残留空括号
    out = out.strip()                                   # 首尾空白在 Windows 文件名里非法
    out = out.strip(" -—_·:：|/\\、,，.。").strip()
    return out or t or fallback
