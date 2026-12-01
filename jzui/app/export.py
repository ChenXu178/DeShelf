# -*- coding: utf-8 -*-
"""jzui.app.export

职责
    导出页与执行器：文件名格式、输出目录、清洗+分章+导出的一次性编排、插图下载与进度上报。
不负责
    不实现清洗/分章/EPUB 的细节（core 负责），只做编排与进度展示。
依赖
    依赖 core.aio 的各协程接口、core.store 的索引、AppBase 的确认框与日志。
公开接口
    ExportMixin（12 个方法，全部经 self 调用；本文件不导出模块级函数）
共享状态
    字段一律在 AppBase.__init__ 里建立；本 mixin 只读取/更新，不自建同名属性。
维护提示
    run_worker 是整条流水线唯一的编排入口：清洗 → 分章 → 落盘 → 汇总，步骤顺序与「停止」按钮的检查点位置都不能随意调整，否则会留下半截文件。
"""

import tkinter as tk
from tkinter import font as tkfont, messagebox, ttk
import core
import os
import traceback
from ..cover_picker import _book_key, _chap_protect
from ..i18n import EN
from ..palette import BG, CARD, FONT, FONT_S, GREEN, LINE, MUTED, RED
from ..uiutil import _SCALE, _center_win, px, safe_name

class ExportMixin:
    """导出页与整条流水线的执行器。

    本类只做方法聚合，实例状态全部来自 AppBase。
    """

    def name_pats(self):
        """「文件名」每项对应的模板：空串=保持原样，None=自定义格式。"""
        return ["", "author - book", "[author] book",
                self.S["name_pat_book_author"], None]

    def _refresh_name_box(self):
        """重填下拉项：自定义格式那一项显示用户填的模板，宽度按最长一项算。

        字符宽固定写死会把中文「《书名》作者：作者名」截断，所以按字体实测像素换算；
        自定义模板可能很长，宽度封顶 24 字，免得把整行撑破。
        """
        S = self.S
        self.name_labels = [S["name_keep"], S["name_author_title"], S["name_bracket"],
                            S["name_book_author"], self._custom_fmt or S["name_custom"]]
        self.cb_name.configure(values=self.name_labels)
        fnt = tkfont.Font(font=ttk.Style().lookup("TCombobox", "font") or "TkTextFont")
        unit = max(fnt.measure("0"), 1)
        widest = max(fnt.measure(t) for t in self.name_labels)
        self.cb_name.configure(width=min(int(widest / unit) + 1, 24))

    def _restore_name_opt(self):
        """恢复上次的文件名格式：认得出是预设就选预设，否则落到「自定义格式」。"""
        fmt = self.cfg.get("name_fmt") or ""
        idx = 0
        if fmt:
            try:
                idx = self.name_pats().index(fmt)
            except ValueError:
                idx = len(self.name_labels) - 1
                self._custom_fmt = fmt
                self._refresh_name_box()  # 老配置只存了模板，补进下拉项再选中
        self._name_idx = idx
        try:
            self.cb_name.current(idx)
        except Exception:  # 下拉项与文案表不同步（索引越界）：保持现状，别挡启动
            pass

    def _on_name_sel(self, _e=None):
        """选中「自定义格式」时弹窗取模板；取消则退回上一次的选择。"""
        try:
            idx = self.cb_name.current()
        except Exception:
            idx = 0
        if idx < 0:
            return
        fmt = self.name_pats()[idx]
        if fmt is None:
            fmt = self.ask_name_fmt()
            if fmt is None:
                try:
                    self.cb_name.current(self._name_idx)
                except Exception:  # 取消后回退失败就维持当前项：不值得再弹一个错
                    pass
                return
            self._custom_fmt = fmt
            self._refresh_name_box()  # 下拉框里直接显示用户填的格式
        self._name_idx = idx
        try:
            self.cb_name.set(self.name_labels[idx])
        except Exception:  # 下拉框已随旧界面销毁（切语言重建中）：重建后会重新同步
            pass
        self.cfg["name_fmt"] = fmt
        self.cfg["name_fmt_custom"] = self._custom_fmt
        core.save_config(self.cfg)

    def ask_name_fmt(self):
        """自定义文件名格式输入框：必须含 book 占位符、不含非法字符，确认返回模板，取消返回 None。"""
        S = self.S
        win_w = 560
        w = tk.Toplevel(self.root)
        w.title(S["name_custom_title"])
        w.transient(self.root)
        w.configure(bg=BG)
        w.resizable(False, False)
        # 底栏先占位，正文再往上排；提示卡 fill="x" 才会铺满，不然文字挤在左边一条
        bar = ttk.Frame(w)
        bar.pack(side="bottom", fill="x", padx=px(12), pady=px(10))
        ttk.Button(bar, text=S["d_ok"], style="Accent.TButton",
                   command=lambda: _ok()).pack(side="right")
        ttk.Button(bar, text=S["d_cancel"], style="Soft.TButton",
                   command=w.destroy).pack(side="right", padx=px(6))

        tip = tk.Label(w, text=S["name_custom_hint"], bg=CARD, fg=MUTED, font=FONT_S,
                       justify="left", anchor="w", wraplength=px(win_w - 54),
                       highlightthickness=1, highlightbackground=LINE,
                       padx=px(10), pady=px(8))
        tip.pack(fill="x", padx=px(12), pady=(px(12), px(8)))

        ttk.Label(w, text=S["name_fmt_label"]).pack(anchor="w", padx=px(12))
        var = tk.StringVar(value=self._custom_fmt or S["name_custom_demo"])
        e = ttk.Entry(w, textvariable=var, font=FONT)
        e.pack(fill="x", padx=px(12), pady=(px(2), 0))
        # 输入合法时这里给一句预览，出错时同一行变红字，窗口不会忽高忽低
        status = tk.Label(w, bg=BG, fg=MUTED, font=FONT_S, anchor="w", justify="left",
                          wraplength=px(win_w - 24))
        status.pack(fill="x", padx=px(14), pady=(px(6), 0))
        got = {"fmt": None}

        def _err(val):
            bad = core.name_fmt_bad_chars(val)
            if bad:
                return S["name_custom_bad_char"].format(" ".join(bad))
            if not core.has_book_token(val):
                return S["name_custom_bad"]
            return ""

        def _refresh(*_a):
            val = var.get().strip()
            msg = _err(val)
            if msg:
                status.configure(fg=RED, text=msg)
            elif not val:
                status.configure(fg=MUTED, text="")
            else:
                status.configure(fg=GREEN, text=S["name_preview"].format(
                    core.apply_name_format(val, S["name_preview_title"],
                                             S["name_preview_author"], "")))

        def _ok(_e=None):
            val = var.get().strip()
            msg = _err(val)  # 非法：留在窗里改，不丢用户输入
            if msg:
                status.configure(fg=RED, text=msg)
                e.focus_set()
                return
            got["fmt"] = val
            w.destroy()

        var.trace_add("write", _refresh)
        _refresh()
        e.bind("<Return>", _ok)
        w.bind("<Escape>", lambda _e: w.destroy())
        e.focus_set()
        e.select_range(0, "end")
        # 高度按内容实测：中英文提示行数不同，写死高度不是留白就是挤压
        w.update_idletasks()
        _center_win(w, win_w, int(round(w.winfo_reqheight() / max(_SCALE, 0.01))))
        w.grab_set()
        self.root.wait_window(w)
        return got["fmt"]

    def name_format(self):
        """主线程取当前文件名模板：空串=保持原样，可直接传给后台线程。"""
        try:
            idx = self.cb_name.current()
        except Exception:
            return ""
        pats = self.name_pats()
        if not (0 <= idx < len(pats)):
            return ""
        return self._custom_fmt if pats[idx] is None else (pats[idx] or "")

    def start_run(self):
        S = self.S
        sel = [b for b in self.books if b["sel"]]
        if not sel:
            messagebox.showinfo(S["d_no_sel"], S["d_no_sel_msg"])
            return
        fmts = [k for k, v in self.fmt_vars.items() if v.get()]
        mode = self.mode_var.get()
        outdir = self.out_var.get().strip()
        if mode in ("new", "none") and not outdir:
            messagebox.showwarning(S["d_no_out"], S["d_no_out_msg"])
            return
        # 原地覆盖清洗不需要输出目录；但只要勾了导出格式，仍必须有输出目录
        if mode == "inplace" and fmts and not outdir:
            messagebox.showwarning(S["d_no_out"], S["d_no_out_msg"])
            return
        if mode == "none" and not fmts:
            messagebox.showwarning(S["d_nothing"], S["d_nothing_msg"])
            return
        if mode == "inplace":
            if not messagebox.askyesno(
                    S["d_confirm_ip"],
                    S["d_confirm_ip_msg"].format(len(sel))):
                return
        if self.busy:
            return
        self.set_busy(True)
        self.cancel = False
        # 规则/正则必须在主线程预取：tk 变量在协程线程里读取会 RuntimeError
        rules = self.active_rules()
        custom = self.custom_re.get().strip() or None
        theme = self.epub_theme()
        self._save_epub_opts()
        # 封面在封面窗里定好了：后台协程只查表，不再自己挑图
        covers = dict(self.cover_map)
        img_dl = self.img_download()
        want_sum = bool(self.sum_var.get())
        name_fmt = self.name_format()
        self.run_bg(self.run_worker(sel, fmts, mode, outdir, rules, custom,
                                    theme, covers, img_dl, want_sum, name_fmt), "run")

    async def run_worker(self, sel, fmts, mode, outdir, rules, custom,
                         theme=core.DEFAULT_THEME, covers=None, img_dl=False,
                         want_sum=True, name_fmt=""):
        """导出分发：清洗 → 分章 → 落 txt / epub，逐本串行、每本内部并发取图。

        阻塞的重活（读盘、清洗、切章、PIL 画封面、zipfile 写 epub）全部在线程池里，
        协程只负责串起流程与往队列塞日志；(done, ...) 写在 finally 里。
        """
        S = self.S
        custom = custom or ""  # 同上：协程里不读 tk 变量
        # 封面窗没开过时按当前默认风格现画（普通字符串，跨线程读安全）
        cover_style = getattr(self, "cover_style", core.DEFAULT_COVER_STYLE)
        ok = fail = 0
        # 清洗内容汇总：按书累积清理明细，全部处理完再一次性落盘
        groups = [] if want_sum else None
        total = len(sel)
        if mode != "inplace" and outdir:
            try:
                await core.run_io(os.makedirs, outdir, exist_ok=True)
            except OSError as e:
                self.q.put(("log", S["log_outdir_fail"].format(e)))
                self.q.put(("done", ("run", 0, total, outdir)))
                return
        try:
            for i, b in enumerate(sel, 1):
                if self.cancel:
                    break
                self.q.put(("prog", (i - 1, total,
                                     S["prog_run"].format(i, total, b["title"]))))
                try:
                    # 这本书的插图日志先攒着，等「[i/N] 书名…」那行之后再一起打
                    notes = []
                    # 原地覆盖始终从磁盘原文按当前规则重洗写回；其余模式优先用内存清洗快照
                    raw = None
                    text = None
                    src = None
                    removed = 0
                    st = {}
                    trace = None
                    blank_n = 0
                    if mode == "inplace":
                        raw = await core.load_text_async(b["path"])
                    else:
                        text = b.get("_clean")
                        if text is None:
                            raw = await core.load_text_async(b["path"])
                        else:
                            # 清洗页已经洗过：直接复用当时记下的清理明细，与快照一致
                            src = b.get("_clean_src")
                            trace = b.get("_clean_trace")
                            blank_n = int(b.get("_clean_blank") or 0)
                    # 「插图链接校验」和「下载插图链接」同开时只跑一趟网络：先把候选链接
                    # 各取一次（字节非空即插图），判定结果喂给清洗，清洗环节不再联网。
                    # 并发版在这里最省时间：一本书几十上百条链接同时飞。
                    prefetch = None
                    if img_dl and outdir and raw is not None and "imgcheck" in rules:
                        pst = {}
                        pstate = {}
                        p_title = (b.get("title")
                                   or os.path.splitext(b.get("name") or "")[0]
                                   or S["unnamed"])
                        prefetch = await core.prefetch_images_async(
                            raw, stats=pst, report=self.img_report(p_title),
                            state=pstate)
                        notes.append(S["log_img_prefetch"].format(
                            pst.get("links", 0), pst.get("images", 0)))
                        if pstate.get("timeout"):
                            notes.append(S["log_img_timeout"].format(
                                pstate.get("done", 0), pstate.get("total", 0)))
                    adds = core.manual_records(b.get("chap_add"))
                    raw_map = raw
                    if raw is not None:
                        text = raw
                        if rules:
                            text, removed = await core.clean_text_async(
                                text, rules, st, self.custom_rules,
                                core.verify_cache(prefetch) if prefetch else None,
                                want_trace=want_sum, want_src=bool(adds),
                                protect_lines=_chap_protect(adds),
                                skip_lines=self.clean_skip_lines(b))
                            if adds:
                                src = st.get("src")
                            if want_sum:
                                trace = st.get("trace")
                                blank_n = st.get("blank", 0)
                    elif adds and not src:
                        # 旧清洗快照没有映射：读原文只为按内容兜底定位手工章
                        raw_map = await core.load_text_async(b["path"])
                    if src and text and len(src) != len(text.splitlines()):
                        src = None
                    re_used = self._re_for(b, custom)
                    self._chap_rule_sync(b, re_used, save=False)  # 规则变了先作废删章下标
                    # 手工建章按原文行号记录，切分前换成清洗正文里的行号：
                    # 导出与预览看到的是同一套目录
                    full = await core.split_chapters_async(
                        text, re_used,
                        core.manual_lines(
                            adds, text, src=src,
                            raw_lines=(raw_map.splitlines()
                                       if raw_map is not None else None)))
                    # 「试分章节」里右键删掉的章只在目录里消失，正文已并进邻章，
                    # TOC 与列表保持一致
                    chapters, _kept = self._chap_apply_del(b, full)
                    gone = len(full) - len(chapters)
                    b["chapters"] = len(chapters)  # 实际切分结果回写，供①书库展示
                    title = b["title"] or os.path.splitext(b["name"])[0]
                    if name_fmt:
                        # 「文件名」选的是预设或自定义模板：book/author 换成书名/作者名
                        base = safe_name(
                            core.apply_name_format(name_fmt, title,
                                                     b.get("author") or "", S["unnamed"]),
                            maxlen=80, fallback=S["unnamed"])
                    else:
                        base = safe_name(title, fallback=S["unnamed"])
                    # 插图先落到「输出目录/插图/书名」，epub 再照这份映射打包
                    images = (await self.fetch_images(text, outdir, base, prefetch,
                                                      notes, title=title)
                              if (img_dl and outdir) else None)
                    # 汇总里要列出已下载的插图：文件名 + 它来自哪条链接。
                    # images 的键是 image_key(链接)，这里按正文出现顺序回填原始链接。
                    img_pairs = []
                    if images:
                        for u in core.image_links_in_text(text):
                            p = images.get(core.image_key(u))
                            if p:
                                img_pairs.append((os.path.basename(p), u))
                    # 落盘的「整理后 TXT」是整本清洗原文（删章只作用于章节树：
                    # EPUB 目录 / 分章 TXT 不再收录被删的章，源文件和整本 TXT 保持原样）
                    if mode == "inplace":
                        bak = b["path"] + ".bak"
                        if not os.path.exists(bak):
                            try:
                                await core.run_io(os.replace, b["path"], bak)
                            except OSError:
                                pass
                        await core.write_text_async(b["path"], text)
                    elif mode == "new" and outdir:
                        await core.write_text_async(
                            self.uniq(outdir, base + ".txt"), text)
                    if outdir:
                        if "epub" in fmts:
                            # 封面窗里定过的直接用那份字节；没定过（没开过窗口）
                            # 才回退：同名图优先，没有就按当前默认风格现画
                            cover = (covers or {}).get(_book_key(b["path"]))
                            if cover is None:
                                try:
                                    cover = await core.cover_for_book_async(
                                        b["path"], title, b.get("author", ""),
                                        "auto", outdir, cover_style)
                                except Exception:
                                    cover = None
                            await core.write_epub_async(
                                self.uniq(outdir, base + ".epub"),
                                title, b["author"], chapters,
                                cover=cover, theme=theme,
                                images=images, lang=self.lang)
                        # “输出到新目录”落盘的 TXT 与合并 TXT 内容等价，避免生成重复文件
                        if "merge" in fmts and mode != "new":
                            await core.save_txt_async(
                                chapters, self.uniq(outdir, base + ".txt"), merge=True)
                        if "split" in fmts:
                            # 分章落的是同名目录，重名判定要连目录一起看，
                            # 否则两本书会写进同一格
                            await core.save_txt_async(
                                chapters,
                                self.uniq(outdir, base + ".txt", also_dir=True),
                                merge=False)
                    self.q.put(("log", S["log_per_book"].format(
                        i, total, title, len(chapters), removed)
                        + (S["chap_del_sum"].format(gone) if gone else "")))
                    for m in notes:
                        self.q.put(("log", m))
                    if want_sum:
                        groups.append({
                            "title": title,
                            "author": b.get("author") or "",
                            "file": b.get("rel") or b.get("name") or b["path"],
                            "lines_before": (len(raw.splitlines()) if raw is not None
                                             else b.get("_clean_before")),
                            "lines_after": len(text.splitlines()),
                            "blank": blank_n,
                            "entries": trace or [],
                            "images": img_pairs,
                            "note": "" if (trace is not None or not rules)
                            else S["sum_note_snapshot"],
                        })
                    ok += 1
                except Exception as e:
                    fail += 1
                    self.q.put(("log", S["log_book_fail"].format(i, total, b["title"], e)))
                    self.q.put(("log", traceback.format_exc(limit=1).strip()))
                    if want_sum:
                        groups.append({
                            "title": b.get("title") or b.get("name") or "",
                            "author": b.get("author") or "",
                            "file": b.get("rel") or b.get("name") or b.get("path") or "",
                            "entries": (),
                            "note": S["sum_note_fail"].format(e),
                        })
            if want_sum:
                await self._write_summary(groups, outdir, rules)
        finally:
            self.q.put(("prog", (total, total, S["prog_done"])))
            final = outdir if mode != "inplace" else (outdir or S["log_out_final"])
            self.q.put(("done", ("run", ok, fail, final)))

    async def _write_summary(self, groups, outdir, rules):
        """把本次处理清洗掉的内容汇总成「输出目录/清洗内容汇总.txt」。

        写失败只记一行日志：汇总只是排查误删的辅助文件，不该让整批处理报错。
        """
        S = self.S
        if not outdir:
            self.q.put(("log", S["log_summary_noout"]))
            return
        if not groups:
            return
        try:
            path, n = await core.write_clean_summary_async(
                os.path.join(outdir, core.SUMMARY_NAME), groups,
                rules=rules, lang="en" if self.lang == EN else "zh",
                custom=self.custom_rules)
        except OSError as e:
            self.q.put(("log", S["log_summary_fail"].format(e)))
            return
        blank_all = sum(int(g.get("blank") or 0) for g in groups)
        self.q.put(("log", S["log_summary_ok"].format(path, len(groups), n, blank_all)))

    def img_report(self, title):
        """插图逐条日志：每处理完一条链接就往日志塞一行（序号、结论、文件名、类型、链接）。

        一张图最长要等 20 秒超时，逐条写日志才能分清「正在下图」和「程序卡死」：
        比起原来那行原地刷新的「下载中 3/57」，这里能直接看到哪条失败、为什么。
        回调在后台事件循环里按正文顺序逐条触发，只往队列塞事件，不碰任何 tk 控件。
        `done == 0` 是开跑通知（只带总数），由 jzcore 在正式处理前调一次。
        """
        S = self.S

        def report(done, total, url, ok, ctype, name):
            if not done:
                self.q.put(("log", S["log_img_start"].format(title, total)))
            elif not ok:
                self.q.put(("log", S["log_img_one_bad"].format(
                    done, total, ctype or "—", url)))
            elif name:
                self.q.put(("log", S["log_img_one_ok"].format(
                    done, total, name, ctype or "image", url)))
            else:
                # 校验+下载合并时，这一步只是认出是图，落盘在 save_images 里做
                self.q.put(("log", S["log_img_one_img"].format(
                    done, total, ctype or "image", url)))

        return report

    async def fetch_images(self, text, outdir, base, prefetch=None, notes=None, title=""):
        """把一本书的插图下载到「输出目录/插图/书名」，返回 {链接: 本地路径}。

        目录按书名复用：同一本书重跑只是覆盖同名编号文件，不会堆出「书名 (1)」。
        prefetch 是清洗前那趟请求的结果（见 core.prefetch_images_async）：给了它就
        直接落盘，不再联网，避免同一批链接被请求两次（逐条日志在那趟请求里已经打过）。
        没有预取时走 core.download_images_async：一批链接并发下载，
        落盘编号仍按正文顺序，与串行版逐张一致。
        notes 传入 list 时，成功/跳过/超时的统计攒进去由调用方统一输出；报错仍即时打。
        """
        S = self.S
        dest = os.path.join(outdir, core.IMG_DIRNAME, base)
        st = {}
        state = {}
        try:
            if prefetch is not None:
                got = await core.save_images_async(prefetch, text, dest, st)
            else:
                got = await core.download_images_async(
                    text, dest, stats=st,
                    report=self.img_report(title or base), state=state)
        except Exception as e:
            self.q.put(("log", S["log_img_fail"].format(e)))
            return None
        msgs = []
        if got:
            msgs.append(S["log_img_save"].format(len(got), dest))
        skip = st.get("links", 0) - len(got or {})
        if skip > 0:
            msgs.append(S["log_img_skip"].format(skip))
        if state.get("timeout"):
            # 到点收手：已经下好的图照常落盘，剩下的保持正文原链接
            msgs.append(S["log_img_timeout"].format(
                state.get("done", 0), state.get("total", 0)))
        if notes is None:
            for m in msgs:
                self.q.put(("log", m))
        else:
            notes.extend(msgs)
        return got or None

    def uniq(self, outdir, filename, also_dir=False):
        """取一个不撞名的文件名；also_dir=True 时连同同名目录一起检查（分章 TXT）。"""
        stem, ext = os.path.splitext(filename)
        n = 0
        while True:
            name = filename if n == 0 else "%s (%d)%s" % (stem, n, ext)
            p = os.path.join(outdir, name)
            taken = os.path.exists(p) or (
                    also_dir and os.path.exists(os.path.join(outdir, os.path.splitext(name)[0])))
            if not taken:
                return p
            n += 1
