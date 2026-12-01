# -*- coding: utf-8 -*-
"""core.chapters.split

职责
    智能分章：内置规则库 + 自定义正则 + 书内专用规则，产出章节列表与每章的行号区间。
不负责
    不校验层级合理性、不生成目录报告。
依赖
    依赖 chapters.numbering 判标题、core.cleaning.rules 的元信息正则。
公开符号
    split_chapters、split_chapters_located
维护提示
    located 版多返回原文行号，界面「试分章节」与异常行跳转都靠它；两者的切分结果必须一致。
"""

import re
from ..base import _LITERAL_ESC
from .numbering import split_title_levels
from ..titles import (
    CHAPTER_PATTERNS, INLINE_MAX_HEAD, MAX_INLINE_LEN, MAX_TITLE_LEN,
    _INLINE_SPLIT, _is_inline_body, _meta_head_line,
)


def split_chapters(text, custom=None, manual=None):
    """切分章节，返回 [(标题, 正文)]。

    custom 非空时只使用自定义正则，否则使用内置中文规则库。
    manual 是用户手动创建的章节 {行号: 章节名}，见 split_chapters_located。
    """
    return [(t, b) for t, b, _ln in split_chapters_located(text, custom, manual)]


def split_chapters_located(text, custom=None, manual=None):
    """同 split_chapters，但每章多带一个「起始行号」（0 基，原文行号）。

    正文预览要按原文行号定位章节、并逐行原样显示（空行、缩进都不能动），
    所以不能再拿「章节正文的行数」去累加——正文被 strip 过、章与章之间的
    空行也不在正文里。起始行号在切分时顺手记下最准。

    多级章节树的每一级都是独立条目，绝不压成一行：一行里写了「第一部 …
    第一卷 … 第1章 …」会拆成三条；连续几行各是一个标题时也各占一条。
    上级条目（部/卷）没有自己的正文，正文归最里面那一级；标题不会丢。

    manual = {行号: 章节名} 是用户在正文预览里手动创建的章节：正文第「行号」
    行就是这一章的标题行，标题用给的名字（原文那行写什么不作数）；正文从
    它的下一行起、到下一章标题行为止。手工章节与正则切出来的章完全同权，
    因而多级标题、校验栏、EPUB / 分章 TXT 都照常处理。
    """
    if custom:
        try:
            re.compile(custom)
        except re.error:
            raise ValueError("自定义章节正则无效，请检查语法")
        pats = [custom]
    else:
        pats = CHAPTER_PATTERNS
    # 手工章节按行号落位：正则认不出的行也能当标题（用户说它是它就是）
    forced = {}
    for k, v in (manual or {}).items():
        try:
            k = int(k)
        except (TypeError, ValueError):
            continue
        name = (v or "").strip()
        if name and k >= 0:
            forced[k] = name
    raw_lines = text.splitlines()

    def _title_line(s):
        """这一行本身会不会被当成章节标题（元信息区不能把它吃进去）。

        既看本书生效的正则，也看内置规则库：本书规则可能只认「第N章」，
        但「第一部 …」「第一卷 …」这类行同样是章节目录，不能被当成书名/作者
        那种元信息 —— 否则页首元信息区会一路吞到第一个章节标题那里，把
        标题下面的正文也一并吞掉。
        """
        if not s or len(s) > MAX_TITLE_LEN or s.endswith("。"):
            return False
        if any(re.match(p, s) for p in pats):
            return True
        return any(re.match(p, s) for p in CHAPTER_PATTERNS)

    # 页首元信息区：开头连续的「书名/作者/简介…」行。这块属于「开篇」，
    # 在正文开头手动建章时「开篇」会被那一章取代，届时要靠这段范围把
    # 书名/作者从新章正文里摘出去。
    # 「开篇」立不立只看一条：第一个章节之前有没有内容（见下面的 append）。
    head_end = 0
    while head_end < len(raw_lines):
        s = raw_lines[head_end].strip()
        if not _meta_head_line(s) or _title_line(s):
            break           # 成句的正文 / 章节标题：元信息区到此为止
        head_end += 1
    chapters = []  # [(标题, 正文, 起始行号)]
    cur_title = "开篇"
    cur_start = 0
    buf = []
    for i, raw in enumerate(raw_lines):
        s = _LITERAL_ESC.sub("", raw.strip())
        hit = forced.get(i)
        tail = ""
        # 以句号结尾的通常是正文而非标题，避免“序章内容。”这类误判
        if hit is None and s and len(s) <= MAX_TITLE_LEN and not s.endswith("。"):
            for p in pats:
                if re.match(p, s):
                    hit = s
                    break
        # 标题与正文挤在同一行（「第2章 《华侨文阵》：她身处的是1965年的唐人街。」）：
        # 这类行以句号结尾，走上面那条会被当成正文、整章并进前一章。
        # 判据：冒号后有一截（>=8 字）以句末标点收尾 -> 前半当标题、后半留给正文。
        if hit is None and len(s) <= MAX_INLINE_LEN:
            mm = _INLINE_SPLIT.match(s)
            if mm and len(mm.group(1).strip()) <= INLINE_MAX_HEAD:
                _t2 = mm.group(2)
                if _is_inline_body(_t2):
                    head = mm.group(1).strip()
                    for p in pats:
                        if re.match(p, head):
                            hit = head
                            tail = _t2.strip()
                            break
        if hit is not None:
            body = "\n".join(buf).strip()
            # 上一章：有正文就收下；没正文但本来就是标题（连续标题）也单独成条 ——
            # 绝不把多级标题压成一行。「开篇」的空占位不留。
            # 第一个章节（正则认出的、内置规则认出的、用户手动建的都算）之前
            # 有多少原文，「开篇」就有多少原文。
            if body or cur_title != "开篇":
                chapters.append((cur_title, body, cur_start))
            # 一行里写了多级（「第一部 风起云涌 第一卷 新手村 第1章 初出茅庐」）：
            # 每级各占一条，正文行归最里面那一级；上级没有自己的正文行。
            heads = split_title_levels(hit)
            for h in heads[:-1]:
                chapters.append((h, "", i))
            cur_title = heads[-1] if heads else hit
            cur_start = i
            buf = []
            # 同行正文归到这一章，缩进照原文留
            if tail:
                buf.append(raw[:len(raw) - len(raw.lstrip())] + tail)
        elif i < head_end and cur_title != "开篇":
            # 页首的书名/作者/简介不是正文：手动建章顶掉了「开篇」也不能把它当正文
            continue
        else:
            buf.append(raw)
    body = "\n".join(buf).strip()
    if body:
        chapters.append((cur_title, body, cur_start))
    elif cur_title not in ("开篇",):
        # 最后一章只有标题、没有正文：标题仍要留在目录里
        chapters.append((cur_title, "", cur_start))
    # 开篇只装书名/作者/简介也留着：第一个章节之前有多少原文就收多少，
    # 不再判断「像不像元信息」—— 少一条规则，少一种「内容被吞掉」的可能。
    if not chapters:
        chapters = [("全文", text.strip(), 0)]
    return chapters
