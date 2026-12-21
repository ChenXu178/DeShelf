# -*- coding: utf-8 -*-
"""core.meta

职责
    从文件名与正文首段猜书名、作者，并清理作者串里的噪声。
不负责
    不读全本（只看调用方给的首段文本）、不改写正文。
依赖
    依赖 core.textio.decode 解码头部字节；被 core.cleaning.* 与界面层使用。
公开符号
    AUTHOR_KEYS、guess_meta_detail、guess_meta
维护提示
    判据全部是正则 + 白名单，改规则要同步 web/DeShelf.html 的同名实现。
"""

import os
import re


_TITLE_LABELS = r"(?:书名|标题|题\s*目|小说名)"


_AUTHOR_LABELS = r"(?:作者|作\s*者)"


_FIELD_LABELS = r"(?:%s|%s)" % (_TITLE_LABELS, _AUTHOR_LABELS)


_LABEL_HEAD = r"(?:^|(?<=[\s\u3000,，;；、|｜/／]))"


_TITLE_IN_TEXT = re.compile(_LABEL_HEAD + _TITLE_LABELS + r"\s*[:：]\s*")


_AUTHOR_IN_TEXT = re.compile(_LABEL_HEAD + _AUTHOR_LABELS + r"\s*[:：]\s*")


_FIELD_END = re.compile(r"\s*%s\s*[:：]" % _FIELD_LABELS)


_BRACKET = re.compile(r"《(.+?)》")


_TITLE_WRAPPED = re.compile(r"^《([^《》]*)》$")


_JUNK = re.compile(r"[（(].*?[]）)]|\[[^\]]*\]|\.txt$|\.TXT$", re.I)


AUTHOR_KEYS = ("作者", "著者", "编者", "编著", "著")


_INVIS = re.compile("[\ufeff\u200b-\u200f\u2028\u2029\u2060]")


_BRACKET_AUTHOR = re.compile(r"[\[【]([^\[\]【】]{1,20})[\]】]")


_META_TAGS = {
    "全本", "全集", "全书", "完本", "完结", "完结本", "连载", "精校", "精校版",
    "校对", "校对版", "修订版", "珍藏版", "收藏版", "无删减", "未删节", "手打",
    "手打版", "全文", "全文字", "txt", "text", "下载", "免费", "最新章节",
}


_AUTHOR_BAD = {
    "未知", "佚名", "无名", "不详", "暂无", "无", "作者", "n/a", "na",
    "unknown", "null", "none",
}


def _author_keys_re(keys=None):
    """把标识元组编成正则分支，长标识在前（编著 先于 著）。"""
    return "|".join(re.escape(k) for k in sorted(keys or AUTHOR_KEYS, key=len, reverse=True))


def _author_re(keys=None):
    """「作者标识 + 作者名」的匹配式。

    标识后面必须跟冒号或者空白，否则「著作权法」「名著合集」会被误当成作者行；
    名字里碰到下一个「作者：」就停，免得「作者：甲作者：乙」拼成「甲作者」。
    """
    body = _author_keys_re(keys)
    return re.compile(
        r"(?:%s)\s*(?:[:：]\s*|\s+)"
        r"((?:(?!(?:%s)\s*[:：])[^\s\[\]【】()（）《》_\-—－:：,，。;；、])+)" % (body, body))


def _cut_field(s):
    """把字段值截到下一个「书名：」「作者：」等标识之前，并去掉残留分隔符。"""
    m = _FIELD_END.search(s)
    if m:
        s = s[:m.start()]
    return s.strip(" \t\u3000,，;；|｜/／、")


def _clean_author(s):
    """清洗作者串，去掉扩展名残留、书名号、多余空格与不可见字符。"""
    s = _INVIS.sub("", s or "")
    s = re.sub(r"(?:\.(?:txt|text))+$", "", s.strip(), flags=re.I)
    s = s.strip(" \t\u3000-—－_·.,，。;；:：、<>《》|｜/／\"'“”‘’")
    s = re.sub(r"\s+", " ", s).strip()
    if not s or len(s) > 20 or s.isdigit():
        return ""
    if s.lower() in _AUTHOR_BAD or s in _META_TAGS:
        return ""
    return s


def _clean_name(name):
    name = _JUNK.sub("", name)
    name = re.sub(r"[_\-—－]+", " ", name)
    return re.sub(r"\s+", " ", name).strip()


def _clean_title(title):
    """书名被成对《》包裹时只留正文，其余形式（含半包裹/多重包裹）原样返回。"""
    title = (title or "").strip()
    m = _TITLE_WRAPPED.match(title)
    if m:
        title = m.group(1).strip()
    return title


def guess_meta_detail(filename, text, author_keys=None):
    """推断书名与作者，并给出各自的来源，无法识别时明确标为 "none"。

    author_keys 可替换文件名里的作者标识（默认 AUTHOR_KEYS）。
    返回 {"title", "author", "title_from", "author_from"}，
    来源取 "text"（正文明写）/ "filename"（文件名）/ "none"（没识别出来）。
    """
    title, author = "", ""
    title_from = author_from = "none"

    # 1) 正文优先：前 25 行里的「书名：」「作者：」，同一行有多个字段也能分别取到
    for line in (text or "").splitlines()[:25]:
        if not title:
            m = _TITLE_IN_TEXT.search(line)
            if m:
                cand = _cut_field(line[m.end():])
                if cand:
                    title, title_from = cand, "text"
        if not author:
            m = _AUTHOR_IN_TEXT.search(line)
            if m:
                cand = _clean_author(_cut_field(line[m.end():]))
                if cand:
                    author, author_from = cand, "text"

    # 2) 文件名：去掉 BOM/隐藏字符与所有 .txt 尾巴，只留主名
    base = _INVIS.sub("", os.path.basename(filename or ""))
    base = re.sub(r"(?:\.(?:txt|text))+$", "", base, flags=re.I)

    m = _BRACKET.search(base)
    if m and not title:
        cand = m.group(1).strip()
        if cand:
            title, title_from = cand, "filename"

    # 3) 文件名：方括号里的名字（[作者]书名 / 书名[作者]）
    rest = _BRACKET.sub("", base)
    for m in _BRACKET_AUTHOR.finditer(rest):
        cand = _clean_author(m.group(1))
        if cand:
            if not author:
                author, author_from = cand, "filename"
            rest = rest.replace(m.group(0), " ")
            break

    # 4) 文件名：「作者：xxx」等标识，只认第一个；正文已有作者时也照样剔出书名
    m = _author_re(author_keys).search(rest)
    if m:
        if not author:
            cand = _clean_author(m.group(1))
            if cand:
                author, author_from = cand, "filename"
        rest = rest.replace(m.group(0), " ")

    rest = _clean_name(rest)
    if rest:
        parts = [p for p in rest.split(" ") if p]
        if not title and parts:
            title, title_from = parts[0], "filename"
        if not author and len(parts) >= 2:
            cand = _clean_author(parts[-1])
            if cand and 1 < len(cand) <= 12:
                author, author_from = cand, "filename"

    return {"title": _clean_title(title), "author": author,
            "title_from": title_from, "author_from": author_from}


def guess_meta(filename, text):
    """从文件名与正文开头推断 (书名, 作者)，书名兜底为文件名本身。"""
    d = guess_meta_detail(filename, text)
    title = d["title"] or _clean_name(os.path.splitext(os.path.basename(filename or ""))[0])
    title = _clean_title(title)
    return (title.strip() or _clean_title(os.path.basename(filename or ""))), d["author"]
