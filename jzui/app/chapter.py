# -*- coding: utf-8 -*-
"""jzui.app.chapter

职责
    分章页：正则与本书专用规则、试分章节、章节表编辑、章节树校验与异常行跳转、正文阅读器入口。
不负责
    不实现分章判据与层级校验（core.chapters.* 负责），也不导出文件。
依赖
    依赖 core.chapters.split / manual / check 的接口、jzui.chapter_reader、AppBase 的通用弹窗。
公开接口
    ChapterMixin（48 个方法，全部经 self 调用；本文件不导出模块级函数）
共享状态
    字段一律在 AppBase.__init__ 里建立；本 mixin 只读取/更新，不自建同名属性。
维护提示
    章节表里同时存在「原文行号」与「清洗后行号」两套坐标，所有跳转都必须经 located 版数据换算；混用两套坐标会让跳转落到别的行上（这是历史上真实出现过的 bug）。
"""

import tkinter as tk
from tkinter import messagebox, ttk
import core
import bisect
import os
from ..chapter_reader import ChapterReader
from ..cover_picker import _chap_protect, _join_blocks, _manual_rec, _remap_del
from ..i18n import ZH
from ..palette import BG, CARD, FONT_S, INK, LINE, MUTED, menu_kwargs
from ..uiutil import _center_win, px

class ChapterMixin:
    """分章页：试分、章节表、校验与预览。

    本类只做方法聚合，实例状态全部来自 AppBase。
    """

    # 分章环节要忽略的清洗规则：插图链接校验会逐条发请求，一本书几百条链接就能
    # 把试分拖到几分钟；分章只关心正文行结构，图链留不留都不影响切分结果。
    # 只作用于试分 / 建章 / 导出章节树这条链路，批量清洗与导出分发照旧。
    _CHAP_SKIP_RULES = ("imgcheck",)

    def _fill_chap_pick(self):
        """同步「试分书籍」下拉：只列①书库中已勾选的书（与批量清洗页同一套规则）。

        勾选变化后原来选中的书可能掉出列表 → 回退到勾选首本；一本都没勾就清空并
        禁用下拉，表格还空着时在汇总行给出「先去①勾选」的提示（与清洗页空状态一致）。
        """
        cb = getattr(self, "cb_chap", None)
        if cb is None:
            return
        pool = self.selected_books()
        names = [(b["title"] or os.path.splitext(b["name"])[0]) for b in pool]
        try:
            cb["values"] = names
            cb.configure(state="readonly" if names else "disabled")
        except tk.TclError:
            return
        cur = self.chap_pick_text.get()
        if cur not in names:
            cur = names[0] if names else ""
        self.chap_pick_text.set(cur)
        if not names:
            tv = getattr(self, "tv_chap", None)
            if tv is not None and not tv.get_children() and hasattr(self, "chap_var"):
                self.chap_var.set(self.S["chap_pick_empty"])

    def _chap_rules(self):
        """分章用的清洗规则：勾选规则里去掉「插图链接校验」。

        与 active_rules() 的唯一区别就是这一条 —— 需求是「试分别联网」。清洗页的
        预览、批量清洗、导出分发仍然用 active_rules()，那里的校验行为一点没变。
        """
        skip = self._CHAP_SKIP_RULES
        return [r for r in self.active_rules() if r not in skip]

    def _re_for(self, b, fallback=None):
        """这本书实际生效的分章正则，按顺序取：

        1. 本书规则 b["book_re"]（只对这一本生效，随书条目落盘）；
        2. 全局规则 self.custom_re（所有书共用，随索引顶层 chap_re 落盘）；
        3. 都没有 → 内置默认规则库（返回 None，split_chapters 内部用内置规则）。
        后台线程不能读 tk 变量，所以调用方必须把全局值经 fallback 传进来。
        """
        own = (b.get("book_re") or "").strip()
        if own:
            return own
        return fallback if fallback is not None else (self.custom_re.get().strip() or None)

    def sync_book_re(self):
        """切换「试分书籍」时：先把上一步编辑存回原书，再载入新书的规则。"""
        self.store_book_re()
        b = self.picked_book()
        self._re_book = b
        self.book_re_var.set((b.get("book_re") or "") if b else "")
        self.refresh_re_state()

    def store_book_re(self):
        """把「本书规则」输入框写回它对应的那本书（空则清掉，回到用全局规则）。

        只动书条目里的 book_re：全局规则是 self.custom_re（索引顶层 chap_re），
        所有书共用，这里一个字都不改。
        本书规则一改，章节列表就按新规则重排：旧的删章下标随即作废。
        """
        # 只认 _re_book（输入框当前展示的是哪本书）：没对齐时写回等于拿旧内容
        # 覆盖别的书，宁可不动 —— 对齐由 sync_book_re / _re_align 负责
        b = self._re_book
        if not b:
            return
        val = ""
        try:
            val = self.book_re_var.get().strip()
        except Exception:
            return
        if val == (b.get("book_re") or ""):
            self.refresh_re_state()
            return  # 没改动：不写索引、不清记录
        if val:
            b["book_re"] = val
        else:
            b.pop("book_re", None)  # 切回全局规则
        # 列表随规则重排：按下标记的删章记录跟着作废
        if b.pop("chap_del", None):
            self.log(self.S["log_chap_del_reset"])
        self._save_books_index()
        self.refresh_re_state()

    def _re_align(self, b):
        """切分前把「本书规则」输入框对齐到这本书，避免张冠李戴。

        对的就是这本 → 把可能的改动写回去；还没对齐（刚打开程序/刚载入索引）
        → 先把书里存的规则载入输入框，绝不能反过来拿输入框的旧内容覆盖它。
        """
        if self._re_book is b:
            self.store_book_re()
            return
        self._re_book = b
        self.book_re_var.set((b.get("book_re") or "") if b else "")
        self.refresh_re_state()

    def clear_book_re(self):
        self.book_re_var.set("")
        self.store_book_re()

    def refresh_re_state(self):
        try:
            b = self._re_book
            self.re_state.set(self.S["book_re_on"] if (b and b.get("book_re")) else "")
        except Exception:
            pass

    def show_re_help(self):
        """「常用写法」：把常见的章节标题写法连正则列出来，选中一条直接填进对应的框。"""
        S = self.S
        w = tk.Toplevel(self.root)
        w.title(S["re_help_title"])
        w.configure(bg=BG)
        w.transient(self.root)
        _center_win(w, 820, 640)

        # 底栏先占位，再让列表 expand 吃剩余高度（否则按钮被挤没）
        bar = tk.Frame(w, bg=BG)
        bar.pack(side="bottom", fill="x", padx=px(10), pady=px(10))
        ttk.Button(bar, text=S["re_close"], style="Soft.TButton",
                   command=w.destroy).pack(side="right")
        ttk.Button(bar, text=S["re_fill_book"], style="Soft.TButton",
                   command=lambda: fill(False)).pack(side="right", padx=px(6))
        ttk.Button(bar, text=S["re_fill_global"], style="Accent.TButton",
                   command=lambda: fill(True)).pack(side="right")

        tip = tk.Label(w, text=S["re_help_intro"], bg=CARD, fg=INK, font=FONT_S,
                       justify="left", anchor="w", wraplength=px(770),
                       highlightthickness=1, highlightbackground=LINE,
                       padx=px(10), pady=px(8))
        tip.pack(fill="x", padx=px(10), pady=(px(10), px(6)))

        body = ttk.Frame(w)
        body.pack(fill="both", expand=True, padx=px(10), pady=(0, px(4)))
        tv = ttk.Treeview(body, columns=("use", "re"), show="headings", height=10)
        tv.heading("use", text=S["re_tpl_col"])
        tv.heading("re", text=S["re_tpl_re"])
        tv.column("use", width=px(250), anchor="w", stretch=False)
        tv.column("re", width=px(500), anchor="w")
        sb = ttk.Scrollbar(body, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tv.pack(side="left", fill="both", expand=True)
        lang_i = 0 if self.lang == ZH else 1
        for t in core.CHAP_TPL:
            tv.insert("", "end", values=(t[lang_i], t[2]))
        kids = tv.get_children()
        if kids:
            tv.selection_set(kids[0])
            tv.focus(kids[0])
        tv.bind("<Double-1>", lambda _e: fill(True))

        def fill(glob):
            sel = tv.selection()
            if not sel:
                return
            pat = tv.item(sel[0], "values")[1]
            if glob:
                self.custom_re.set(pat)
                w.destroy()
                return
            b = self.picked_book()
            if not b:
                messagebox.showinfo(S["re_help_title"], S["re_no_book"], parent=w)
                return
            self._re_book = b
            self.book_re_var.set(pat)
            self.store_book_re()
            w.destroy()

    def picked_book(self):
        """单本试分目标 = 下拉所选（只认①书库勾选的书）；无有效值时回退勾选首本。"""
        self._fill_chap_pick()
        t = self.chap_pick_text.get()
        for b in self.selected_books():
            if (b["title"] or os.path.splitext(b["name"])[0]) == t:
                return b
        return self.first_selected()

    def _on_tab_changed(self, _e=None):
        """切换页签时对齐两页共享状态：③ 同步试分下拉，① 重刷「章节」列。"""
        try:
            idx = self.nb.index("current")
        except Exception:
            return
        if idx == 2:
            self._fill_chap_pick()
            self.sync_book_re()  # 「本书规则」输入框对齐到下拉选中的那本书
        elif idx == 1:
            self._fill_clean_pick()  # 回到清洗页：下拉对齐①书库当前勾选
        elif idx == 0:
            self.refresh_chap_col()

    def _chap_params(self, b):
        """主线程：把「切这本书」要用的 tk 侧参数一次取好。

        自定义规则框、勾选的清洗规则都是 tk 变量，只能在主线程读；协程里
        读会抛 RuntimeError。顺带把「规则变了先作废旧删章下标」这件必须落盘
        的簿记也在这里做完。
        """
        self._re_align(b)
        custom = self._re_for(b, self.custom_re.get().strip() or None)
        if self._chap_rule_sync(b, custom):
            self.log(self.S["log_chap_del_reset"])
        if self._idx_dirty:
            self._save_books_index()  # 全局规则改过：顺手把顶层 chap_re 写回索引
        return {"custom": custom,
                # 分章只清洗正文结构：忽略「插图链接校验」，避免几百条链接把试分卡住
                "rules": self._chap_rules(),
                "adds": core.manual_records(b.get("chap_add"))}

    async def _chap_build_async(self, b, p, text=None, raw=None, src=None):
        """协程：读盘 + 清洗 + 切分，返回 (完整切分结果, 生效正则, 起始行, 原文)。

        起始行是每章标题在**原始文件**里的行号（0 基），最后一项返回的也是
        未经清洗/修改的原文 —— 正文预览始终显示原文，章节定位再用起始行。
        切分本身仍以清洗后的正文为准（广告/导航删掉后才不会误判标题），
        所以要把切分得到的行号经 src（清洗后第 i 行来自原文第几行）换回来。
        这里不剔除「已删除的章节」：删除记录随时会变，统一由 _chap_final 处理。
        用户手动创建的章节（b["chap_add"]）按原始行号记录，交给
        core.manual_lines 换算成待切正文里的行号。

        text/raw/src 可以预先给好（「已清洗内容」刚算出的那一份），省掉一次
        读盘与清洗；没给齐就自己从磁盘读原文重算，宁可多算也不让映射错位。
        耗时全在线程池：几十万字的书读盘、清洗、正则切分都不占事件循环，
        弹窗（正文预览 / 已清洗内容 / 章节树）因此能立刻开、内容算完再填。
        """
        adds = p["adds"]
        if text is None:
            text = b.get("_clean")
            src = b.get("_clean_src") if text is not None else None
        if raw is None:
            raw = await core.load_text_async(b["path"])
        raw_lines = raw.splitlines()
        raw_n = len(raw_lines)
        # src 必须与清洗后正文逐行对应，且原文行号不能越出当前原文；
        # 旧快照/缺映射/文件被改短时重算，不能拿错位行号去开预览
        # （那会出现「跳过去找不到对应文本」）。
        src_ok = (bool(src) and text is not None
                  and len(src) == len(text.splitlines())
                  and src[0] >= 1 and src[-1] <= raw_n)
        if not src_ok:
            if p["rules"]:
                stats = {}
                text, _r = await core.clean_text_async(
                    raw, p["rules"], stats, self.custom_rules,
                    protect_lines=_chap_protect(adds), want_src=True,
                    skip_lines=self.clean_skip_lines(b))
                src = stats.get("src") or []
            else:
                text = raw
                src = list(range(1, raw_n + 1))
        located = await core.split_chapters_located_async(
            text, p["custom"],
            core.manual_lines(adds, text, src=src, raw_lines=raw_lines))
        chapters = [(t, body) for t, body, _ln in located]
        # 清洗后行号 → 原始文件行号；被删标题不可能出现在切分结果里，
        # 这里只做越界保护。
        starts = [src[ln] - 1 if 0 <= ln < len(src) else 0
                  for _t, _body, ln in located]
        return chapters, p["custom"], starts, raw

    def load_chap_data(self, b, then, label="chap"):
        """主线程入口：取参 → 后台协程切这本书 → 回主线程调 then。

        then(完整切分, 生效正则, 起始行, 原文, 错误)：成功时错误为 None，
        失败时前四个为 None（ValueError = 自定义章节正则写坏了，由 then 决定
        怎么提示）。界面在等待期间不置忙：「试分」这类操作用户随时可以再点，
        后点的那个会直接覆盖结果。
        """
        p = self._chap_params(b)
        title = b.get("title") or os.path.splitext(b.get("name") or "")[0]
        self.status_var.set(self.S["st_chap_read"].format(title))
        self.run_bg(self._chap_job(b, p, then), label)

    async def _chap_job(self, b, p, then):
        full = custom = starts = text = None
        err = None
        try:
            full, custom, starts, text = await self._chap_build_async(b, p)
        except Exception as e:
            err = e
        self.ui_call(then, full, custom, starts, text, err)

    def _chap_rule_sync(self, b, custom, save=True):
        """记住这本书的列表是按哪条规则切出来的（只在内存，不写索引）。

        生效规则本来就能由 book_re / 顶层 chap_re / 内置规则算出来，不用另存；
        但「删除章节」记的是下标，规则一换下标就指向别的章，所以拿上一次切分
        用的规则比一下，变了才把删除记录清掉。
        只碰内存标记和 chap_del：全局规则与本书 book_re 都不改。
        save=False 供后台线程用：线程里不碰 tk，落盘交给主线程（见 on_done）。
        """
        used = (custom or "").strip()
        prev = b.get("_chap_re")  # 上次切分用的规则，私有字段，不落盘
        b["_chap_re"] = used
        if prev is None or prev == used:
            return False  # 首次切分（含刚载入索引）：按现规则认，删章记录仍有效
        had_del = bool(b.pop("chap_del", None))
        if had_del:
            if save:
                self._save_books_index()
            else:
                self._idx_dirty = True
        return had_del

    def _chap_apply_del(self, b, chapters):
        """只从目录里去掉被删的章，正文一条不丢地并进相邻章节。

        规则：有上一章 → 「标题 + 正文」追加到上一章正文末尾；
        书开头就被删（没有上一章）→ 接到下一章正文开头（仍按阅读顺序）；
        只有标题没有正文的上级章节条目 → 直接去掉，不往正文里塞标题；
        极端情况整本条目都被删（界面上会拦住最后一条）→ 收成一章保住正文。
        返回 (目录里的章节, 各自在原切分结果里的下标)：
        下标只用于把表格行对回原书，同名的章互不牵连（见 _chap_rule_sync）。
        """
        dels = {int(x) for x in (b.get("chap_del") or [])
                if isinstance(x, int) and not isinstance(x, bool)}
        if not dels:
            return list(chapters), list(range(len(chapters)))
        kept, idx, pending = [], [], []
        for i, (title, body) in enumerate(chapters):
            if i in dels:
                if not body.strip():
                    # 只有标题、没有正文（「部/卷」这类上级章节条目）：
                    # 目录里删掉即可，没有正文要并进邻章，别把标题混进正文。
                    continue
                # 标题 + 正文按原文那样紧挨着（空行留给「与上一章正文之间」）
                block = title + "\n" + body.strip("\n")
                if kept:
                    kept[-1] = (kept[-1][0], _join_blocks(kept[-1][1], block))
                else:
                    pending.append(block)  # 还没有上一章：攒着，等下一章开头再放
                continue
            if pending:
                body = _join_blocks(*(pending + [body]))
                pending = []
            kept.append((title, body))
            idx.append(i)
        if not kept:
            # 全书条目都被删：正文不能跟着消失，用第一章的标题收成一章
            first = chapters[0][0]
            rest = [_join_blocks(t, bd) for t, bd in chapters[1:]]
            kept = [(first, _join_blocks(chapters[0][1], *rest))]
            idx = [0]
        return kept, idx

    def _chap_final(self, b, full):
        """由完整切分结果得到「最终章节」：(chapters, ck, 去掉了几个目录条目, 各章下标)。

        列表、导出章节树、EPUB/分章 TXT 都走这一个出口，所以目录与列表永远一致。
        """
        chapters, idx = self._chap_apply_del(b, full)
        ck = core.check_chapters([t for t, _body in chapters], self.lang)
        return chapters, ck, len(full) - len(chapters), idx

    def export_chap_tree(self):
        """把下拉框选中这本书的章节树导出到书库目录：原名_章节树.txt。

        切分与写文件都在后台协程里做（大书几十万字，不该卡主线程）；写完回
        主线程补表格、弹提示。
        """
        S = self.S
        b = self.picked_book()
        if not b:
            messagebox.showinfo(S["d_no_sel"], S["d_no_sel_msg"])
            return
        outdir = self.out_var.get().strip()  # 导出到「导出分发」页选的输出目录
        if not outdir:
            messagebox.showwarning(S["d_tree_outdir"], S["d_tree_outdir_msg"])
            return
        # 刚用同一本书、同一正则、同一界面语言、同一批手工章节切过就直接复用
        cache = self._chap_cache_get(
            b, self._re_for(b, self.custom_re.get().strip() or None))
        if cache:
            self.run_bg(self._export_tree_job(b, cache["full"], outdir), "tree")
            return
        self.load_chap_data(b, lambda full, _c, _s, _t, err:
                            self._tree_loaded(b, full, outdir, err), "tree")

    def _tree_loaded(self, b, full, outdir, err):
        if self._chap_error(err):
            return
        self.run_bg(self._export_tree_job(b, full, outdir), "tree")

    def _chap_error(self, err, key="d_export_fail"):
        """切分失败时按错误类型弹提示；没错返回 False（让调用方继续往下走）。"""
        if err is None:
            return False
        S = self.S
        self.status_var.set(S["st_ready"])   # 状态栏还停在「正在读取…」：收回来
        if isinstance(err, ValueError):      # 自定义章节正则写坏了
            messagebox.showerror(S["d_re_bad"], str(err))
        else:
            messagebox.showerror(S[key], str(err))
        return True

    async def _export_tree_job(self, b, full, outdir):
        """协程：算报告 + 写文件（都是阻塞活），写好后回主线程收尾。"""
        S = self.S
        try:
            chapters, ck, gone, idx = self._chap_final(b, full)
            titles = [t for t, _body in chapters]
            total = sum(len(x[1]) for x in chapters)
            head = (S["tr_book"].format(b["title"] or b["name"]),
                    S["tr_src"].format(b["path"]),
                    S["tr_split"].format(len(chapters), "{:,}".format(total),
                                         ck["levels"]),
                    S["tr_check"].format(ck["summary"]))
            body = await core.run_io(core.chapter_tree_report, titles, ck, head,
                                       lang=self.lang)
            name = os.path.splitext(b["name"] or os.path.basename(b["path"]))[0]
            bad = '\\/:*?"<>|'
            name = "".join("_" if c in bad else c for c in name).strip() or "book"
            # 统一成同一套分隔符：输出目录可能是 C:/a/b，拼上文件名会变成 C:/a/b\x.txt
            outdir = os.path.normpath(outdir)
            out = os.path.normpath(os.path.join(outdir,
                                                name + S["tree_suffix"] + ".txt"))
            await core.run_io(os.makedirs, outdir, exist_ok=True)
            await core.write_text_crlf_async(out, body)
        except Exception as e:
            self.ui_call(messagebox.showerror, S["d_export_fail"], str(e))
            return
        self.ui_call(self._tree_exported, b, chapters, ck, gone, idx, out)

    def _tree_exported(self, b, chapters, ck, gone, idx, out):
        """主线程：日志 + 按需补表格 + 提示。"""
        S = self.S
        # 底部章节列表还是空的（没先点「试分章节」），或者展示的是别的书：顺手把这次
        # 切出来的结果列出来，免得导出了文件、界面上却一片空白看不出切成了什么
        if (not self.tv_chap.get_children()
                or (not getattr(self, "_chap_batch", False)
                    and getattr(self, "_chap_view_path", None) != b["path"])):
            self._fill_chap_table(b, chapters, ck, gone, idx)
        self.log(S["log_tree_export"].format(out))
        messagebox.showinfo(S["d_export_ok"], S["d_export_ok_msg"].format(out))

    def on_chap_double(self, evt=None):
        """双击一行：批量列表 → 切到这本书的单本试分；单本列表 → 看这一章正文。"""
        S = self.S
        iid = ""
        if evt is not None:
            iid = self.tv_chap.identify_row(evt.y)
        if not iid:
            sel = self.tv_chap.selection()
            iid = sel[0] if sel else ""
        if not iid:
            return
        if not getattr(self, "_chap_batch", False):
            # 行序就是章节在 _chap_final 结果里的序（同名章靠行序区分，不看标题）
            try:
                pos = int(self.tv_chap.index(iid))
            except (ValueError, tk.TclError):
                return
            self.show_chap_content(pos)
            return
        b = (getattr(self, "_chap_rows", None) or {}).get(iid)
        if not b:
            return
        if self.busy:
            if not getattr(self, "_chap_running", False):
                return          # 跑的是导出/清洗等别的任务：等它跑完再双击
            # 批量试分还没跑完：先停下（后台线程按 cancel 收尾），等 on_done 把任务
            # 彻底停稳、队列里剩下的行都回填完之后，再切到单本试分 —— 否则边跑边
            # 换表，批量结果会继续插进单本列表里。
            self._pending_chap_jump = b
            self.cancel = True
            self.status_var.set(S["stopping"])
            self.log(S["log_chap_jump_stop"].format(
                b["title"] or os.path.splitext(b["name"])[0]))
            return
        self._chap_jump_to(b)

    def _chap_jump_to(self, b):
        """切到这本书的单本试分：下拉框同步 + 按单本流程切章（传书对象，防串台）。

        双击进来的书可能不在①书库的勾选里（下拉只列勾选的书），所以规则输入框
        直接按这本书对齐，不走 picked_book() —— 那个找不到时会回退到勾选首本，
        会把别的书的「本书规则」显示到这一本上。
        """
        self.chap_pick_text.set(b["title"] or os.path.splitext(b["name"])[0])
        self.store_book_re()                 # 先把上一步的编辑写回原来的书
        self._re_book = b
        self.book_re_var.set(b.get("book_re") or "")
        self.refresh_re_state()
        self.preview_chap(b)

    def _chap_add_sig(self, b):
        """手工章节的指纹：新建/改名/删掉都会变，用来作废切分缓存。"""
        return tuple((r["line"], r["title"])
                     for r in core.manual_records(b.get("chap_add")))

    def _chap_cache_get(self, b, custom):
        """能复用的切分缓存：同一本、同一正则、同一语言、同一批手工章节。"""
        cache = getattr(self, "_chap_cache", None)
        if (cache and cache.get("path") == b["path"]
                and cache.get("lang") == self.lang
                and cache.get("custom") == custom
                and cache.get("add") == self._chap_add_sig(b)
                and "starts" in cache):
            return cache
        return None

    def _chap_cache_put(self, b, custom, full, starts, text):
        self._chap_cache = {"path": b["path"], "custom": custom, "lang": self.lang,
                            "full": full, "starts": starts, "text": text,
                            "add": self._chap_add_sig(b)}

    def show_chap_content(self, pos=None, row=None, book=None, allow_create=True,
                          expect=None):
        """双击章节 / 已清洗内容 → 打开逐行正文窗口并定位。

        pos 是章节下标（章节列表用）；row 是 0 基**原文**行号（已清洗内容
        用，对应关系见 core.clean_text 的 src / orig）；expect 是那条清理
        明细的文本，行号对不上时按它在原文里兜底查找；book 明确指定书，避免
        清洗页误用分章页残留的 _chap_view_book；allow_create=False 时窗口
        底栏不出现「创建章节」。

        预览始终显示未经清洗的原文；切分仍用清洗后正文，章节起点已在
        _chap_build_async 里换回原文行。窗口只渲染目标位置上下若干行，
        滚动时再向上/下补，避免整本书一次性插进 Text。
        原文与切分走切分缓存；没有缓存就在后台协程里现切（读盘 + 清洗 +
        正则切分都不占主线程），算好再开窗 —— 双击不会把窗口冻住。
        """
        S = self.S
        b = book or self._chap_view_book or self.picked_book()
        if not b:
            messagebox.showinfo(S["d_no_sel"], S["d_no_sel_msg"])
            return
        if pos is None:
            pos = 0
        custom = self._re_for(b, self.custom_re.get().strip() or None)
        cache = self._chap_cache_get(b, custom)
        if cache:
            self._open_reader(b, cache["full"], cache["starts"], cache["text"], pos,
                              row=row, allow_create=allow_create, expect=expect)
            return
        # 数据没预加载好：仍走同一条后台切分路径，算完回主线程再定位。
        # row/expect 必须连同加载结果一起回传，不能在加载前拿旧 starts 先算。
        self.load_chap_data(
            b, lambda full, _c, starts, text, err:
            self._reader_loaded(b, pos, row, allow_create, expect,
                                full, starts, text, err),
            "reader")

    def _reader_loaded(self, b, pos, row, allow_create, expect, full, starts,
                       text, err):
        if self._chap_error(err, "d_chap_fail"):
            return
        self._open_reader(b, full, starts, text, pos, row=row,
                          allow_create=allow_create, expect=expect)

    def _open_reader(self, b, full, starts, text, pos, row=None, allow_create=True,
                     expect=None):
        """主线程：按完整切分结果开正文窗口（删章只改目录，起始行按下标取）。"""
        S = self.S
        if not full or not starts or not text:
            return
        _chapters, _ck, _gone, idx = self._chap_final(b, full)
        starts = [starts[i] for i in idx]
        note = None
        if row is not None:
            # 预览拿到的 text 是原文；原始行号优先直接信，文件被改过/记录过期
            # 时按明细内容就近兜底，并把「已偏移/只能估计」写在右上角。
            try:
                row, state = core.locate_source_line(
                    text.splitlines(), int(row) + 1, expect or "")
            except (TypeError, ValueError):
                row, state = 0, "guess"
            if state == "shifted":
                note = S["chap_locate_shifted"]
            elif state == "guess":
                note = S["chap_locate_guess"]
            # 行定位以「删章之后仍在目录里的起始行」为准：目标行落在被删章里时，
            # 二分自然会落到并入后的相邻章，不会指到不存在的下标。
            pos = max(0, bisect.bisect_right(starts, row) - 1)
        pos = min(max(int(pos), 0), len(starts) - 1)
        # 同一时间只留一个正文窗口：再双击直接换成新的一章，不堆一屏子窗口
        old = getattr(self, "_chap_win", None)
        if old is not None:
            try:
                old._close()
            except Exception:
                pass
        try:
            self._chap_win = ChapterReader(
                self.root, b, text, starts, pos, S,
                on_create=self.create_chapter if allow_create else None,
                show_create=allow_create, row=row)
            if note:
                self._chap_win._hint(note, MUTED)
        except tk.TclError:
            self._chap_win = None

    def create_chapter(self, b, line, title, orig, rows):
        """正文预览里「创建章节」：把第 line 行当标题行，新建一章。

        line 是预览里那一行的原文行号（0 基），orig 是它当时的原文，rows 是
        全书行数 —— 三个一起记进索引：清洗规则一改行号会平移，靠 orig 才能
        重新对位（见 core.manual_lines）。确认后立刻落盘、重刷章节列表与
        章节树，预览窗口由调用方关闭。返回 True 表示已建好。
        """
        name = (title or "").strip()
        if not name:
            return False
        # 主线程先把参数取好（tk 变量只能在主线程读），再看有没有可复用的旧切分
        p_old = self._chap_params(b)
        cache = self._chap_cache_get(b, p_old["custom"])
        old = ([(t, bd, s) for (t, bd), s in zip(cache["full"], cache["starts"])]
               if cache else None)
        rec = _manual_rec(line, name, orig, rows)
        adds = [r for r in core.manual_records(b.get("chap_add"))
                if r["line"] != rec["line"]]  # 同一行只留一条：再建一次就是改名
        adds.append(rec)
        b["chap_add"] = core.manual_records(adds)
        p_new = {"custom": p_old["custom"], "rules": p_old["rules"],
                 "adds": core.manual_records(adds)}
        # 「建章」要按新记录重切一整本：几十万字不能压在界面线程上，交后台
        # 协程算，算完回主线程落盘 + 重刷（窗口已经在调用方那边关掉了）。
        self.run_bg(self._create_chapter_job(b, line, name, p_old, p_new, old), "chap")
        return True

    async def _create_chapter_job(self, b, line, name, p_old, p_new, old):
        S = self.S
        try:
            if old is None:   # 没有缓存：先按「建章前」的记录切一遍，删章下标才对得上
                full_old, _c, starts_old, _t = await self._chap_build_async(b, p_old)
                old = [(t, bd, s) for (t, bd), s in zip(full_old, starts_old)]
            full, custom, starts, text = await self._chap_build_async(b, p_new)
        except Exception as e:
            self.q.put(("log", S["log_chap_book_fail"].format(1, 1, name, e)))
            return
        new = [(t, bd, s) for (t, bd), s in zip(full, starts)]
        self.ui_call(self._chapter_created, b, line, name, custom, full, starts,
                     text, old, new)

    def _chapter_created(self, b, line, name, custom, full, starts, text, old, new):
        """主线程：删章下标整体平移 → 缓存 → 落盘 → 重刷列表与章节树。"""
        S = self.S
        if b.get("chap_del"):
            b["chap_del"] = _remap_del(old, new, {int(x) for x in b["chap_del"]})
        self._chap_cache_put(b, custom, full, starts, text)
        self._save_books_index()      # 立刻落盘：重开程序仍然认这一章
        self._chap_refresh(b)         # 列表 + 章节树 + 校验栏一起重刷
        self.log(S["log_chap_add"].format(b["title"] or b["name"],
                                          int(line) + 1, name,
                                          len(self.tv_chap.get_children())))

    def preview_chap(self, book=None):
        """试分章节：规则与读盘都交给后台协程，算完再填表（界面不冻）。

        结果写进切分缓存：删章重刷 / 导出章节树 / 正文预览都不必再读盘切一遍
        （换书/换正则/换语言/换手工章节后自动失效）。

        点击后立刻把「试分章节 / 试分全部选中」两个按钮一起置灰（_set_chap_trying），
        算完不论成功失败都在 _preview_chap_ready 的 finally 里恢复；这里的
        busy / _chap_trying 判断是第二道闸，用来挡住双击、菜单等绕过按钮的入口。
        """
        S = self.S
        b = book or self.picked_book()
        if not b:
            messagebox.showinfo(S["d_no_sel"], S["d_no_sel_msg"])
            return
        if self.busy or self._chap_trying:
            # 按钮已置灰，正常点不到；双击章节行等旁路会走到这里 —— 给一行状态提示，
            # 免得用户以为是程序没反应
            self.status_var.set(S["st_chap_busy"])
            return                      # 已有任务在跑：不叠第二次切分
        self._chap_cols(False)
        self._set_chap_trying(True)     # 立即置灰：防连点叠任务、结果互相覆盖
        try:
            self.load_chap_data(
                b, lambda full, custom, starts, text, err:
                self._preview_chap_ready(b, full, custom, starts, text, err), "chap")
        except Exception as e:          # noqa: BLE001 —— 任务都没提交出去（循环已关）
            # 这种情况回调永远不会来，必须在这里把按钮与状态栏还原
            self._set_chap_trying(False)
            self.status_var.set(S["st_ready"])
            messagebox.showerror(S["d_chap_fail"], str(e))

    def _preview_chap_ready(self, b, full, custom, starts, text, err):
        """单本试分回到主线程：填表，并在任何情况下恢复两个试分按钮。

        成功（填表完成）、失败（正则写坏 / 读盘失败，_chap_error 弹提示）、
        以及填表自身抛异常，三条路径都要走到 finally —— 否则按钮会永久停在
        置灰状态，用户只能重启程序。
        """
        try:
            if self._chap_error(err, "d_chap_fail"):
                return
            chapters, ck, gone, idx = self._chap_final(b, full)
            self._chap_cache_put(b, custom, full, starts, text)
            self._fill_chap_table(b, chapters, ck, gone, idx)
        finally:
            self._set_chap_trying(False)

    def _fill_chap_table(self, b, chapters, ck, gone=0, idx=None):
        """把单本试分结果写进底部表格 + 汇总行（「试分章节」与「导出章节树」共用）。

        idx 是每行在完整切分结果里的下标（删章按它记，不看标题）。
        """
        S = self.S
        self._chap_cols(False)
        for i in self.tv_chap.get_children():
            self.tv_chap.delete(i)
        self._chap_view_path = b["path"]  # 表格里当前展示的是哪本书
        self._chap_view_book = b
        self._chap_row_index = {}  # 行 → 完整切分结果里的下标
        # 校验：异常章整行标红并在「校验」栏写原因，正常的照原样显示；
        # 二级以上（含）的章节树，上级章节（非最里层）在校验栏标出自己处在第几级
        marks, lvmap = ck["marks"], ck["lv"]
        depths = ck.get("depths") or {}
        # 表格最多列 2000 章：几千章的书一次性插进 Treeview 会卡十来秒，
        # 而且没人会滚动到 2000 行之后找；超出的部分只在汇总行注明（导出不受影响）
        cap = 2000
        for i, (t, body) in enumerate(chapters[:cap], 1):
            msg = marks.get(i)
            lv = lvmap.get(i)
            # 上级章节连「正常」也带上级别：第1级 正常 / 第1级 第2章缺失/顺序错误
            text = msg or ck["ok"]
            if lv:
                text = S["chap_ck_lv"].format(lv) + " " + text
            # 按章节树层级缩进：部 → 卷 → 章 逐级右移，嵌套关系一眼可见
            # （多级标题在切分时已拆成独立条目，这里只需按深度缩进）
            depth = depths.get(i) or 1
            shown = ("    " * (depth - 1) + t) if depth > 1 else t
            iid = self.tv_chap.insert("", "end", tags=("bad",) if msg else (),
                                      values=(i, shown, "{:,}".format(len(body)), text))
            self._chap_row_index[iid] = idx[i - 1] if idx else i - 1
        total = sum(len(x[1]) for x in chapters)
        # 汇总行带上「已删除 N 章」，免得用户以为是自己把书切坏了
        self.chap_var.set(S["chap_sum"].format(b["title"], len(chapters), "{:,}".format(total))
                          + (S["chap_ck_bad"].format(ck["bad"]) if ck["bad"] else "")
                          + (S["chap_del_sum"].format(gone) if gone else "")
                          + (S["chap_trunc"].format(cap) if len(chapters) > cap else "")
                          + S["chap_read_hint"])
        self._set_book_chaps(b, len(chapters))  # 写回书籍状态 → ① 书库「章节」列同步
        # 日志给全本书的章节树概况：多少级、多少章（章数就是切出的章数）
        self.log("《%s》试分 %d 章%s%s" % (b["title"], len(chapters),
                                         S["chap_tree"].format(ck["levels"]),
                                         S["chap_ck_bad"].format(ck["bad"]) if ck["bad"] else ""))
        self.sync_chap_jump()  # 表里重新有了异常行：底栏「跳转异常位置」随之开关
        self.status_var.set(S["st_ready"])   # 「正在读取…」到这里结束

    def _chap_bad_rows(self):
        """列表里当前标红的行，按显示顺序：单本=校验异常章，批量=校验异常书。

        红行就是「章节树异常」的唯一来源（_fill_chap_table / 批量回填都只给
        异常行打 bad 标签），所以按钮的可用状态与它一一对应。
        """
        tv = getattr(self, "tv_chap", None)
        if tv is None:
            return []
        out = []
        for iid in tv.get_children():
            tags = tv.item(iid, "tags") or ()
            if "bad" in tags:
                out.append(iid)
        return out

    def sync_chap_jump(self):
        """按列表里现存的异常行刷新按钮：有异常且不在后台任务中才可点，清完自动置灰。"""
        btn = getattr(self, "btn_chap_jump", None)
        rows = self._chap_bad_rows()
        on = bool(rows) and not getattr(self, "busy", False)
        if btn is not None:
            btn.configure(state="normal" if on else "disabled")
        last = getattr(self, "_chap_bad_last", "")
        if not on:
            self._chap_bad_last = ""       # 没有异常可跳：游标归零
        elif last and last not in rows:
            self._chap_bad_last = ""       # 上次跳的那行已修好/被移除：下次从首个开始

    def jump_chap_bad(self):
        """滚动到下一个异常位置；到末尾后回到首个异常，可一直循环。"""
        tv = getattr(self, "tv_chap", None)
        if tv is None:
            return
        rows = self._chap_bad_rows()
        if not rows:
            self.sync_chap_jump()
            return
        last = getattr(self, "_chap_bad_last", "")
        try:
            i = rows.index(last) if last else -1
        except ValueError:
            i = -1                        # 上次那行已经不在表里：从头开始
        iid = rows[(i + 1) % len(rows)]
        self._chap_bad_last = iid
        # 选中 + 聚焦：跳到哪一行一眼可见；yview(iid) 把它滚到列表顶部，
        # 靠末尾的行由 Treeview 自动贴底（滚不过去就退回 see，至少保证可见）。
        try:
            tv.selection_set(iid)
            tv.focus(iid)
            tv.yview(iid)
        except tk.TclError:
            pass
        tv.see(iid)

    def popup_chap(self, event):
        """分章列表右键菜单：删除选中的这一章（只作用于当前这本书）。"""
        S = self.S
        if getattr(self, "_chap_batch", False):
            return  # 批量试分的一行是一本书，没有单章可删
        row = self.tv_chap.identify_row(event.y)
        if not row:
            return
        self.tv_chap.selection_set(row)
        # 标题列按层级缩进过：确认框/日志里用去掉缩进的原标题
        title = (self.tv_chap.set(row, "title") or "").strip()
        # 认表格里正在展示的那本书：下拉框可能已经切到别的书但没重试分，
        # 直接按下拉框取会把这章记到另一本书头上
        b = self._chap_view_book or self.picked_book()
        idx = (getattr(self, "_chap_row_index", None) or {}).get(row)
        if not b or not title or idx is None:
            return
        m = tk.Menu(self.root, tearoff=0, **menu_kwargs())
        m.add_command(label=S["m_chap_del"],
                      command=lambda: self.del_chapter(b, idx, title))
        if b.get("chap_del"):
            m.add_separator()
            m.add_command(label=S["m_chap_del_undo"],
                          command=lambda: self.undel_chapters(b))
        m.tk_popup(event.x_root, event.y_root)

    def del_chapter(self, b, idx, title):
        """把一章从目录里去掉（正文并进邻章）：只记下标，源文件一个字都不动。

        按下标（不是标题）记，同名章节不会一起被删。
        """
        S = self.S
        book = b["title"] or os.path.splitext(b["name"])[0]
        # 只剩一条目录时删了就没地方承载正文了（并进邻章也无邻章可并）
        if len(self.tv_chap.get_children()) <= 1:
            messagebox.showinfo(S["d_chap_del"], S["d_chap_del_last"],
                                parent=self.root)
            return
        if not messagebox.askyesno(S["d_chap_del"],
                                   S["d_chap_del_msg"].format(book, title),
                                   parent=self.root):
            return
        dels = {x for x in (b.get("chap_del") or [])
                if isinstance(x, int) and not isinstance(x, bool)}
        dels.add(int(idx))
        b["chap_del"] = sorted(dels)
        self._save_books_index()  # 与「修改书名」一致：立刻落盘，重开仍在
        # 章数要等表格重刷完才知道（可能还要后台重切一遍），日志放回调里
        self._chap_refresh(b, lambda left: self.log(
            S["log_chap_del"].format(title, left)))

    def undel_chapters(self, b):
        """恢复本书被删除的全部章节（源文件本来就完好，只是被清单挡住了）。"""
        S = self.S
        n = len(b.get("chap_del") or [])
        if not n:
            return
        b.pop("chap_del", None)
        self._save_books_index()
        self._chap_refresh(b)
        self.log(S["log_chap_del_undo"].format(b["title"] or b["name"], n))

    def _chap_refresh(self, b, done=None):
        """按最新删除记录重刷底部表格：有缓存就复用，没有就后台重切一遍。

        done(章节数) 在表格刷完之后回主线程调用（删章日志要等新的章数出来）；
        走后台的那条路返回 None，缓存的这条路直接返回章节数。
        """
        cache = self._chap_cache_get(
            b, self._re_for(b, self.custom_re.get().strip() or None))
        full = cache.get("full") if cache else None
        if full is None:
            self.load_chap_data(b, lambda f, c, s, t, err:
                                self._chap_refreshed(b, f, c, s, t, err, done))
            return None
        chapters, ck, gone, idx = self._chap_final(b, full)
        self._fill_chap_table(b, chapters, ck, gone, idx)
        if done is not None:
            done(len(chapters))
        return len(chapters)

    def _chap_refreshed(self, b, full, custom, starts, text, err, done):
        if self._chap_error(err, "d_chap_fail"):
            return
        self._chap_cache_put(b, custom, full, starts, text)
        chapters, ck, gone, idx = self._chap_final(b, full)
        self._fill_chap_table(b, chapters, ck, gone, idx)
        if done is not None:
            done(len(chapters))

    def _save_books_index(self):
        """书籍字典里改了内容（删章 / 分章规则）就立刻落盘索引，下次打开仍生效。"""
        self._idx_dirty = False
        d = self.dir_var.get().strip()
        if d and os.path.isdir(d):
            self.save_index_now(d)

    def _chap_cols(self, batch):
        """分章表格列头：False=单本预览(章序/标题/字数/校验)，True=批量试分(序号/书名/章节/校验)。"""
        S = self.S
        self.tv_chap.heading("no", text="#")
        self.tv_chap.heading("title", text=S["col_c_book"] if batch else S["col_chap_title"])
        self.tv_chap.heading("chars", text=S["col_c_chaps"] if batch else S["col_chars"])
        self.tv_chap.heading("check", text=S["col_chap_check"])
        self.tv_chap.column("title", width=px(320) if batch else px(420))
        self.tv_chap.column("chars", width=px(140) if batch else px(100))
        self.tv_chap.column("check", width=px(170) if batch else px(240))
        self._chap_batch = batch

    def preview_chap_all(self):
        """批量试分：对书库中所有勾选的书籍逐本切章，结果按 序号/书名/章节 列出。

        与「导出分发」一致：真实切章放到后台线程，进度经队列回传主线程，
        底栏 status_var 实时刷新，运行日志逐本输出一行；「停止」按钮可中断。

        两个试分按钮在这里由 set_busy(True) 一起置灰（批量本身就要锁住整条
        任务链），任务收尾的 on_done 统一 set_busy(False) 恢复；万一任务没能
        提交出去（事件循环已关闭），由本方法的 except 兜底回滚，不让界面卡在
        「忙碌」状态。
        """
        S = self.S
        sel = [b for b in self.books if b["sel"]]
        if not sel:
            messagebox.showinfo(S["d_no_sel"], S["d_no_sel_msg"])
            return
        if self.busy or self._chap_trying:
            # 与单本试分同理：按钮已灰，走到这里说明是从别的入口来的，给一行提示
            self.status_var.set(S["st_chap_busy"])
            return
        # 正则/清洗规则必须在主线程预取：tk 变量在线程内读取会 RuntimeError
        custom = self.custom_re.get().strip() or None
        rules = self._chap_rules()   # 批量试分同样忽略「插图链接校验」，不联网
        try:
            core.split_chapters("", custom)  # 空文本秒过，仅校验自定义正则语法
        except ValueError as e:
            messagebox.showerror(S["d_re_bad"], str(e))
            return
        self._chap_cols(True)
        for i in self.tv_chap.get_children():
            self.tv_chap.delete(i)
        self._chap_rows = {}  # 行 → 书：双击回填单本试分用
        self._pending_chap_jump = None   # 新一轮批量试分：清掉上一轮的待跳转
        self.sync_chap_jump()  # 表已清空：先置灰，跑完再按异常行恢复（见 set_busy）
        self._chap_running = True        # 供双击判断「是不是批量试分在跑」
        self.set_busy(True)
        self.cancel = False
        self.status_var.set(S["prog_chap"].format(0, len(sel), sel[0]["title"]))
        self.log(S["log_chap_start"].format(len(sel), len(rules),
                                            custom or S["log_chap_builtin"]))
        try:
            self.run_bg(self.chap_worker(sel, custom, rules), "chap")
        except Exception as e:          # noqa: BLE001 —— 事件循环已关闭 / 提交失败
            # 提交失败就不会有 on_done 收尾：这里把忙碌态、进度与两个按钮都还原，
            # 否则界面会一直显示「试分中」且按钮永久置灰
            self._chap_running = False
            self.set_busy(False)
            self.prog_var.set(0)
            self.status_var.set(S["st_ready"])
            messagebox.showerror(S["d_chap_fail"], str(e))

    async def chap_worker(self, sel, custom, rules):
        """批量试分：逐本切章，读盘与切分都在线程池里做，结果经队列回填表格。"""
        S = self.S
        # 空串（而不是 None）传给 _re_for：协程里不许回落到读 tk 变量
        custom = custom or ""
        total = len(sel)
        ok_n = sum_n = bad = ck_bad = 0
        try:
            for i, b in enumerate(sel, 1):
                if self.cancel:
                    break
                name = b["title"] or os.path.splitext(b["name"])[0]
                self.q.put(("prog", (i - 1, total,
                                     S["prog_chap"].format(i, total, name))))
                try:
                    adds = core.manual_records(b.get("chap_add"))
                    text = b.get("_clean")
                    src = b.get("_clean_src") if text is not None else None
                    raw = None
                    if text is None:
                        raw = await core.load_text_async(b["path"])
                        if rules:
                            st = {}
                            text, _r = await core.clean_text_async(
                                raw, rules, st, self.custom_rules,
                                protect_lines=_chap_protect(adds),
                                want_src=bool(adds),
                                skip_lines=self.clean_skip_lines(b))
                            src = st.get("src") if adds else None
                        else:
                            text = raw
                            src = list(range(1, len(text.splitlines()) + 1))
                    elif adds and not src:
                        # 旧快照没有行号映射：读一遍原文，至少让内容兜底有原文行
                        raw = await core.load_text_async(b["path"])
                    if src and len(src) != len(text.splitlines()):
                        src = None
                    # 本书有自己的规则就用自己的；规则变了先作废旧的删章下标
                    re_used = self._re_for(b, custom)
                    self._chap_rule_sync(b, re_used, save=False)
                    full = await core.split_chapters_async(
                        text, re_used,
                        core.manual_lines(
                            adds, text, src=src,
                            raw_lines=raw.splitlines() if raw is not None else None))
                    # 手动删掉的章只去掉目录条目（正文并进邻章），批量章数与导出一致
                    chapters, _kept = self._chap_apply_del(b, full)
                    gone = len(full) - len(chapters)
                    ck = core.check_chapters([t for t, _body in chapters], self.lang)
                except Exception as e:
                    bad += 1
                    self.q.put(("log", S["log_chap_book_fail"].format(i, total, name, e)))
                    continue
                ok_n += 1
                sum_n += len(chapters)
                if ck["bad"]:
                    ck_bad += 1
                # 主线程写回章数 + 追加结果行（批量只给汇总，不列每章详情）
                self.q.put(("chaprow", (ok_n, b, len(chapters), ck["summary"], ck["bad"])))
                # 日志带本书的章节树概况：多少级、多少章（章数由 {3} 给出）
                self.q.put(("log", S["log_chap_per_book"].format(
                    i, total, name, len(chapters), "{:,}".format(len(text)))
                            + S["chap_tree"].format(ck["levels"])
                            + (S["chap_del_sum"].format(gone) if gone else "")))
        finally:
            self.q.put(("prog", (total, total, S["prog_done"])))
            self.q.put(("done", ("chap", ok_n, sum_n, bad, self.cancel, ck_bad)))
