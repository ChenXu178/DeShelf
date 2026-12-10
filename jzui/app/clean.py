# -*- coding: utf-8 -*-
"""jzui.app.clean

职责
    清洗页：规则勾选联动、清洗前后预览与标红、排除行、已清洗内容窗、自定义规则、插图校验进度。
不负责
    不实现单条清洗规则（core.cleaning.* 负责），也不做分章。
依赖
    依赖 core.cleaning.pipeline 的协程版、core.store 的规则包、AppBase 的通用弹窗与日志。
公开接口
    CleanMixin（39 个方法，全部经 self 调用；本文件不导出模块级函数）
共享状态
    字段一律在 AppBase.__init__ 里建立；本 mixin 只读取/更新，不自建同名属性。
维护提示
    预览与真实清洗必须走同一个 clean_text 入口，只靠 enabled 与 img_cache 区分；任何在界面里另写一遍判据的做法都会让「预览看到的」与「导出得到的」不一致。
"""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import core
import jzasync
import os
from ..cover_picker import _chap_protect
from ..i18n import EN
from ..palette import (
    BG, DISABLED_FG, FIELD, FONT_S, GREEN, INK, MONO, MUTED, MUTED_2, MUTED_3,
    menu_kwargs,
)
from ..uiutil import _center_win, _wrap_label, px

class CleanMixin:
    """清洗页：规则联动、预览、排除行与已清洗内容。

    本类只做方法聚合，实例状态全部来自 AppBase。
    """

    _IMG_SUB_RULES = ("imgkeep", "imgcheck")

    _CLEAN_SNAP_KEYS = ("_clean", "_clean_src", "_clean_trace", "_clean_blank",
                        "_clean_before")

    def _book_label(self, b):
        return b.get("title") or os.path.splitext(b.get("name") or "")[0]

    def _clean_book_by_name(self, name):
        for b in self.selected_books():
            if self._book_label(b) == name:
                return b
        return None

    def _fill_clean_pick(self):
        """同步批量清洗页的「预览书籍」下拉：只列①书库勾选的书。"""
        cb = getattr(self, "cb_clean", None)
        if cb is None:
            return
        pool = self.selected_books()
        names = [self._book_label(b) for b in pool]
        try:
            cb["values"] = names
            cb.configure(state="readonly" if names else "disabled")
        except tk.TclError:
            return
        cur = self.clean_pick_text.get()
        if cur not in names:
            cur = names[0] if names else ""
        self.clean_pick_text.set(cur)
        if not names:
            self._clean_refresh_pending = False
            self._show_clean_empty()
            return
        # 下拉框已经有书了，底部统计行不能还挂着「无已选书籍」：
        # 空状态是早先没勾书时写进去的，勾上/切回本页都得跟着改掉。
        if getattr(self, "_clean_view_path", None) is None and hasattr(self, "cmp_var"):
            old = self.cmp_var.get()
            if old in ("", self.S["clean_pick_empty"]):
                b = self._clean_book_by_name(cur)
                if b is not None:
                    self.cmp_var.set(
                        self.S["clean_pick_ready"].format(self._book_label(b)))
        # 勾选变化导致当前预览的书不在了：旧结果作废，别让左右栏和下拉框对不上
        want = self._clean_book_by_name(cur)
        if self._clean_view_path is not None and (
                want is None or want.get("path") != self._clean_view_path):
            self._clear_clean_preview(self.S["clean_pick_stale"])

    def picked_clean_book(self):
        """批量清洗页的预览目标 = 下拉所选；无有效值时回退勾选首本。"""
        self._fill_clean_pick()
        return (self._clean_book_by_name(self.clean_pick_text.get())
                or self.first_selected())

    def _on_clean_pick(self, _e=None):
        """切换「预览书籍」：已经预览过就按新书重跑，避免看到的还是上一本。"""
        b = self._clean_book_by_name(self.clean_pick_text.get())
        if not b:
            self._clean_refresh_pending = False
            self._show_clean_empty()
            return
        if not self._clean_has_preview:
            # 还没点过「预览效果」：先只是一句提示，选书本身不触发读盘/联网
            self._clear_clean_preview(
                self.S["clean_pick_ready"].format(self._book_label(b)))
            return
        if self.busy:
            # 当前任务（预览/清洗/导出）还没收尾：记下待刷新，on_done 再跑
            self._clean_refresh_pending = True
            self._clear_clean_preview(self.S["clean_pick_stale"])
            return
        self.preview_clean()

    def _clear_clean_preview(self, msg=""):
        """清空左右栏与当前预览标记；msg 非空时同步到底部统计行。"""
        self._clean_view_path = None
        for t in (getattr(self, "txt_before", None),
                  getattr(self, "txt_after", None)):
            if t is None:
                continue
            try:
                t.configure(state="normal")
                t.delete("1.0", "end")
                t.configure(state="disabled")
            except tk.TclError:
                pass
        if msg and hasattr(self, "cmp_var"):
            self.cmp_var.set(msg)

    def _show_clean_empty(self):
        """没有勾选书籍时的空状态：下拉框禁用、左右栏清空、给出下一步提示。"""
        self._clear_clean_preview(self.S["clean_pick_empty"])

    def active_rules(self):
        return [i for i, v in self.rule_vars.items() if v.get()]

    def _rule_visible(self, rid):
        if rid in self._IMG_SUB_RULES:
            return bool(self.rule_vars["url"].get())
        return True

    def refresh_rule_state(self):
        """按「含网址的行」「保留插图链接」的勾选状态，显隐、启停插图两条规则。"""
        frames = getattr(self, "_rule_frames", None)
        if not frames:
            return
        prev = None
        for r in core.RULES:
            row = frames.get(r["id"])
            if not self._alive(row):
                continue
            if not self._rule_visible(r["id"]):
                row.pack_forget()
                continue
            if not row.winfo_manager():
                if prev is None:
                    row.pack(anchor="w", fill="x")
                else:
                    row.pack(anchor="w", fill="x", after=prev)
            prev = row
        cb = self._rule_cb_by_id.get("imgcheck")
        if self._alive(cb):
            on = bool(self.rule_vars["imgkeep"].get())
            cb.state(["!disabled"] if on else ["disabled"])
            lab = self._rule_tip_by_id.get("imgcheck")
            if self._alive(lab):
                lab.configure(foreground=MUTED_2 if on else DISABLED_FG)
        cv = getattr(self, "_rules_canvas", None)
        inner = getattr(self, "_rule_inner", None)
        if self._alive(cv) and self._alive(inner):
            try:
                cv.update_idletasks()
                cv.configure(scrollregion=cv.bbox("all"))
            except Exception:  # 画布还没有内容或被销毁：bbox 为空，滚动区保持原样
                pass
        self.refresh_imgdl_state()

    def refresh_imgdl_state(self):
        """「下载插图链接」跟随清洗页的「保留插图链接」，按开关切换走两条路：

        · 开 → 取消置灰，并**默认替用户勾上**（第一次打开、或从关切到开时）；
          之后用户自己取消勾选，别的规则再刷新也不会硬勾回来。
        · 关 → 置灰不可选，同时清空勾选（不许出现「灰着却勾着」的状态）。

        判定「从关切到开」靠 self._imgkeep_on 记忆上一次的状态：只认状态变化，
        不认当前值，否则每次 refresh_rule_state（含语言重建）都会把用户手动
        取消掉的勾选重新打开。
        注意：切语言时清洗页先建、导出页后建，这一步可能发生在「下载插图链接」
        还没重建出来的时候，旧控件又已销毁 —— 所以必须先确认控件还活着。
        """
        cb = getattr(self, "cb_imgdl", None)
        if not self._alive(cb):
            return
        on = bool(self.rule_vars["imgkeep"].get())
        prev = getattr(self, "_imgkeep_on", None)
        self._imgkeep_on = on
        if on:
            cb.state(["!disabled"])
            if prev is not True:
                self.img_dl_var.set(True)      # 默认勾选
        else:
            cb.state(["disabled"])
            if self.img_dl_var.get():
                self.img_dl_var.set(False)

    def img_download(self):
        """主线程取当前选择：清洗规则没开「保留插图链接」时一律按不下载处理。"""
        return bool(self.img_dl_var.get()) and bool(self.rule_vars["imgkeep"].get())

    def refresh_epub_opts_state(self):
        """版面主题 / 封面只作用于 EPUB：没勾「导出 EPUB」时整组置灰。

        值本身留着（取消勾选再勾回来不用重选），只是不让改。
        """
        on = bool(self.fmt_vars["epub"].get())
        for w in (getattr(self, "lb_theme", None),
                  getattr(self, "btn_theme", None), getattr(self, "btn_cover", None)):
            if self._alive(w):
                w.state(["!disabled"] if on else ["disabled"])

    def set_rules(self, val):
        for r in core.RULES:
            v = self.rule_vars[r["id"]]
            v.set(val if val is not None else r["id"] in core.DEFAULT_ON)

    def set_rule_ids(self, ids):
        """按 id 列表设置内置规则勾选（规则包导入用）。"""
        want = set(ids or [])
        for r in core.RULES:
            self.rule_vars[r["id"]].set(r["id"] in want)

    def _save_custom(self):
        self.cfg["custom_rules"] = list(self.custom_rules)
        core.save_config(self.cfg)

    def import_rules(self):
        S = self.S
        p = filedialog.askopenfilename(
            title=S["b_imp_rules"],
            filetypes=[("卷帙规则包", "*.json"), ("所有文件", "*.*")])
        if not p:
            return
        try:
            ids, cust, name, bad = core.load_rules_pack(p)
        except ValueError as e:
            messagebox.showerror(S["d_error"], str(e))
            return
        self.set_rule_ids(ids)
        self.custom_rules = cust
        self._save_custom()
        msg = S["log_rules_loaded"].format(len(ids), len(cust), name or "-")
        if bad:
            msg += S["log_rules_bad"].format(bad)
        self.log(msg)
        messagebox.showinfo(S["d_info"], msg)

    def export_rules(self):
        S = self.S
        p = filedialog.asksaveasfilename(
            title=S["b_exp_rules"], defaultextension=".json",
            initialfile="卷帙规则包.json",
            filetypes=[("卷帙规则包", "*.json")])
        if not p:
            return
        try:
            core.save_rules_pack(p, self.active_rules(), self.custom_rules)
        except OSError as e:
            messagebox.showerror(S["d_error"], str(e))
            return
        msg = S["log_rules_saved"].format(p)
        self.log(msg)
        messagebox.showinfo(S["d_info"], msg)

    def edit_custom(self):
        """弹窗编辑自定义规则：一行一条，``动作||正则||说明``。"""
        S = self.S
        w = tk.Toplevel(self.root)
        w.title(S["b_edit_rules"])
        w.configure(bg=BG)
        _center_win(w, 760, 520)
        ttk.Label(w, text=S["custom_hint"], foreground=MUTED_3, font=FONT_S,
                  wraplength=px(720), justify="left").pack(anchor="w", padx=px(10),
                                                           pady=(px(8), px(4)))
        t = tk.Text(w, wrap="none", font=MONO, bg=FIELD, fg=INK, relief="solid", bd=1)
        t.pack(fill="both", expand=True, padx=px(10), pady=px(4))
        t.insert("1.0", core.custom_to_text(self.custom_rules))
        bar = ttk.Frame(w)
        bar.pack(fill="x", padx=px(10), pady=px(10))

        def _ok():
            rules, bad = core.text_to_custom(t.get("1.0", "end"))
            self.custom_rules = rules
            self._save_custom()
            msg = S["log_rules_edit"].format(len(rules))
            if bad:
                msg += S["log_rules_bad"].format(bad)
            self.log(msg)
            w.destroy()

        # 与主题/封面等弹窗同一套配色：确定是主操作（实心蓝），取消是次操作（浅蓝描边）
        ttk.Button(bar, text=S["d_ok"], style="Accent.TButton",
                   command=_ok).pack(side="right")
        ttk.Button(bar, text=S["d_cancel"], style="Soft.TButton",
                   command=w.destroy).pack(side="right", padx=px(6))

    def _fill_before(self, text, stats, skip=None):
        """左栏原文：被清洗掉的内容标红（与 Web 版预览同一套标记）。

        整行被删的整行标红；行内只挖掉一段的（HTML 标签、行尾网址）只标那一段，
        其余正文保持原色，所以「划线的是垃圾、没标的是正文」一眼能分清。

        skip 是「排除清洗」的原文行号（1 基）：这些行按**行号**跳过标红。
        del / cut / mark 的键都是行文本，同一句广告在书里出现多次时，未排除的
        那几行会把它塞进删除记录，光比文本会把已经排除的行也标红 —— 用户看到
        就是「排除了还在标红」。行号是唯一准确的判据，这里以它为准。
        """
        t = self.txt_before
        t.configure(state="normal")
        t.delete("1.0", "end")
        dels = stats.get("del") or set()
        cuts = stats.get("cut") or {}
        marks = stats.get("mark") or {}
        skip = set(skip or ())
        for i, line in enumerate(text.splitlines()[:400], 1):
            if i in skip:
                t.insert("end", line + "\n")     # 已排除清洗：原样显示，不标红
                continue
            if line in dels:
                t.insert("end", line + "\n", "del")
                continue
            ranges = list(marks.get(line, ()))
            if line in cuts:
                ranges.append((cuts[line], len(line)))
            if not ranges:
                t.insert("end", line + "\n")
                continue
            ranges.sort()
            pos = 0
            for start, end in ranges:
                a = min(max(start, pos), len(line))
                z = min(max(end, a), len(line))
                if a > pos:
                    t.insert("end", line[pos:a])
                if z > a:
                    t.insert("end", line[a:z], "del")
                pos = z
            t.insert("end", line[pos:] + "\n")
        t.configure(state="disabled")

    def preview_clean(self):
        """预览清洗：读盘、联网校验、清洗全放后台协程，主界面不跟着卡。

        「插图链接校验」要给每条链接发一次请求（单条最长 6 秒），几百条能把
        窗口冻成幻灯片。所以这里只在主线程取参数并置忙，剩下的交给
        preview_clean_worker（协程，联网按 core.IMG_CONCURRENCY 并发）；
        填框回主线程做（队列见 poll / on_done）。
        """
        b = self.picked_clean_book()
        if not b:
            self._show_clean_empty()   # 无勾选书籍：清空左右栏并给空状态提示
            return
        if self.busy:
            return
        self._clean_refresh_pending = False
        self.set_busy(True)
        self.cancel = False
        self.run_bg(self.preview_clean_worker(
            b, self.active_rules(), list(self.custom_rules)), "preview")

    def imgcheck_progress(self):
        """插图校验进度：每判完一条链接往日志塞一行（序号、结论、类型、网址）。

        回调在后台事件循环里执行，只往队列放事件，不碰任何 tk 控件。
        """
        S = self.S

        def report(done, total, url, ok, ctype):
            if ok:
                self.q.put(("log", S["log_imgchk_ok"].format(
                    done, total, ctype or "image", url)))
            else:
                self.q.put(("log", S["log_imgchk_bad"].format(
                    done, total, ctype or "—", url)))

        return report

    async def preview_clean_worker(self, b, rules, custom):
        """后台预览：先并发核验插图链接（结果实时进日志），再按规则清洗。

        核验结果当 img_cache 传给 clean_text：清洗环节命中缓存，不会把同一批
        链接再请求一遍（与导出时 verify_cache / prefetch 那套同一个键）。
        clean_text 是纯 CPU，整段丢线程池，事件循环照样能处理插图请求。
        """
        S = self.S
        got = None
        try:
            text = await core.load_text_async(b["path"])
            img_cache = None
            if "imgcheck" in rules:
                self.q.put(("log", S["log_imgchk_start"]))
                state = {}
                img_cache = await core.verify_image_links_async(
                    text, progress=self.imgcheck_progress(),
                    stop=lambda: self.cancel, state=state)
                ok_n = sum(1 for v in img_cache.values() if v)
                self.q.put(("log", S["log_imgchk_done"].format(
                    len(img_cache), ok_n)))
                if state.get("timeout"):
                    # 预算用完就收手：剩下的链接按「未校验」处理，清洗不再联网
                    self.q.put(("log", S["log_img_timeout"].format(
                        state.get("done", 0), state.get("total", 0))))
                if self.cancel:
                    return
            stats = {}
            cleaned, _removed = await core.clean_text_async(
                text, rules, stats, custom, img_cache=img_cache, want_del=True,
                protect_lines=_chap_protect(core.manual_records(b.get("chap_add"))),
                skip_lines=self.clean_skip_lines(b))
            got = (b, text, cleaned, stats, rules)
        except Exception as e:
            self.q.put(("log", S["log_preview_fail"].format(e)))
        finally:
            self.q.put(("done", ("prev", got)))

    def _fill_preview(self, b, text, cleaned, stats, rules):
        """把预览结果填进左右两栏（只在主线程调用）。"""
        S = self.S
        removed = int(stats.get("removed") or 0)
        # 已排除清洗的行原样显示，不跟着别处同名广告一起标红
        self._fill_before(text, stats, self.clean_skip_lines(b))
        t = self.txt_after
        t.configure(state="normal")
        t.delete("1.0", "end")
        t.insert("1.0", "\n".join(cleaned.splitlines()[:400]))
        t.configure(state="disabled")
        cut = stats.get("trimmed", 0)
        key = "cmp_var_cut" if cut else "cmp_var"
        dup = stats.get("jsdup", 0)
        merged = stats.get("merged", 0)
        glued = stats.get("glued", 0)
        wrap_skip = stats.get("wrap_skip", 0)
        msg = S[key].format(removed, len(text), len(cleaned), cut)
        if dup:
            msg += S["cmp_jsdup"].format(dup)
        dupch = stats.get("dupchap", 0)
        dupno = stats.get("dupnum", 0)
        if dupch or dupno:
            msg += S["cmp_dupchap"].format(dupch, dupno)
        img_kept = stats.get("img", 0)
        if img_kept:
            msg += S["cmp_img"].format(img_kept)
        if merged:
            msg += S["cmp_merge"].format(merged)
        if glued:
            msg += S["cmp_glue"].format(glued)
        if wrap_skip:
            msg += S["cmp_wrap_skip"].format(wrap_skip)
        # 两条段落修复默认关：关着也要告诉用户文件里有几处，否则他会以为没问题
        if "punct" not in rules or "unwrap" not in rules:
            scan = core.scan_para_issues(text.splitlines())
            if "punct" not in rules and scan["lone"]:
                msg += S["cmp_hint_lone"].format(scan["lone"])
            if "unwrap" not in rules and scan["blocks"]:
                msg += S["cmp_hint_wrap"].format(scan["blocks"])
        self.cmp_var.set(msg)
        # 记住左右栏现在展示的是哪本：切换「预览书籍」时据此判断要不要刷新
        self._clean_view_path = b.get("path")
        self._clean_has_preview = True
        self.log("《%s》规则 %d 条，删除 %d 行，只裁行尾 %d 行，简繁重复 %d 行，重复标题 %d 行，合并断行 %d 处"
                 % (b["title"], len(rules), removed, cut, dup, dupch, merged))

    def cleaned_items(self, b):
        """当前书被清洗掉的内容 → (书名, [(行号, 规则名, 内容)], 删除空行数)。

        明细与导出时写的「清洗内容汇总.txt」同源：都取 clean_text 的
        stats["trace"]，规则名也走汇总那套取名（core.trace_reason），所以
        列表里的每一行都能在汇总文件里逐字找到。空行与纯空格不列条目，
        只统计数量。
        规则取当前勾选、现读盘现算：改完勾选再看就是最新结果（与「预览效果」
        一样不吃旧快照；导出走 _clean_trace，那是有意复用清洗时的明细）。

        这是同步入口，只给脚本/测试用（内部临时起一个事件循环）；
        界面走 show_cleaned_items 的协程版，读盘与清洗都在线程池里。
        """
        # 给 ctx 一个空字典：让明细走和界面完全相同的「原始行号」出口
        return jzasync.run_blocking(
            self._cleaned_items_async(b, self.active_rules(), {}))

    async def _cleaned_items_async(self, b, rules, ctx=None):
        """协程：读盘 + 按当前规则现洗一遍取明细（几十万字也不压主线程）。

        ctx 非空时顺带留下：raw（原始正文）、clean（清洗后正文）、src（清洗后
        第 i 行来自原始文件第几行）、stats（这次 clean_text 的统计与标红数据）。
        正文预览始终显示原始正文，所以预加载要用 raw + src 把章节起点换回原文；
        clean 只用于切分；stats 给左右栏预览用，省掉为看一次结果再洗一遍。
        """
        lang = "en" if self.lang == EN else "zh"
        stats = {}
        adds = core.manual_records(b.get("chap_add"))
        text = await core.load_text_async(b["path"])
        # 手工章节的标题行不许被算成“被清洗掉”：与导出时同样交给 protect_lines
        cleaned, _removed = await core.clean_text_async(
            text, rules, stats, self.custom_rules, want_trace=True, want_del=True,
            protect_lines=_chap_protect(adds), want_src=ctx is not None,
            skip_lines=self.clean_skip_lines(b))
        if ctx is not None:
            ctx["raw"] = text
            ctx["clean"] = cleaned
            ctx["src"] = list(stats.get("src") or [])
            # 同一份 stats 也够填左右栏预览（标红要 del/cut/mark）：
            # 明细算完顺手把预览刷出来，不必为看一次结果再读盘洗一遍
            ctx["stats"] = stats
        # 表格里的「原文行号」优先用 trace 的 orig（原始文件行号）；
        # 没有 want_src 的旧入口退回 line，保持脚本/测试兼容。
        rows = [((e.get("orig") or e.get("line")), core.trace_reason(e, lang),
                 e.get("text") or "")
                for e in (stats.get("trace") or [])]
        title = b.get("title") or os.path.splitext(b.get("name") or "")[0]
        return title, rows, int(stats.get("blank") or 0)

    def clean_skip_lines(self, b):
        """这本书被手动排除的行号（原文行号，1 基）：清洗时原样跳过。

        记录存在书籍字典的 clean_skip，随索引写进 .deshelf_index.json；读进来的
        脏数据由 core.clean_skip_lines 规整（去重、丢坏值），这里拿来就能用。
        """
        return core.clean_skip_lines(b.get("clean_skip"))

    def _drop_clean_snapshot(self, b):
        """排除记录变了：作废旧清洗快照与切分缓存（下次用会重新算）。"""
        for k in self._CLEAN_SNAP_KEYS:
            b.pop(k, None)
        self._chap_cache = None

    def exclude_clean_line(self, b, line):
        """把一行加进「排除清洗」并立刻落盘，返回是否新增。

        清洗快照（_clean / _clean_trace / _clean_src）与切分缓存都是按旧规则算的，
        排除之后一律作废：不然后续导出、分章还在用「含这行结果」的旧快照，
        刚排除的行就又冒出来了。行号无效或已经在列表里时什么都不改。
        """
        try:
            n = int(line)
        except (TypeError, ValueError):
            return False
        if n <= 0:
            return False
        cur = self.clean_skip_lines(b)
        if n in cur:
            return False
        b["clean_skip"] = sorted(cur + [n])
        self._drop_clean_snapshot(b)
        self._save_books_index()         # 立刻落盘：重开程序仍然排除
        return True

    def _clean_refresh_after_skip(self, b):
        """「已清洗内容」里改过排除记录后，关窗时按新记录重跑一次预览。

        排除/取消排除都会改变清洗结果：左右栏要是还挂着旧结果，用户会以为改动
        没生效。只有这本书仍是「预览书籍」当前选中的那本才重跑（别的书的结果
        跟这次改动无关）；当前正忙就记 pending，由 on_done 收尾后补跑。
        """
        cur = self._clean_book_by_name(self.clean_pick_text.get())
        if cur is None or cur.get("path") != b.get("path"):
            return
        if self.busy:
            self._clean_refresh_pending = True
            self._clear_clean_preview(self.S["clean_pick_stale"])
            return
        self.preview_clean()

    def clear_clean_skip(self, b):
        """清空这本书的全部「排除清洗」记录并立刻落盘，返回是否有变化。

        恢复成「一行都不排除」：快照/切分缓存同样作废，后续清洗会重新按规则
        处理这些行（与从未排除过完全一致）。没有记录时什么都不做。
        """
        if not self.clean_skip_lines(b):
            b.pop("clean_skip", None)    # 只剩脏数据：顺手清掉，别写回索引
            return False
        b.pop("clean_skip", None)
        self._drop_clean_snapshot(b)
        self._save_books_index()
        return True

    def show_cleaned_items(self):
        """弹窗用列表列出当前书被清洗掉的内容：行号 / 匹配规则 / 文本内容。

        数据与「生成清洗内容汇总」同源（见 cleaned_items），空行与空格不进
        列表、只在抬头统计。Treeview 一列放不下长内容，所以列表下方跟着选中
        行显示完整文本；底部可复制选中行或整份列表（制表符分隔，可直接粘进
        表格软件）。右键某行可「排除清洗」：这行不再当垃圾清掉，行号记进
        .deshelf_index.json（书条目的 clean_skip），后续每次清洗都跳过它。

        读盘 + 清洗先丢后台协程，算完回主线程开窗：点按钮立刻有反应，
        大书也不会让整个窗口假死。等待期间按钮置灰（见 set_cleaned_busy），
        既防止重复点出一堆任务，也让人看得见「这一下点到了」。

        开窗之前先把预览左右栏按同一次结果刷一遍（见 _sync_clean_view）：
        首次打开时两栏还是空的，光是弹一堆「被删了什么」的明细，用户关掉
        窗口仍然看不到清洗前后的对比，等于白算一遍。
        """
        S = self.S
        b = self.picked_clean_book()
        if not b:
            self._show_clean_empty()
            return
        if getattr(self, "_cleaned_busy", False):
            return          # 上一轮还在算（按钮已置灰，这里兜住快捷键/连点）
        name = b.get("title") or os.path.splitext(b.get("name") or "")[0]
        # tk 变量只能在主线程读：分章规则与手工章节一并取好再交给协程，
        # 明细算完后直接用同一份参数预加载正文预览。
        rules = self.active_rules()
        p = {"custom": self._re_for(b, self.custom_re.get().strip() or None),
             "rules": rules, "adds": core.manual_records(b.get("chap_add"))}
        ctx = {}
        self.set_cleaned_busy(True)
        self.status_var.set(S["st_chap_read"].format(name))
        self.run_bg(self._cleaned_items_job(b, rules, p, ctx), "cleaned")

    def set_cleaned_busy(self, busy):
        """「已清洗内容」按钮的忙闲：算的时候置灰，算完恢复。

        计算在后台协程里做（读盘 + 按当前规则洗一遍），只有回到主线程的
        收尾（_cleaned_items_done）才会恢复可点，所以灰着的时间正好覆盖
        「点了 → 弹窗出来」这段等待。
        """
        self._cleaned_busy = bool(busy)
        btn = getattr(self, "btn_cleaned", None)
        if btn is None:
            return
        try:
            btn.configure(state="disabled" if busy else "normal")
        except tk.TclError:
            pass            # 窗口已经关了：状态无所谓

    async def _cleaned_items_job(self, b, rules, p, ctx):
        title = rows = blank = None
        err = None
        try:
            title, rows, blank = await self._cleaned_items_async(b, rules, ctx)
        except Exception as e:
            err = e
        # 明细算完顺手把正文预览要的切分也备好：直接用刚洗出的文本走同一条
        # 切分路径（_chap_build_async），双击时就能命中切分缓存、立刻定位。
        # 预加载失败不影响列表：双击时仍会走正常加载并把错误提示出来。
        if err is None and ctx.get("clean") is not None:
            try:
                full, custom, starts, raw_text = await self._chap_build_async(
                    b, p, ctx["clean"], raw=ctx.get("raw"), src=ctx.get("src"))
                ctx.update({"full": full, "custom": custom, "starts": starts,
                            "text": raw_text})
            except Exception:
                ctx.pop("full", None)
                ctx.pop("starts", None)
        # 不管成功失败都要回主线程恢复按钮：失败时还得能再点一次
        self.ui_call(self._cleaned_items_done, b, title, rows, blank, err, ctx)

    def _cleaned_items_done(self, b, title, rows, blank, err, ctx):
        """主线程：先恢复按钮与状态栏，再按结果开窗或提示。"""
        S = self.S
        self.set_cleaned_busy(False)
        self.status_var.set(S["st_ready"])
        if err is not None:
            messagebox.showerror(S["d_preview_fail"], str(err))
            return
        # 切分预加载成功就先写进正文预览的缓存：双击明细时直接命中，
        # 不必再读盘/清洗/切一遍（缓存键与 show_chap_content 完全一致）。
        if ctx.get("full") and ctx.get("starts"):
            self._chap_cache_put(b, ctx["custom"], ctx["full"], ctx["starts"],
                                 ctx["text"])
        # 先刷左右栏、再开弹窗：明细和预览是同一次清洗的两个视图，首次打开
        # （左右栏还空着）时先让预览到位，关掉弹窗就能看见结果，不用再点一次
        # 「预览效果」。填框用的就是上面这份 ctx，不再读盘/清洗。
        self._sync_clean_view(b, ctx)
        self._open_cleaned_items(b, title, rows, blank)

    def _sync_clean_view(self, b, ctx):
        """把「已清洗内容」这次算出的结果顺手填进预览左右栏。

        只在两个条件都满足时填：①「预览书籍」仍指着这本书（用户中途切走就
        不抢他的选择）；②当前没有别的预览/清洗任务在跑（否则会把人家即将
        回填的结果顶掉）。两栏的标红/统计与预览效果完全同一套（_fill_preview），
        所以对话框里的明细和窗外看到的结果永远对得上。
        """
        stats = ctx.get("stats")
        text = ctx.get("raw")
        cleaned = ctx.get("clean")
        if not stats or text is None or cleaned is None:
            return
        cur = self._clean_book_by_name(self.clean_pick_text.get())
        if cur is None or cur.get("path") != b.get("path"):
            return
        if self.busy:
            return
        self._fill_preview(b, text, cleaned, stats, self.active_rules())

    def _open_cleaned_items(self, b, title, rows, blank):
        """主线程：把明细填进列表弹窗（纯界面，不再读盘/清洗）。

        右键「排除清洗」＝告诉后续清洗「这行别删」：行号进 b["clean_skip"] 并
        立刻落盘，本条（同行的所有条目）从列表移除，抬头统计跟着减；底部的
        「取消排除清洗」在没有排除记录时置灰，有记录时可一键清空全书排除项。
        两者都算改过 clean_skip，关窗时按新记录重跑一次预览（见
        _clean_refresh_after_skip），左右栏不会停在旧结果上。
        """
        S = self.S
        w = tk.Toplevel(self.root)
        w.title(S["cleaned_title"].format(title))
        w.configure(bg=BG)
        w.transient(self.root)
        _center_win(w, 820, 560)

        head_var = tk.StringVar(value=S["cleaned_head"].format(len(rows), blank))
        head = ttk.Label(w, textvariable=head_var,
                         foreground=MUTED, font=FONT_S, justify="left", anchor="w")
        head.pack(fill="x", padx=px(12), pady=(px(10), px(4)))
        head.bind("<Configure>", _wrap_label)

        # 底部按钮、选中行全文先占底边：中间列表 expand=True，后 pack 的控件会被挤成 0 高
        hint = tk.StringVar(value="")
        detail = tk.StringVar(value=S["cleaned_detail_none"])
        changed = [False]     # 弹窗里改过 clean_skip：关窗时要按新结果重跑预览
        bar = ttk.Frame(w)
        bar.pack(side="bottom", fill="x", padx=px(12), pady=px(8))
        btn_close = ttk.Button(bar, text=S["d_close"], style="Soft.TButton")
        btn_close.pack(side="right")
        ttk.Button(bar, text=S["cleaned_copy_all"], style="Soft.TButton",
                   command=lambda: _copy("all")).pack(side="left")
        ttk.Button(bar, text=S["cleaned_copy_sel"], style="Soft.TButton",
                   command=lambda: _copy("sel")).pack(side="left", padx=(0, px(6)))
        # 「取消排除清洗」：本书有排除记录才可点（默认置灰），一次清空全部
        btn_clear = ttk.Button(bar, text=S["cleaned_excl_clear"],
                               style="Soft.TButton", state="disabled")
        btn_clear.pack(side="left", padx=(0, px(6)))
        ttk.Label(bar, textvariable=hint, foreground=GREEN, font=FONT_S
                  ).pack(side="left", padx=(px(10), 0))

        # Treeview 不折行：选中哪行，完整内容就显示在列表下面这行
        dlab = ttk.Label(w, textvariable=detail, foreground=INK, justify="left",
                         anchor="w", font=FONT_S, wraplength=px(760))
        dlab.pack(side="bottom", fill="x", padx=px(14), pady=(px(6), 0))
        dlab.bind("<Configure>", _wrap_label)

        box = ttk.Frame(w)
        box.pack(fill="both", expand=True, padx=px(12))
        tv = ttk.Treeview(box, columns=("line", "rule", "text"), show="headings",
                          height=14, selectmode="browse")
        for c, txt, colw, stretch in (
                ("line", S["cleaned_col_line"], px(90), False),
                ("rule", S["cleaned_col_rule"], px(150), False),
                ("text", S["cleaned_col_text"], px(460), True)):
            tv.heading(c, text=txt)
            tv.column(c, width=colw, anchor="w", stretch=stretch)
        vsb = ttk.Scrollbar(box, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        tv.pack(side="left", fill="both", expand=True)
        for ln, rule, txt in rows:
            tv.insert("", "end", values=("" if ln is None else ln, rule, txt))
        self._cleaned_tv = tv          # 测试/调试要读列表内容
        self._cleaned_win = w

        def _picked():
            got = []
            for iid in tv.selection():
                v = tv.item(iid, "values")
                got.append((v[0], v[1], v[2] if len(v) > 2 else ""))
            return got

        def _on_sel(_e=None):
            got = _picked()
            detail.set(S["cleaned_detail"].format(got[0][2]) if got
                       else S["cleaned_detail_none"])
            hint.set("")

        def _copy(scope):
            got = _picked() if scope == "sel" else list(rows)
            if not got:
                hint.set(S["cleaned_copy_none"])
                return
            text = "\n".join("%s\t%s\t%s" % (ln, rule, txt)
                             for ln, rule, txt in got)
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            hint.set(S["cleaned_copied"].format(len(got)))

        def _preview_row(line):
            """明细里的原文行号（1 基）→ 原文正文行下标（0 基）。

            正文预览显示的就是原始文件，这里不再经过清洗后的 src 映射；
            行号越界/内容对不上由 _open_reader 里的 locate_source_line 兜底。
            """
            try:
                return max(0, int(line) - 1)
            except (TypeError, ValueError):
                return None

        def _open_preview(e=None):
            """双击明细：打开原文预览并定位到这条内容附近（不再复制）。"""
            iid = tv.identify_row(e.y) if e is not None else None
            if e is not None and not iid:
                return "break"       # 双击表头/空白处不拿已选中的行开预览
            if iid:
                tv.selection_set(iid)
            got = _picked()
            if not got:
                return "break"
            self.show_chap_content(row=_preview_row(got[0][0]), book=b,
                                   expect=got[0][2], allow_create=False)
            return "break"

        def _exclude_selected():
            """右键菜单「排除清洗」：把选中行从列表拿掉，记进索引永久跳过。

            同一原文行可能有多条明细（一行同时命中了网址与自定义规则），
            这些条目一起移除 —— 后续清洗按行号跳过，留着它们只会跟结果对不上。
            记录立刻落盘（见 exclude_clean_line），并作废旧清洗快照与切分缓存。
            """
            got = _picked()
            if not got:
                return
            try:
                n = int(got[0][0])
            except (TypeError, ValueError):
                hint.set(S["cleaned_excl_bad"])
                return
            if n <= 0:
                hint.set(S["cleaned_excl_bad"])
                return
            added = self.exclude_clean_line(b, n)

            def _same_line(v):
                try:
                    return int(v) == n
                except (TypeError, ValueError):
                    return False

            keep = [r for r in rows if not _same_line(r[0])]
            gone_n = len(rows) - len(keep)
            rows[:] = keep                 # 复制全部也按剩下的来
            for iid in tv.get_children():
                tv.delete(iid)
            for ln, rule, txt in rows:
                tv.insert("", "end", values=("" if ln is None else ln, rule, txt))
            detail.set(S["cleaned_detail_none"])
            head_var.set(S["cleaned_head"].format(len(rows), blank))
            hint.set(S["cleaned_excl_ok"].format(n, gone_n) if added
                     else S["cleaned_excl_exist"].format(n))
            if added:
                changed[0] = True      # 关窗时按新记录重跑预览
            _sync_clear()              # 有排除记录了，「取消排除清洗」可以点了
            # 清洗页正在预览这本书：旧结果里还有刚排除的行，先撤下来免得对不上
            if getattr(self, "_clean_view_path", None) == b.get("path"):
                self._clear_clean_preview(S["clean_pick_ready"].format(
                    b.get("title") or os.path.splitext(b.get("name") or "")[0]))

        def _sync_clear():
            """「取消排除清洗」的可用性：本书确实有排除记录才亮起来。"""
            try:
                btn_clear.configure(
                    state="normal" if self.clean_skip_lines(b) else "disabled")
            except tk.TclError:
                pass                    # 窗口已经关了

        def _clear_skip():
            """一键清空本书的全部排除记录（等价于从来没排除过）。"""
            n = len(self.clean_skip_lines(b))
            if not self.clear_clean_skip(b):
                _sync_clear()
                return
            changed[0] = True
            _sync_clear()
            detail.set(S["cleaned_detail_none"])
            hint.set(S["cleaned_excl_cleared"].format(n))

        def _close():
            """关窗（按钮 / 标题栏 X / Esc）：改过排除记录就先重跑一次预览。"""
            if changed[0]:
                self._clean_refresh_after_skip(b)
            w.destroy()

        menu = tk.Menu(w, tearoff=0, **menu_kwargs())
        menu.add_command(label=S["cleaned_menu_exclude"],
                         command=_exclude_selected)

        def _popup(e):
            """右键：先选中指针下那一行，再弹菜单（菜单只作用于选中行）。"""
            iid = tv.identify_row(e.y)
            if not iid:
                return "break"          # 表头/空白处右键：没有可排除的行
            tv.selection_set(iid)
            tv.focus(iid)
            try:
                menu.tk_popup(e.x_root, e.y_root)
            finally:
                menu.grab_release()
            return "break"

        tv.bind("<<TreeviewSelect>>", _on_sel)
        tv.bind("<Double-1>", _open_preview)
        tv.bind("<Button-3>", _popup)
        btn_close.configure(command=_close)
        btn_clear.configure(command=_clear_skip)
        w.protocol("WM_DELETE_WINDOW", _close)   # 点标题栏的 X 也算关窗
        w.bind("<Escape>", lambda _e: _close())
        _sync_clear()                            # 进来就按已有记录定住灰/亮点
        self._cleaned_exclude = _exclude_selected  # 测试/调试要触发右键动作
        self._cleaned_clear = _clear_skip          # 测试/调试要触发「取消排除清洗」
        self._cleaned_close = _close               # 测试/调试要触发关窗

    def start_clean(self):
        """批量清洗：对勾选书籍按当前规则清洗，结果缓存到内存供后续分章/导出复用。"""
        S = self.S
        sel = [b for b in self.books if b["sel"]]
        if not sel:
            messagebox.showinfo(S["d_no_sel"], S["d_no_sel_msg"])
            return
        if not self.active_rules():
            messagebox.showinfo(S["d_rule_none"], S["d_rule_none_msg"])
            return
        if self.busy:
            return
        # 规则必须在主线程预取：tk 变量在协程线程里读取会 RuntimeError
        rules = self.active_rules()
        self.set_busy(True)
        self.cancel = False
        self.run_bg(self.clean_worker(sel, rules), "clean")

    async def clean_worker(self, sel, rules):
        """批量清洗：一本接一本（每本内部读盘与清洗都走线程池）。

        书籍字典的写入（_clean/_clean_trace/chars/chapters）仍在后台做，
        与改造前的线程模型一致：主线程照旧靠队列事件刷新表格。
        """
        S = self.S
        total = len(sel)
        ok = rm_sum = 0
        try:
            for i, b in enumerate(sel, 1):
                if self.cancel:
                    break
                self.q.put(("prog", (i - 1, total,
                                     S["prog_clean"].format(i, total, b["title"]))))
                try:
                    text = await core.load_text_async(b["path"])
                    b["_clean_before"] = len(text.splitlines())  # 汇总里显示「原 N 行 → 洗后 M 行」
                    st = {}
                    # 手工建章的标题行不许被洗掉：否则那一章在清洗后的正文里失锚
                    text, removed = await core.clean_text_async(
                        text, rules, st, self.custom_rules, want_trace=True,
                        want_src=True,
                        protect_lines=_chap_protect(
                            core.manual_records(b.get("chap_add"))),
                        skip_lines=self.clean_skip_lines(b))
                    b["_clean"] = text  # 清洗快照：分章/导出优先使用（与 Web 版一致）
                    # 清洗快照对应的行号映射：正文预览显示原文时，章节起点与
                    # 手工章节记录都要靠它换回原始文件行。
                    b["_clean_src"] = st.get("src") or []
                    # 清理明细随快照一起留着：「导出分发」的清洗内容汇总直接复用它，
                    # 免得为了出一份汇总把已经洗过的正文再洗一遍
                    b["_clean_trace"] = st.get("trace") or []
                    b["_clean_blank"] = st.get("blank", 0)  # 汇总里的「删除空行 N 行」
                    b["chars"] = len(text)
                    b["chapters"] = -1  # 正文已变，旧章数作废（与 Web 版一致）
                    rm_sum += removed
                    ok += 1
                except Exception as e:
                    self.q.put(("log", S["log_book_fail"].format(i, total, b["title"], e)))
        finally:
            self.q.put(("prog", (total, total, S["prog_done"])))
            self.q.put(("done", ("clean", ok, rm_sum, self.cancel)))
