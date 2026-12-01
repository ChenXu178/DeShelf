# -*- coding: utf-8 -*-
"""core.cleaning.pipeline

职责
    清洗编排：按勾选的规则顺序逐行处理，同时产出用于预览标红与汇总报告的溯源信息。
不负责
    不实现单条规则；所有判据都来自 rules/para/dedupe/ads。
依赖
    依赖 cleaning 下全部子模块、core.meta 猜元信息、core.images.links 辨图链。
公开符号
    clean_text
维护提示
    clean_text 是整条流水线的唯一入口，改顺序会让所有导出的行号位移；内部按阶段有段落注释，函数头列了阶段名，增删阶段要同步更新两处。
"""

from .ads import _ad_split, _keep_idx
from .dedupe import dedupe_chap_numbers, dedupe_chapter_titles, dedupe_script_dup
from .para import (
    _residual, _slim, fix_line_heads, strip_url_tags,
    to_halfwidth, unwrap_paragraphs,
)
from .rules import AD_TINY, MOJI_RE, NAV_RE, SITE_RE, UNWRAP_MAX
from ..images.links import find_image_links
from ..images.net import IMG_TIMEOUT
from ..store import compile_custom
from ..titles import is_chapter_title_line


def clean_text(text, enabled, stats=None, custom=None, img_cache=None, want_del=False,
               want_trace=False, protect_lines=None, want_src=False,
               skip_lines=None):
    """按启用的规则清洗文本，返回 (新文本, 删除行数)。

    stats 若传入 dict，会写入 trimmed（只裁了行尾广告、正文得以保留的行数）、
    img（被当作插图保留的行数）、blank（删掉的空行数，含掐掉的首尾空行）、
    dupchap（删掉的重复标题行数）、dupnum（标题里收掉的重复序号处数）。
    custom 是自定义规则列表（见 compile_custom），在内置规则之后执行。
    img_cache 传入 dict 可复用「插图链接校验」的判定（见 verify_cache）：
    命中时不再联网 —— 「下载插图链接」同时开着时，导出流程就是这样把
    校验与下载合并成一趟请求的。
    want_del=True 时额外在 stats 里写入预览标红所需的三项（与 Web 版一致）：
    del（被整行删掉的原行集合）、cut（原行 → 行尾网址开始的位置）、
    mark（原行 → 行内被挖掉的若干区间）。
    want_trace=True 时额外在 stats 里写入 trace：按出现顺序记录的清理明细
    [{"kind", "line", "text", "rule", "label"}]。line 是这条内容在**原文**里的
    行号（从 1 开始；开了「合并句中断行」时按合并后的行算），kind 见
    TRACE_KINDS，text 是被清理掉的那段文字，rule 是命中的内置规则 id
    （url / site / nav / moji / jsdup / dupchap / custom），label 只给自定义规则用
    （规则名或正则）。纯空格与空行不留记录。它只服务于「清洗内容汇总」的
    误删排查，平时不生成。
    want_src=True 时在 stats 里写入 src：清洗后第 i 行来自**原始文件**第
    src[i] 行（1 基；开了「合并句中断行」也仍然指原始文件行）。trace 里
    每条同时多一个 orig（原始文件行号）。「已清洗内容」跳正文预览、以及
    章节起点换算成原文行，都靠这份映射；只在这个入口生成，导出汇总不付
    这份内存。
    protect_lines 是「用户手动创建的章节标题行」的原文文本（已 strip）：这些
    行任何规则都不许删、也不参与断行合并 —— 章节锚点一旦被洗掉，那一章就
    再也定位不回来了。
    skip_lines 是用户在「已清洗内容」里手动排除的原文行号（1 基，可含字符串）：
    这些行原样保留、任何规则都不碰（含简繁去重、重复标题、首尾空行），也不
    参与标点回贴与断行合并。记录随书籍存进 .deshelf_index.json 的 clean_skip，
    每次清洗都重新读，保证重复清洗的结果稳定一致。
    """
    on = set(enabled or [])
    cust = compile_custom(custom)
    shield = {x.strip() for x in (protect_lines or ()) if (x or "").strip()}
    # 手动排除的原文行号：索引里可能是字符串/负数/重复项，统一收成 1 基整数集合
    skip = set()
    for x in (skip_lines or ()):
        try:
            n = int(x)
        except (TypeError, ValueError):
            continue
        if n > 0:
            skip.add(n)
    # 预览标红用：只有预览会传 want_del，批量清洗不记录，省内存也省时间
    del_lines = set() if want_del else None
    cut_map = {} if want_del else None
    mark_map = {} if want_del else None
    removed = 0
    trimmed = 0
    glued = 0
    merged = 0
    wrap_skip = 0
    blank_n = 0        # 删掉的空行数：不逐条进明细，只在汇总里单独计数
    trace = [] if want_trace else None
    # 段落修复会把多行并成一行，之后 trace 里的 line 是「合并后的行号」。
    # origin 记的是合并后第 i 行来自原始文件第几行（0 基），want_src 时
    # 用它把行号还原到原文；没有段落修复时留空，行号本来就一一对应。
    origin = []

    def _note(kind, txt, line, rule="", label=""):
        """记一条清理明细。line 是合并后的原文行号；rule 是命中的内置规则 id，
        自定义规则记 kind=custom + label（规则名或正则），汇总据此写明
        「为什么被清理」。want_src 时额外带 orig：原始文件里的行号。"""
        if trace is None:
            return
        t = (txt or "").strip()
        if t:
            rec = {"kind": kind, "text": t, "line": line,
                   "rule": rule, "label": label}
            if want_src:
                try:
                    # 没有段落修复时合并前后行号一一相同，orig 直接等于 line
                    rec["orig"] = ((origin[int(line) - 1] + 1) if origin
                                   else int(line))
                except (TypeError, ValueError, IndexError):
                    pass
            trace.append(rec)

    # 段落修复放在所有逐行规则之前：后面那些规则（网址、导航、空行）看到合并
    # 后的行才判得准，否则“本节未完”这类被切碎的广告行会漏。
    if "punct" in on or "unwrap" in on:
        lines = text.splitlines()
        origin = list(range(len(lines)))

        def _keep_now():
            """不许动的行下标：手工章节标题（按文本）+ 手动排除的行（按原文行号）。"""
            got = _keep_idx(lines, shield)
            if skip:
                got = set(got or ())
                got |= {i for i, o in enumerate(origin) if (o + 1) in skip}
            return got or None

        if "punct" in on:
            out_origin = []
            lines, glued = fix_line_heads(
                lines, _keep_now(), origins=origin,
                origin_out=out_origin)
            origin = out_origin
        if "unwrap" in on:
            out_origin = []
            lines, merged, wrap_skip = unwrap_paragraphs(
                lines, UNWRAP_MAX, _keep_now(), origins=origin,
                origin_out=out_origin)
            origin = out_origin
        text = "\n".join(lines)
    prev_blank = False
    use_url = "url" in on
    use_site = "site" in on
    # 插图两条规则挂在「含网址的行」下面：网址规则没开时它们无从谈起，直接不生效。
    # imgcheck 还必须同时开着 imgkeep —— 校验只是把“按后缀认”换成“按响应头认”。
    use_img = "imgkeep" in on and (use_url or use_site)
    use_imgchk = use_img and "imgcheck" in on
    img_cache = {} if img_cache is None else img_cache   # 同一条链接只判一次
    img_kept = 0                    # 被当作插图保留的行数
    # out_src 与 out 一一对应：记每行来自原文的第几行（简繁去重要靠它回找行号）
    raw_lines = text.splitlines()
    out, out_src = [], []

    def _orig_no(i):
        """合并后第 i 行（1 基）对应的原始文件行号。"""
        try:
            return origin[i - 1] + 1 if origin else i
        except (IndexError, TypeError):
            return i

    for i_raw, raw in enumerate(raw_lines, 1):
        if skip and _orig_no(i_raw) in skip:
            # 用户在「已清洗内容」里手动排除的行：原样保留，任何规则都不碰
            out.append(raw)
            out_src.append(i_raw)
            prev_blank = False
            continue
        if shield and raw.strip() in shield:
            # 用户手动创建的章节标题行：原样保留，任何规则都不碰它。
            # 那一章的起止全靠这一行定位（见 split_chapters_located 的 manual）。
            out.append(raw)
            out_src.append(i_raw)
            prev_blank = False
            continue
        s = raw
        lead = 0
        if "trim" in on:
            lead = len(raw) - len(raw.lstrip())   # 行首抹掉的空白：行内位置要加回它
            s = s.strip()
        if "half" in on:
            s = to_halfwidth(s)                   # 全角转半角一对一，长度不变
        cut = 0
        drop = False
        protect = False
        rule = ""              # 命中哪条内置规则（汇总里的「清理原因」）
        label = ""             # 自定义规则的说明（规则名或正则）
        if use_img:
            links = find_image_links(s, use_imgchk, IMG_TIMEOUT, img_cache)
            if links:
                if use_site and SITE_RE.search(s) and _residual(s) < AD_TINY:
                    # 图链落在站点宣传行里（除链接外没几个字）：跟着整行当广告删掉
                    drop = True
                    rule = "site"
                else:
                    # 这一行是插图：原样保留，不再让网址/广告规则去裁它
                    protect = True
                    img_kept += 1
        if drop:
            removed += 1
            if want_del:
                del_lines.add(raw)
            _note("drop", s, i_raw, rule)
            continue
        if use_url and not protect:
            # 含网址的 HTML 标签整块清掉，标签外的文字保留
            s_before = s
            s, tag_hit, tag_spans = strip_url_tags(s)
            if tag_hit:
                if not s.strip(" \u3000"):
                    removed += 1
                    if want_del:
                        del_lines.add(raw)
                    _note("drop", s_before, i_raw, "url")
                    continue
                if tag_spans:
                    # 标签是从行中间挖掉的：正文还在，只记被挖掉的那几段
                    _note("tag", "".join(s_before[a:z] for a, z in tag_spans),
                          i_raw, "url")
                if want_del and tag_spans:
                    # 记下被挖掉的那几段，预览要标红
                    cur = mark_map.setdefault(raw, [])
                    for a, z in tag_spans:
                        cur.append((a + lead, z + lead))
                if "trim" in on:
                    s = s.strip()
        if (use_url or use_site) and not protect:
            why = {}
            act, pos = _ad_split(s, use_url, use_site, why)
            rule = why.get("rule", rule)
            if act == "drop":
                drop = True
            elif act == "cut":
                cut = pos
        if not drop and not cut:
            if "nav" in on and NAV_RE.search(s):
                drop = True
                rule = "nav"
            elif "moji" in on and MOJI_RE.search(s):
                # 只把命中的乱码片段原地抹掉：行内其余正文与标点留在原行，
                # 抹完只剩空白（整行都是乱码）才退化成整行删除。
                moji_spans = [(m.start(), m.end()) for m in MOJI_RE.finditer(s)]
                s_clean = MOJI_RE.sub("", s)
                if not s_clean.strip(" \u3000"):
                    drop = True
                    rule = "moji"
                else:
                    if want_del:
                        # 记下被抹掉的区间，预览里只把这几段标红
                        cur = mark_map.setdefault(raw, [])
                        for a, z in moji_spans:
                            cur.append((a + lead, z + lead))
                    _note("moji", "".join(s[a:z] for a, z in moji_spans),
                          i_raw, "moji")
                    s = s_clean
        if drop:
            removed += 1
            if want_del:
                del_lines.add(raw)
            _note("drop", s, i_raw, rule, label)
            continue
        if cut:
            # 裁掉的是行尾那截广告：留下的是 s[:cut]，被清洗掉的就是余下部分
            s_head, s_tail = s[:cut], s[cut:]
            s = s_head.rstrip(" \u3000，,、；;：:")
            if not _slim(s):
                removed += 1
                if want_del:
                    del_lines.add(raw)
                _note("drop", s_head + s_tail, i_raw, rule, label)
                continue
            trimmed += 1
            _note("cut", s_tail, i_raw, rule, label)
            if want_del:
                cut_map[raw] = cut + lead
        # 自定义规则：drop 整行丢弃，cut 只挖掉命中的片段（挖空了交给空行规则处理）
        if cust:
            hit_rm = ""
            for rx, act, note in cust:
                m = rx.search(s)
                if not m:
                    continue
                if act == "cut":
                    hit_rm = m.group(0)
                    s = s[:m.start()] + s[m.end():]
                    label = note
                    rule = "custom"
                else:
                    drop = True
                    rule = "custom"
                    label = note
                break
            if drop:
                removed += 1
                if want_del:
                    del_lines.add(raw)
                _note("drop", s, i_raw, rule, label)
                continue
            if hit_rm:
                _note("custom", hit_rm, i_raw, rule, label)
        if "blank" in on and not s:
            removed += 1
            blank_n += 1
            if want_del:
                del_lines.add(raw)
            continue
        if "blank2" in on and not s:
            if prev_blank:
                removed += 1
                blank_n += 1
                if want_del:
                    del_lines.add(raw)
                continue
            prev_blank = True
            out.append("")
            out_src.append(i_raw)
            continue
        prev_blank = False
        if "indent" in on and s:
            s = "　　" + s
        out.append(s)
        out_src.append(i_raw)

    def _skip_at(k):
        """out 里第 k 行是不是用户手动排除的那一行（按原文行号认）。"""
        return bool(skip) and 0 <= k < len(out_src) and _orig_no(out_src[k]) in skip

    # 重复章节标题：先收掉标题里连写的章号，再删掉连排的重复标题行。
    # 放在简繁去重之前：先把自己造出来的重复清干净，后面的规则看到的行集合最纯；
    # 又放在逐行规则之后：标题行此时已被 trim / indent 处理过，比较不受空白干扰。
    dupchap_n = dupnum_n = 0
    if "dupchap" in on and out:
        for k, s in enumerate(out):
            if (not s or s.strip() in shield or _skip_at(k)
                    or not is_chapter_title_line(s)):
                continue
            fixed, gone_nos = dedupe_chap_numbers(s)
            if not gone_nos:
                continue
            dupnum_n += len(gone_nos)
            if trace is not None:
                for g in gone_nos:
                    _note("dupnum", g, out_src[k], "dupchap")
            out[k] = fixed
        kept, gone = dedupe_chapter_titles(out, shield)
        if gone and skip:
            # 手动排除的行哪怕跟上一行标题一模一样也不许删
            safe = {k for k in gone if _skip_at(k)}
            if safe:
                gone -= safe
                kept = [s for k, s in enumerate(out) if k not in gone]
        if gone:
            dupchap_n = len(gone)
            removed += dupchap_n
            if want_del:
                # 预览按原文行标红：out_src 是原文行号（1 基）
                for k in gone:
                    r = out_src[k] - 1
                    if 0 <= r < len(raw_lines):
                        del_lines.add(raw_lines[r])
            if trace is not None:
                for k in sorted(gone):
                    _note("dupchap", out[k], out_src[k], "dupchap")
            out = kept
            out_src = [src for k, src in enumerate(out_src) if k not in gone]
    # 简繁重复行：放在缩进之后、掐首尾空行之前，与 Web 版顺序一致
    jsdup_n = 0
    js_gone = set()          # 简繁去重删掉的行在 out 里的下标
    if "jsdup" in on and out:
        kept, dels = dedupe_script_dup(out, js_gone)
        if shield:
            # 受保护的标题行也不许被简繁去重吃掉：它一没，那一章就只剩行号了
            safe = {k for k, s in enumerate(out) if s.strip() in shield}
            if safe & js_gone:
                js_gone -= safe
                kept = [s for k, s in enumerate(out) if k not in js_gone]
                dels = [out[k] for k in sorted(js_gone)]
        if dels:
            jsdup_n = len(dels)
            removed += jsdup_n
            if want_del:
                del_lines.update(dels)
            if trace is not None:
                for j in sorted(js_gone):
                    _note("jsdup", out[j], out_src[j], "jsdup")
            out = kept
            out_src = [src for k, src in enumerate(out_src) if k not in js_gone]
    # 去掉首尾空行：用指针扫描避免 pop(0) 在大文本上的 O(n²)
    start = 0
    while start < len(out) and not out[start]:
        start += 1
    end = len(out)
    while end > start and not out[end - 1]:
        end -= 1
    if start or end != len(out):
        blank_n += start + (len(out) - end)   # 掐掉的首尾空行也算删掉的空行
        out = out[start:end]
        out_src = out_src[start:end]
    if trace is not None:
        # 明细里的 line 直接就是原文行号，只需按行号排一下（简繁去重的条目是
        # 循环结束后补记的，位置要回到文件顺序上）
        trace.sort(key=lambda r: r["line"])
    if stats is not None:
        stats["removed"] = removed
        stats["trimmed"] = trimmed
        stats["dupchap"] = dupchap_n
        stats["dupnum"] = dupnum_n
        stats["jsdup"] = jsdup_n
        stats["merged"] = merged
        stats["glued"] = glued
        stats["wrap_skip"] = wrap_skip
        stats["img"] = img_kept
        stats["blank"] = blank_n
        if want_del:
            stats["del"] = del_lines
            stats["cut"] = cut_map
            stats["mark"] = mark_map
        if trace is not None:
            stats["trace"] = trace
            stats["trace_n"] = len(trace)
        if want_src:
            # 清洗后第 i 行 ← 原始文件第 src[i] 行（1 基）。out_src 记的是
            # 「合并后」的行号，再用 origin 还原到真正的原文行：正文预览显示
            # 原文、章节起点和已清洗内容跳转都按这一份映射走。
            stats["src"] = [
                origin[x - 1] + 1 if origin and 0 < x <= len(origin) else x
                for x in out_src
            ]
    return "\n".join(out) + ("\n" if out else ""), removed
