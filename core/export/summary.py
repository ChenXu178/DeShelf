# -*- coding: utf-8 -*-
"""core.export.summary

职责
    清洗内容汇总：按书统计被删内容、命中规则与原文行号，生成给人核对的报告文本。
不负责
    不执行清洗、不改索引。
依赖
    只依赖规则清单（规则名的中英显示）与标准库；排版工具 _pad_label 在本模块内。
公开符号
    SUMMARY_NAME、TRACE_KINDS、trace_reason、summary_text、write_clean_summary
维护提示
    报告格式是对外契约（用户按它逐条核对误删），列宽常量 _SUM_W_* 改动会改变整份文件。
"""

import time
from ..base import APP_CN, APP_EN
from ..cleaning.rules import RULES


SUMMARY_NAME = "清洗内容汇总.txt"


TRACE_KINDS = ("drop", "cut", "tag", "moji", "custom", "jsdup", "dupchap", "dupnum")


_TRACE_LABEL = {
    "zh": {"drop": "整行删除", "cut": "行尾裁剪", "tag": "HTML 标签",
           "moji": "乱码清除", "custom": "自定义规则", "jsdup": "简繁重复",
           "dupchap": "重复标题", "dupnum": "重复序号"},
    "en": {"drop": "line removed", "cut": "tail trimmed", "tag": "HTML tag",
           "moji": "corrupted chars removed", "custom": "custom rule",
           "jsdup": "script duplicate", "dupchap": "repeated title",
           "dupnum": "repeated number"},
}


_SUM_LABEL = {
    "zh": {
        "head": APP_CN + " " + APP_EN + " · 清洗内容汇总",
        "when": "生成时间：%s",
        "rules": "清洗规则：%s",
        "custom_rules": "自定义规则：%s",
        "none": "（未启用任何规则）",
        "doc": ("说明：本文件按书籍分类汇总「开始处理」时被清洗掉的内容，用于回查误删。\n"
                "　　　原文行号 = 该内容在原文件里的行号（从 1 开始；开了「合并句中断行」"
                "按合并后的行算）；\n"
                "　　　清理原因 = 命中的那条规则（自定义规则给出规则名或正则）；\n"
                "　　　空格与空行不逐条列出，只统计删除数量；\n"
                "　　　插图 = 本次下载到「输出目录/插图/书名」的文件名，右侧是它来自哪条链接。"),
        "total": "共 %d 本书 · 清理 %d 条 · 删除空行 %d 行",
        "book": "[%d/%d] 《%s》%s",
        "author": " · %s",
        "file": "源文件：%s",
        "lines": "%d 行 → 清洗后 %d 行 · 清理 %d 条 · 删除空行 %d 行",
        "lines_na": "清理 %d 条 · 删除空行 %d 行",
        "col": ("原文行号", "清理原因", "类型", "被清理的内容"),
        "stat": "原因统计：%s",
        "stat_item": "%s %d 条",
        "stat_blank": "空行 %d 行",
        "custom": "自定义规则「%s」",
        "unknown": "（未标注原因）",
        "empty": "（无清理记录）",
        "skip": "（未记录明细：%s）",
        "imgs": "插图：%d 张（文件名 ← 原始链接）",
        "img_item": "  %s  ←  %s",
    },
    "en": {
        "head": APP_CN + " " + APP_EN + " · Cleanup Summary",
        "when": "Generated: %s",
        "rules": "Rules: %s",
        "custom_rules": "Custom rules: %s",
        "none": "(no rule enabled)",
        "doc": ("Note: this file groups everything removed by \u201cStart\u201d, by book, so you can "
                "check whether real text was deleted by mistake.\n"
                "      Src line = line number in the ORIGINAL text (1-based; with "
                "\u201cjoin wrapped lines\u201d on, lines are counted after joining);\n"
                "      Reason = the rule that removed it (custom rules show their name "
                "or pattern);\n"
                "      blank lines and whitespace are not listed one by one, only counted;\n"
                "      Illustrations = files saved under \u201coutput/\u56fe\u63d2/\u4e66\u540d\u201d, "
                "each followed by the link it came from."),
        "total": "%d book(s) · %d record(s) · %d blank line(s) removed",
        "book": "[%d/%d] %s%s",
        "author": " by %s",
        "file": "File: %s",
        "lines": "%d lines \u2192 %d after cleaning · %d record(s) · %d blank line(s) removed",
        "lines_na": "%d record(s) · %d blank line(s) removed",
        "col": ("Src line", "Reason", "Kind", "Removed content"),
        "stat": "By reason: %s",
        "stat_item": "%s \u00d7%d",
        "stat_blank": "blank lines \u00d7%d",
        "custom": "custom rule \u201c%s\u201d",
        "unknown": "(reason not recorded)",
        "empty": "(nothing removed)",
        "skip": "(detail not recorded: %s)",
        "imgs": "Illustrations: %d (file \u2190 source link)",
        "img_item": "  %s  \u2190  %s",
    },
}


_SUM_SEP = "=" * 78


_SUM_SUB = "-" * 78


_SUM_W_LINE = 8


_SUM_W_REASON = 22


_SUM_W_KIND = 10


def _pad_label(s, width=12, min_sep=1):
    """按显示宽度补空格（中文算两格），让汇总里的各列对得齐。

    min_sep 是内容超出列宽时至少留的空格数；表头行自己带了列间隔，传 0。
    """
    s = s or ""
    w = sum(2 if ord(c) > 0x2E80 else 1 for c in s)
    return s + " " * max(min_sep, width - w)


def _sum_row(line, reason, kind, text):
    return "%*d  %s%s%s" % (_SUM_W_LINE, line, _pad_label(reason, _SUM_W_REASON),
                            _pad_label(kind, _SUM_W_KIND), text)


def _reason_text(e, name_of, kinds, L):
    """一条明细的「清理原因」：自定义规则用规则名/正则，内置规则用规则名。

    老数据没有 rule 字段时退回按类型说明，保证每条都有原因可看。
    """
    label = (e.get("label") or "").strip()
    if label:
        return L["custom"] % label
    rid = e.get("rule") or ""
    if rid == "custom":
        return kinds.get("custom", "")
    if rid and name_of.get(rid):
        return name_of[rid]
    return kinds.get(e.get("kind"), "") or L["unknown"]


def trace_reason(e, lang="zh"):
    """一条清理明细在汇总里显示的「清理原因」。

    界面上的「已清洗内容」列表与导出的 清洗内容汇总.txt 共用这一个出口，
    自定义规则照旧显示规则名/正则，内置规则显示规则名，两边不会各叫各的。
    """
    L = _SUM_LABEL.get(lang) or _SUM_LABEL["zh"]
    kinds = _TRACE_LABEL.get(lang) or _TRACE_LABEL["zh"]
    by_id = {r["id"]: (r["name_en"] if lang == "en" else r["name"]) for r in RULES}
    return _reason_text(e, by_id, kinds, L)


def _sum_stats(entries, name_of, kinds, L, blank=0):
    """按清理原因汇总条数：返回「站点宣传行 3 条 · 含网址的行 1 条 · 空行 2 行」。"""
    counts = {}
    for e in entries:
        k = _reason_text(e, name_of, kinds, L)
        counts[k] = counts.get(k, 0) + 1
    items = [L["stat_item"] % (k, n)
             for k, n in sorted(counts.items(), key=lambda kv: -kv[1])]
    if blank:
        items.append(L["stat_blank"] % blank)
    return " · ".join(items)


def summary_text(books, rules=None, lang="zh", when=None, custom=None):
    """把按书籍分类的清理记录拼成汇总文本（见 write_clean_summary）。

    books: [{"title", "author", "file", "lines_before", "lines_after", "blank",
             "entries": [{"kind", "line", "text", "rule", "label"}], "note"}]；
    entries 可直接用 clean_text(stats) 里的 stats["trace"]（rule/label 就是
    命中的规则），blank 用 stats["blank"]（删掉的空行数，只统计数量）。
    rules 是启用的内置规则 id；custom 是自定义规则列表，只用于在抬头列出
    「规则名(正则)」，方便把每条明细的原因对回具体规则。
    """
    L = _SUM_LABEL.get(lang) or _SUM_LABEL["zh"]
    kinds = _TRACE_LABEL.get(lang) or _TRACE_LABEL["zh"]
    by_id = {r["id"]: (r["name_en"] if lang == "en" else r["name"]) for r in RULES}
    # 抬头把规则标识一并列出：明细里的原因名能对回这里的 id
    names = ["%s (%s)" % (by_id.get(i, i), i) for i in (rules or [])]
    custs = ["%s (%s)" % ((r.get("name") or "").strip() or r.get("pattern", ""),
                          r.get("pattern", ""))
             for r in (custom or [])
             if isinstance(r, dict) and r.get("enabled") is not False
             and (r.get("pattern") or "").strip()]
    all_entries = [e for b in books for e in (b.get("entries") or ())]
    total = len(all_entries)
    blank_all = sum(int(b.get("blank") or 0) for b in books)

    out = [L["head"],
           L["when"] % (when or time.strftime("%Y-%m-%d %H:%M:%S")),
           L["rules"] % (", ".join(names) if names else L["none"])]
    if custs:
        out.append(L["custom_rules"] % ", ".join(custs))
    out += ["",
            L["doc"],
            "",
            L["total"] % (len(books), total, blank_all)]
    if total or blank_all:
        out.append(L["stat"] % _sum_stats(all_entries, by_id, kinds, L, blank_all))
    out.append("")
    for i, b in enumerate(books, 1):
        entries = b.get("entries") or []
        title = b.get("title") or ""
        author = b.get("author") or ""
        blank = int(b.get("blank") or 0)
        out.append(_SUM_SEP)
        out.append(L["book"] % (i, len(books), title, (L["author"] % author) if author else ""))
        if b.get("file"):
            out.append(L["file"] % b["file"])
        lb, la = b.get("lines_before"), b.get("lines_after")
        if lb is None or la is None:
            out.append(L["lines_na"] % (len(entries), blank))
        else:
            out.append(L["lines"] % (lb, la, len(entries), blank))
        stat = _sum_stats(entries, by_id, kinds, L, blank)
        if stat:
            out.append(L["stat"] % stat)
        out.append(_SUM_SUB)
        if b.get("note"):
            out.append(L["skip"] % b["note"])
        if not entries:
            out.append(L["empty"])
        else:
            out.append("  " + _pad_label(L["col"][0], _SUM_W_LINE, 0) + "  "
                       + _pad_label(L["col"][1], _SUM_W_REASON)
                       + _pad_label(L["col"][2], _SUM_W_KIND) + L["col"][3])
            for e in entries:
                txt = (e.get("text") or "").replace("\r", " ").replace("\n", " ").replace("\t", " ")
                out.append(_sum_row(int(e.get("line") or 1),
                                    _reason_text(e, by_id, kinds, L),
                                    kinds.get(e.get("kind"), e.get("kind") or ""),
                                    txt))
        # 已下载的插图：文件名 ← 原始链接（images 由导出流程按正文顺序回填）
        imgs = b.get("images") or ()
        if imgs:
            out.append("")
            out.append(L["imgs"] % len(imgs))
            for item in imgs:
                name, url = (item[0], item[1]) if len(item) > 1 else (item[0], "")
                out.append(L["img_item"] % (name, url))
        out.append("")
    return "\n".join(out) + "\n"


def write_clean_summary(path, books, rules=None, lang="zh", custom=None):
    """写「清洗内容汇总.txt」，返回 (路径, 条目数)。

    按书籍分类、逐条记清洗后的行号、清理原因（命中的规则）与被清理的文字，
    并按原因统计条数，只用于分析误删；条目为空的书也会留一段说明。
    """
    data = summary_text(books, rules, lang, custom=custom)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(data)
    return path, sum(len(b.get("entries") or ()) for b in books)
