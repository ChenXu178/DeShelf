# -*- coding: utf-8 -*-
"""jzui.app.library

职责
    书库页：扫描入库、表格刷新、勾选与重复项标记、元信息编辑、索引加载与保存、清单导出。
不负责
    不做清洗与分章；需要清洗时只提供 selected_books 之类的数据入口。
依赖
    依赖 core.scan / core.store / core.textio 的协程版、jzui.uiutil 的名字安全化。
公开接口
    LibraryMixin（28 个方法，全部经 self 调用；本文件不导出模块级函数）
共享状态
    字段一律在 AppBase.__init__ 里建立；本 mixin 只读取/更新，不自建同名属性。
维护提示
    所有耗时动作都走 self.run_bg + 协程版接口，禁止在界面线程里直接读整本；索引写入一律经 save_index_now（它带脏标记合并，避免每改一行就写盘）。
"""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import core
import os
import subprocess
import time
from ..i18n import fmt_count
from ..palette import BG, FONT, FONT_S, MUTED, menu_kwargs
from ..uiutil import _SCALE, _center_win, px
from collections import Counter

class LibraryMixin:
    """书库页：入库、选择、索引与清单导出。

    本类只做方法聚合，实例状态全部来自 AppBase。
    """

    def add_book(self, info):
        idx = len(self.books)
        info.setdefault("chapters", -1)  # 章数字段：-1 = 尚未试分
        # 重新扫描会重建书目：把之前记下的「排除清洗」按源文件接回来，
        # 不然用户辛苦排除的行一扫就全没了（记录见 exclude_clean_line）
        keep = getattr(self, "_keep_skip", None)
        if keep and not info.get("clean_skip"):
            old = keep.get(os.path.normcase(info.get("path") or ""))
            if old:
                info["clean_skip"] = list(old)
        self.books.append(info)
        rel = info.get("rel", os.path.basename(info["path"]))
        self.tv.insert("", "end", iid=str(idx), values=(
            "✓" if info["sel"] else "", info["title"], info["author"],
            fmt_count(info["chars"], self.lang), info["enc"], self.chap_cell(info),
            core.human_size(info["size"]), rel))
        self.refresh_info()

    def refresh_info(self):
        n = len(self.books)
        m = sum(1 for b in self.books if b["sel"])
        d = self.dup_count()
        s = self.S["lib_info"].format(n, m)
        if d:
            s += self.S["lib_info_dup"].format(d)
        self.info_var.set(s)
        self._refresh_cover_btn()  # 勾选变了，封面按钮上的「已设置 N 本」跟着变
        # 批量清洗页的「预览书籍」与分章页的「试分书籍」都跟着①书库的勾选走
        # （界面还没建好时跳过）
        if hasattr(self, "cb_clean"):
            self._fill_clean_pick()
        if hasattr(self, "cb_chap"):
            self._fill_chap_pick()

    def chap_cell(self, b):
        """书库「章节」列的显示值：未试分显示 -，试分后显示已切出的章数。

        章数唯一来源是书籍字典的 chapters 字段（scan_file 预置 -1），
        ③ 分章页试分后写回这里，① 书库列表据此渲染，两页共用同一份状态。
        """
        try:
            n = int(b.get("chapters", -1))
        except (TypeError, ValueError):
            n = -1
        return str(n) if n >= 0 else "-"

    def _set_book_chaps(self, b, n):
        """把试分结果写回书籍状态，并即时刷新①书库对应行的「章节」单元格。"""
        b["chapters"] = n
        try:
            iid = str(self.books.index(b))
        except ValueError:
            return
        if self.tv.exists(iid):
            self.tv.set(iid, "chap", self.chap_cell(b))

    def refresh_chap_col(self):
        """按 books 快照重灌全部「章节」单元格（切回①书库时与分章页对齐）。"""
        for i, b in enumerate(self.books):
            iid = str(i)
            if self.tv.exists(iid):
                self.tv.set(iid, "chap", self.chap_cell(b))

    def reload_rows(self):
        """按 books 快照整表重灌（批量清洗改 chars 后刷新书库列表）。"""
        for row in self.tv.get_children():
            self.tv.delete(row)
        for i, b in enumerate(self.books):
            self.tv.insert("", "end", iid=str(i), values=(
                "✓" if b["sel"] else "", b["title"], b["author"],
                fmt_count(b["chars"], self.lang), b["enc"], self.chap_cell(b),
                core.human_size(b["size"]), b.get("rel", os.path.basename(b["path"]))))
        if hasattr(self, "cb_clean"):
            self._fill_clean_pick()  # 书名/勾选/书单变了，清洗页下拉跟着对齐
        if hasattr(self, "cb_chap"):
            self._fill_chap_pick()   # 分章页「试分书籍」同一套规则

    def dup_count(self):
        c = Counter(b["md5"] for b in self.books)
        return sum(v for v in c.values() if v > 1)

    def toggle_row(self, event):
        row = self.tv.identify_row(event.y)
        if not row:
            return
        b = self.books[int(row)]
        b["sel"] = not b["sel"]
        self.tv.set(row, "sel", "✓" if b["sel"] else "")
        self.refresh_info()

    def set_all(self, val):
        for i, b in enumerate(self.books):
            b["sel"] = val
            self.tv.set(str(i), "sel", "✓" if val else "")
        self.refresh_info()

    def invert_sel(self):
        for i, b in enumerate(self.books):
            b["sel"] = not b["sel"]
            self.tv.set(str(i), "sel", "✓" if b["sel"] else "")
        self.refresh_info()

    def sel_dup(self):
        S = self.S
        c = Counter(b["md5"] for b in self.books)
        dups = {k for k, v in c.items() if v > 1}
        if not dups:
            messagebox.showinfo(S["d_no_dup"], S["d_no_dup_msg"])
            return
        for i, b in enumerate(self.books):
            b["sel"] = b["md5"] in dups
            self.tv.set(str(i), "sel", "✓" if b["sel"] else "")
        self.refresh_info()
        self.log(S["log_dup_sel"].format(sum(1 for b in self.books if b["sel"])))

    def popup(self, event):
        S = self.S
        row = self.tv.identify_row(event.y)
        if not row:
            return
        self.tv.selection_set(row)
        b = self.books[int(row)]
        m = tk.Menu(self.root, tearoff=0, **menu_kwargs())
        m.add_command(label=S["m_open_loc"],
                      command=lambda: self.open_folder(b["path"]))
        m.add_command(label=S["m_open_note"],
                      command=lambda: self.open_file(b["path"]))
        m.add_separator()
        m.add_command(label=S["m_edit_title"],
                      command=lambda: self.edit_book_meta(b, "title"))
        m.add_command(label=S["m_edit_author"],
                      command=lambda: self.edit_book_meta(b, "author"))
        m.add_separator()
        m.add_command(label=S["m_copy_path"],
                      command=lambda: self.copy_path(b["path"]))
        m.add_separator()
        m.add_command(label=S["m_remove_book"],
                      command=lambda: self.remove_book(b))
        m.tk_popup(event.x_root, event.y_root)

    def edit_book_meta(self, b, field):
        """右键「修改书名 / 修改作者」：弹窗手动改一个字段。

        输入框预填当前识别结果；点「确定」（或回车）才写回书籍字典、列表单元格
        和 .deshelf_index.json，点「取消」/Esc/关窗保持原样。书名留空表示回退到
        文件名显示（导出时同样回退），作者留空表示未知。
        """
        S = self.S
        is_title = field == "title"
        label = S["col_title"] if is_title else S["col_author"]
        w = tk.Toplevel(self.root)
        w.title(S["d_edit_title"] if is_title else S["d_edit_author"])
        w.transient(self.root)
        w.configure(bg=BG)
        w.resizable(False, False)

        # 底栏先占位，正文再往上排（与程序内其他弹窗一致）
        bar = ttk.Frame(w)
        bar.pack(side="bottom", fill="x", padx=px(12), pady=px(10))
        got = {"val": None}

        var = tk.StringVar(value=b.get(field) or "")
        e = ttk.Entry(w, textvariable=var, font=FONT, width=42)
        e.pack(fill="x", padx=px(12), pady=(px(12), 0))
        tip = tk.Label(w, text=S["edit_hint_title"] if is_title else S["edit_hint_author"],
                       bg=BG, fg=MUTED, font=FONT_S, justify="left", anchor="w",
                       wraplength=px(360))
        tip.pack(fill="x", padx=px(14), pady=(px(6), px(4)))

        def _ok(_e=None):
            got["val"] = var.get().strip()
            w.destroy()

        ttk.Button(bar, text=S["d_ok"], style="Accent.TButton",
                   command=_ok).pack(side="right")
        ttk.Button(bar, text=S["d_cancel"], style="Soft.TButton",
                   command=w.destroy).pack(side="right", padx=px(6))
        e.bind("<Return>", _ok)
        w.bind("<Escape>", lambda _e: w.destroy())
        e.focus_set()
        e.select_range(0, "end")
        # 高度按内容实测：中英文提示行数不同，写死高度不是留白就是挤压
        w.update_idletasks()
        _center_win(w, 420, int(round(w.winfo_reqheight() / max(_SCALE, 0.01))))
        w.grab_set()
        self.root.wait_window(w)
        if got["val"] is None:
            return  # 取消：什么都不动
        val = got["val"]
        if val == (b.get(field) or ""):
            return  # 没改动：不写索引也不刷日志
        b[field] = val
        # 用 is 定位行号：dict == dict 可能在内容相同时命中别的书
        idx = next((i for i, x in enumerate(self.books) if x is b), -1)
        if idx >= 0 and self.tv.exists(str(idx)):
            self.tv.set(str(idx), field, val)
        d = self.dir_var.get().strip()
        if d and os.path.isdir(d):
            self.save_index_now(d)
        shown = val or (S["meta_untitled"] if is_title else S["meta_no_author"])
        self.status_var.set(S["st_meta_saved"].format(label, shown))
        self.log(S["log_meta_saved"].format(label, shown))

    def remove_book(self, b):
        """只从列表里移除，不动磁盘文件（手滑添加的文件靠这个收拾）。"""
        S = self.S
        try:
            self.books.remove(b)
        except ValueError:
            return
        self.reload_rows()
        self.mark_dup()
        d = self.dir_var.get().strip()
        if d and os.path.isdir(d):
            self.save_index_now(d)
        self.log(S["log_book_removed"].format(b.get("title") or b.get("path", "")))

    def open_folder(self, path):
        try:
            subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        except OSError:
            self.log(self.S["log_open_fail"].format(path))

    def open_file(self, path):
        try:
            os.startfile(path)
        except OSError:
            self.log(self.S["log_file_fail"].format(path))

    def copy_path(self, path):
        self.root.clipboard_clear()
        self.root.clipboard_append(path)

    def export_list(self):
        S = self.S
        if not self.books:
            return
        p = filedialog.asksaveasfilename(defaultextension=".csv",
                                         filetypes=[(S["csv_type"], "*.csv")],
                                         initialfile=S["csv_name"])
        if not p:
            return
        try:
            with open(p, "w", encoding="utf-8-sig", newline="") as f:
                f.write(S["csv_hdr"] + "\n")
                for b in self.books:
                    f.write('"%s","%s",%d,%s,%d,"%s"\n' % (
                        b["title"].replace('"', '""'), b["author"].replace('"', '""'),
                        b["chars"], b["enc"], b["size"], b.get("rel", "").replace('"', '""')))
            self.log(S["log_csv_ok"].format(p))
        except OSError as e:
            messagebox.showerror(S["d_export_fail"], str(e))

    def pick_files(self):
        """单独挑几个 txt 进书库，不必先选目录整目录扫（对齐网页版「选择 TXT 文件」）。"""
        S = self.S
        if self.busy:
            return
        ps = filedialog.askopenfilenames(
            title=S["d_pick_files"],
            filetypes=[(S["flt_txt"], "*.txt *.text"), (S["flt_all"], "*.*")])
        if not ps:
            return
        self.add_files(list(ps))

    def add_files(self, paths):
        """单独添加若干 txt（主线程入口）。

        改造前这一步在 GUI 线程里直接 scan_file（读整本 + 算 md5），选十几本大书
        就要卡好几秒；现在读盘交给协程，书条目经队列回主线程贴表，
        收尾（去重着色、落盘索引、状态栏）统一在 on_done 里做。
        """
        S = self.S
        root = self.dir_var.get().strip()
        if not root or not os.path.isdir(root):
            root = os.path.dirname(os.path.abspath(paths[0]))
            self.dir_var.set(root)
            self.log(S["log_root_fallback"].format(root))
        self.run_bg(self._add_files(list(paths), root), "add")

    async def _add_files(self, paths, root):
        """协程：逐个 scan_file（线程池里读盘），结果只往队列塞事件。"""
        S = self.S
        have = set()
        for b in self.books:
            try:
                have.add(os.path.normcase(os.path.abspath(b["path"])))
            except KeyError:
                pass
        added = skipped = 0
        try:
            for p in paths:
                ap = os.path.abspath(p)
                if os.path.normcase(ap) in have:
                    skipped += 1
                    continue
                try:
                    info = await core.scan_file_async(ap)
                except Exception as e:
                    self.q.put(("log", S["log_skip"].format(os.path.basename(p), e)))
                    skipped += 1
                    continue
                info["rel"] = os.path.relpath(ap, root)
                info["sel"] = True
                self.q.put(("book", info))     # 主线程 poll() → add_book
                have.add(os.path.normcase(ap))
                added += 1
        finally:
            self.q.put(("done", ("add", root, added, skipped)))

    def save_index_now(self, root):
        """立刻落盘索引：手动添加/删除书籍后，下次打开不用重扫也能看到。

        全局分章规则（所有书共用）写在顶层 chap_re，书条目里只留本书自己的
        book_re / chap_del，两者互不影响。_chap_re 这类下划线开头的字段是
        运行期状态（上次切分用的规则、清洗快照等），不写进索引。
        """
        self._idx_dirty = False
        try:
            core.save_index(root, {
                "root": root, "scanned": time.time(),
                "chap_re": self.custom_re.get().strip(),  # 全局规则：所有书共用
                "books": [{k: v for k, v in b.items()
                           if k != "path" and k != "_chap_re"}
                          for b in self.books]})
        except OSError:
            pass

    def do_scan(self, fresh=False):
        S = self.S
        d = self.dir_var.get().strip()
        if not d or not os.path.isdir(d):
            messagebox.showwarning(S["d_dir_invalid"], S["d_dir_invalid_msg"])
            return
        if self.busy:
            return
        if not fresh and self.load_index(d):
            return
        # 扫描会把书目重建成全新的字典：先把「排除清洗」按源文件码一份，
        # 扫到同一本书时由 add_book 接回去（扫完在 on_done 里清掉）
        self._keep_skip = {os.path.normcase(b["path"]): b["clean_skip"]
                           for b in self.books if b.get("clean_skip")}
        self.clear_books()
        self.set_busy(True)
        self.cancel = False
        self.log(S["log_scan_start"].format(d))
        self.run_bg(self.scan_worker(d), "scan")

    def clear_books(self):
        self.books = []
        for i in self.tv.get_children():
            self.tv.delete(i)
        self.refresh_info()

    async def scan_worker(self, root):
        """扫描目录：os.walk 与每本书的 scan_file 都在线程池里跑。

        结果照旧只往队列塞 ("log"/"book"/"prog")，主线程 poll() 消费；
        ("done", ...) 写在 finally 里，协程就算半路出错也不会把界面钉在忙碌态。
        """
        S = self.S
        got = 0
        total = 0
        try:
            files = await core.text_files_under_async(root)
            total = len(files)
            self.q.put(("log", S["log_found"].format(total)))
            for i, p in enumerate(files, 1):
                if self.cancel:
                    break
                try:
                    info = await core.scan_file_async(p)
                    info["rel"] = os.path.relpath(p, root)
                    self.q.put(("book", info))
                    got += 1
                except Exception as e:
                    self.q.put(("log", S["log_skip"].format(os.path.basename(p), e)))
                if i % 5 == 0 or i == total:
                    self.q.put(("prog", (i, total, S["prog_scan"].format(i, total))))
        finally:
            self.q.put(("done", ("scan", root, got, total)))

    def load_index(self, root):
        S = self.S
        data = core.load_index(root)
        books = data.get("books") or []
        if not books:
            return False
        # 全局分章规则存在索引顶层（所有书共用），打开书库时恢复回输入框；
        # 旧索引若把它塞进了书条目，按「本书规则」迁移，别污染全局规则
        if "chap_re" in data:
            self.custom_re.set(data.get("chap_re") or "")
        self._idx_dirty = False  # 刚读进来的东西不用再写回去
        self.clear_books()
        missing = 0
        for b in books:
            old_re = b.pop("chap_re", None)  # 旧字段：本书规则
            if old_re and not b.get("book_re"):
                b["book_re"] = old_re
            b.pop("chap_re_used", None)  # 旧字段：生效规则由 book_re/顶层 chap_re 算
            # 手工建章的记录（原文行号 + 章节名）：脏数据一律丢掉，别让切分崩
            adds = core.manual_records(b.pop("chap_add", None))
            if adds:
                b["chap_add"] = adds
            p = os.path.join(root, b.get("rel", ""))
            if not os.path.exists(p):
                missing += 1
                continue
            if int(os.path.getmtime(p)) != int(b.get("mtime", 0)) or os.path.getsize(p) != b.get("size"):
                b["stale"] = True
            b["path"] = p
            b.setdefault("sel", True)
            self.add_book(b)
        self.mark_dup()
        if not self.out_var.get():
            self.out_var.set(root.rstrip("\\/") + S["out_suffix"])
        stale_n = sum(1 for b in self.books if b.get("stale"))
        extra = S["log_idx_stale"].format(stale_n) if stale_n else ""
        self.log(S["log_idx_load"].format(
            len(self.books), time.strftime("%Y-%m-%d %H:%M", time.localtime(data.get("scanned", 0))), extra))
        if missing:
            self.log(S["log_idx_missing"].format(missing))
        return True

    def mark_dup(self):
        c = Counter(b["md5"] for b in self.books)
        for i, b in enumerate(self.books):
            if c[b["md5"]] > 1:
                self.tv.item(str(i), tags=("dup",))

    def on_done(self, payload):
        """后台任务的统一收尾：由 poll() 消费 ("done", payload) 事件时调用。

        payload[0] 是任务类型，后面每种的字段各不相同：
            ("scan",  root, 新增数, 总数)          扫描入库
            ("add",   root, 新增数, 跳过数)        添加文件
            ("run",   ok,   失败数, 输出目录)      清洗+分章+导出
            ("prev",  书,   预览结果)              清洗预览
            ("clean", 成功, 删除字数, 是否被停止)   批量清洗
            ("chap",  成功, 总章数, 异常数, 是否被停止, 异常书数)  批量试分
        副作用：先无条件复位忙碌态（两个试分按钮据此恢复）、清进度条；
        各分支再刷新表格/索引/状态栏；最后按 _idx_dirty 补一次落盘，并按
        _pending_chap_jump / _clean_refresh_pending 补做被推迟的动作。
        """
        S = self.S
        kind = payload[0]
        self.set_busy(False)
        self._chap_running = False      # 批量试分线程已收尾
        self.prog_var.set(0)
        if kind == "scan":
            _s, root, got, total = payload
            self.mark_dup()
            self.status_var.set(S["st_scan_done"].format(got, total))
            self.log(S["log_scan_done"].format(got, S["log_stopped"] if self.cancel else ""))
            self.save_index_now(root)  # 与手动增删书同一套写法（含顶层全局规则）
            self._keep_skip = None     # 扫描收尾：临时留的排除记录用完即弃
        elif kind == "add":
            # 「添加文件」收尾：book 事件已按队列顺序贴进表格，这里统一落盘 + 报数
            _s, root, added, skipped = payload
            if added:
                self.mark_dup()
                self.save_index_now(root)
            self.log(S["log_add_files"].format(added, skipped))
            extra = S["log_add_skip_only"].format(skipped) if skipped and not added else ""
            self.status_var.set(S["st_add_files"].format(added, extra))
        elif kind == "run":
            _s, ok, fail, outdir = payload
            self.reload_rows()  # 回写实际切分章数/字数后重灌书库列表
            self.mark_dup()
            self.status_var.set(S["st_run_done"].format(ok, fail))
            self.log(S["log_run_done"].format(ok, fail) + "，输出目录 %s" % outdir)
            if outdir and os.path.isdir(outdir) and not self.cancel:
                try:
                    os.startfile(outdir)
                except OSError:
                    pass
        elif kind == "prev":
            # 清洗预览（可能走了插图校验的子线程）：结果已在后台算好，这里只填框
            _s, got = payload
            cur = self._clean_book_by_name(self.clean_pick_text.get())
            if got is not None:
                if cur is None:
                    self._show_clean_empty()
                elif got[0].get("path") == cur.get("path"):
                    # 结果就是当前选中的书（中途切走又切回来也算）：直接收下
                    self._clean_refresh_pending = False
                    self._fill_preview(*got)
                else:
                    # 跑的时候用户切了书：旧结果丢掉，末尾按当前选择重刷
                    self._clean_refresh_pending = True
                    self._clear_clean_preview(S["clean_pick_stale"])
            self.status_var.set(S["st_ready"])
        elif kind == "clean":
            _s, ok, rm_sum, cancelled = payload
            self.reload_rows()
            self.status_var.set(S["st_clean_done"].format(ok, "{:,}".format(rm_sum)))
            self.log(S["log_clean_done"].format(ok, "{:,}".format(rm_sum))
                     + (S["log_stopped"] if cancelled else ""))
        elif kind == "chap":
            _s, ok_n, sum_n, bad, cancelled, ck_bad = payload
            self.refresh_chap_col()
            extra = S["chap_ck_books"].format(ck_bad) if ck_bad else ""
            self.chap_var.set(S["chap_all_done"].format(ok_n, sum_n, bad) + extra
                              + S["chap_dbl_hint"])
            st = S["st_chap_done"].format(ok_n, sum_n, bad)
            self.status_var.set(st + (S["log_stopped"] if cancelled else ""))
            self.log(S["log_chap_done"].format(ok_n, bad, sum_n) + extra
                     + (S["log_stopped"] if cancelled else ""))
        # 后台线程只改书籍字典（分章规则 / 删章记录），落盘统一回主线程做
        if self._idx_dirty:
            self._save_books_index()
        # 批量试分途中双击了某本已处理完的书：任务停稳、队列里的行都回填完之后，
        # 再切到那本书的单本试分（见 on_chap_double）
        pend = getattr(self, "_pending_chap_jump", None)
        if pend is not None:
            self._pending_chap_jump = None
            self._chap_jump_to(pend)
        # 「预览书籍」在忙时被切换：当前任务收尾后按新选择补一次预览
        if getattr(self, "_clean_refresh_pending", False):
            if not self._clean_book_by_name(self.clean_pick_text.get()):
                self._clean_refresh_pending = False
            elif not self.busy:
                self._clean_refresh_pending = False
                self.preview_clean()
