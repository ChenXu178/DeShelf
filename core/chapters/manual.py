# -*- coding: utf-8 -*-
"""core.chapters.manual

职责
    手工章节：用户手动指定的切分点、排除行，以及把清洗后的行号映射回原文件。
不负责
    不自动判标题、不改正文内容。
依赖
    依赖 core.base.clean_skip_lines 规整排除行、chapters.split 的 located 结果。
公开符号
    MANUAL_KEYS、manual_records、manual_lines、locate_source_line
维护提示
    行号一律是 1 基、指原文件；清洗会删行，所以这里必须用 located 版的数据做映射。
"""

import bisect
from ..cleaning.para import to_halfwidth


MANUAL_KEYS = ("line", "title", "text", "rows")


def manual_records(entries):
    """把手工作章记录规整成 [{line,title,text,rows}]，按行号排好。"""
    out = []
    for e in entries or ():
        if not isinstance(e, dict):
            continue
        name = (e.get("title") or "").strip()
        if not name:
            continue
        try:
            line = int(e.get("line") or 0)
        except (TypeError, ValueError):
            line = 0
        try:
            rows = int(e.get("rows") or 0)
        except (TypeError, ValueError):
            rows = 0
        out.append({"line": max(0, line), "title": name,
                    "text": (e.get("text") or "").strip(), "rows": max(0, rows)})
    out.sort(key=lambda r: r["line"])
    return out


def _src_row(src, line1):
    """原文行号（1 基）→ 清洗后行下标（0 基）。

    该行被清洗规则删掉时，落到它下面第一条还在的行：手动建章的位置正好
    是「这个删除点的上下文」，不会因为删了几行就整章错位。
    """
    if not src:
        return 0
    i = bisect.bisect_left(src, max(1, int(line1)))
    return min(i, len(src) - 1)


def manual_lines(entries, text, src=None, raw_lines=None):
    """手工章节记录 → 这段 text 里的行号，返回 {行号: 章节名}。

    text 是准备交给 split_chapters 的正文（通常是清洗后的）。手工记录的
    line 以**原始文件**行号为准；src 是 clean_text 给出的「清洗后第 i 行
    来自原文第几行」，有它才能把原文行号换成 text 里的下标。

    raw_lines 可选：原文逐行。用来识别旧版记录（旧版预览显示的是清洗后
    文本，记录里的 line 实际上是 text 行号）并按内容兜底。没有 src 时
    退回旧语义，直接按 text 行号定位，保证旧索引和测试仍能工作。
    """
    recs = manual_records(entries)
    if not recs:
        return {}
    lines = text.splitlines()
    if not lines:
        return {}
    src = list(src or [])
    if src and len(src) != len(lines):
        src = []                    # 映射与正文不配套：宁可按旧语义，也不乱指
    raw_n = len(raw_lines) if raw_lines is not None else 0
    got = {}
    for r in recs:
        old_pos = _locate_line(r, lines)
        new_pos = None
        if src:
            idx = _src_row(src, r["line"] + 1)
            # 换成 text 行号后仍按内容找一遍：保护行被原样保留时能精确命中
            new_pos = _locate_line({"line": idx, "text": r["text"], "rows": 0},
                                   lines)
        # 两个候选里优先选「内容真的对得上」的那个；都因为清洗改写而
        # 对不上时，再按记录里的 rows（原文行数 / 旧预览行数）判断。
        hit_new = (new_pos is not None
                   and lines[new_pos].strip() == r["text"])
        hit_old = lines[old_pos].strip() == r["text"]
        if hit_new != hit_old:
            pos = new_pos if hit_new else old_pos
        elif raw_n and r["rows"] == raw_n and new_pos is not None:
            pos = new_pos
        elif r["rows"] and r["rows"] == len(lines):
            pos = old_pos
        else:
            pos = new_pos if new_pos is not None else old_pos
        got[pos] = r["title"]
    return got


def locate_source_line(lines, line1, snippet=""):
    """在原文里定位一条清理明细，返回 (0 基行号, 状态)。

    状态：
      exact   —— 行号在范围内，且内容（若给了）就在这一行；
      shifted —— 行号对不上，但按内容在别处找到了（附近优先，再扫全文）；
      guess   —— 行号越界且内容也找不到，只能夹到最近行。

    正文预览始终显示原文，所以「已清洗内容」的原始行号优先直接使用；
    clean_text 的 orig 已经处理过合并断行，这里只兜住文件被改过/记录
    过期的少数情况，避免跳过去一片空白。
    """
    lines = list(lines or [])
    n = len(lines)
    if n <= 0:
        return 0, "guess"
    try:
        want = int(line1) - 1
    except (TypeError, ValueError):
        want = 0
    in_range = 0 <= want < n
    want = min(max(want, 0), n - 1)
    needle = to_halfwidth((snippet or "").strip()).replace("\u3000", " ")
    if not needle:
        return want, ("exact" if in_range else "guess")
    if in_range and needle in to_halfwidth(lines[want]).replace("\u3000", " "):
        return want, "exact"
    best = None
    for i, ln in enumerate(lines):
        if needle in to_halfwidth(ln).replace("\u3000", " "):
            d = abs(i - want)
            if best is None or d < best[0]:
                best = (d, i)
    if best is not None:
        return best[1], "shifted"
    return want, "guess"


def _locate_line(rec, lines):
    """手工章节在 lines 里的落点（0 基）：行号优先，内容兜底。"""
    n = len(lines)
    want = min(max(int(rec.get("line") or 0), 0), n - 1)
    txt = (rec.get("text") or "").strip()
    if not txt:
        return want
    # 1. 行号处的原文一字不差：没被清洗挪过，行号最准
    if lines[want].strip() == txt:
        return want
    # 2. 按内容找：清洗删掉了上下若干行，行号会平移，内容不会
    best, best_d = None, 0
    for i, ln in enumerate(lines):
        if ln.strip() == txt:
            d = abs(i - want)
            if best is None or d < best_d:
                best, best_d = i, d
    if best is not None:
        return best
    # 3. 那一行被规则改写/合并了：按整体行数比例估，别把章落到书尾
    rows = int(rec.get("rows") or 0)
    if rows > 0 and rows != n:
        return min(max(int(round(want * float(n) / rows)), 0), n - 1)
    return want
