# -*- coding: utf-8 -*-
"""core.titles

职责
    「什么算章节标题」的唯一判据来源：内置规则库、标题行长上限、内联标题切分、元信息行识别。
不负责
    不切分章节（用 chapters.split）、不去重、不校验层级。
依赖
    只依赖 core.cleaning.rules 的正则；被 chapters.split、chapters.numbering 与 cleaning.dedupe 共用。
公开符号
    CHAPTER_PATTERNS、MAX_TITLE_LEN、MAX_INLINE_LEN、INLINE_MAX_HEAD、INLINE_MIN_TAIL、CHAP_TPL、is_chapter_title_line
维护提示
    清洗的「重复章节标题」与智能分章必须是同一套判据，否则同一条标题在预览里被当成正文、在分章里被当成标题；两处判据都从这里取，别再各写一份。
"""

import re
from .chapters.numbering import chapter_number_spans


def is_chapter_title_line(s):
    """这一行算不算章节标题（清洗用，只认内置规则库）。

    判据与 split_chapters 的 _title_line 一致：行长 ≤ MAX_TITLE_LEN、不以「。」结尾，
    且命中内置规则库 CHAPTER_PATTERNS；序号写法另由 chapter_number_spans 兜底
    （「【第3章】…」「卷一 第3回」这类）。关键字覆盖「章节節回卷篇集部」以及
    序章 / 楔子 / 尾声 / 番外 这类固定标题。
    清洗环节拿不到本书的自定义章节正则（那是分章页的事），所以只按内置规则判。
    """
    t = (s or "").strip()
    if not t or len(t) > MAX_TITLE_LEN or t.endswith("。"):
        return False
    if any(re.match(p, t) for p in CHAPTER_PATTERNS):
        return True
    return bool(chapter_number_spans(t))


CHAPTER_PATTERNS = [
    r"第\s*[0-9０-９零〇一二三四五六七八九十百千万两]{1,15}\s*[章节節回卷篇集部]\s*[^\n]{0,40}",
    r"(?:^|\s)(?:卷|Chapter|CHAPTER|chapter)\s*[0-9０-９零〇一二三四五六七八九十百千万]{1,15}[^\n]{0,40}",
    r"(?:序章|序言|楔子|引子|尾声|後记|后记|番外|终章|結局|结局|完本)[^\n]{0,40}",
]


MAX_TITLE_LEN = 50


MAX_INLINE_LEN = 90


INLINE_MAX_HEAD = 30


INLINE_MIN_TAIL = 12


_INLINE_SPLIT = re.compile(r"^(.{1,40}?)[：:]\s*(.+)$")


_INLINE_TAIL = re.compile(r"[。！？…”」]$")


def _is_inline_body(t):
    if len(t) >= INLINE_MIN_TAIL:
        return True
    return len(t) >= 6 and bool(_INLINE_TAIL.search(t))


CHAP_TPL = [
    ("第1章 / 第十二节 / 第三回（最常用）",
     "Chapter 1 / 第十二节 / 第三回 (most common)",
     r"第[0-9０-９零〇一二三四五六七八九十百千两]+[章节回卷篇集部]"),
    ("第一折 / 第五折（自定义量词）",
     "第一折 / 第五折 (custom counter)",
     r"第[0-9０-９零〇一二三四五六七八九十百千两]+折"),
    ("卷一 第3回（卷和回混排）",
     "卷一 第3回 (volumes and chapters mixed)",
     r"(卷[0-9０-９一二三四五六七八九十]+|第[0-9０-９一二三四五六七八九十]+回)"),
    ("01 / 02 纯数字起行",
     "01 / 02 plain numbers at line start",
     r"[0-9]{1,4}[、.．:： ]"),
    ("一、二、三、中文序号",
     "一、 二、 Chinese ordinals",
     r"[一二三四五六七八九十百千]+[、.．]"),
    ("Chapter 1 / CHAPTER 12（英文）",
     "Chapter 1 / CHAPTER 12 (English)",
     r"(Chapter|CHAPTER|chapter)\s*[0-9]+"),
    ("【第3章】/ 【第3話】（带方括号）",
     "【第3章】/ 【第3話】 (bracketed)",
     r"【?第[0-9０-９一二三四五六七八九十百千]+[话話章节節回]】?"),
    ("宽版兜底：第X章 ＋ 序章/楔子/尾声/番外",
     "Catch-all: 第X章 plus 序章/楔子/尾声/番外",
     r"(第[0-9０-９零〇一二三四五六七八九十百千两]{1,15}[章节節回卷篇集部]"
     r"|序章|序言|楔子|引子|尾声|尾聲|后记|後記|终章|終章|番外)"),
]


_META_LINE = re.compile(r"^(?:书名|标题|题\s*目|小说名|作\s*者|著\s*者|简介|内容简介|内容介绍)\s*[:：]")


_META_BARE_MAX = 24


_META_BARE_NOPUNCT = "。！？!?；;，,、…：:.“”\"'（）()"


def _meta_head_line(s):
    """页首这一行像不像「书名 / 作者 / 简介」这类元信息（空行不打断元信息区）。

    「开篇」只装这类东西：开头没有它们、只有第X章…这类章节标题和正文时，
    分章不另立「开篇」，免得目录第一行挂个空壳或一堆不该有的正文。
    判据只用于**章节标题之前**的那几行：带「书名：/作者：」标签的算；
    短、不带句读的裸行（常见的不带标签书名/作者）也算；其余（成句的长行、
    网址）一律当正文。
    """
    s = (s or "").strip()
    if not s:
        return True
    if _META_LINE.match(s):
        return True
    if len(s) > _META_BARE_MAX:
        return False
    if "www." in s.lower() or "http" in s.lower():
        return False
    return not any(ch in s for ch in _META_BARE_NOPUNCT)
