# -*- coding: utf-8 -*-
"""core.chapters.check

职责
    章节层级推断与校验：把分章结果整理成带层级的树，指出缺号/跳号/重号，并导出章节树与 EPUB 目录节点。
不负责
    不决定在哪儿切章（那是 chapters.split）、不改正文。
依赖
    依赖 chapters.numbering 的解析结果；被 export.epub 用于生成 NCX/nav。
公开符号
    CHAPTER_HOLD_TITLES、is_special_head、check_chapters、chapter_tree_report、chapter_toc_nodes
维护提示
    _infer_and_check 是单文件里最长的纯算法函数，内部按「建节点 → 推断 → 复核」分段；改判据要重跑章节树样例。
"""

import re
from ..base import _esc
from .numbering import (
    CHAPTER_EXTRA_RE, _PART_HEAD_RE, _SEP_CHARS, is_extra_title,
    parse_chap_numbers,
)


_CK_LABEL = {
    "zh": {"ok": "正常",
           "fail": "第{0}章序号提取失败",
           "gap": "第{0}章缺失/顺序错误",
           "gap2": "第{0}-{1}章缺失/顺序错误",
           "dup": "章节重复（第{0}章）",
           "order": "第{0}章顺序错误",
           "badnum": "章节号错误（第{0}章）",
           "sum": "共{0}个异常"},
    "en": {"ok": "OK",
           "fail": "Chapter {0}: number not recognised",
           "gap": "Chapter {0} missing or out of order",
           "gap2": "Chapters {0}-{1} missing or out of order",
           "dup": "Duplicate chapter ({0})",
           "order": "Chapter {0} out of order",
           "badnum": "Wrong chapter number ({0})",
           "sum": "{0} issue(s)"},
}


CHAPTER_HOLD_TITLES = ("开篇", "全文")


_NOTE_HEAD_RE = re.compile(
    r"感言|作者的话|作者有话|请假条|请假说明|更新说明|完本说明|写在最后")


_SPECIAL_HEADS = ("序章", "序言", "楔子", "引子", "尾声", "尾聲")


class _Lv(object):
    """章节树里的一条「层」。

    层由本书实际出现的数字变化动态建立：单位字只是这一层的名字，
    parent 指向更外层（可能在建层之后才被回填），last 记这一层最近的号。
    """
    __slots__ = ("unit", "parent", "last", "nodes", "inline")

    def __init__(self, unit, parent=None, inline=False):
        self.unit = unit
        self.parent = parent
        self.last = None
        self.nodes = 0          # 挂在这一层上的章节数（0 = 只是某行的上级，自己没有章节行）
        self.inline = inline    # 这一层是标题里写出来的（「第一部 第二卷 第三十一章」），不能剪掉


def _lv_ctx(lv):
    """这一章所属上级的「身份」：各级最近的号组成元组。

    换卷/换部后元组就变了 —— 判断「是否跨了上级」靠它，而不是靠父节点是谁：
    一行三级（第一部 第二卷 第三十一章）的上级根本没有自己的章节行。
    """
    keys = []
    p = lv.parent if lv is not None else None
    while p is not None and len(keys) < 8:      # 深度封顶：防御任何意外的环
        keys.append((p.unit, p.last))
        p = p.parent
    return tuple(keys)


def _lv_has_child(levels, lv):
    """这一层下面是否已经挂了别的层。"""
    for x in levels.values():
        if x is not None and x.parent is lv:
            return True
    return False


def _add_node(node_list, ch, value, lv, vals=None):
    """把一章登记进 node_list，返回该节点（方便补充信息）。"""
    if lv is not None:
        lv.nodes += 1
    nd = {"ch": ch, "value": value, "level": lv, "ctx": _lv_ctx(lv),
          "vals": vals or ([value] if value is not None else [])}
    node_list.append(nd)
    return nd


def _infer_and_check(items, marks, holes, L, skip=(), expect=None):
    """对一组章节（正文或番外）推断层级，再从后往前复核，异常写进 marks。

    items: [(章序, [(值, 单位字)])]，按文档顺序；toks 为空表示序号提取失败。
    marks: {章序: 文案}，只写异常章。
    holes: 被降级的号（不再算层级/子章节的章号）：正文因此出现空洞时不算缺章。
           只有独立番外会自带号，它们不进正文组，所以这里不预置番外的号。
    skip: 不参与校验的章序（「开篇」「全文」这类占位标题）。
    expect: {章序: 推算章号}，组内连上一章都找不到时用它兜底（番外组常用）。
    返回 (树层级数, {章序: 层级}, 真挂着子章节的章序集合)。
    """
    nodes = []          # 每章一个节点：{"ch", "value", "level", "ctx"}
    levels = {}         # 单位字 -> 层
    leaf = None         # 最内层（「章」所在层）
    breaks = []         # [(节点下标, 层, 是否强判)]：推断出来的父层，供空层回退
    quiet = set(skip)   # 不写 fail、也不参与连号判断的章（占位标题、章内小标题）
    # 全书自上而下的统计：每个单位字「自己那一级」出现了多少次。层级不能只看
    # 眼前这几章 —— 尤其是用户手动建的那一章，它可能出现在正文最开头，把本来
    # 该在外面的「部/卷」当成更内层，整棵树的层级就全错了。整本书看一遍：
    # 出现得多的那一种才是最内层。
    unit_cnt = {}
    for _ch, _toks in items:
        if _toks:
            _u = _toks[-1][1]
            unit_cnt[_u] = unit_cnt.get(_u, 0) + 1

    fail_run = 0                            # 连续多少个没有序号的章
    for idx, (ch, toks) in enumerate(items):
        if not toks:
            # 抽不到序号：fail，同时作为序列断点。按上一章推算它「本该是第几章」，
            # 报错时用这个号（第808条切分记录其实是第766章）而不是切分序号。
            nd = _add_node(nodes, ch, None, None)
            if leaf is not None and leaf.last is not None:
                nd["expect"] = leaf.last + 1 + fail_run
            fail_run += 1
            continue
        fail_run = 0
        if len(toks) > 1:
            # 行内自带多级：标题的书写顺序就是由外到内的层级顺序
            prev_lv = None
            for v, u in toks:
                lv = levels.get(u)
                if lv is None:
                    lv = _Lv(u, prev_lv, True)      # 标题里写明的层：不许剪枝
                    levels[u] = lv
                elif (prev_lv is not None and lv is not prev_lv and lv.parent is None
                      and lv.nodes and not _lv_has_child(levels, lv)):
                    # 把已有的层挂到这一行的上级下面。限制：
                    # 同一行重复同一个量词（标题被并成一行）不能自己当自己的父层；
                    # 这层得真有自己的章节行、且还没挂过子层，否则几个杂标题就能
                    # 把层与层首尾相接，把整棵树的层级越推越高（出现 9 级空层）。
                    lv.parent = prev_lv
                lv.last = v
                prev_lv = lv
            leaf = prev_lv
            # 只有「写在这一行里、且不是本章自己那层」的上级层才算 inline：
            # 它们没有自己的章节行，但确实是书里写出来的结构，不能剪枝。
            for _v, _u in toks[:-1]:
                lv2 = levels.get(_u)
                if lv2 is not None and lv2 is not leaf:
                    lv2.inline = True
            _add_node(nodes, ch, toks[-1][0], leaf, [v for v, _u in toks])
            continue
        v, u = toks[0]
        if leaf is None:                    # 全文第一处序号：建立最内层
            leaf = _Lv(u)
            levels[u] = leaf
            leaf.last = v
            _add_node(nodes, ch, v, leaf)
            continue
        known = levels.get(u)               # 这个单位字已经有自己的层：先回到那一层
        if known is not None and known is not leaf:
            # 例：第一卷 → 第1章 → 第二卷。不能因为 2 == 1+1 就把「卷」当成章
            known.last = v
            _add_node(nodes, ch, v, known)
            continue
        # 序号连续（换个单位字也算同一层：「第1章」→「第二回」），但那个单位只
        # 在全书零星出现时不能并进来 —— 页首手工建了「第0章 序」，紧跟着的
        # 「第1部」正好等于 0+1，按连续处理就把「部」错当成了章这一级。
        if (leaf.last is not None and v == leaf.last + 1
                and (u == leaf.unit
                     or unit_cnt.get(u, 0) >= unit_cnt.get(leaf.unit, 0))):
            leaf.last = v
            _add_node(nodes, ch, v, leaf)
            continue
        if known is not None:               # 同一层里不连续：交给后面的复核报错
            known.last = v
            _add_node(nodes, ch, v, known)
            continue
        # 新单位字：要么是更内层（从 0/1 重排），要么是更外层（分级）
        nxt = items[idx + 1][1] if idx + 1 < len(items) else []
        nxt_v = nxt[0][0] if nxt else None
        nxt_u = nxt[0][1] if nxt else None
        if v in (0, 1):
            # 先看是不是「更外层」：卷/部这类标记常常插在正文中间，且前面已经连了
            # 一大段章（如「第60章」之后来「第一卷…」）。这时它只能在上层，不能把
            # 前面 60 章都变成它的子章节 —— 否则会出现「1203 章 / 9 卷」这种倒金字塔。
            if (leaf.nodes >= 5 and leaf.last is not None
                    and v <= max(3, leaf.last // 2)):
                lv = _Lv(u, leaf.parent)
                leaf.parent = lv
                levels[u] = lv
                lv.last = v
                _add_node(nodes, ch, v, lv)
                breaks.append((len(nodes) - 1, lv, True))
                continue
            # 再看「整本书谁多谁少」：这一级的章节数比当前最内层少得多，说明它是
            # 更外层（部/卷本来就比章少）。典型场景：用户在正文最开头手动建了一章
            # 「第1章 …」，后面才出现「第一部 …」—— 不能因为「1」从 0/1 起就把它
            # 当成章的下一级，否则整棵树的层级会反着长，后面的章全都认不出来。
            if unit_cnt.get(u, 0) < unit_cnt.get(leaf.unit, 0):
                lv = _Lv(u, leaf.parent)
                leaf.parent = lv
                levels[u] = lv
                lv.last = v
                _add_node(nodes, ch, v, lv)
                breaks.append((len(nodes) - 1, lv, False))
                continue
            # 要成「更内层」，后面得真有内容跟上：同单位接 v+1（第二篇→第三篇），
            # 或更下一级从 0/1 开始（第一卷→第1章）。都不满足就只是章内小标题
            # （如「第一篇《问道》…」），按无需校验处理，也不让它长出一层。
            if nxt_v is None or not ((nxt_u == u and nxt_v == v + 1)
                                     or (nxt_u != u and nxt_v in (0, 1))):
                quiet.add(ch)
                _add_node(nodes, ch, None, None)
                continue
            lv = _Lv(u, leaf)
            levels[u] = lv
            lv.last = v
            leaf = lv
            _add_node(nodes, ch, v, lv)
            continue
        if leaf.last is not None and (
                v <= max(3, leaf.last // 2)                  # 量级骤降：56 → 2
                or (nxt_v is not None and nxt_v == v + 1)):   # 下一章正好是 v+1
            lv = _Lv(u, leaf.parent)
            leaf.parent = lv
            levels[u] = lv
            lv.last = v
            _add_node(nodes, ch, v, lv)
            breaks.append((len(nodes) - 1, lv, False))
            continue
        # 认不出层级：就当最内层的一章，交给后面的复核报缺章/顺序错误
        leaf.last = v
        _add_node(nodes, ch, v, leaf)

    # 空层回退：判为「上级」的层要站得住脚，否则按 fail 处理并把这一层摘掉。
    # 靠「0/1 重排」推断出的层（strict）全书至少得有 2 章挂上来，孤零零一章的
    # 多半是正文里的杂标题；靠「量级骤降」推断的层只要有章节挂在它下面就算数。
    for pos, lv, strict in breaks:
        cnt = 0
        for nd in nodes:
            if nd["level"] is lv:
                cnt += 1
        if strict:
            keep = cnt >= 2
        else:
            keep = False
            for nd in nodes[pos + 1:]:
                p = nd["level"]
                p = p.parent if p is not None else None
                hop = 0
                while p is not None and hop < 8:
                    if p is lv:
                        keep = True
                        break
                    p = p.parent
                    hop += 1
                if keep:
                    break
        if keep:
            continue
        for nd in nodes:
            if nd["level"] is lv:
                for x in nd.get("vals") or ():
                    holes.add(x)                # 号还在，只是不当层级：别让邻章报缺号
                nd["value"] = None
                nd["level"] = None
        # 从树上摘掉，否则它会白白把下方所有章节的层级顶高
        for x in levels.values():
            if x is not None and x.parent is lv:
                x.parent = lv.parent
        for u, x in list(levels.items()):
            if x is lv:
                levels.pop(u, None)

    # 金字塔兜底：正常的章节树由外向内逐级变多。若某一层比它的上级还少一个数量级
    # （如「第1级 1203 章 / 第2级 9 章」），说明这层的标题根本不该算子章节 ——
    # 这些章按 fail 处理，并把这一层从树上摘掉，让父层恢复原状。
    for _round in range(3):
        counts = {}
        for nd in nodes:
            lv = nd["level"]
            if lv is not None:
                counts[lv] = counts.get(lv, 0) + 1
        bad = [lv for lv, c in counts.items()
               if lv.parent is not None and counts.get(lv.parent)
               and c * 10 <= counts[lv.parent]]
        if not bad:
            break
        for lv in bad:
            for nd in nodes:
                if nd["level"] is lv:
                    for x in nd.get("vals") or ():
                        holes.add(x)            # 号还在，只是不该当子章节
                    nd["value"] = None
                    nd["level"] = None
                    marks.pop(nd["ch"], None)
            for x in levels.values():
                if x is not None and x.parent is lv:
                    x.parent = lv.parent
            for u, x in list(levels.items()):
                if x is lv:
                    levels.pop(u, None)

    # 空层剪枝：没有任何章节挂在上面的层只是「某行的上级」，留着只会把下面
    # 所有章节的层级白白顶高（导出里就会出现「开头没分级却缩进了两格」）。
    for _round in range(4):
        counts = {}
        for nd in nodes:
            if nd["level"] is not None:
                counts[nd["level"]] = counts.get(nd["level"], 0) + 1
        empties = [lv for lv in levels.values()
                   if not counts.get(lv) and not lv.inline]
        if not empties:
            break
        for lv in empties:
            for x in levels.values():
                if x is not None and x.parent is lv:
                    x.parent = lv.parent
            for u, x in list(levels.items()):
                if x is lv:
                    levels.pop(u, None)

    # 上级章节必须真挂着子章节：同一层里，下一个同级章节出现之前如果没有
    # 任何子层章节，说明这个「卷/部」下面是空的 —— 按 fail 处理。
    kids = {}
    for lv in levels.values():
        if lv.parent is not None:
            kids.setdefault(lv.parent, []).append(lv)
    waiting = {}                            # 层 -> 还没等到子章节的那个节点
    for nd in nodes:
        lv = nd["level"]
        if lv is None:
            continue
        p = lv.parent                      # 这一章是子层章节：清掉所有祖先层的等待
        hop = 0
        while p is not None and hop < 8:
            wp = waiting.pop(p, None)
            if wp is not None:
                wp["kids"] = wp.get("kids", 0) + 1      # 记下它确实有子章节
            p = p.parent
            hop += 1
        prev_nd = waiting.pop(lv, None)
        if prev_nd is not None:            # 同级下一章都来了，它下面还是空的
            for x in prev_nd.get("vals") or ():
                holes.add(x)
            prev_nd["value"] = None
            prev_nd["level"] = None
            marks.pop(prev_nd["ch"], None)
        if kids.get(lv):
            waiting[lv] = nd
    for lv, nd in waiting.items():
        for x in nd.get("vals") or ():
            holes.add(x)
        nd["value"] = None
        nd["level"] = None
        marks.pop(nd["ch"], None)

    # 从后往前复核：每一层要么连号，要么在跨上级后从 0/1 重新递增
    by_level = {}
    for nd in nodes:
        if nd["level"] is not None:
            by_level.setdefault(nd["level"], []).append(nd)
    for lv, seq in by_level.items():
        # 先挑出「章号写错」的章：号和上一章差得离谱，而下一章又接着上一章往下数。
        # 例：705、706、707、**8**、709 —— 8 是 708 写错，只报这一章，别连累 709。
        for i in range(1, len(seq) - 1):
            cur, prev, nxt = seq[i], seq[i - 1], seq[i + 1]
            cv, pv, nv = cur["value"], prev["value"], nxt["value"]
            if cv is None or pv is None or nv is None or cv in (0, 1):
                continue                    # 从 0/1 重排交给后面的规则
            if abs(cv - pv - 1) >= 3 and 0 <= nv - pv - 1 <= 3:
                marks.setdefault(cur["ch"], L["badnum"].format(cv))
                cur["value"] = None         # 当断点：后面的章不再参考它
                cur["prev_good"] = pv       # 但下一章还得跟「上一章的好号」比
        # 再查重号：同一层、同一上级下号只能出现一次，隔多远重复都算章节重复。
        # 重复的那一章按断点处理，免得后面的章被它连累成「缺章/顺序错误」。
        seen = {}
        for nd in seq:
            v = nd["value"]
            if v is None or v in (0, 1):
                continue                    # 0/1 属于「从头上分」，交给下面的顺序错误规则
            k = (nd["ctx"], v)
            if k in seen:
                marks.setdefault(nd["ch"], L["dup"].format(v))
                nd["value"] = None
            else:
                seen[k] = nd["ch"]
        for i in range(len(seq) - 1, 0, -1):
            cur, prev = seq[i], seq[i - 1]
            cv, pv = cur["value"], prev["value"]
            if pv is None:
                pv = prev.get("prev_good")  # 上一章号写错：跟它之前的那个好号比
                if pv is None:
                    continue                # fail / 重号 是断点，不让前后连坐
            if cv is None:
                continue
            if cv == pv + 1:
                continue                    # ① 序号连续
            if cur["ctx"] != prev["ctx"] and cv in (0, 1):
                continue                    # ② 跨上级后从 0/1 重新递增
            if cv == pv:
                marks[cur["ch"]] = L["dup"].format(cv)      # 连着两章同一个号
                continue
            if cv in (0, 1):
                marks[cur["ch"]] = L["order"].format(cv)    # 没分级却从头重排
                continue
            if cv > pv + 1:
                if all(x in holes for x in range(pv + 1, cv)):
                    continue                # 缺的那些号被降级章占了，不算缺章
                lo, hi = pv + 1, cv - 1
                marks[cur["ch"]] = (L["gap2"] if hi > lo else L["gap"]).format(lo, hi)
            else:
                marks[cur["ch"]] = L["gap"].format(cv)

    for nd in nodes:
        if nd["value"] is None and nd["ch"] not in marks and nd["ch"] not in quiet:
            # 报「本该是第几章」：被降级的用它自己的章号，纯 fail 的按上一章 +1，
            # 组内没有上一章时用全书文档顺序推算的号，都没有才退回切分序号。
            vals = nd.get("vals") or []
            n = vals[0] if vals else (nd.get("expect")
                                      or (expect or {}).get(nd["ch"]))
            marks[nd["ch"]] = L["fail"].format(nd["ch"] if n is None else n)

    # 每一章在树里的层级（1 = 最外层），供界面标注「第N级」。
    # 只数「前面真出现过章节」的上级层：上级章节还没出现时，这一章就是顶格，
    # 不然会出现「开头没有任何分级，却缩进两格」的假层级。
    levels, depths, seen_lv, parents = 1, {}, {}, set()
    for nd in nodes:
        lv = nd["level"]
        if lv is None:
            continue
        d, p, hop = 1, lv.parent, 0
        while p is not None and hop < 8:
            if p.inline or p in seen_lv:    # 标题里写出来的上级层也算一级
                d += 1
            p = p.parent
            hop += 1
        depths[nd["ch"]] = d
        if nd.get("kids"):
            parents.add(nd["ch"])           # 真挂着子章节的「卷/部」
        seen_lv[lv] = nd
        if d > levels:
            levels = d
    return levels, depths, parents


def is_special_head(title):
    """是不是「序章 / 序言 / 楔子 / 引子 / 尾声 / 尾聲」这类卷首卷尾的固定名目。

    允许前面带括号等标点（「【楔子】」「（尾声）」）；只看开头，命中正文中间出现
    这些词的不算。这类标题本来就不带章号，抽不到序号是正常情况。
    """
    s = (title or "").strip()
    i = 0
    while i < len(s) and s[i] in _SEP_CHARS:
        i += 1
    return s[i:].startswith(_SPECIAL_HEADS)


def _extra_child_ok(v, u, prev_v, prev_u, main_last, main_unit):
    """番外的下一章是否仍属于这段番外：编号是不是接着番外自己数的。

    main_last/main_unit 是父节点之前正文数到的最后一个号与它的量词：同量词且
    正好 +1 就是主线回来了（番外到此为止）；号仍在主线之下则是番外自己跳号。
    """
    same_unit = main_unit is not None and u == main_unit
    if same_unit and v == main_last + 1:
        return False                    # 主线接着往下数：番外段落到此结束
    if v in (0, 1):
        return True                     # 又从 0/1 起算：番外内部另起一段
    if v == prev_v + 1:
        return True                     # 接着自己数（换量词也认：番外里可能再分卷）
    # 番外自己跳号（中间漏了几章），而且号还在主线之下：仍算番外
    return same_unit and u == prev_u and v < main_last


def _find_extra_sections(titles, toks_of, skip):
    """找出「番外」父节点，以及其后编号从 0/1 重新起算的子章节。

    一本书常这样收尾：「第1366章 …」→「番外」→「第一章 长生之谜」→
    「第二章 于我百千万次时」…。这里的「第一章」不是正文的第 1 章（正文早数到
    1366 了），而是番外自己从 1 重数的内容，应当挂在「番外」下面，不能当成正文
    并列章节去报「第1章顺序错误」。

    判定分两步：
    · 父节点：标题带 番外/外传/特别篇/后记 标记的那一行（带不带章节号都算，
      「番外」「第1366章 番外一」都可以），且**紧跟着**的下一行编号从 0/1 起；
    · 子章节：从那一行起编号接着番外自己数（+1；番外内部跳号但号仍在正文之下
      也算），一旦编号回到主线（同量词、等于父节点前最后一个正文号 + 1）、遇到
      另一个番外标记、或抽不到序号，就到此为止。

    返回 [(父节点章序, [(子章节章序, toks), ...])]，按文档顺序。父节点仍留在原来的
    正文/番外分组里校验，子章节由调用方单成一组（编号从 1 重排，不参与正文连号）。
    """
    out, n = [], len(titles)
    main_last, main_unit = None, None    # 父节点之前正文数到的最后一个号
    i = 1
    while i <= n:
        t = titles[i - 1] or ""
        if i not in skip:
            toks = toks_of.get(i) or []
            anchor = bool(CHAPTER_EXTRA_RE.search(t))
            if toks and not is_extra_title(t):
                # 正文行、带号的番外（「第1366章 番外一」）都在主线上：更新主线号
                main_last, main_unit = toks[-1]
            kids = []
            if anchor:
                j = i + 1
                first = toks_of.get(j) or []
                if (j <= n and j not in skip and first
                        and first[-1][0] in (0, 1)
                        and not CHAPTER_EXTRA_RE.search(titles[j - 1] or "")):
                    kids.append((j, first))
                    prev_v, prev_u = first[-1]
                    j += 1
                    while j <= n and j not in skip:
                        if CHAPTER_EXTRA_RE.search(titles[j - 1] or ""):
                            break
                        kt = toks_of.get(j) or []
                        if not kt:
                            break
                        v, u = kt[-1]
                        if not _extra_child_ok(v, u, prev_v, prev_u,
                                               main_last, main_unit):
                            break
                        kids.append((j, kt))
                        prev_v, prev_u = v, u
                        j += 1
            if kids:
                out.append((i, kids))
                i = j
                continue
        i += 1
    return out


def check_chapters(titles, lang="zh"):
    """校验章节序号，返回 {"total", "marks", "bad", "summary", "ok", "tree",
    "levels", "lv", "depths"}。

    titles 是 split_chapters 的标题列表（顺序即章序，从 1 开始）。
    marks: {章序: 异常文案}，只含异常章；没有 key 的章在校验栏显示「正常」。
    带序号的番外（「第1366章 番外一」）按普通章节进章节树，与正文一起连号；
    只有不带序号的独立番外（「番外一 小剧场」「后记终」）单独成组计算，不占
    正文的章序号。
    「番外」后面紧跟从 0/1 重新数起的章节（「番外」+「第一章 …」+「第二章 …」）
    时，这些章挂到番外节点下面当子章节，单成一组校验，不再报「第1章顺序错误」。
    抽不到序号的作者感言/请假条（「完本感言」「上架感言」「作者的话」）不报 fail，
    也不参与连号与推算 —— 它们和正文无关；「序章/序言/楔子/引子/尾声/尾聲」这类
    卷首卷尾名目同理：无号属正常，标题原文与它周围的层级都不变。
    levels 是章节树的层级数（1 = 只有「章」一层），tree 是树里的章节数；
    lv 只收录**非最里层**的章：{章序: 层级}，界面拿它在校验栏标「第N级」；
    depths 收录全部章节的层级，供「导出章节树」按缩进排版。
    """
    L = _CK_LABEL.get(lang) or _CK_LABEL["zh"]
    titles = list(titles or ())
    if len(titles) <= 1:                    # 没切出章节（只有「全文」/「开篇」）：无从校验
        return {"total": len(titles), "marks": {}, "bad": 0, "ok": L["ok"],
                "summary": L["ok"], "tree": len(titles), "levels": 1,
                "lv": {}, "depths": {}}
    skip, toks_of = set(), {}
    for i, t in enumerate(titles, 1):
        st = (t or "").strip()
        if st in CHAPTER_HOLD_TITLES or _PART_HEAD_RE.match(st):
            # 「开篇」「全文」是分章占位标题、「第一部分：xxx」是章内小标题：
            # 都不提取序号，也不算 fail，且不影响前后章节的连号判断
            skip.add(i)
            toks_of[i] = []
            continue
        toks = parse_chap_numbers(t)
        toks_of[i] = toks
        if not toks and (_NOTE_HEAD_RE.search(st) or is_special_head(st)):
            # 「完本感言」「作者的话」这类与正文无关的条目、「序章」「楔子」「尾声」
            # 这类固定名目：抽不到号不算 fail，也不占号、不打断连号、不改标题原文
            # 与层级（写了「第100章 感言」「第1章 序章」的照旧校验）
            skip.add(i)
    # 「番外」父节点 + 其后编号从 0/1 重新起算的子章节：子章节从正文/番外分组里
    # 摘出来单独成组，父节点原地保留（见 _find_extra_sections 的判定说明）
    sections = _find_extra_sections(titles, toks_of, skip)
    sec_rows = {j for _a, kids in sections for j, _toks in kids}
    main, extra = [], []
    for i, t in enumerate(titles, 1):
        if i in sec_rows:                   # 番外的子章节：另成一组校验
            continue
        if i in skip:
            main.append((i, []))
            continue
        if is_extra_title(t):
            # 独立番外：不占正文的号，也就不该给正文补「缺章」的洞
            extra.append((i, toks_of[i]))
        else:
            main.append((i, toks_of[i]))
    # 全书文档顺序上的「推算章号」：某章抽不到序号时按前一章 +1 顶上。独立番外与
    # 番外的子章节都不在正文序列里，跳过不算（各自的分组另有兜底）。
    expect, last_no, run = {}, None, 0
    extra_rows = {i for i, _toks in extra}
    for i in range(1, len(titles) + 1):
        if i in skip or i in extra_rows or i in sec_rows:
            continue
        toks = toks_of.get(i) or []
        if toks:
            last_no, run = toks[-1][0], 0
        elif last_no is not None:
            expect[i] = last_no + 1 + run
            run += 1
    marks = {}
    # 番外/后记里没带号的那几章（「后记终」之类）本来就不在正文序列里，不报 fail
    extra_skip = {i for i, toks in extra if not toks}
    lv_main, dep_main, kid_main = _infer_and_check(main, marks, set(), L, skip, expect)
    lv_extra, dep_extra, kid_extra = _infer_and_check(extra, marks, set(), L,
                                                      extra_skip, expect)
    # 番外段落：子章节按自己的编号从 1 重排，再整体挂到父节点下面（层级 +1）
    dep_sec, lv_sec, lv_anchor = {}, 1, {}
    known_dep = dict(dep_main)
    known_dep.update(dep_extra)
    for anchor, kids in sections:
        lv_s, dep_s, kid_s = _infer_and_check(kids, marks, set(), L, (), None)
        base = known_dep.get(anchor)
        if base is None:
            # 无号的「番外」自己没层级：跟它前面最近的一章同级（在「第一卷」里
            # 就跟着「第一卷」的子章节同级），找不到才退回顶层
            base = 1
            for k in range(anchor - 1, 0, -1):
                if k in known_dep:
                    base = known_dep[k]
                    break
        for ch, d in dep_s.items():
            dep_sec[ch] = base + d
        for ch in kid_s:                    # 番外内部还有上级（卷/篇）：同样标层级
            if dep_s.get(ch, 0) < lv_s:
                lv_anchor[ch] = base + dep_s[ch]
        lv_anchor[anchor] = base            # 父节点：现在真挂着子章节
        lv_sec = max(lv_sec, base + lv_s)
    # 最里层不标层级；也只有真挂着子章节的「卷/部」才标，普通章不标
    lv = {}
    for ch in kid_main:
        if dep_main.get(ch, 0) < lv_main:
            lv[ch] = dep_main[ch]
    for ch in kid_extra:
        if dep_extra.get(ch, 0) < lv_extra:
            lv[ch] = dep_extra[ch]
    lv.update(lv_anchor)
    bad = len(marks)
    depths = dict(dep_main)
    depths.update(dep_extra)
    depths.update(dep_sec)
    # 无号的「番外」父节点原本没有层级记录：既然当了父节点，就补上它这一级
    for anchor, _kids in sections:
        depths.setdefault(anchor, lv_anchor.get(anchor) or 1)
    return {"total": len(titles), "marks": marks, "bad": bad,
            "ok": L["ok"], "summary": L["ok"] if not bad else L["sum"].format(bad),
            "tree": len(main) + len(extra) + len(sec_rows),
            "levels": max(lv_main, lv_extra, lv_sec),
            "lv": lv, "depths": depths}


def _report_meta(titles, depths):
    """导出用的「显示层级」与「序号计数」。

    显示层级取这一行**最外层**序号的层级：「第二卷 绽放的生命！ 第101章 …」这种
    把卷写在章前面的行，按级首行顶格排，它下面的子章节再缩进一级。
    序号计数只数解析出序号的章，所以「开篇」这类无序号章记 0，正文从 1 起；
    无号但当了父节点的「番外」保留自己的显示层级（子章节要缩进在它下面），计数
    仍记 0 —— 它本身没有章号。
    """
    meta, seq = [], 0
    for i, t in enumerate(titles, 1):
        toks = parse_chap_numbers(t)
        d = depths.get(i)
        if d is None or not toks:
            meta.append((d or 0, 0, toks))
        else:
            seq += 1
            meta.append((max(1, d - max(0, len(toks) - 1)), seq, toks))
    return meta


_RP_LABEL = {
    "zh": {"title": "章节树导出",
           "per_level": "各级章节数：",
           "level": "  第%d级：%d 章",
           "nolevel": "  无层级（序号提取失败 / 占位标题）：%d 章",
           "hint": "章节树（缩进 = 层级；[n] 为参与编号的章序，无序号章记 0；"
                   "← 后为标题里解析出的序号链 | 校验结果）：",
           "lv": "第%d级",
           "nochain": "无序号",
           "ok": "正常"},
    "en": {"title": "Chapter tree export",
           "per_level": "Chapters per level:",
           "level": "  Level %d: %d chapter(s)",
           "nolevel": "  No level (number not parsed / placeholder): %d chapter(s)",
           "hint": "Chapter tree (indent = level; [n] = chapter index, 0 = unnumbered; "
                   "← parsed number chain | check result):",
           "lv": "Level %d",
           "nochain": "no number",
           "ok": "OK"},
}


def chapter_tree_report(titles, ck=None, head=(), indent="    ", lang="zh"):
    """把章节树摊成可排查的纯文本（「导出章节树」用）。

    head 是调用方给的表头行（书名、源文件…）；正文按层级缩进，每行给
    [序号]标题 ← 解析出的序号链 | 层级/校验结果，方便顺序号对不上时逐层看。
    跨层级（换卷/换部）之间空一行，便于肉眼分段。lang 决定表头与标签的语言。
    """
    R = _RP_LABEL.get(lang) or _RP_LABEL["zh"]
    titles = list(titles or ())
    if ck is None:
        ck = check_chapters(titles, lang)
    marks = ck.get("marks") or {}
    lvmap = ck.get("lv") or {}
    depths = ck.get("depths") or {}
    ok = ck.get("ok") or R["ok"]
    meta = _report_meta(titles, depths)
    lines = [R["title"]] + ["%s" % h for h in head]
    lines.append("")
    counts, nolevel = {}, 0
    for disp, _num, _toks in meta:
        if not disp:
            nolevel += 1
        else:
            counts[disp] = counts.get(disp, 0) + 1
    lines.append(R["per_level"])
    for d in sorted(counts):
        lines.append(R["level"] % (d, counts[d]))
    if nolevel:
        lines.append(R["nolevel"] % nolevel)
    lines.append("")
    lines.append(R["hint"])
    prev = None
    for i, (disp, num, toks) in enumerate(meta, 1):
        if prev is not None and disp < prev:
            lines.append("")                    # 层级回退 = 换卷 / 换部：空一行分段
        prev = disp
        chain = " / ".join("%d%s" % (v, u) for v, u in toks) or R["nochain"]
        msg = marks.get(i)
        if msg:
            state = ((R["lv"] % lvmap[i]) + " " if i in lvmap else "") + msg
        elif i in lvmap:
            state = "%s %s" % (R["lv"] % lvmap[i], ok)
        else:
            state = ok
        lines.append("%s[%d] %s  ← %s | %s"
                     % (indent * (disp - 1) if disp else "", num,
                        (titles[i - 1] or "").strip(), chain, state))
    return "\n".join(lines) + "\n"


def chapter_toc_nodes(titles):
    """把章节标题整理成嵌套的目录树（EPUB 的 nav / NCX 共用）。

    返回顶层节点列表，节点形如 {"title", "page", "kids"}，page 是 1 基的
    章节页序号。层级用 check_chapters 推断的 depths，与「导出章节树」是同一
    套判断，所以阅读器侧边栏的嵌套顺序和源文档的部/卷/章结构一致。
    序号抽不到的占位章按顶层算；层级不跳级（新层最多比上一章深一层），
    免得目录里凭空少一层、子节点挂到看不见的地方去。
    """
    titles = list(titles or ())
    if not titles:
        return []
    depths = check_chapters(titles).get("depths") or {}
    roots, stack = [], []  # stack: [(层深, 该层的子节点列表)]
    for i, (disp, _num, _toks) in enumerate(_report_meta(titles, depths), 1):
        d = disp or 1
        if stack:
            d = min(d, stack[-1][0] + 1)
        d = max(1, d)
        while stack and stack[-1][0] >= d:
            stack.pop()
        node = {"title": (titles[i - 1] or "").strip(), "page": i, "kids": []}
        (stack[-1][1] if stack else roots).append(node)
        stack.append((d, node["kids"]))
    return roots


def _ncx_points(nodes, ind, seq):
    """把目录树摊成嵌套的 <navPoint>：子层写进父层里，playOrder 按先序递增。"""
    pad = "  " * ind
    out = []
    for nd in nodes:
        seq[0] += 1
        n = seq[0]
        out.append('%s<navPoint id="np%d" playOrder="%d">' % (pad, n, n))
        out.append("%s  <navLabel><text>%s</text></navLabel>"
                   % (pad, _esc(nd["title"])))
        out.append('%s  <content src="c%04d.xhtml"/>' % (pad, nd["page"]))
        if nd["kids"]:
            out.extend(_ncx_points(nd["kids"], ind + 1, seq))
        out.append("%s</navPoint>" % pad)
    return out


def _nav_list(nodes, ind):
    """把目录树摊成嵌套的 <ol>（EPUB3 nav 导航文档用）。"""
    pad = "  " * ind
    out = [pad + "<ol>"]
    for nd in nodes:
        href = "c%04d.xhtml" % nd["page"]
        title = _esc(nd["title"])
        if nd["kids"]:
            out.append('%s  <li><a href="%s">%s</a>' % (pad, href, title))
            out.extend(_nav_list(nd["kids"], ind + 2))
            out.append("%s  </li>" % pad)
        else:
            out.append('%s  <li><a href="%s">%s</a></li>' % (pad, href, title))
    out.append(pad + "</ol>")
    return out
