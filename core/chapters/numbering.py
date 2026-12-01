# -*- coding: utf-8 -*-
"""core.chapters.numbering

职责
    章号解析：中文数字 ↔ 整数、标题里的章号区间、层级词与「附加标题」判据。
不负责
    不切分章节、不校验层级是否正确。
依赖
    依赖 core.cleaning.rules；被 chapters.split 与 chapters.check 使用。
公开符号
    CHAPTER_EXTRA_RE、cn_to_int、chapter_number_spans、parse_chap_numbers、split_title_levels、has_chap_number、is_extra_title
维护提示
    纯字符串运算、无 IO；边界用例（零〇、百千、两、大写数字）全部在 _test_core.py 里覆盖。
"""

import re
from ..base import _LITERAL_ESC


CHAPTER_EXTRA_RE = re.compile(r"番外|外传|外傳|特别篇|特別篇|后记|後記")


_CN_DIGIT = {"〇": 0, "零": 0, "○": 0, "一": 1, "二": 2, "两": 2, "兩": 2,
             "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


_CN_UNIT = {"十": 10, "百": 100, "千": 1000, "万": 10000, "亿": 100000000}


_NUM_CHARS = "0-9０-９〇零○一二三四五六七八九十百千万亿两兩"


def cn_to_int(s):
    """中文 / 全角 / 阿拉伯混写的数字串 → int；认不出返回 None。

    中文数字串有两种读法，按**有没有位权字**（十 百 千 万 亿）区分：
    · 有位权字 → 常规数值读法，按位权逐级累加：四百八十二 = 482、两百五十一 = 251、
      一百零三 = 103；位权字前面省掉「一」也认（十 = 10、十一 = 11、
      一百十 = 110、一百十一 = 111、一百十三 = 113、一千一百十 = 1110）；
    · 没有位权字 → 逐位拼接读法，每个数字占一个十进制位：四八二 = 482、
      一〇二 = 102、二〇二四 = 2024；单个字仍等于它本身（一 = 1、〇 = 0）。
    纯阿拉伯数字（含全角）按整数直接解析。返回的是十进制整数，供章节号比较/排序用。
    """
    s = (s or "").strip()
    if not s:
        return None
    t = "".join(chr(ord(c) - 0xFEE0) if 0xFF10 <= ord(c) <= 0xFF19 else c for c in s)
    if t.isdigit():
        return int(t)
    if not any(ch in _CN_UNIT for ch in s):
        # 没有「十百千万亿」：逐位拼接（「四八二」= 482）。原来逐字覆盖的读法只会
        # 留下最后一位（读成 2），而网文里「第X章」用逐位写法很常见，必须按位拼。
        digits = []
        for ch in s:
            if ch in _CN_DIGIT:
                digits.append(str(_CN_DIGIT[ch]))
            elif "0" <= ch <= "9":
                digits.append(ch)
            else:
                return None             # 混着别的字：认不出
        return int("".join(digits)) if digits else None
    total = section = num = 0
    seen = False
    for ch in s:
        if ch in _CN_DIGIT:
            num = _CN_DIGIT[ch]
            seen = True
        elif ch in _CN_UNIT:
            u = _CN_UNIT[ch]
            if u >= 10000:                  # 万 / 亿：先结算当前小节
                section += num
                total += (section or 1) * u
                section = num = 0
            else:
                if not num:
                    # 位权字前面省掉了「一」：十一 = 11、一百十 = 110、
                    # 一百十一 = 111、一千一百十 = 1110。旧写法只在「全书第一次
                    # 见到数字」时才补 1，于是「一百十」被读成 100、「一百十一」
                    # 读成 101 —— 老小说里这种省略很常见，必须按 1 补齐。
                    num = 1
                section += num * u
                num = 0
            seen = True
        elif "0" <= ch <= "9":
            num = num * 10 + int(ch)
            seen = True
        else:
            return None
    if not seen:
        return None
    return total + section + num


_EXTRA_NO_RE = re.compile(
    r"(?P<u>番外|外传|外傳|特别篇|特別篇|后记|後記)\s*(?P<n>[0-9０-９]{1,6}"
    r"|[〇零○一二三四五六七八九十百千]{1,8})")


_EXTRA_UNITS = frozenset(("番外", "外传", "外傳", "特别篇", "特別篇", "后记", "後記"))


_EXTRA_MARKS = tuple(sorted(_EXTRA_UNITS))


_CHAP_NO_RE = re.compile(
    r"第\s*(?P<n1>[%s]{1,12})\s*(?P<u1>部(?!分)|[篇集卷章节節回话話折])"
    r"|(?P<u2>[部篇集卷])\s*(?P<n2>[%s]{1,12})"
    r"|(?P<u3>Chapter|CHAPTER|chapter|Chap\.?|CHAP\.?)\s*(?P<n3>[0-9０-９]{1,6})"
    % (_NUM_CHARS, _NUM_CHARS))


_LEAD_NO_RE = re.compile(
    r"^\s*(?P<n>[0-9０-９]{1,6}|[〇零○一二三四五六七八九十百千]{1,8})\s*(?:[、.．,，:：\s]|$)")


_PART_HEAD_RE = re.compile(
    r"^\s*第\s*[0-9０-９〇零○一二三四五六七八九十百千万两]{1,12}\s*部分")


_SEP_CHARS = set(
    " \t\r\n\u3000,，.。、：:；;!！?？·|/-\\—–~～#*_+=<>《》【】[]（）()「」『』\"'“”‘’")


_CHAP_LIKE_UNITS = set("章节節回话話折")


def chapter_number_spans(title):
    """从一个章节标题里取出全部序号及其位置，返回 [(起, 止, 值, 单位字)]。

    规则与 parse_chap_numbers 完全一致，只是多带序号在（strip 过的）标题里
    的起止下标，供 split_title_levels 按层级把一行标题切成多段。抽不到返回 []。
    """
    s = _LITERAL_ESC.sub("", title or "").strip()
    if not s:
        return []
    head = s[:40]                            # 只扫标题前 40 字，别把正文数字当序号
    cands = []
    for m in _CHAP_NO_RE.finditer(head):
        if m.group("u1"):
            v, u = cn_to_int(m.group("n1")), m.group("u1")
        elif m.group("u2"):
            v, u = cn_to_int(m.group("n2")), m.group("u2")
        else:
            v, u = cn_to_int(m.group("n3")), "章"
        if v is not None:
            cands.append((m.start(), m.end(), v, u))
    out, last = [], -1
    for i, (st, en, v, u) in enumerate(cands):
        # 左边：标题开头、分隔符之后、紧接上一个序号，或紧跟番外标记词
        # （「番外第1366章」这种标记词贴着序号的写法）
        if not (st == 0 or st == last or head[st - 1] in _SEP_CHARS
                or head[:st].endswith(_EXTRA_MARKS)):
            continue                         # 夹在文字里，不是序号
        # 右边：都要以分隔符/结尾收束，或紧接下一个序号，否则
        # 「第二百四十五章 第二部科幻片」里的“第二部”会被当成上级层。
        # 只有「章」类量词在标题开头时豁免（「第一章陨落的天才」很常见）。
        right_ok = (en >= len(head) or head[en] in _SEP_CHARS
                    or (i + 1 < len(cands) and cands[i + 1][0] == en))
        if not right_ok and not (st == 0 and u in _CHAP_LIKE_UNITS):
            continue
        out.append((st, en, v, u))
        last = en
    if out:
        # 有「第X章/卷N/Chapter N」这类真序号：它就是这一行的章号，番外标记只是
        # 附带的说明（「第1366章 番外一」→ 1366，不再把「番外一」的 1 当序号）。
        # 番外标记在序号前面（「番外一 第1366章」）同样按 1366 处理。
        return out
    # 没有任何真序号，才退回认番外自带的号（「番外一」「后记二」）：单位字用标记
    # 词本身，番外/后记各成一条，供番外组自己校验。
    m = _EXTRA_NO_RE.search(head)
    if m and (m.start() == 0 or head[m.start() - 1] in _SEP_CHARS):
        v = cn_to_int(m.group("n"))
        if v is not None:
            return [(m.start(), m.end(), v, m.group("u"))]
    m = _LEAD_NO_RE.match(head)              # 「12、」「十二、」这类没有量词的写法
    if m:
        v = cn_to_int(m.group("n"))
        if v is not None:
            out.append((m.start(), m.end(), v, "章"))
    return out


def parse_chap_numbers(title):
    """从一个章节标题里取出全部序号，返回 [(值, 单位字)]，按出现顺序。

    一行里可以有多级（「第一部 第二卷 第三十一章」→ 三个号）。抽不到返回 []。
    单位字只是「这个号属于哪一类」的标识，不参与层级排序 —— 层级由
    check_chapters 按本书实际的数字变化动态推断。
    """
    return [(v, u) for _st, _en, v, u in chapter_number_spans(title)]


def split_title_levels(title):
    """把一行标题按层级序号切成多段，每段只装自己这一级。
    只有一个序号（普通章节）或抽不到序号时原样返回一段，不受影响。
    序号前零星不属于序号的文字（如「【免费】第1章 …」）跟着第一段走，不丢字。
    """
    s = _LITERAL_ESC.sub("", title or "").strip()
    spans = chapter_number_spans(s)
    if len(spans) <= 1:
        return [s] if s else []
    segs = []
    for i, (st, _en, _v, _u) in enumerate(spans):
        begin = 0 if i == 0 else st
        end = spans[i + 1][0] if i + 1 < len(spans) else len(s)
        seg = s[begin:end].strip()
        if seg:
            segs.append(seg)
    return segs or [s]


def has_chap_number(title):
    """标题里是否有「第X章/卷N/Chapter N」这类真正的章节序号。

    番外自带的号（「番外一」解析出的单位字是标记词本身）不算：它只说明这一行
    是番外，不说明它在正文序列里的位置。
    """
    return any(u not in _EXTRA_UNITS for _v, u in parse_chap_numbers(title))


def is_extra_title(title):
    """独立的番外 / 外传 / 特别篇：单独成组，不参与正文序号校验。

    带章节序号的番外（「第1366章 番外一」「番外二 第1367章」）不算 —— 番外标记
    只是说明，这一行照章节树归位，章号取「第1366章」，与正文一起排序/去重。
    只有既带番外标记、又没有任何章节序号的标题（「番外一 小剧场」「后记终」）
    才进番外数组。
    """
    if not CHAPTER_EXTRA_RE.search(title or ""):
        return False
    return not has_chap_number(title)
