# -*- coding: utf-8 -*-
"""jzui.app.layout

职责
    主窗骨架与四个页面的构建：ttk 样式、卡片、菜单、页签、书库/清洗/分章/导出页的控件树。
不负责
    不写业务规则（清洗判据、分章判据都在 core）；不处理页面内的操作流程。
依赖
    依赖 jzui.palette 的全部色板与字体、jzui.theme_picker / cover_picker 的对话框、core 的主题接口。
公开接口
    LayoutMixin（21 个方法，全部经 self 调用；本文件不导出模块级函数）
共享状态
    字段一律在 AppBase.__init__ 里建立；本 mixin 只读取/更新，不自建同名属性。
维护提示
    控件一律建在 self.win/self.root 之下，不要在页面方法里新建 Toplevel；本文件的 _build_* 只负责“摆控件 + 绑定变量”，行为写在对应页面 mixin 里。
"""

import tkinter as tk
from tkinter import font as tkfont, messagebox, ttk
import core
from ..cover_picker import CoverPicker, _book_key
from ..i18n import EN, ZH
from ..palette import (
    BG, BLUE, BLUE_D, CARD,
    FONT, FONT_B, FONT_S, GREEN_BTN,
    GREEN_BTN_D, INK, LINE, MONO,
    MUTED, RED,
)
from ..theme_picker import ThemePicker, theme_title
from ..uiutil import _ellipsize, _wrap_label, px

class LayoutMixin:
    """主窗骨架与四个页面的控件树。

    本类只做方法聚合，实例状态全部来自 AppBase。
    """

    def _style(self):
        """卡片式扁平皮肤。

        tkinter 画不了圆角和阴影，能做的是把「凹陷灰框 + 一样重的按钮」换成
        「浅底 + 1px 描边 + 分层按钮」，观感立刻从 Win98 拉到现代系统工具。
        色值故意和网页版同一套，两端看起来才像同一个软件。
        """
        st = ttk.Style()
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        px1 = px(1)
        st.configure(".", background=BG, font=FONT, foreground=INK)

        # ---- 容器 ----
        # 所有容器底层一律铺白：卡片是白的，控件若还留着灰底，就会在卡片里
        # 冒出一个个灰方块——这正是「背景颜色不统一」的来源。
        for name in ("TFrame", "Card.TFrame", "TLabel", "Card.TLabel",
                     "TCheckbutton", "Card.TCheckbutton",
                     "TRadiobutton", "Card.TRadiobutton"):
            st.configure(name, background=CARD)
        st.configure("TLabel", foreground=INK)
        st.configure("Muted.TLabel", foreground=MUTED)
        st.configure("CardMuted.TLabel", background=CARD, foreground=MUTED)
        st.configure("Title.TLabel", background=CARD, foreground=INK, font=FONT_B)

        # ---- 分组框：去凹槽，改成 1px 描边的卡片 ----
        st.configure("Card.TLabelframe", background=CARD, bordercolor=LINE,
                     borderwidth=px1, relief="solid")
        st.configure("Card.TLabelframe.Label", background=CARD, foreground=MUTED,
                     font=FONT_S)

        # ---- 按钮：三级配色 ----
        # 卡片是白的，按钮若也用白底（旧版 #FFFFFF），就只剩 1px 描边能看出边界，
        # 一眼扫过去像几段文字。这里给「没写 style」的按钮一个中性浅灰蓝兜底：
        #   主操作 = 实心蓝/绿（Accent / Go），次操作 = 浅蓝描边（Soft），
        #   其余 = 中性灰蓝（本样式）。层次自上而下递减，且都明显区别于 CARD。
        st.configure("TButton", background="#E9EEF4", foreground=INK,
                     bordercolor="#C0CBD6", lightcolor="#E9EEF4",
                     darkcolor="#E9EEF4", focuscolor="#E9EEF4",
                     padding=(px(10), px(4)), relief="flat",
                     borderwidth=px1)
        st.map("TButton",
               background=[("disabled", "#F2F3F5"), ("pressed", "#D2DCE7"),
                           ("active", "#DEE6EF")],
               lightcolor=[("pressed", "#D2DCE7"), ("active", "#DEE6EF")],
               darkcolor=[("pressed", "#D2DCE7"), ("active", "#DEE6EF")],
               foreground=[("disabled", "#A8ADB4")],
               bordercolor=[("active", "#A9B8C7")])

        for name, bg, bg_d in (("Accent.TButton", BLUE, BLUE_D),
                               ("Go.TButton", GREEN_BTN, GREEN_BTN_D)):
            st.configure(name, background=bg, foreground="#FFFFFF",
                         bordercolor=bg_d, lightcolor=bg, darkcolor=bg,
                         focuscolor=bg, padding=(px(14), px(5)))
            st.map(name,
                   background=[("disabled", "#B9C4CF"), ("pressed", bg_d),
                               ("active", bg_d)],
                   foreground=[("disabled", "#F0F2F4")])

        # 浅蓝描边：次级但重要的按键（全选/试分全部/规则包等），
        # 白底太素、实心又抢主按钮的戏
        st.configure("Soft.TButton", background="#D7E6F8", foreground="#174D85",
                     bordercolor="#9DC0E4", lightcolor="#D7E6F8",
                     darkcolor="#D7E6F8", focuscolor="#D7E6F8",
                     padding=(px(10), px(4)))
        st.map("Soft.TButton",
               background=[("disabled", "#EDF1F5"), ("pressed", "#BCD4EF"),
                           ("active", "#C8DEF6")],
               lightcolor=[("pressed", "#BCD4EF"), ("active", "#C8DEF6")],
               darkcolor=[("pressed", "#BCD4EF"), ("active", "#C8DEF6")],
               foreground=[("disabled", "#9BAAB8")],
               bordercolor=[("active", "#7FA9D6")])

        # ---- 页签：选中项白底并往下压 2px，像贴在内容上 ----
        # 页签条本身也用白底，否则顶栏白 → 页签灰 → 内容白，窗口被切成三截。
        st.configure("TNotebook", background=CARD, bordercolor=LINE,
                     borderwidth=px1, tabmargins=(px(2), px(3), px(2), 0))
        st.configure("TNotebook.Tab", background="#E9EDF2", foreground=MUTED,
                     bordercolor=LINE, padding=(px(14), px(5)),
                     lightcolor="#E9EDF2", darkcolor="#E9EDF2")
        st.map("TNotebook.Tab",
               background=[("selected", CARD), ("active", "#F1F4F8")],
               foreground=[("selected", INK)],
               expand=[("selected", (0, 0, 0, px(2)))])

        # ---- 表格 ----
        st.configure("Treeview", background=CARD, fieldbackground=CARD,
                     foreground=INK, rowheight=px(26), bordercolor=LINE,
                     borderwidth=px1, font=FONT, lightcolor=LINE, darkcolor=LINE)
        st.configure("Treeview.Heading", background="#E7EAED", foreground="#3C4147",
                     font=FONT_B, relief="flat", padding=(px(6), px(5)),
                     bordercolor=LINE)
        st.map("Treeview.Heading", background=[("active", "#DFE3E7")])
        st.map("Treeview", background=[("selected", "#D6E4F2")],
               foreground=[("selected", INK)])

        # ---- 输入类 ----
        st.configure("TEntry", fieldbackground="#FFFFFF", foreground=INK,
                     bordercolor=LINE, lightcolor="#FFFFFF", darkcolor="#FFFFFF",
                     insertcolor=INK, padding=(px(6), px(3)))
        st.map("TEntry", bordercolor=[("focus", BLUE)],
               lightcolor=[("focus", BLUE)])
        st.configure("TCombobox", fieldbackground="#FFFFFF", background=CARD,
                     foreground=INK, bordercolor=LINE, arrowcolor=MUTED,
                     padding=(px(5), px(3)))
        st.map("TCombobox", bordercolor=[("focus", BLUE)],
               fieldbackground=[("readonly", "#FFFFFF")],
               foreground=[("readonly", INK)])
        st.configure("TSpinbox", fieldbackground="#FFFFFF", bordercolor=LINE,
                     arrowcolor=MUTED, padding=(px(4), px(3)))

        # ---- 进度条 / 滚动条 / 分隔线 ----
        st.configure("TProgressbar", troughcolor="#EBEEF2", background=BLUE,
                     bordercolor="#EBEEF2", lightcolor=BLUE, darkcolor=BLUE,
                     thickness=px(10))
        st.configure("TScrollbar", background="#D3D7DC", troughcolor=BG,
                     bordercolor=BG, arrowcolor=MUTED, width=px(12),
                     lightcolor="#D3D7DC", darkcolor="#D3D7DC")
        st.map("TScrollbar", background=[("active", "#C3C8CE")])
        st.configure("TSeparator", background=LINE)

        # 下拉列表（这是原生 Listbox，只能走 option 数据库）
        try:
            self.root.option_add("*TCombobox*Listbox.background", "#FFFFFF")
            self.root.option_add("*TCombobox*Listbox.foreground", INK)
            self.root.option_add("*TCombobox*Listbox.selectBackground", BLUE)
            self.root.option_add("*TCombobox*Listbox.selectForeground", "#FFFFFF")
            self.root.option_add("*TCombobox*Listbox.borderWidth", px1)
        except tk.TclError:
            pass

    def _cardify(self, w):
        """卡片内的 ttk 控件切到 Card.* 变体，否则灰底方块会糊在白卡上。

        注意 ttk 控件的 winfo_class() 是 TFrame / TLabel / TCheckbutton，
        不是 Frame / Label —— 早先按后者判断，这个函数一直是空转的，
        所以卡片里永远是灰底，整个窗口看着一块白一块灰。
        """
        try:
            kids = w.winfo_children()
        except tk.TclError:
            return
        for c in kids:
            cls = c.winfo_class()
            if cls in ("TFrame", "TLabel", "TCheckbutton", "TRadiobutton"):
                try:
                    cur = str(c.cget("style") or "")
                except tk.TclError:
                    cur = "x"
                if not cur:
                    try:
                        c.configure(style="Card." + cls)
                    except tk.TclError:
                        pass
            elif cls in ("Frame", "Label", "Canvas", "Text"):
                # 原生控件没有 style，直接刷底色
                try:
                    c.configure(bg=CARD)
                except tk.TclError:
                    pass
                if cls == "Canvas":
                    try:
                        c.configure(highlightthickness=0)
                    except tk.TclError:
                        pass
            self._cardify(c)

    def _menu(self):
        S = self.S
        m = tk.Menu(self.root)
        self.root.configure(menu=m)
        fm = tk.Menu(m, tearoff=0)
        fm.add_command(label=S["m_pick_dir"], command=self.pick_dir)
        fm.add_command(label=S["m_rescan"], command=self.do_scan)
        fm.add_command(label=S["m_rescan_fresh"], command=lambda: self.do_scan(fresh=True))
        fm.add_separator()
        fm.add_command(label=S["m_quit"], command=self.on_close)
        m.add_cascade(label=S["m_file"], menu=fm)
        sm = tk.Menu(m, tearoff=0)
        sm.add_command(label=S["m_sel_all"], command=lambda: self.set_all(True))
        sm.add_command(label=S["m_sel_none"], command=lambda: self.set_all(False))
        sm.add_command(label=S["m_invert"], command=self.invert_sel)
        sm.add_separator()
        sm.add_command(label=S["m_sel_dup"], command=self.sel_dup)
        sm.add_command(label=S["m_export_csv"], command=self.export_list)
        m.add_cascade(label=S["m_lib"], menu=sm)
        lm = tk.Menu(m, tearoff=0)
        self._lang_rb = tk.StringVar(value=self.lang)
        lm.add_radiobutton(label="中文", value=ZH, variable=self._lang_rb,
                           command=lambda: self.switch_lang(ZH))
        lm.add_radiobutton(label="English", value=EN, variable=self._lang_rb,
                           command=lambda: self.switch_lang(EN))
        m.add_cascade(label=S["m_lang"], menu=lm)
        hm = tk.Menu(m, tearoff=0)
        hm.add_command(label=S["m_usage"],
                       command=lambda: self.show_text(S["usage_title"], S["help_text"]))
        hm.add_command(label=S["m_disclaimer"],
                       command=lambda: self.show_text(S["disclaimer_title"], S["disclaimer_text"]))
        hm.add_separator()
        hm.add_command(label=S["m_check_update"], command=self.check_update)
        hm.add_command(label=S["m_about"], command=self.show_about)
        m.add_cascade(label=S["m_help"], menu=hm)

    def _top(self, root):
        S = self.S
        f = ttk.Frame(root, padding=(px(10), px(7)), style="Card.TFrame")
        f.pack(fill="x", padx=px(8), pady=(px(6), px(6)))
        # 语言开关直接放在界面上：中文界面显示「EN」，英文界面显示「中文」。
        # 只挂在菜单里的话，不懂中文的人根本找不到「语言」那一项。
        ttk.Button(f, text=("EN" if self.lang == ZH else "中文"),
                   style="Soft.TButton",
                   command=lambda: self.switch_lang(EN if self.lang == ZH else ZH)
                   ).pack(side="right", padx=(px(6), 0))
        ttk.Label(f, text=S["lib_dir"]).pack(side="left")
        e = ttk.Entry(f, textvariable=self.dir_var)
        e.pack(side="left", fill="x", expand=True, padx=px(4))
        e.bind("<Return>", lambda _e: self.do_scan())
        ttk.Button(f, text=S["browse"], style="Soft.TButton",
                   command=self.pick_dir).pack(side="left")
        ttk.Button(f, text=S["b_add_files"], style="Accent.TButton",
                   command=self.pick_files).pack(side="left", padx=(px(4), 0))
        ttk.Button(f, text=S["scan"], style="Accent.TButton",
                   command=self.do_scan).pack(side="left", padx=(px(4), 0))
        ttk.Button(f, text=S["b_rescan"], style="Soft.TButton",
                   command=lambda: self.do_scan(fresh=True)).pack(side="left", padx=px(4))
        self.btn_stop = ttk.Button(f, text=S["stop"], style="Soft.TButton",
                                   command=self.do_stop, state="disabled")
        self.btn_stop.pack(side="left")
        self._cardify(f)

    def _tabs(self, root):
        S = self.S
        nb = ttk.Notebook(root)
        self.nb = nb
        nb.pack(fill="both", expand=True, padx=px(8), pady=(0, px(4)))
        # 每页也铺白底：页里放的卡片本来就是白的，页底留灰只会在卡片周围
        # 露出一圈灰边，看着像没铺满。
        self.tab_lib = ttk.Frame(nb, style="Card.TFrame")
        self.tab_clean = ttk.Frame(nb, style="Card.TFrame")
        self.tab_chap = ttk.Frame(nb, style="Card.TFrame")
        self.tab_out = ttk.Frame(nb, style="Card.TFrame")
        nb.add(self.tab_lib, text=S["tab1"])
        nb.add(self.tab_clean, text=S["tab2"])
        nb.add(self.tab_chap, text=S["tab3"])
        nb.add(self.tab_out, text=S["tab4"])
        self._build_lib()
        self._build_clean()
        self._build_chap()
        self._build_out()
        nb.bind("<<NotebookTabChanged>>", self._on_tab_changed)

    def _build_lib(self):
        S = self.S
        f = self.tab_lib
        bar = ttk.Frame(f)
        bar.pack(fill="x", padx=px(2), pady=(px(8), px(6)))
        for txt, cmd in ((S["m_sel_all"], lambda: self.set_all(True)),
                         (S["m_sel_none"], lambda: self.set_all(False)),
                         (S["m_invert"], self.invert_sel),
                         (S["m_sel_dup"], self.sel_dup)):
            ttk.Button(bar, text=txt, style="Soft.TButton",
                       command=cmd).pack(side="left", padx=(0, px(4)))
        ttk.Label(bar, text=S["lib_hint"], foreground=MUTED).pack(side="left", padx=px(6))
        self.info_var = tk.StringVar(value=S["lib_info"].format(0, 0))
        ttk.Label(bar, textvariable=self.info_var, foreground=MUTED).pack(side="right")

        cols = ("sel", "title", "author", "chars", "enc", "chap", "size", "rel")
        wrap = ttk.Frame(f)
        wrap.pack(fill="both", expand=True, padx=px(2), pady=(0, px(4)))
        self.tv = ttk.Treeview(wrap, columns=cols, show="headings", selectmode="extended")
        heads = {"sel": "✓", "title": S["col_title"], "author": S["col_author"],
                 "chars": S["col_chars"], "enc": S["col_enc"], "chap": S["col_chap"],
                 "size": S["col_size"], "rel": S["col_rel"]}
        widths = {"sel": px(32), "title": px(190), "author": px(100), "chars": px(80),
                  "enc": px(76), "chap": px(56), "size": px(78), "rel": px(320)}
        for c in cols:
            self.tv.heading(c, text=heads[c])
            self.tv.column(c, width=widths[c], anchor="w" if c in ("title", "author", "rel") else "center")
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.tv.yview)
        self.tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tv.pack(side="left", fill="both", expand=True)
        self.tv.tag_configure("dup", foreground="#C05621")
        self.tv.bind("<Double-1>", self.toggle_row)
        self.tv.bind("<Button-3>", self.popup)

    def _build_clean(self):
        S = self.S
        f = self.tab_clean
        left = ttk.LabelFrame(f, text=S["grp_rules"].format(len(core.RULES)),
                              width=px(304), style="Card.TLabelframe")
        left.pack(side="left", fill="y", padx=(px(6), px(4)), pady=px(6))
        left.pack_propagate(False)

        # 规则列表单独滚动、底部按钮固定：
        # 一屏放不下时不至于把最后几条（简繁重复行等）整条裁掉且无处可看。
        bf = ttk.Frame(left)
        bf.pack(side="bottom", fill="x", padx=px(8), pady=px(8))
        ttk.Button(bf, text=S["b_all_rules"], style="Soft.TButton",
                   command=lambda: self.set_rules(True)).pack(side="left")
        ttk.Button(bf, text=S["b_def_rules"], style="Soft.TButton",
                   command=lambda: self.set_rules(None)).pack(side="left", padx=px(4))
        bf2 = ttk.Frame(left)
        bf2.pack(side="bottom", fill="x", padx=px(8))
        ttk.Button(bf2, text=S["b_imp_rules"], style="Soft.TButton",
                   command=self.import_rules).pack(side="left")
        ttk.Button(bf2, text=S["b_exp_rules"], style="Soft.TButton",
                   command=self.export_rules).pack(side="left", padx=px(3))
        ttk.Button(bf2, text=S["b_edit_rules"], style="Soft.TButton",
                   command=self.edit_custom).pack(side="left")

        wrap = ttk.Frame(left)
        wrap.pack(side="top", fill="both", expand=True)
        vsb = ttk.Scrollbar(wrap, orient="vertical")
        vsb.pack(side="right", fill="y")
        cv = tk.Canvas(wrap, bg=BG, highlightthickness=0, bd=0,
                       yscrollincrement=px(16))
        vsb.configure(command=cv.yview)
        cv.pack(side="left", fill="both", expand=True)
        inner = ttk.Frame(cv)
        cv_win = cv.create_window((0, 0), window=inner, anchor="nw")
        self._rules_canvas = cv
        self._rule_inner = inner

        en = self.lang == EN
        self._rule_cbs = []
        self._rule_rows = []
        self._rule_frames = {}
        self._rule_cb_by_id = {}
        self._rule_tip_by_id = {}
        for r in core.RULES:
            name = r["name_en"] if en else r["name"]
            tip = r["tip_en"] if en else r["tip"]
            row = ttk.Frame(inner)
            cb = ttk.Checkbutton(row, text=name, variable=self.rule_vars[r["id"]])
            cb.pack(anchor="w", padx=px(8), pady=(px(3), 0))
            lab = ttk.Label(row, text="    " + tip, foreground="#777777",
                            font=FONT_S, wraplength=px(236))
            lab.pack(anchor="w", padx=px(8))
            row.pack(anchor="w", fill="x")
            self._rule_frames[r["id"]] = row
            self._rule_rows.append(row)
            self._rule_cbs.append(cb)
            self._rule_cb_by_id[r["id"]] = cb
            self._rule_tip_by_id[r["id"]] = lab
        # 插图两条规则跟着「含网址的行」显隐；「插图链接校验」还要等
        # 「保留插图链接」打开才允许勾选。
        # 变量上的 trace 回调不随界面重建消失：先摘掉上一轮挂的，否则切几次语言后
        # 每勾一下都会把 refresh_rule_state 重复调上好几遍（还可能点到已销毁的控件）。
        for _vid, _name in getattr(self, "_rule_traces", ()):
            try:
                self.rule_vars[_vid].trace_remove("write", _name)
            except Exception:  # 变量/回调已随旧界面销毁：没有可解绑的，忽略
                pass
        self._rule_traces = [
            (_rid, self.rule_vars[_rid].trace_add(
                "write", lambda *a: self.refresh_rule_state()))
            for _rid in ("url", "imgkeep")
        ]
        self.refresh_rule_state()

        # 「下面还有 N 条」提示：光有滚动条不够，一屏只显示 6~8 条时
        # 用户会以为规则就这么多（v1.3.4 的简繁选项就是这样被忽视的）。
        self.rule_hint = ttk.Label(left, text="", foreground="#C05621",
                                   font=FONT_S, wraplength=px(272))
        self.rule_hint.pack(side="bottom", fill="x", padx=px(8), pady=(0, px(2)))

        def _hidden_count():
            try:
                _f, last = cv.yview()
                h = inner.winfo_height()
            except Exception:
                return 0
            if h <= 1:
                return 0
            bottom = last * h
            return sum(1 for w in self._rule_rows
                       if w.winfo_manager() and w.winfo_y() + px(4) > bottom)

        def _sync(first, last):
            vsb.set(first, last)
            n = _hidden_count()
            self.rule_hint.configure(
                text=S["rule_more"].format(n) if n else "")

        cv.configure(yscrollcommand=_sync)

        def _later_sync():
            # 界面可能在 30ms 内被「切换语言」整棵重建：旧画布已销毁就别再碰它
            if not self._alive(cv):
                return
            try:
                _sync(*cv.yview())
            except tk.TclError:
                pass

        # 内层宽度跟随画布（否则文字按请求宽度排版、右边被切）
        def _on_cv_conf(e):
            cv.itemconfigure(cv_win, width=e.width)
            self.root.after(30, _later_sync)

        def _on_inner_conf(_e):
            cv.configure(scrollregion=cv.bbox("all"))
            self.root.after(30, _later_sync)

        cv.bind("<Configure>", _on_cv_conf)
        inner.bind("<Configure>", _on_inner_conf)

        def _wheel(e):
            try:
                first, last = cv.yview()
            except Exception:
                return
            if first <= 0.0 and last >= 1.0:  # 内容不满一屏：不拦滚轮
                return
            step = -1 if e.delta > 0 else 1
            cv.yview_scroll(step * max(1, abs(int(e.delta / 120))), "units")

        def _bind_wheel(w):
            w.bind("<MouseWheel>", _wheel)
            try:
                kids = w.winfo_children()
            except Exception:
                return
            for c in kids:
                _bind_wheel(c)

        _bind_wheel(cv)
        _bind_wheel(inner)
        self._cardify(left)

        right = ttk.Frame(f)
        right.pack(side="left", fill="both", expand=True, padx=px(4), pady=px(6))
        bar = ttk.Frame(right)
        bar.pack(fill="x")
        btnrow = ttk.Frame(bar)
        btnrow.pack(fill="x")
        # 「预览书籍」放在「预览效果」左边：只列①书库勾选的书，切换后预览跟着换
        ttk.Label(btnrow, text=S["lab_clean_pick"]).pack(side="left")
        self.cb_clean = ttk.Combobox(btnrow, textvariable=self.clean_pick_text,
                                     state="readonly", width=24)
        self.cb_clean.pack(side="left", padx=px(4))
        self.cb_clean.bind("<<ComboboxSelected>>", self._on_clean_pick)
        self.btn_preview = ttk.Button(btnrow, text=S["b_preview"],
                                      style="Accent.TButton",
                                      command=self.preview_clean)
        self.btn_preview.pack(side="left", padx=(px(6), 0))
        # 「已清洗内容」：不点导出也能逐条核对这本书被删掉/挖掉了什么
        self.btn_cleaned = ttk.Button(btnrow, text=S["b_cleaned"], style="Soft.TButton",
                                      command=self.show_cleaned_items)
        self.btn_cleaned.pack(side="left", padx=(px(6), 0))
        self.btn_clean_apply = ttk.Button(btnrow, text=S["b_clean_apply"],
                                          style="Go.TButton",
                                          command=self.start_clean)
        self.btn_clean_apply.pack(side="left", padx=(px(6), 0))
        self.cmp_var = tk.StringVar(value="")
        # 清洗详情单独占按钮下面一行：按钮行现在还有「预览书籍」下拉框，
        # 再挤在右边已经放不下；按可用宽度折行，始终左对齐。
        cmp_lab = ttk.Label(bar, textvariable=self.cmp_var, foreground="#2E7D32",
                            justify="left", anchor="w")
        cmp_lab.pack(fill="x", pady=(px(4), 0))
        cmp_lab.bind("<Configure>", _wrap_label)
        # 提示文字单独占一行，并按可用宽度自动换行：跟按钮挤在同一行时，
        # 窗口一窄就被切掉，用户得拉宽窗口才看得到后半句。
        self.hint_lab = ttk.Label(bar, text=S["clean_hint"], foreground="#666666",
                                  justify="left", anchor="w")
        self.hint_lab.pack(fill="x", pady=(px(2), 0))
        self.hint_lab.bind("<Configure>", _wrap_label)
        box = ttk.Frame(right)
        box.pack(fill="both", expand=True, pady=px(4))
        self.txt_before = self._mk_text(box, S["col_pre"])
        self.txt_after = self._mk_text(box, S["col_post"])
        # 预览时被清洗掉的内容标红：整行删除的整行标红，行内挖掉的只标那一段
        self.txt_before.tag_configure("del", foreground=RED)
        self._fill_clean_pick()

    def _mk_text(self, parent, title):
        """「清洗前 / 清洗后」两栏共用的正文框。

        wrap="word"：长行自动折到下一行，不横向溢出、也不会被窗口边缘截掉。
        - 中文没有空格，Tk 按字折行，整行能填满；
        - 英文在词边界折，不会把单词从中间劈开；
        - 长串不可断的（推广网址、base64 图片名）放不下时按字符折，照样不出边框。
        折行位置跟着控件宽度走：窗口一拉伸/缩窄，Text 自己重新排版，两栏完全一致
        （两栏都由本函数创建，样式与换行设置不可能走偏），所以只留纵向滚动条。
        """
        f = ttk.LabelFrame(parent, text=title, style="Card.TLabelframe")
        f.pack(side="left", fill="both", expand=True, padx=px(2))
        # width 必须给小值：pack 按顺序满足请求宽度，80 字符会吃满空间导致两栏不等分
        t = tk.Text(f, wrap="word", font=MONO, width=30, height=10, bg="#FFFFFF",
                    relief="flat", borderwidth=0, highlightthickness=1,
                    highlightbackground=LINE, highlightcolor=BLUE)
        sb = ttk.Scrollbar(f, orient="vertical", command=t.yview)
        t.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y", padx=(0, px(4)), pady=px(4))
        t.pack(fill="both", expand=True, padx=px(4), pady=px(4))
        self._cardify(f)
        return t

    def _build_chap(self):
        S = self.S
        f = self.tab_chap
        top = ttk.Frame(f)
        top.pack(fill="x", padx=px(8), pady=(px(8), px(4)))
        ttk.Label(top, text=S["re_label"]).pack(side="left")
        e = ttk.Entry(top, textvariable=self.custom_re)
        e.pack(side="left", fill="x", expand=True, padx=px(4))
        ttk.Button(top, text=S["re_help"], style="Soft.TButton",
                   command=self.show_re_help).pack(side="left", padx=(0, px(6)))
        self.btn_chap_try = ttk.Button(top, text=S["b_try"], style="Accent.TButton",
                                       command=self.preview_chap)
        self.btn_chap_try.pack(side="left")
        self.btn_chap_all = ttk.Button(top, text=S["b_try_all"],
                                       style="Soft.TButton",
                                       command=self.preview_chap_all)
        self.btn_chap_all.pack(side="left", padx=(px(6), 0))
        pick = ttk.Frame(f)
        pick.pack(fill="x", padx=px(8), pady=(px(2), 0))
        ttk.Label(pick, text=S["lab_chap_pick"]).pack(side="left")
        self.chap_pick_text = tk.StringVar()
        self.cb_chap = ttk.Combobox(pick, textvariable=self.chap_pick_text,
                                    state="readonly", width=46)
        self.cb_chap.pack(side="left", padx=px(4))
        # 把这本书的章节树（含层级、解析出的序号链、校验结果）导出成文本，便于排查
        self.btn_chap_tree = ttk.Button(pick, text=S["b_chap_tree"],
                                        style="Soft.TButton",
                                        command=self.export_chap_tree)
        self.btn_chap_tree.pack(side="left", padx=(0, px(6)))
        ttk.Label(pick, text=S["chap_pick_hint"], foreground="#666666",
                  font=FONT_S).pack(side="left")
        # 每本书可以有自己的分章正则：留空就用上面的全局正则
        prow = ttk.Frame(f)
        prow.pack(fill="x", padx=px(8), pady=(px(4), 0))
        ttk.Label(prow, text=S["book_re"]).pack(side="left")
        self.book_re_var = tk.StringVar(value="")
        e_book = ttk.Entry(prow, textvariable=self.book_re_var)
        e_book.pack(side="left", fill="x", expand=True, padx=px(4))
        ttk.Button(prow, text=S["book_re_clr"],
                   command=self.clear_book_re).pack(side="left")
        self.re_state = tk.StringVar(value="")
        ttk.Label(prow, textvariable=self.re_state, foreground="#2E7D32",
                  font=FONT_S).pack(side="left", padx=px(6))
        e_book.bind("<Return>", lambda _e: self.store_book_re())
        e_book.bind("<FocusOut>", lambda _e: self.store_book_re())
        self.cb_chap.bind("<<ComboboxSelected>>", lambda _e: self.sync_book_re())
        self._re_book = None
        ttk.Label(f, text=S["chap_hint"],
                  foreground="#666666", font=FONT_S).pack(anchor="w", padx=px(8))
        wrap = ttk.Frame(f)
        wrap.pack(fill="both", expand=True, padx=px(8), pady=px(4))
        self.tv_chap = ttk.Treeview(wrap, columns=("no", "title", "chars", "check"),
                                    show="headings", height=8)
        for c, w, t in (("no", px(60), "#"), ("title", px(420), S["col_chap_title"]),
                        ("chars", px(100), S["col_chars"]),
                        ("check", px(240), S["col_chap_check"])):
            self.tv_chap.heading(c, text=t)
            self.tv_chap.column(c, width=w,
                                anchor="w" if c == "title" else "center")
        # 校验不过的章整行标红（Treeview 只能按行着色）；正常的行保持默认色
        self.tv_chap.tag_configure("bad", foreground=RED)
        # 批量试分的结果行：双击进入这本书的单本试分
        self._chap_rows = {}
        # 表格里当前展示的是哪本书的单本结果（删章按它走，不看下拉框现选）
        self._chap_view_book = None
        self._chap_row_index = {}  # 行 → 完整切分结果里的下标（删章即记这个）
        self.tv_chap.bind("<Double-1>", self.on_chap_double)
        # 右键单章菜单：删除这一章（只影响当前这本书）
        self.tv_chap.bind("<Button-3>", self.popup_chap)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.tv_chap.yview)
        self.tv_chap.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tv_chap.pack(side="left", fill="both", expand=True)
        # 底栏：左边是汇总/提示文字，右边是「跳转异常位置」。列表里没有异常时置灰，
        # 每次试分/删章重刷后由 sync_chap_jump 按实际行状态开关（见 jump_chap_bad）。
        self.chap_var = tk.StringVar(value=S["chap_res"])
        bar = ttk.Frame(f)
        bar.pack(fill="x", padx=px(8), pady=(0, px(6)))
        self._chap_bad_last = ""   # 上次跳到的异常行：再点一次就从它往后找
        self._pending_chap_jump = None  # 批量试分途中双击的书：停稳后再切单本
        self._chap_running = False      # 「试分全部选中」的后台线程是否在跑
        # 按钮先 pack 到右侧：窄窗口时挤掉的是左侧提示文字的尾巴，不是按钮
        self.btn_chap_jump = ttk.Button(bar, text=S["b_chap_jump"],
                                        style="Soft.TButton", state="disabled",
                                        command=self.jump_chap_bad)
        self.btn_chap_jump.pack(side="right", padx=(px(8), 0))
        ttk.Label(bar, textvariable=self.chap_var,
                  anchor="w").pack(side="left", fill="x", expand=True)

    def _build_out(self):
        S = self.S
        f = self.tab_out
        g1 = ttk.LabelFrame(f, text=S["grp_where"], style="Card.TLabelframe")
        g1.pack(fill="x", padx=px(8), pady=(px(10), px(6)))
        for v, t in (("new", S["r_new"]), ("inplace", S["r_inplace"]), ("none", S["r_none"])):
            ttk.Radiobutton(g1, text=t, value=v, variable=self.mode_var,
                            command=self.sync_out).pack(anchor="w", padx=px(10), pady=px(2))

        g2 = ttk.LabelFrame(f, text=S["grp_fmt"], style="Card.TLabelframe")
        g2.pack(fill="x", padx=px(8), pady=px(6))
        row = ttk.Frame(g2)
        row.pack(fill="x", padx=px(10), pady=px(4))
        ttk.Checkbutton(row, text=S["f_epub"], variable=self.fmt_vars["epub"],
                        command=self.refresh_epub_opts_state
                        ).pack(side="left", padx=(0, px(16)))
        ttk.Checkbutton(row, text=S["f_merge"],
                        variable=self.fmt_vars["merge"]).pack(side="left", padx=(0, px(16)))
        ttk.Checkbutton(row, text=S["f_split"],
                        variable=self.fmt_vars["split"]).pack(side="left")
        # 「文件名」：保持原样以外的选项都换算成 book/author 模板，与自定义格式同一套解析
        ttk.Label(row, text=S["f_name"]).pack(side="left", padx=(px(12), 0))
        self._custom_fmt = self.cfg.get("name_fmt_custom") or ""
        self._name_idx = 0
        self.cb_name = ttk.Combobox(row, state="readonly")
        self.cb_name.pack(side="left", padx=(px(4), 0))
        self._refresh_name_box()  # 填选项 + 按最长一项算宽度
        self._restore_name_opt()
        self.cb_name.bind("<<ComboboxSelected>>", self._on_name_sel)
        # EPUB 排版主题与封面：只影响导出的 epub，不改正文
        row2 = ttk.Frame(g2)
        row2.pack(fill="x", padx=px(10), pady=(0, px(6)))
        # 主题来自 styles 目录：按钮点开选图窗口，这里只显示当前主题名
        self.lb_theme = ttk.Label(row2, text=S["f_theme"])
        self.lb_theme.pack(side="left")
        self.themes = core.list_themes()
        self.theme_by_id = {t["id"]: t for t in self.themes}
        self.theme_id = core.DEFAULT_THEME
        self.btn_theme = ttk.Button(row2, text="", width=10,
                                    style="Soft.TButton",
                                    command=self.choose_theme)
        self.btn_theme.pack(side="left", padx=(px(4), 0))
        # 主题名长短不一：按钮宽度固定，文字按实际宽度截断加省略号（见 _fit_theme_btn）
        self.btn_theme.bind("<Configure>", self._fit_theme_btn)
        # 封面与主题同一套按钮样式：点开窗口逐本设置，不再用下拉框选策略
        self.btn_cover = ttk.Button(row2, text=S["cover_btn"], width=10,
                                    style="Soft.TButton",
                                    command=self.choose_covers)
        self.btn_cover.pack(side="left", padx=(px(16), 0))
        # 插图下载：只影响 epub 打包与「插图/书名」目录，不改正文
        self.cb_imgdl = ttk.Checkbutton(row2, text=S["f_imgdl"], variable=self.img_dl_var)
        self.cb_imgdl.pack(side="left", padx=(px(16), 0))
        self.refresh_imgdl_state()
        self._restore_epub_opts()
        self.refresh_epub_opts_state()

        g3 = ttk.LabelFrame(f, text=S["grp_out"], style="Card.TLabelframe")
        g3.pack(fill="x", padx=px(8), pady=px(6))
        r = ttk.Frame(g3)
        r.pack(fill="x", padx=px(10), pady=px(6))
        ttk.Entry(r, textvariable=self.out_var).pack(side="left", fill="x", expand=True, padx=(0, px(4)))
        ttk.Button(r, text=S["browse"], style="Soft.TButton", command=self.pick_out).pack(side="left")
        # 汇总文件只落到输出目录，不改正文；用来回查“被清洗掉的是不是正文”
        self.cb_sum = ttk.Checkbutton(g3, text=S["f_summary"],
                                      variable=self.sum_var,
                                      command=self._save_sum_opt)
        self.cb_sum.pack(anchor="w", padx=px(10), pady=(0, px(6)))

        bar = ttk.Frame(f)
        bar.pack(fill="x", padx=px(8), pady=px(10))
        self.btn_go = ttk.Button(bar, text=S["b_go"], style="Go.TButton", command=self.start_run)
        self.btn_go.pack(side="left")
        self.pb = ttk.Progressbar(bar, variable=self.prog_var, maximum=100)
        self.pb.pack(side="left", fill="x", expand=True, padx=px(10))
        ttk.Label(f, text=S["out_note"],
                  foreground="#777777", font=FONT_S).pack(anchor="w", padx=px(8))
        for g in (g1, g2, g3):
            self._cardify(g)

    def _restore_epub_opts(self):
        """按配置恢复版面主题（存 CSS 文件名）和内置封面的默认风格。"""
        self.theme_id = self._valid_theme(self.cfg.get("theme"))
        style = self.cfg.get("cover_style")
        self.cover_style = (style if style in core.cover_style_ids()
                            else core.DEFAULT_COVER_STYLE)
        self._refresh_theme_btn()
        self._refresh_cover_btn()

    def _valid_theme(self, tid):
        """配置里的主题可能已被删除/移走：自定义 CSS 看文件还在不在，内置看列表。"""
        if core.is_custom_theme(tid):
            return tid if core.load_theme(tid) else core.DEFAULT_THEME
        ids = [t["id"] for t in self.themes]
        if tid in ids:
            return tid
        if core.DEFAULT_THEME in ids:
            return core.DEFAULT_THEME
        return ids[0] if ids else core.DEFAULT_THEME

    def _refresh_theme_btn(self):
        """按钮上显示当前主题名；太长就省略号截断（完整名字在选主题窗口里看）。"""
        t = self.theme_by_id.get(self.theme_id)
        if t is None:  # 自定义 CSS 不在内置列表里
            t = core.load_theme(self.theme_id)
        self._theme_text = (theme_title(t, self.S, self.lang) if t
                            else self.S["f_theme"])
        self._fit_theme_btn()

    def _theme_btn_font(self):
        """主题按钮用的字体：与 ttk 基础样式同一套，量文字宽度才准。"""
        if getattr(self, "_btn_font", None) is None:
            try:
                self._btn_font = tkfont.Font(root=self.root, font=FONT)
            except Exception:
                self._btn_font = tkfont.nametofont("TkDefaultFont")
        return self._btn_font

    def _fit_theme_btn(self, _e=None):
        """按按钮当前宽度把主题名收进一行：塞不下就用「…」截断。

        按钮宽度是固定的（width=10 个字），换文案不会反过来改宽度，所以这里
        不会来回抖；换 DPI / 布局变化时靠 <Configure> 再量一次。
        """
        btn = getattr(self, "btn_theme", None)
        if not self._alive(btn) or getattr(self, "_theme_fitting", False):
            return
        text = getattr(self, "_theme_text", "")
        try:
            w = btn.winfo_width()
            if w <= 1:                      # 还没布局：先按请求宽度估
                w = btn.winfo_reqwidth()
            # 去掉左右内边距（Soft.TButton: px(10)）和描边，再留一点余量
            avail = w - 2 * px(10) - px(4)
            shown = _ellipsize(text, self._theme_btn_font(), avail)
            if btn.cget("text") != shown:
                self._theme_fitting = True  # 改文字可能触发 Configure，防递归
                try:
                    btn.configure(text=shown)
                finally:
                    self._theme_fitting = False
        except tk.TclError:
            pass

    def choose_theme(self):
        """弹出主题选择窗口：左侧预览、右侧缩略图网格，确定后写进配置。"""
        S = self.S
        # 每次打开都重扫一遍：用户往 styles 里丢一个新 CSS 不必重启程序
        self.themes = core.list_themes() or self.themes
        self.theme_by_id = {t["id"]: t for t in self.themes}
        if not self.themes and not core.is_custom_theme(self.theme_id):
            messagebox.showwarning(S["d_warn"], S["theme_none"])
            return
        got = ThemePicker(self.root, self.themes, self.theme_id,
                          self.lang, S).show()
        if got:
            self.theme_id = got
            self._refresh_theme_btn()
            self._save_epub_opts()

    def choose_covers(self):
        """弹出封面设置窗口：网格列出已勾选的书，右键逐本换封面。

        确定后把整份封面（字节已备好）留在 self.cover_map 里，开始处理时
        按它写进 epub —— 与窗口里看到的封面完全一致。窗口里选的默认封面
        风格和「哪几本是内置封面」也一并带回来，下次打开照原样还原。
        """
        S = self.S
        sel = [b for b in self.books if b["sel"]]
        if not sel:
            messagebox.showinfo(S["cover_no_books"], S["cover_no_books_msg"])
            return
        picker = CoverPicker(self.root, sel, self.cover_map,
                             self.out_var.get().strip(), self.lang, S,
                             style=self.cover_style, pins=self.cover_pins)
        got = picker.show()
        if got is None:  # 取消：保留原来的设置
            return
        self.cover_map = got
        self.cover_style = getattr(picker, "result_style", self.cover_style)
        self.cover_pins = getattr(picker, "result_pins", self.cover_pins)
        self._refresh_cover_btn()
        self._save_epub_opts()
        n = sum(1 for b in sel if _book_key(b["path"]) in self.cover_map)
        self.log(S["log_cover_set"].format(n))

    def _refresh_cover_btn(self):
        """按钮上直接写「已设置 N 本」，一眼能看出封面配好没有。"""
        btn = getattr(self, "btn_cover", None)
        if not self._alive(btn):
            return
        n = sum(1 for b in self.books if b.get("sel")
                and _book_key(b.get("path")) in self.cover_map)
        try:
            btn.configure(text=(self.S["cover_btn_n"].format(n) if n
                                else self.S["cover_btn"]))
        except tk.TclError:
            pass

    def epub_theme(self):
        """主线程取当前版面主题（封面另有 cover_map，见 choose_covers）。"""
        return self._valid_theme(self.theme_id)

    def _save_epub_opts(self):
        self.cfg["theme"] = self.epub_theme()
        self.cfg["cover_style"] = self.cover_style
        core.save_config(self.cfg)

    def _save_sum_opt(self):
        self.cfg["summary"] = bool(self.sum_var.get())
        core.save_config(self.cfg)
