# -*- coding: utf-8 -*-
"""core.cleaning.ads

职责
    广告与站点推广行的判定：整行推广语、粘在段尾的网址尾巴、保留索引计算。
不负责
    不重写正文结构（那是 core.cleaning.para 的事）。
依赖
    依赖 core.cleaning.para._slim/_residual 做瘦身比较。
公开符号
    （本模块只导出私有名）
维护提示
    阈值组合（AD_*）改动要跑 _test_core.py 的清洗用例，那里锁定了大量真实样本。
"""

from .para import _residual, _slim
from .rules import (
    AD_AFTER, AD_HEAD_RE, AD_MIN_BODY, AD_SHORT,
    AD_TAIL_MAX, AD_TINY, HTML_TAG_RE, SITE_RE,
    URL_BODY_RE, URL_RE, _HEAD_LINE, _PROMO_WORDS,
)


def _promo_only_line(s):
    """整行除了推广套话和网址，几乎不剩正文。

    `欢迎关注笔趣阁，畅享百万书库https://…` 这种行里网址能有两百个字符，
    按字数判断会被当成“长正文”；这里先把网址、HTML 标签、推广套话都剥掉，
    再看还剩几个字 —— 剩不下东西就是广告行。
    """
    txt = HTML_TAG_RE.sub("", URL_BODY_RE.sub("", s or "")).strip()
    if not txt or _slim(txt) > AD_SHORT:
        return False
    if not (_PROMO_WORDS.search(txt) or SITE_RE.search(txt)):
        return False
    rest = _PROMO_WORDS.sub("", SITE_RE.sub("", txt))
    # 门槛压得很低（≤3 字）：像「他打开了网址https://…」这种真句子要留下，
    # 只有剥完推广词几乎不剩字（“欢迎关注笔趣阁，畅享百万书库”）才整行删。
    return _slim(rest) <= 3


def _ad_split(s, use_url, use_site, why=None):
    """判定一行里的广告，返回 (动作, 位置)。

    动作：
      keep — 不当作广告（正文恰好撞到关键词，或网址夹在句子中间）
      cut  — 只从位置处裁掉行尾那一截，前面的正文保留
      drop — 整行都是广告，丢弃

    很多盗版站把网址直接粘在段落末尾（“……偷走的？”WwW.xxx.com），
    旧逻辑按整行删除，会把整本书的正文一起删光，所以这里要分情况。

    why 传入 dict 时会写入 {"rule": "url" | "site"}：这一行到底是命中
    「含网址的行」还是「站点宣传行」被处理掉的，汇总要用它标清理原因。
    """
    mu = URL_RE.search(s) if use_url else None
    ms = SITE_RE.search(s) if use_site else None
    if not mu and not ms:
        return "keep", 0
    site_first = bool(ms) and (not mu or ms.start() <= mu.start())
    if why is not None:
        why["rule"] = "site" if site_first else "url"
    if site_first:
        start, end = ms.start(), ms.end()
    else:
        start = mu.start()
        mf = URL_BODY_RE.match(s, start)   # 吃下整条网址，别只算协议头
        end = mf.end() if mf else mu.end()
    head = s[:start]
    body = _slim(head)          # 这段广告前面还剩多少真内容
    total = _slim(s)            # 整行有多少真内容
    tail = s[end:]              # 整条网址后面剩下的部分
    tail_slim = _slim(tail)
    # 推广套话 + 网址、剥掉网址后没剩正文：整行就是广告。
    # 必须挡在下面「正文 + 贴行尾网址 → 只裁网址」之前，否则会留下一句推广语。
    if _promo_only_line(s):
        return "drop", 0
    if site_first:
        # 命中的是推广语：短行整行删；长行只在推广语贴着行尾时裁掉
        if total < AD_SHORT:
            return "drop", 0
        if body >= AD_MIN_BODY and len(s) - start <= AD_TAIL_MAX:
            return "cut", start
        return "keep", 0
    # 命中的是网址
    if _residual(s) == 0:
        return "drop", 0            # 整行只有网址（长图链常见）
    if AD_HEAD_RE.search(head) and total < AD_SHORT:
        return "drop", 0            # 网址前面是推广语、整行很短 → 广告行
    if tail_slim == 0 and _residual(s) < AD_MIN_BODY and not _HEAD_LINE.search(s):
        return "drop", 0            # “图片：https://…”：除网址外只剩几个字的标签，整行是广告
    if body >= AD_MIN_BODY and tail_slim == 0:
        return "cut", start         # 网址贴着行尾（多长都算），前面的正文保留
    if body < AD_MIN_BODY:
        if body == 0 and (total < AD_TINY or AD_HEAD_RE.search(head + tail)):
            return "drop", 0        # 网址打头、整行就是广告（前后都是推广语）
        # 网址前面只有几个字（“欢迎访问”），后面又接着推广语、且不长
        # → 整行仍是广告。只靠“前面有没有正文”判会漏掉这一类。
        if AD_HEAD_RE.search(tail) and tail_slim <= AD_TAIL_MAX:
            return "drop", 0
        return "keep", 0            # 其余是正文里夹着网址，宁可不动
    # 正文 + 贴行尾的广告尾巴（后面没有接着正文）→ 只裁尾巴
    if tail_slim <= AD_AFTER and len(s) - start <= AD_TAIL_MAX:
        return "cut", start
    # 网址夹在长句中间 → 不动
    return "keep", 0


def _keep_idx(lines, keep):
    """受保护行（内容原样匹配）在当前行列表里的下标集合。"""
    if not keep:
        return None
    got = {i for i, ln in enumerate(lines) if ln.strip() in keep}
    return got or None
