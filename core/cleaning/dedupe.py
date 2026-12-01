# -*- coding: utf-8 -*-
"""core.cleaning.dedupe

职责
    重复内容去重：繁简混排的重复段落、盗版站插入的重复章节标题与重复章号。
不负责
    不做行级格式修复、不删广告行。
依赖
    依赖 core.cleaning.rules 的繁简表与 _DD_* 相似度阈值。
公开符号
    dedupe_script_dup、dedupe_chap_numbers、dedupe_chapter_titles
维护提示
    相似度阈值的注释里写明了必须与 web 版同时改，改一处不改另一处会出现两端结果不一致。
"""

import re
from ..chapters.numbering import _CHAP_NO_RE, _SEP_CHARS, cn_to_int
from .rules import (
    T2S_PAIRS, _AMBI, _DD_ANCHOR, _DD_BLK_EXT,
    _DD_BLK_LEN, _DD_BLK_RUN, _DD_BLK_SIM, _DD_BLK_TOP,
    _DD_BLK_VOTE, _DD_FUZZY, _DD_MINLEN, _DD_RATIO,
    _T2S, _VER_DECO, _VER_MARK,
)
from ..titles import is_chapter_title_line


def _t2s_map():
    """繁→简单字表，惰性构建一次（只用于比对，不改写正文）。"""
    global _T2S
    if _T2S is None:
        table = {}
        s = T2S_PAIRS
        for i in range(0, len(s) - 1, 2):
            table[s[i]] = s[i + 1]
        _T2S = table
    return _T2S


def _word_char(c):
    k = ord(c)
    if 0x4E00 <= k <= 0x9FFF or 0x3400 <= k <= 0x4DBF:
        return True
    if 0x30 <= k <= 0x39 or 0x41 <= k <= 0x5A or 0x61 <= k <= 0x7A:
        return True
    if 0xFF10 <= k <= 0xFF19 or 0xFF21 <= k <= 0xFF3A or 0xFF41 <= k <= 0xFF5A:
        return True
    return False


def _norm_key(s):
    """归一：繁→简 + 只留文字数字（标点空白不参与，繁体版换标点也认得出）。"""
    t = _t2s_map()
    return "".join(t.get(c, c) for c in s if _word_char(c))


def _trad_score(s):
    t = _t2s_map()
    return sum(1 for c in s if c in t and c not in _AMBI)


def _is_ver_mark(s):
    """整行去掉装饰符号只剩一个版本字样 —— 站点给正文分版本用的分隔行。"""
    return len(s) <= 60 and _VER_DECO.sub("", s) in _VER_MARK


def _bi(k):
    """归一化字符串的二元组集合。"""
    if len(k) < 2:
        return {k} if k else set()
    return {k[i:i + 2] for i in range(len(k) - 1)}


def _over(a, b):
    """bigram 包含率（不是 Jaccard）：一边多插了几个乱码字，交集几乎不变，
    Jaccard 会被拉到及格线下，包含率才认得出「仍是同一句」。"""
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def dedupe_script_dup(lines, gone_out=None):
    """同一段正文有简繁两份时删繁体那份，返回 (保留的行, 删掉的行)。

    gone_out 传入 set 时写入被删行在 lines 里的下标 —— 「清洗内容汇总」要靠它
    把删掉的位置换算成清洗后的行号。

    三步，两端一致：
      1) 繁→简归一后文本相同、字面不同、繁体字更多 → 删；
      2) 盗版站常在其中一份里乱插字（网址、乱码、伪字），归一后对不上，
         按 bigram 包含率认成同一句 → 删繁体那份；
      3) 整章「简体一份 + 繁体一份」时，连「螢幕/屏幕」这类两岸用词差异
         也会让单行比对失手，于是按偏移找出成对的整块，整块删繁体那份；
      另外 `##########  繁體版  ##########` 这类版本标记行整行删掉，
      块内两份字面一模一样的行只留一份。
    """
    n = len(lines)
    keys = [""] * n
    sc = [0] * n
    gone = set()
    for i in range(n):
        if lines[i] and _is_ver_mark(lines[i]):
            gone.add(i)             # 版本标记行：先去，别让它参与投票
    for i, s in enumerate(lines):
        if not s or i in gone:
            continue
        k = _norm_key(s)
        keys[i] = k
        if k:
            sc[i] = _trad_score(s)

    # ---- 1) 同一个归一化文本里，比最简那份更繁的行 ----
    lowest = {}
    for i in range(n):
        k = keys[i]
        if not k:
            continue
        b = lowest.get(k)
        if b is None or sc[i] < b:
            lowest[k] = sc[i]
    for i in range(n):
        k = keys[i]
        if k and lowest[k] < sc[i]:
            gone.add(i)

    gs = [None] * n
    for i in range(n):
        if len(keys[i]) >= _DD_BLK_LEN:
            gs[i] = _bi(keys[i])

    # ---- 2) 模糊：一边插了乱码，归一化文本对不上，但仍是同一句 ----
    index = {}
    for i in range(n):
        k = keys[i]
        if len(k) < _DD_MINLEN:
            continue
        for p in (k[:_DD_ANCHOR], k[-_DD_ANCHOR:]):
            index.setdefault(p, []).append(i)
    for i in range(n):
        k = keys[i]
        if len(k) < _DD_MINLEN or sc[i] <= 0:
            continue
        best, bj = 0.0, -1
        for j in index.get(k[:_DD_ANCHOR], ()) + index.get(k[-_DD_ANCHOR:], ()):
            if j == i or j in gone or sc[j] >= sc[i]:
                continue
            a, b = len(k), len(keys[j])
            if max(a, b) > min(a, b) * _DD_RATIO + 2:
                # 站点把乱码整段追加（或前置）在一行上时，长度会差出一大截，
                # 但短的那行仍是长那行的完整前缀/后缀 —— 认成同一句。
                sh, lg = (k, keys[j]) if a <= b else (keys[j], k)
                if not (lg.startswith(sh) or lg.endswith(sh)):
                    continue
            c = _over(gs[i], gs[j])
            if c > best or (c == best and (bj < 0 or j < bj)):
                best, bj = c, j
        if best >= _DD_FUZZY:
            gone.add(i)

    # ---- 3) 块对齐：按偏移投票找出成对的整块 ----
    pos = {}
    for i in range(n):
        k = keys[i]
        if len(k) < 4:
            continue
        pos.setdefault(k[:_DD_ANCHOR], []).append(i)
    votes = {}
    for ps in pos.values():
        m = len(ps)
        if m < 2 or m > 8:
            continue
        for a in range(m):
            for b in range(a + 1, m):
                d = ps[b] - ps[a]
                votes[d] = votes.get(d, 0) + 1
    order = sorted(votes.items(), key=lambda kv: (-kv[1], kv[0]))[:_DD_BLK_TOP]

    def near(t, d):
        """位置 t 与 t+d 是否算同一句（允许一边插了噪声字）。"""
        if t < 0 or t + d >= n:
            return False
        ka, kb = keys[t], keys[t + d]
        if not ka or not kb:
            return False
        if ka == kb:
            return True
        if len(ka) < _DD_BLK_LEN or len(kb) < _DD_BLK_LEN:
            return False
        if max(len(ka), len(kb)) > min(len(ka), len(kb)) * _DD_RATIO + 2:
            return False
        return _over(gs[t], gs[t + d]) >= _DD_BLK_SIM

    for d, sup in order:
        if sup < _DD_BLK_VOTE:
            break
        limit = n - d
        t = 0
        while t < limit:
            if not near(t, d):
                t += 1
                continue
            s0 = e0 = t
            while e0 + 1 < limit and near(e0 + 1, d):
                e0 += 1
            if e0 - s0 + 1 >= _DD_BLK_RUN:
                same = True
                for k in range(s0, e0 + 1):
                    if lines[k] != lines[k + d]:
                        same = False
                        break
                if not same:            # 两块字面完全一样 = 原文自身重复，不碰
                    lo, hi, c = s0, e0, 0
                    while lo > 0 and c < _DD_BLK_EXT and near(lo - 1, d):
                        lo -= 1
                        c += 1
                    c = 0
                    while hi + 1 < limit and c < _DD_BLK_EXT and near(hi + 1, d):
                        hi += 1
                        c += 1
                    ca = cb = 0
                    for k in range(lo, hi + 1):
                        if sc[k] > sc[k + d]:
                            ca += 1
                        elif sc[k + d] > sc[k]:
                            cb += 1
                    drop = 0 if ca >= cb else d      # 副本在哪一侧（两侧繁简打分拉平时用）
                    for k in range(lo, hi + 1):
                        if sc[k] > sc[k + d]:
                            gone.add(k)
                        elif sc[k + d] > sc[k]:
                            gone.add(k + d)
                        elif lines[k] == lines[k + d] and lines[k]:
                            gone.add(k + drop)       # 两边字面完全一样：只留一份
                    t = hi + 1
                    continue
            t = e0 + 1

    kept, dels = [], []
    for i, s in enumerate(lines):
        if i in gone:
            dels.append(s)
        else:
            kept.append(s)
    if gone_out is not None:
        gone_out.update(gone)
    return kept, dels


def _title_key(s):
    """标题比较用的键：空白全去掉，「第2章　单灵根」与「第2章  单灵根」算同一行。"""
    return re.sub(r"[\s\u3000]+", "", s or "")


def _is_sep_gap(gap):
    """两个章号之间的间隔只有空白/分隔符（中间没夹字）。

    「第2章 第2章」的间隔是空格、「第2章、第2章」是顿号，都算；
    「第2章 单灵根 第2章」中间夹了字，不算 —— 那是正文里又提了一次章号。
    """
    return all(ch in _SEP_CHARS for ch in gap)


def dedupe_chap_numbers(s):
    """标题里连写多遍的同一序号只留最前面一处，返回 (新标题, [删掉的序号…])。

    「第2章 第2章 单灵根」→「第2章 单灵根」；三连及以上也只留一处。
    只合并紧挨着（中间只有空白/分隔符）、数值与量词都相同的序号：
    「第一部 第二卷 第三十一章」这种真多级标题各号不同，原样保留。
    """
    src = s or ""
    toks = []                                   # [(起, 止, 值, 量词)]
    for m in _CHAP_NO_RE.finditer(src[:40]):
        if m.group("u1"):
            v, u = cn_to_int(m.group("n1")), m.group("u1")
        elif m.group("u2"):
            v, u = cn_to_int(m.group("n2")), m.group("u2")
        else:
            v, u = cn_to_int(m.group("n3")), "章"
        if v is not None:
            toks.append((m.start(), m.end(), v, u))
    if len(toks) < 2:
        return src, []
    drops = []
    prev = toks[0]
    for cur in toks[1:]:
        if cur[2] == prev[2] and cur[3] == prev[3] and _is_sep_gap(src[prev[1]:cur[0]]):
            drops.append((cur[0], cur[1]))
            prev = cur                          # 三连以上：以刚删掉的这处为基准继续比
            continue
        prev = cur
    if not drops:
        return src, []
    parts, pos, gone = [], 0, []
    for st, en in drops:
        z = en
        while z < len(src) and src[z] in " \t\u3000":
            z += 1                              # 连着后面的空白一起吞，免得留下两个空格
        parts.append(src[pos:st])
        gone.append(src[st:z].strip())
        pos = z
    parts.append(src[pos:])
    return "".join(parts).rstrip(" \t\u3000"), [g for g in gone if g]


def dedupe_chapter_titles(lines, protect=None, gone_out=None):
    """删掉连排的重复标题行，保留第一行，返回 (保留的行, 删掉的下标集合)。

    中间只有空行/空格不算正文，所以空行既不打断「标题连排」，也不参与比较；
    遇到正文行（非标题）就把「上一个标题」忘掉，「第2章 / 正文 / 第2章」不会被删。
    protect 是受保护行（用户手动创建的章节标题，内容原样匹配）：它们自己不被删，
    也不会把前面同标题的那一行顶掉。gone_out 传入 set 时写入被删行下标，
    「清洗内容汇总」与标红预览要靠它换算回原文行号。
    """
    shield = {x.strip() for x in (protect or ()) if (x or "").strip()}
    kept, gone = [], set()
    prev_key = None
    for i, s in enumerate(lines):
        t = (s or "").strip()
        if not t:
            kept.append(s)                      # 空行不算正文：不断开标题连排
            continue
        title = is_chapter_title_line(t)
        if title and t not in shield and _title_key(t) == prev_key:
            gone.add(i)
            continue
        kept.append(s)
        prev_key = _title_key(t) if title else None
    if gone_out is not None:
        gone_out |= gone
    return kept, gone
