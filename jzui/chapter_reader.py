# -*- coding: utf-8 -*-
"""jzui.chapter_reader

职责
    分章正文阅读器：按块续载、正则搜索高亮、选区复制、在原文件上定位。
不负责
    不切分章节、不改正文、不写盘。
依赖
    只依赖标准库与 tkinter；数据由调用方以行列表 + 行号映射传入。
公开符号
    CHAP_VIEW_CHUNK、CHAP_VIEW_BACK、CHAP_VIEW_EDGE、CHAP_FIND_MAX、CHAP_HIT_BG、CHAP_HIT_CUR_BG、ChapterReader
维护提示
    正文按 CHAP_VIEW_CHUNK 行一块懒加载：整本几万行一次性塞进 Text 会卡死界面；搜索命中数受 CHAP_FIND_MAX 限制，超出只提示不继续找（避免正则灾难性回溯）。
"""

import tkinter as tk
from tkinter import messagebox, ttk
import bisect
import os
import re
from .i18n import TEXTS, ZH
from .palette import (
    BG, BLUE, CARD, FIELD, FONT, FONT_B, FONT_S, HIT_BG, HIT_CUR_BG, INK,
    LINE, MONO, MUTED, RED, ROW_NUM, SELECT_BG,
)
from .uiutil import _SCALE, _center_win, px

CHAP_VIEW_CHUNK = 600   # 每次续载多少行


CHAP_VIEW_BACK = 120    # 打开时在目标章上方先垫多少行（能看到上一章结尾）


CHAP_VIEW_EDGE = 0.01   # 距顶/底多近就触发续载（占当前已载入内容的比例）


CHAP_FIND_MAX = 5000


CHAP_HIT_BG = HIT_BG        # 全部匹配：淡黄底，正文照常能读


CHAP_HIT_CUR_BG = HIT_CUR_BG  # 当前匹配：橙底，与其它匹配一眼分得开


def _short_err(e):
    """re.error 的原文可能又长又带换行：截短了才放得进右上角那一行提示。"""
    s = " ".join(str(e).split())
    return s if len(s) <= 60 else s[:57] + "…"


class ChapterReader:
    """逐行正文窗口：按需插入原文行、滚动续载，打开即定位到指定章。

    底栏「复制」「创建章节」两个按钮跟着行选中走：没选中任何一行时置灰，
    选中一行就能把这一行原文复制走，或者以它当标题行新建一章
    （on_create 由主界面提供，负责记账、落盘、重刷列表）。

    右上角是正则搜索：匹配在「全文」上算（内存里的 lines），但染色与跳转只在
    已载入的窗口里做——命中行不在窗口里就按 jump_to 同一套方式重载一段
    （上方垫 CHAP_VIEW_BACK 行 + 一屏 CHAP_VIEW_CHUNK 行），之后照旧滚动续载。
    """

    def __init__(self, master, book, text, starts, target=0, S=None, on_create=None,
                 show_create=True, row=None):
        self.S = S or TEXTS[ZH]
        self.book = book
        # 手动创建的章节标题就落在这一行（0 基原文行号），on_create 用它定位
        self.on_create = on_create
        # 「创建章节」只在从章节列表进入时给：从「已清洗内容」跳进来是查误删，
        # 不该顺手把一行清洗残留建成新章。
        self.show_create = bool(show_create)
        # 原文逐行原样留着：不 strip、不合并空行，空行也各占一行、也有行号
        self.lines = text.splitlines() or [""]
        self.rows = len(self.lines)
        # 各章起始行（0 基原文行号）：用于定位，也用来认出「哪一行是章节标题」
        self.starts = [min(max(int(x), 0), self.rows - 1)
                       for x in (starts or [0])] or [0]
        self._title_rows = set(self.starts)  # 只染色，不改原文一个字
        self._lo = self._hi = 0     # 已插入控件的行范围 [lo, hi)
        self._loading = False
        self._closed = False        # 窗口已关：延迟续载的回调直接作废
        self._pending = None
        self._pos = (0.0, 1.0)
        self._target = 0            # 双击的那一章（布局完成后还要再居中一次）
        self._centered = False
        self._center_hooked = False
        # ---- 搜索状态：拼好的全文、行首偏移、命中表、当前第几个
        self._full = None           # 首次搜索才拼（不用搜索的人不付这份内存）
        self._row_off = None        # 每行的起始字符偏移，偏移 → 行号靠它二分
        self._hits = []             # [(起始行, 起始列, 结束行, 结束列)]
        self._hit_i = -1            # 当前命中在 _hits 里的下标，-1 = 还没跳
        self._hit_src = ""          # 上次搜索用的正则原文：一样就是「下一个」
        self._hit_more = False      # 命中数撞了 CHAP_FIND_MAX 的上限
        self._build(master, book)
        self.jump_to(target, row=row)

    # -------------------------------------------------------- 界面
    def _build(self, master, book):
        S = self.S
        name = book.get("title") or os.path.splitext(book.get("name") or "")[0] or ""
        win = self.win = tk.Toplevel(master)
        win.title(S["chap_win_title"].format(name))
        win.transient(master)
        win.configure(bg=BG)
        win.minsize(px(560), px(420))
        _center_win(win, 920, 720)
        win.bind("<Escape>", lambda _e: self._close())

        # 底栏与提示先占位，正文区再吃剩余高度（否则会被挤没）
        bar = ttk.Frame(win)
        bar.pack(side="bottom", fill="x", padx=px(10), pady=px(10))
        ttk.Button(bar, text=S["re_close"], style="Soft.TButton",
                   command=self._close).pack(side="right")
        # 复制 / 创建章节：贴在「关闭」左边，未选中任何行时一律置灰。
        # 从「已清洗内容」跳进来时只留「复制」，不提供建章入口。
        if self.show_create:
            self.btn_new = ttk.Button(bar, text=S["chap_win_new"], style="Accent.TButton",
                                      state="disabled", command=self._create)
            self.btn_new.pack(side="right", padx=(px(6), px(16)))
        self.btn_copy = ttk.Button(bar, text=S["chap_win_copy"], style="Soft.TButton",
                                   state="disabled", command=self._copy)
        self.btn_copy.pack(side="right", padx=(0, 0 if self.show_create else px(16)))
        self.stat = tk.Label(bar, text="", bg=BG, fg=MUTED, font=FONT_S, anchor="w")
        self.stat.pack(side="left")

        head = tk.Frame(win, bg=CARD, highlightthickness=1, highlightbackground=LINE)
        head.pack(fill="x", padx=px(10), pady=(px(10), px(6)))
        # 第一行：左边书名，右边搜索条（靠 right + left expand 把它顶到右上角）
        top = tk.Frame(head, bg=CARD)
        top.pack(fill="x")
        tk.Label(top, text=name, bg=CARD, fg=INK, font=FONT_B, anchor="w",
                 padx=px(10), pady=px(3)).pack(side="left", fill="x", expand=True)
        find = tk.Frame(top, bg=CARD)
        find.pack(side="right", padx=(0, px(8)), pady=px(3))
        tk.Label(find, text=S["chap_find_re"], bg=CARD, fg=MUTED,
                 font=FONT_S).pack(side="left", padx=(0, px(4)))
        self.var_find = tk.StringVar()
        self.ent_find = ttk.Entry(find, textvariable=self.var_find, width=24)
        self.ent_find.pack(side="left")
        # 回车 = 点「搜索」；Esc 只清搜索，不关整个窗口（关窗仍是窗口级 Esc）
        self.ent_find.bind("<Return>", lambda _e: (self._search(), "break")[1])
        self.ent_find.bind("<Escape>", lambda _e: (self._clear_find(), "break")[1])
        self.btn_find = ttk.Button(find, text=S["chap_find_btn"],
                                   style="Accent.TButton", command=self._search)
        self.btn_find.pack(side="left", padx=(px(6), 0))
        ttk.Button(find, text=S["chap_find_clear"], style="Soft.TButton",
                   command=self._clear_find).pack(side="left", padx=(px(4), 0))
        # 第二行：左边章节/行数信息，右边搜索反馈（第几个匹配、无结果、正则写坏）
        sub = tk.Frame(head, bg=CARD)
        sub.pack(fill="x")
        self.meta = tk.Label(sub, text="", bg=CARD, fg=MUTED, font=FONT_S,
                             anchor="w", padx=px(10), pady=px(3))
        self.meta.pack(side="left", fill="x", expand=True)
        self.hit_lbl = tk.Label(sub, text="", bg=CARD, fg=MUTED, font=FONT_S,
                                anchor="e", padx=px(10), pady=px(3))
        self.hit_lbl.pack(side="right")

        body = ttk.Frame(win)
        body.pack(fill="both", expand=True, padx=px(10), pady=(0, px(4)))
        # 正文一律同一套字体/行距，不做标题加粗、不加段间距：原文什么样就显示什么样
        self.txt = tk.Text(body, wrap="word", font=FONT, bg=FIELD, fg=INK,
                           relief="flat", borderwidth=0, highlightthickness=1,
                           highlightbackground=LINE, highlightcolor=BLUE,
                           insertwidth=0, cursor="arrow", padx=px(8), pady=px(6),
                           height=10, width=40)
        # 行号列（灰、等宽）：折行后第二行起用 lmargin2 缩进，看起来仍是「一列」
        self.txt.tag_configure("num", foreground=ROW_NUM, font=MONO)
        self.txt.tag_configure("body", lmargin2=px(52))
        # 章节标题行只换字体/颜色做高亮：不加 spacing，段间距仍与原文一致
        self.txt.tag_configure("title", font=FONT_B, foreground=BLUE)
        # 行选中：只设底色。用内置 sel 标记会触发 Tk 反复重排文本（每点一次
        # 总高度都在涨、画面慢慢漂），自定义 tag 没有这个毛病
        self.txt.tag_configure("rowsel", background=SELECT_BG)
        # 搜索命中：只铺底色、不动字体，正文本身仍按原样读。
        # 先配 "hit"（全部匹配）再配 "hitcur"（当前匹配）：后配置的优先级更高，
        # 所以当前那一处会稳稳盖在其它匹配（以及行选中底色）之上。
        self.txt.tag_configure("hit", background=CHAP_HIT_BG)
        self.txt.tag_configure("hitcur", background=CHAP_HIT_CUR_BG)
        self.txt.configure(state="disabled")
        self.txt.bind("<MouseWheel>", self._wheel)
        # 单击选中整行（列表式交互）：默认的字符级选区和插入光标在这里都别要；
        # 双击/三击也不让它退回「选词/选段」，否则整行选中会被默认绑定拆掉。
        # 按住左键拖动一律拦掉：Text 的 <B1-Motion> 会自己拉一条字符选区出来
        self.txt.bind("<Button-1>", self._click_row)
        self.txt.bind("<Double-1>", self._click_row)
        self.txt.bind("<Triple-1>", self._click_row)
        self.txt.bind("<B1-Motion>", self._no_drag)
        self.txt.bind("<Shift-Button-1>", self._no_drag)
        self.txt.bind("<Control-Button-1>", self._no_drag)
        self.sb = ttk.Scrollbar(body, orient="vertical", command=self._yview)
        self.txt.configure(yscrollcommand=self._on_scroll)
        self.sb.pack(side="right", fill="y")
        self.txt.pack(side="left", fill="both", expand=True)

    # -------------------------------------------------------- 行数据
    def _walk(self, a, b):
        """[a, b) 行：按原文原样给出，一行一项（空行给空串，不跳过、不合并）。

        章节标题行多带一个 "title" 标签，只影响字体与颜色，文本还是原文那一行。
        """
        for r in range(max(0, a), min(b, self.rows)):
            yield r, self.lines[r], "title" if r in self._title_rows else "body"

    def _emit(self, a, b, prepend=False):
        """把 [a, b) 行写进控件：整段拼成一次 insert，减少 Tcl 往返（大块才不卡）。

        正文严格照原文插入：不 rstrip、不丢空行，行首缩进、行尾空白、制表符
        与全角空格都原样写进去；行号只是我们在行首加的列表栏，不改正文。
        """
        args = []
        for n, line, kind in self._walk(a, b):
            args.append("{:>6}  ".format(n + 1))
            args.append(("num",))
            args.append(line + "\n")
            args.append((kind,))
        if args:
            self.txt.insert("1.0" if prepend else "end", *args)

    # -------------------------------------------------------- 装载 / 定位
    def jump_to(self, pos, row=None):
        """打开时定位到第 pos 章；给了 row 就再精确到那一行。

        row 是 0 基的预览行号（从「已清洗内容」按原文行号换算而来）：装载与
        居中都以它为准，并把这一行选中，方便直接对照被删内容的前后文。
        只给 pos 时行为与原来完全一致，落在章节标题行。
        """
        pos = min(max(int(pos), 0), len(self.starts) - 1)
        target = self.starts[pos]
        anchor = target if row is None else min(max(int(row), 0), self.rows - 1)
        a = max(0, anchor - CHAP_VIEW_BACK)
        b = min(self.rows, a + CHAP_VIEW_CHUNK)
        self._load(a, b, before=False)
        self._center_on(anchor)
        # 标题栏里的章名直接取原文那一行：与正文逐字一致，不做二次拼装
        self.meta.configure(text=self.S["chap_win_meta"].format(
            self.lines[target].strip() or "—", pos + 1, len(self.starts),
            "{:,}".format(self.rows)))
        if row is not None:
            self._select_row(anchor)
        self._safe(self.txt.focus_set)

    def _center_on(self, target):
        """把目标章滚到窗口垂直中间（上下各留半屏），而不是贴在首行。"""
        self._target = target
        idx = max(1, target - self._lo + 1)
        self._safe(lambda: self.txt.yview("%d.0" % idx))
        if self._center_now(idx):
            self._centered = True
            return
        # 刚建好的窗口还没完成布局（控件高度是 1）：等拿到真实尺寸再对一次
        if not self._center_hooked:
            self._center_hooked = True
            self._safe(lambda: self.txt.bind("<Configure>", self._center_evt, add="+"))

    def _center_evt(self, _e=None):
        if self._centered or self._closed:
            return
        if self._center_now(max(1, self._target - self._lo + 1)):
            self._centered = True
            self._safe(lambda: self.txt.unbind("<Configure>"))

    def _center_now(self, idx):
        """按「显示行」对半屏：长段落折行后一行逻辑行占好几行像素，按逻辑行会滚过头。"""
        try:
            h = self.txt.winfo_height()
            if h <= 1:
                return False
            n = self.txt.count("@0,0", "@0,%d" % (h - 1), "displaylines")
            half = (int(n[0]) if n else 0) // 2
            if half <= 0:
                return False
            self.txt.yview(self.txt.index("%d.0 - %d display lines" % (idx, half)))
        except (tk.TclError, ValueError):
            return False
        return True

    def _load(self, a, b, before):
        """插入 [a, b) 行：before=True 往上方补，False 往下方补。"""
        if a >= b or self._loading or self._closed:
            return
        self._loading = True
        top = 0
        try:
            if before:
                # 记下原来贴顶的逻辑行：插到它上方后要把它顶回原位，画面才不跳
                try:
                    top = int(self.txt.index("@0,0").split(".")[0])
                except (tk.TclError, ValueError):
                    top = 0
            self.txt.configure(state="normal")
            self._emit(a, b, prepend=before)
            self.txt.configure(state="disabled")
            if before:
                added = self._lo - a
                self._lo = a
                self._safe(lambda: self.txt.yview("%d.0" % (top + added)))
            else:
                if self._hi <= self._lo:  # 控件还是空的：第一次装载
                    self._lo = a
                self._hi = b
            self._update_stat()
        finally:
            self._loading = False
        # 新插进来的这一段里可能还压着别的匹配（向上补、向下补都会遇到）：
        # 每次装载后按新范围重刷一遍命中底色，高亮才不会随滚动断档。
        if self._hits:
            self._paint_hits()
        # 内容还没铺满一屏时不会产生滚动，这里主动再补一块，直到铺满
        try:
            first, last = self.txt.yview()
        except tk.TclError:
            return
        self._pos = (first, last)
        if last >= 1.0 - CHAP_VIEW_EDGE and self._hi < self.rows:
            self._later(self._maybe_load, 20)

    def _update_stat(self):
        self.stat.configure(text=self.S["chap_win_loaded"].format(
            self._lo + 1, self._hi, self.rows))

    # -------------------------------------------------------- 滚动续载
    def _on_scroll(self, first, last):
        try:
            self.sb.set(first, last)
        except tk.TclError:
            return
        self._pos = (float(first), float(last))
        if self._pending is None and not self._loading:
            self._pending = self._later(self._maybe_load, 40)

    def _maybe_load(self):
        self._pending = None
        if self._loading or self._closed:
            return
        first, last = self._pos
        # 先看下方：内容不满一屏时 first=0/last=1，也该继续往下铺
        if last >= 1.0 - CHAP_VIEW_EDGE and self._hi < self.rows:
            self._load(self._hi, min(self.rows, self._hi + CHAP_VIEW_CHUNK), before=False)
        elif first <= CHAP_VIEW_EDGE and self._lo > 0:
            self._load(max(0, self._lo - CHAP_VIEW_CHUNK), self._lo, before=True)

    def _click_row(self, e):
        """单击选中整行（列表式交互）：折行的行连带它折下去的几行一起选中。"""
        try:
            line = int(self.txt.index("@%d,%d" % (e.x, e.y)).split(".")[0])
            self.txt.tag_remove("rowsel", "1.0", "end")
            self.txt.tag_add("rowsel", "%d.0" % line, "%d.0" % (line + 1))
            # 插入标记跟着落在这行：获得焦点时 Tk 会 see(insert)，不先挪过来
            # 的话点一行就被滚走；顺带方向键/翻页也从这一行继续
            self.txt.mark_set("insert", "%d.0" % line)
            self.txt.focus_set()
            self._sel_changed(True)   # 选中了：复制 / 创建章节 解除置灰
        except (tk.TclError, ValueError):
            pass
        return "break"  # 不落到默认绑定：否则会变成字符级选择 + 插入光标

    def _select_row(self, row):
        """按 0 基行号选中一整行（正文与行号栏一起高亮），供点击与定位共用。"""
        if self._hi <= self._lo:
            return
        try:
            row = min(max(int(row), self._lo), self._hi - 1)
            line = row - self._lo + 1
            self.txt.tag_remove("rowsel", "1.0", "end")
            self.txt.tag_add("rowsel", "%d.0" % line, "%d.0" % (line + 1))
            # 插入标记跟着落在这行：获得焦点时 Tk 会 see(insert)，不先挪过来
            # 的话点一行就被滚走；顺带方向键/翻页也从这一行继续
            self.txt.mark_set("insert", "%d.0" % line)
            self._sel_changed(True)   # 选中了：复制（以及建章，若显示）解除置灰
        except (tk.TclError, ValueError):
            pass

    def _sel_changed(self, on):
        """按「有没有选中行」启停底栏两个按钮（置灰 = 点了也不响应）。"""
        state = "normal" if on else "disabled"
        for btn in (getattr(self, "btn_copy", None), getattr(self, "btn_new", None)):
            try:
                btn.configure(state=state)
            except (AttributeError, tk.TclError):
                pass

    def _sel_row(self):
        """当前选中行在原文里的行号（0 基）；一行都没选返回 None。

        选中只落在控件里某一行上，续载往上垫行后控件行号会变，所以要减掉
        已载入范围的下界，换回原文行号。
        """
        try:
            rng = self.txt.tag_ranges("rowsel")
        except tk.TclError:
            return None
        if not rng:
            return None
        try:
            row = self._lo + int(str(rng[0]).split(".")[0]) - 1
        except (ValueError, IndexError):
            return None
        return row if 0 <= row < self.rows else None

    def _copy(self):
        """把选中的那一行原文复制到剪贴板（行号栏是界面自己加的，不带）。"""
        row = self._sel_row()
        if row is None:
            return
        try:
            self.win.clipboard_clear()
            self.win.clipboard_append(self.lines[row])
        except tk.TclError:
            return
        # 按钮上闪一下「已复制」：底栏左侧要显示已载入行数，不跟它抢位置
        try:
            self.btn_copy.configure(text=self.S["chap_win_copied"], state="disabled")
            self._safe(lambda: self.win.after(900, self._copy_reset))
        except tk.TclError:
            pass

    def _copy_reset(self):
        if self._closed:
            return
        try:
            self.btn_copy.configure(text=self.S["chap_win_copy"])
        except tk.TclError:
            return
        self._sel_changed(self._sel_row() is not None)

    def _create(self):
        """以选中行当章节标题行新建一章：标题可改，正文取到下一章开头。"""
        row = self._sel_row()
        if row is None or self.on_create is None:
            return
        orig = self.lines[row].strip()
        title = self._ask_title(orig)
        if not title:
            return
        try:
            ok = self.on_create(self.book, row, title, orig, self.rows)
        except Exception as e:  # 分章规则写坏了也不该把窗口留在半死状态
            messagebox.showerror(self.S["d_chap_fail"], str(e), parent=self.win)
            return
        if ok:
            self._close()   # 建完就关窗，列表已由主界面重刷

    def _ask_title(self, default):
        """章节标题输入框：默认填选中那行的原文，确认返回去空白的标题。"""
        S = self.S
        w = tk.Toplevel(self.win)
        w.title(S["chap_new_title"])
        w.transient(self.win)
        w.configure(bg=BG)
        w.resizable(False, False)
        got = {"title": None}
        bar = ttk.Frame(w)
        bar.pack(side="bottom", fill="x", padx=px(12), pady=px(10))

        def _ok(_e=None):
            val = var.get().strip()
            if not val:
                messagebox.showwarning(S["d_warn"], S["chap_new_empty"], parent=w)
                return
            got["title"] = val
            w.destroy()

        ttk.Button(bar, text=S["d_ok"], style="Accent.TButton",
                   command=_ok).pack(side="right")
        ttk.Button(bar, text=S["d_cancel"], style="Soft.TButton",
                   command=w.destroy).pack(side="right", padx=px(6))
        row = ttk.Frame(w)
        row.pack(fill="x", padx=px(12), pady=px(12))
        ttk.Label(row, text=S["chap_new_hint"]).pack(side="left")
        var = tk.StringVar(value=default)
        e = ttk.Entry(row, textvariable=var, width=40)
        e.pack(side="left", fill="x", expand=True, padx=(px(6), 0))
        e.bind("<Return>", _ok)
        w.bind("<Escape>", lambda _e: w.destroy())
        e.focus_set()
        e.select_range(0, "end")   # 默认文本整段选中：直接输入就是覆盖
        w.update_idletasks()
        _center_win(w, 460, int(round(w.winfo_reqheight() / max(_SCALE, 0.01))))
        w.grab_set()
        self.win.wait_window(w)
        return got["title"]

    def _no_drag(self, _e=None):
        """拖动/带修饰键的点击：一律不进入字符级选择，选行只认单击。"""
        self._safe(lambda: self.txt.tag_remove("sel", "1.0", "end"))
        return "break"

    def _wheel(self, e):
        """滚轮：一格走 3 行（触控板的小 delta 按 1 格算），并让续载逻辑有机会触发。"""
        try:
            self.txt.yview_scroll(-3 if (getattr(e, "delta", 0) or 0) > 0 else 3,
                                  "units")
        except tk.TclError:
            pass
        return "break"

    def _yview(self, *args):
        self._safe(lambda: self.txt.yview(*args))

    # -------------------------------------------------------- 正则搜索
    #
    # 匹配在「全文」上算（self.lines 拼起来的那一份），所以结果覆盖整本书，
    # 不受「只载入了附近几百行」的限制；但染色与滚动只对已载入的窗口做：
    # 命中行落在窗口外时先按块重载一段（与 jump_to 同一套 _load/_maybe_load），
    # 之后的滚动照旧续载 —— 整本几十万字仍然不会一次性塞进 Text。
    def _prepare_search(self):
        """首次搜索时才拼全文并记下每行首偏移：偏移→(行, 列) 靠二分，不必逐行扫。"""
        if self._full is None:
            offs = []
            pos = 0
            for ln in self.lines:
                offs.append(pos)
                pos += len(ln) + 1     # +1 是拼接时补的那个换行符
            self._row_off = offs
            self._full = "\n".join(self.lines)
        return self._full

    def _row_col(self, off):
        """字符偏移 → (原文行号, 行内列号)。"""
        r = min(max(bisect.bisect_right(self._row_off, off) - 1, 0), self.rows - 1)
        return r, off - self._row_off[r]

    def _find_all(self, pat):
        """全文中所有匹配，返回 [(起始行, 起始列, 结束行, 结束列)]。

        零宽匹配（`^`、`$`、`a*`、纯断言）没有可以染色的字符，直接跳过，
        否则一条 `a*` 就能在几十万字上刷出几十万个空标记。
        """
        text = self._prepare_search()
        hits = []
        more = False
        for m in pat.finditer(text):
            s, e = m.span()
            if e <= s:
                continue
            if len(hits) >= CHAP_FIND_MAX:   # 撞上限：只留前面这些，提示里说明
                more = True
                break
            sr, sc = self._row_col(s)
            er, ec = self._row_col(e)
            hits.append((sr, sc, er, ec))
        self._hit_more = more
        return hits

    def _txt_idx(self, row, col):
        """(原文行号, 列) → 控件索引：行越界就夹到已载入边界，列要加上行号栏的宽度。"""
        r = min(max(row, self._lo), self._hi - 1)
        line = r - self._lo + 1
        if row < self._lo:
            return "%d.0" % line
        if row > self._hi - 1:
            return "%d.0" % (line + 1)   # 越过尾部：落到控件末行的行首
        # 行号栏是 "{:>6}  "，行号上千万时它会变长，所以按实际行号算宽度
        return "%d.%d" % (line, col + len("{:>6}  ".format(r + 1)))

    def _paint_hits(self):
        """给已载入范围内的匹配铺底色：当前那处用 hitcur，其余用 hit。"""
        try:
            self.txt.tag_remove("hit", "1.0", "end")
            self.txt.tag_remove("hitcur", "1.0", "end")
            if self._hits and self._hi > self._lo:
                for i, (sr, sc, er, ec) in enumerate(self._hits):
                    if er < self._lo or sr >= self._hi:
                        continue          # 整处都在窗口外，等续载到它再染
                    self.txt.tag_add("hitcur" if i == self._hit_i else "hit",
                                     self._txt_idx(sr, sc), self._txt_idx(er, ec))
        except tk.TclError:
            pass

    def _search(self):
        """搜索按钮 / 回车：正则改了就从首个匹配重来，没改就去下一个（到头绕回首个）。"""
        raw = self.var_find.get()
        if not raw:                      # 空输入 = 清除高亮，不当成写错正则
            self._clear_find()
            return
        if raw != self._hit_src:         # 新正则：重算全部命中，重新从第 1 个开始
            try:
                pat = re.compile(raw)
            except re.error as e:
                # 写坏了就只提示，不动上一次的高亮，用户改完还能接着找
                self._hint(self.S["chap_find_bad"].format(_short_err(e)), RED)
                return
            self._hit_src = raw
            self._hits = self._find_all(pat)
            self._hit_i = -1
            if not self._hits:
                self._paint_hits()       # 上一次的高亮一并撤掉
                self._set_find_btn(False)
                self._hint(self.S["chap_find_none"], RED)
                return
            self._set_find_btn(True)
        elif not self._hits:             # 同一条正则本来就没命中：再点也还是没有
            self._hint(self.S["chap_find_none"], RED)
            return
        self._goto_hit(self._hit_i + 1)   # 首次是 0，再点就是 1、2…，取模即循环

    def _goto_hit(self, i):
        """跳到第 i 个匹配（自动取模实现循环）；命中行不在窗口里就先重载一段。"""
        n = len(self._hits)
        if n <= 0:
            return
        self._hit_i = i % n
        sr = self._hits[self._hit_i][0]
        if sr < self._lo or sr >= self._hi:
            self._reload_around(sr)
        self._paint_hits()
        self._see_row(sr)
        self._update_hit_label()

    def _reload_around(self, row):
        """命中行不在已载入窗口里：清空控件后按 jump_to 的方式重载命中附近一段。

        上方垫 CHAP_VIEW_BACK 行、下方铺 CHAP_VIEW_CHUNK 行，之后仍由
        _maybe_load 往两侧续载，和打开窗口时的装载路径完全一致。
        """
        a = max(0, row - CHAP_VIEW_BACK)
        b = min(self.rows, a + CHAP_VIEW_CHUNK)
        try:
            self.txt.configure(state="normal")
            self.txt.delete("1.0", "end")
            self.txt.configure(state="disabled")
        except tk.TclError:
            return
        self._lo = self._hi = 0
        self._sel_changed(False)         # 原来的行选中跟着文本一起没了
        self._load(a, b, before=False)

    def _see_row(self, row):
        """把某行滚到窗口中间（与章节居中共用 _center_now）；还没布局就退回 see。"""
        idx = max(1, row - self._lo + 1)
        if self._center_now(idx):
            return
        self._safe(lambda: self.txt.see("%d.0" % idx))

    def _update_hit_label(self):
        n = len(self._hits)
        if n <= 0 or self._hit_i < 0:
            return
        more = self.S["chap_find_more"].format(CHAP_FIND_MAX) if self._hit_more else ""
        self._hint(self.S["chap_find_hit"].format(self._hit_i + 1, n) + more)

    def _set_find_btn(self, has_hits):
        """有命中后按钮改叫「下一个」：一眼看出再点一次是继续往后找，而不是重搜。"""
        text = self.S["chap_find_next"] if has_hits else self.S["chap_find_btn"]
        self._safe(lambda: self.btn_find.configure(text=text))

    def _hint(self, text, color=MUTED):
        """右上角反馈行：正常的「第 3/12 个匹配」用灰字，写错正则/没命中用红字。"""
        self._safe(lambda: self.hit_lbl.configure(text=text, fg=color))

    def _clear_find(self, _e=None):
        """清除搜索状态：撤掉全部高亮、清空提示，输入框与按钮复原（Esc 也走这里）。"""
        self._hits = []
        self._hit_i = -1
        self._hit_src = ""
        self._hit_more = False
        self._paint_hits()
        self._set_find_btn(False)
        self._hint("")
        try:
            self.var_find.set("")
        except tk.TclError:
            return
        self._safe(lambda: self.ent_find.focus_set())

    # -------------------------------------------------------- 杂项
    def _later(self, func, ms):
        """窗口可能已经关掉：after 也要包一层，别让 TclError 冒到主循环。"""
        try:
            return self.win.after(ms, func)
        except tk.TclError:
            return None

    def _safe(self, func):
        try:
            func()
        except tk.TclError:
            pass

    def _close(self):
        self._closed = True
        if self._pending is not None:
            try:
                self.win.after_cancel(self._pending)
            except Exception:
                pass
            self._pending = None
        self._safe(self.win.destroy)
