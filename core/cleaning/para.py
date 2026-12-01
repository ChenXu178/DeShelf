# -*- coding: utf-8 -*-
"""core.cleaning.para

职责
    段落级修复：行首粘连、成对行合并、段落解包、半角化、URL 标签裁剪。
不负责
    不判断广告、不去重、不统计、不写盘。
依赖
    依赖 core.cleaning.rules 的判定集合与阈值。
公开符号
    fix_line_heads、scan_para_issues、unwrap_paragraphs、to_halfwidth、strip_url_tags
维护提示
    这些函数是纯函数，输入输出都是行列表，不持有状态；保持这一性质便于复用与测试。
"""

from .rules import (
    HTML_TAG_RE, UNWRAP_MAX, URL_BODY_RE, URL_RE,
    _BRACKET_END, _HARD_ONLY, _HEAD_BAN, _HEAD_LINE,
    _ONLY_MAX, _ONLY_PUNCT, _OPEN_ANY, _QUOTE_END,
    _SENT_END, _SEP_LINE, _SLIM_RE, _SOFT_ONLY,
)


def _is_block_line(s):
    """章节标题、分隔线：不能参与合并，也不该被贴标点。"""
    if not s:
        return True
    if _SEP_LINE.match(s):
        return True
    t = s.strip("　 \t")
    return len(t) <= 50 and bool(_HEAD_LINE.match(t))


def _join_pair(prev, nxt):
    """把 nxt 接到 prev 后面：保留 prev 的缩进，丢掉 nxt 的行首空白。"""
    return prev.rstrip() + nxt.strip("　 \t")


def _only_kind(s):
    """整行只有标点时，判它属于哪一类。

    close = 只有收尾引号/括号（一定不可能另起一段，贴回永远是对的）
    hard  = 只有逗号句号问号（同上）
    soft  = 只有省略号/破折号（作家常用它单独一行表示沉默、停顿，**不动**）
    None  = 带「」这样成对写法，或参了别的字符（按段落处理，不动）
    """
    if any(ch in _OPEN_ANY for ch in s):
        return None
    if any(ch in _QUOTE_END or ch in _BRACKET_END for ch in s):
        return "close"
    core = [c for c in s if not c.isspace()]
    if core and all(c in _HARD_ONLY for c in core):
        return "hard"
    if core and all(c in _SOFT_ONLY for c in core):
        return "soft"
    return None


def fix_line_heads(lines, keep=None, origins=None, origin_out=None):
    """标点单独占一行 / 跑到行首 → 接回上一行。返回 (新行, 修好的行数)。

    只动两种坏行：整行只有收尾引号或逗号句号的、行首就是标点的。
    **省略号/破折号独占一行一律不碰** —— 290 个真实样本里这类共 153 行，
    绝大多数是作者故意的（“……”单独一行表示沉默），贴上去等于改人家的排版。

    keep 是「不许动」的行下标集合（用户手动创建的章节标题行）：这些行既不
    往外并、也不许被上一行吸走，否则那一章的分章锚点就找不回来了。
    origins / origin_out 是给「正文预览始终显示原文」用的行号映射：输入每行
    来自原文第几行，输出与结果行一一对应（并走的行留在被并到的那一行上）。
    """
    src = list(origins) if origins is not None else list(range(len(lines)))
    out, out_src, n, prot = [], [], 0, []
    for i, raw in enumerate(lines):
        s = raw.strip()
        mine = keep is not None and i in keep
        if not s or mine or _is_block_line(s):
            out.append(raw)
            out_src.append(src[i] if i < len(src) else i)
            prot.append(mine)
            continue
        prev = out[-1] if out else ""
        if prev and not (prot[-1] if prot else False) and not _is_block_line(prev.strip()):
            if len(s) <= _ONLY_MAX and _ONLY_PUNCT.match(s):
                if _only_kind(s) in ("close", "hard"):
                    # 收尾引号上一行已经有了，就别再叠一个
                    if not (s[-1] in _QUOTE_END and prev.rstrip().endswith(s[-1])):
                        out[-1] = prev.rstrip() + s
                        n += 1
                        continue
            elif s[0] in _HEAD_BAN:
                out[-1] = prev.rstrip() + s
                n += 1
                continue
        out.append(raw)
        out_src.append(src[i] if i < len(src) else i)
        prot.append(False)
    if origin_out is not None:
        origin_out.extend(out_src)
    return out, n


def scan_para_issues(lines):
    """不改文本，只估这两类毛病各有多少：标点独占一行、句中被硬断的段。

    规则默认是关的，关掉时上面那句“改了几处”就是 0，用户会以为文件没问题。
    所以额外跑一遍扫描，结果只用来提示“发现了 N 处，勾选第几条可以修”。
    """
    lone = 0
    prev = ""
    for raw in lines:
        s = raw.strip()
        if not s:
            prev = ""
            continue
        if (len(s) <= _ONLY_MAX and _ONLY_PUNCT.match(s)
                and _only_kind(s) in ("close", "hard")
                and prev and not _is_block_line(prev)):
            lone += 1
        prev = s

    blocks, bucket = 0, []

    def flush():
        nonlocal blocks, bucket
        if len(bucket) >= 4:
            total = sum(len(x) for x in bucket)
            no_end = sum(1 for x in bucket if x[-1] not in _SENT_END)
            if total >= 120 and no_end * 10 >= len(bucket) * 6:
                blocks += 1
        bucket = []

    for raw in list(lines) + [""]:
        s = raw.strip()
        if not s:
            flush()
            continue
        if _is_block_line(s):
            flush()
            continue
        bucket.append(s)
    flush()
    return {"lone": lone, "blocks": blocks}


def unwrap_paragraphs(lines, max_len=UNWRAP_MAX, keep=None, origins=None,
                      origin_out=None):
    """把空行之间被硬断的行接回去。返回 (新行, 合并处数, 跳过段数)。

    空行＝段落界，段内无条件全并 —— 不能靠“行尾有没有标点”判断，因为硬断点
    经常正好落在句号/问号后面（实测图2 那样会把整段并错）。

    keep 是「不许动」的行下标集合（用户手动创建的章节标题行）：这些行自己
    单独成段，也不接下一行 —— 内容一字不改，分章锚点才定位得回来。
    origins / origin_out 同 fix_line_heads：记录合并后的每一行来自原文第几行。
    """
    src = list(origins) if origins is not None else list(range(len(lines)))
    out, out_src, merged, skipped, block, block_src = [], [], 0, 0, [], []

    def flush():
        nonlocal block, block_src, merged, skipped
        if not block:
            return
        if len(block) > 1:
            total = sum(len(x.strip("　 \t")) for x in block)
            if total > max_len:
                skipped += 1
                out.extend(block)
                out_src.extend(block_src)
                block, block_src = [], []
                return
            acc = block[0]
            for x in block[1:]:
                acc = _join_pair(acc, x)
                merged += 1
            out.append(acc)
            out_src.append(block_src[0])
        else:
            out.extend(block)
            out_src.extend(block_src)
        block, block_src = [], []

    for i, raw in enumerate(lines):
        s = raw.strip()
        if not s:
            flush()
            out.append(raw)
            out_src.append(src[i] if i < len(src) else i)
        elif _is_block_line(s) or (keep is not None and i in keep):
            flush()                 # 标题单独成段，硬断点止于此
            out.append(raw)
            out_src.append(src[i] if i < len(src) else i)
        else:
            block.append(raw)
            block_src.append(src[i] if i < len(src) else i)
    flush()
    if origin_out is not None:
        origin_out.extend(out_src)
    return out, merged, skipped


def to_halfwidth(s):
    """只把全角数字与全角字母转成半角；中文标点（，。：；！？等）一律不动。"""
    out = []
    for ch in s:
        code = ord(ch)
        if code == 0x3000:
            out.append(" ")
        elif 0xFF10 <= code <= 0xFF19 or 0xFF21 <= code <= 0xFF3A or 0xFF41 <= code <= 0xFF5A:
            out.append(chr(code - 0xFEE0))
        else:
            out.append(ch)
    return "".join(out)


def _slim(s):
    """去掉空白与常见标点后的字符数，用来衡量这行还剩多少真内容。"""
    return len(_SLIM_RE.sub("", s))


def strip_url_tags(s):
    """清掉含网址的 HTML 标签，返回 (新文本, 是否命中, 被删标签在原行里的位置)。

    盗版站常把配图直接塞进正文（<img src="https://…jpg" alt='…'>），整串标签都是垃圾。
    命中时把这一行的标签全部去掉（否则会留下半截 </a>），标签外面的正文文字照样保留。
    第三项给预览标红用：标签是从行中间挖掉的，既不是整行删除也不是行尾裁剪。
    """
    tags = HTML_TAG_RE.findall(s)
    if not tags or not any(URL_RE.search(t) for t in tags):
        return s, False, ()
    spans = tuple((m.start(), m.end()) for m in HTML_TAG_RE.finditer(s))
    return HTML_TAG_RE.sub("", s), True, spans


def _residual(s):
    """去掉网址与 HTML 标签后还剩多少真内容：为 0 说明这行只有网址/标签。"""
    return _slim(HTML_TAG_RE.sub("", URL_BODY_RE.sub("", s)))
