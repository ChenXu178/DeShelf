# -*- coding: utf-8 -*-
"""jzui.app.base

职责
    应用外壳与共享状态：事件循环桥接、日志/状态栏、忙碌态、语言切换、关窗、通用弹窗与目录选择。
不负责
    不构建具体页面，也不实现清洗/分章/导出的业务流程。
依赖
    依赖 jzasync 的事件循环线程、core 的配置读写；被全部页面 mixin 继承。
公开接口
    AppBase（21 个方法，全部经 self 调用；本文件不导出模块级函数）
共享状态
    字段一律在 AppBase.__init__ 里建立；本 mixin 只读取/更新，不自建同名属性。
维护提示
    本类是全应用唯一持有共享状态的地方：新增跨页面字段请先在这里声明并写注释，再在页面 mixin 里使用，避免同一字段在两处各建一份。
"""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import core
import jzasync
import os
import queue
import re
import webbrowser
from ..dialog import install_themed_messagebox
from ..i18n import EN, MIT_TEXT, TEXTS, pick_lang
from .. import palette as pal
from ..palette import (
    APP_CN, APP_EN, APP_VER, BG,
    BLUE, CARD, FONT, FONT_B,
    FONT_S, FIELD, INK, LINE, MUTED,
    THEME_AUTO, THEME_DARK, THEME_LIGHT,
)
from ..uiutil import (
    _center_win, apply_theme_defaults, apply_theme_to_toplevels,
    apply_window_theme, install_titlebar_theme, px,
)

_URL_RE = re.compile(r'https?://[^\s<>"（）,，。；]+')


class AppBase:
    """应用外壳：生命周期、共享状态与跨页面通用动作。

    本类只做方法聚合，实例状态全部来自 AppBase。
    """

    def __init__(self, root):
        self.root = root
        self.books = []
        # 封面设置窗的结果：{书籍路径键: cover_for_book 元组}，只在本进程有效
        self.cover_map = {}
        # 内置封面：全局默认风格 + 哪几本用的是内置封面（键 -> 风格 id），
        # 重开封面窗时据此还原「这本是内置画出来的」，用户挑的图不受影响
        self.cover_style = core.DEFAULT_COVER_STYLE
        self.cover_pins = {}
        self.q = queue.Queue()
        self.busy = False
        self.cancel = False
        # 单本「试分章节」是否正在跑：与 busy 分开记 —— 试分不阻塞导出/停止等
        # 其它按钮，但两个试分按钮（试分章节 / 试分全部选中）要一起置灰，
        # 避免重复点击叠出两次切分、后完成的把先完成的结果覆盖掉。
        self._chap_trying = False
        # 「检查更新」是否正在跑：与 busy 分开，检查期间导出/扫描照常可用
        self._update_busy = False
        # 后台任务统一跑在这个事件循环线程上（见 jzasync.AsyncRunner）：
        # 扫描 / 清洗 / 分章 / 导出 / 插图联网都是协程，阻塞调用在线程池里做。
        self.runner = jzasync.get_runner()
        self._task = None       # 当前在跑的那个 Future（同一时刻只允许一个批量任务）
        # 后台任务改了书籍字典（分章规则 / 删章）需要落盘索引的标记
        self._idx_dirty = False
        self.cfg = core.load_config()
        self.lang = pick_lang()
        self.S = TEXTS[self.lang]
        # 界面主题偏好：auto 跟随 Windows 应用模式，读不到时由 palette 回退浅色。
        # 与 EPUB 版面主题（self.theme_id）是两回事，别混用。
        self.ui_theme = self.cfg.get("ui_theme")
        if self.ui_theme not in (THEME_AUTO, THEME_LIGHT, THEME_DARK):
            self.ui_theme = THEME_AUTO
        pal.apply_theme(self.ui_theme)
        # 主题按钮：宽度固定，名字长了按宽度加省略号（见 _fit_theme_btn）
        self._theme_text = ""        # 当前主题的完整名字
        self._btn_font = None        # 量文字宽度用的字体（懒加载）
        self._theme_fitting = False  # 改文字时防 <Configure> 递归
        last = self.cfg.get("lastdir", "")
        self.dir_var = tk.StringVar(value=last)
        self.out_var = tk.StringVar(value=self.cfg.get("outdir", ""))
        # 全局分章正则：所有书共用（本书没写专用规则时用它）。改一下就标记
        # 索引待落盘 —— 它跟着 .deshelf_index.json 顶层 chap_re 走，不在书条目里。
        self.custom_re = tk.StringVar()
        self.custom_re.trace_add("write", lambda *_a: setattr(self, "_idx_dirty", True))
        self.mode_var = tk.StringVar(value=self.cfg.get("mode", "new") or "new")
        self.rule_vars = {r["id"]: tk.BooleanVar(value=r["id"] in core.DEFAULT_ON)
                          for r in core.RULES}
        # 自定义规则（来自规则包导入 / 自定义编辑），随配置持久化
        self.custom_rules = [r for r in (self.cfg.get("custom_rules") or [])
                             if isinstance(r, dict)]
        self.fmt_vars = {"epub": tk.BooleanVar(value=True),
                         "merge": tk.BooleanVar(value=False),
                         "split": tk.BooleanVar(value=False)}
        # 「下载插图链接」默认不勾且置灰，等批量清洗勾了「保留插图链接」才放开
        self.img_dl_var = tk.BooleanVar(value=False)
        # 「生成清洗内容汇总」默认开：只写一个 txt，用来回查被清洗掉的内容
        self.sum_var = tk.BooleanVar(value=bool(self.cfg.get("summary", True)))
        self.status_var = tk.StringVar(value=self.S["st_ready"])
        self.prog_var = tk.DoubleVar(value=0)
        # 批量清洗页的「预览书籍」：只列①书库里勾选的书，切换后刷新清洗预览。
        # 变量建在这里而不是 _build_clean 里：切换语言会重建界面，选中项要留住。
        self.clean_pick_text = tk.StringVar()
        self._clean_view_path = None   # 左右栏当前展示的是哪本书
        self._clean_has_preview = False  # 用户是否已经预览过（切换书籍才自动刷新）
        self._clean_refresh_pending = False  # 忙时切了书，等当前任务收尾再刷

        root.title(self.S["w_title"] % (APP_CN, APP_EN, APP_VER))
        root.geometry("%dx%d" % (px(1080), px(760)))
        root.minsize(px(900), px(620))
        root.configure(bg=BG)
        apply_theme_defaults(root)  # 新控件出生即当前主题，杜绝首帧白底
        install_titlebar_theme()  # 之后所有 Toplevel 自动跟随当前主题
        install_themed_messagebox()  # 提示/错误/确认框也走主题化窗口
        apply_window_theme(root, pal.current_theme() == THEME_DARK)
        self._style()
        self._menu()
        self._top(root)
        self._tabs(root)
        self._log(root)
        self._status(root)
        self.poll()
        self._watch_system_theme()
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        self._warn_update_status()
        d = self.dir_var.get()
        if d and os.path.isdir(d):
            if not self.out_var.get():
                self.out_var.set(d.rstrip("\\/") + self.S["out_suffix"])
            self.load_index(d)

    def run_bg(self, coro, label=""):
        """把协程投给后台事件循环，立刻返回 Future（界面不等待结果）。

        改造前这里是 threading.Thread(target=worker).start()。现在任务跑在
        jzasync.AsyncRunner 的事件循环线程上：真正的阻塞调用在线程池里做，
        协程本身只做编排，多本书、多张图的并发不用额外开线程。

        任务自己负责往队列里塞 ("done", ...)（都写在 try/finally 里），
        这里只兜底：漏网的异常写进日志，界面不会一直卡在「忙碌」状态。
        """
        fut = self.runner.submit(coro)

        def _failed(f):
            if f.cancelled():
                return
            err = f.exception()
            if err is None:
                return
            try:
                self.q.put(("log", self.S["log_task_fail"].format(label or "-", err)))
            except Exception:
                pass

        fut.add_done_callback(_failed)
        self._task = fut
        return fut

    def log(self, msg):
        self.q.put(("log", msg))

    def log_progress(self, msg):
        """把日志最后一行原地改成 msg（插图下载进度）：几百张图也只占一行。

        进度行用 tag 标记，下次刷新就按 tag 范围整行删掉重写，于是「3/57」会一路
        走到「57/57」，不会把日志刷满、把前面的处理记录顶出视野。
        """
        box = self.logbox
        try:
            rng = box.tag_ranges("logprog")
            if rng:
                box.delete(rng[0], rng[1])
            box.insert("end", msg + "\n", ("logprog",))
            box.see("end")
        except tk.TclError:
            pass

    def poll(self):
        try:
            while True:
                kind, payload = self.q.get_nowait()
                if kind == "log":
                    # 普通日志接在进度行后面：进度行就此定住，不再被改写
                    self.logbox.tag_remove("logprog", "1.0", "end")
                    self.logbox.insert("end", payload + "\n")
                    self.logbox.see("end")
                elif kind == "logprog":
                    self.log_progress(payload)
                elif kind == "book":
                    self.add_book(payload)
                elif kind == "chaprow":
                    # 批量试分逐本回填：先写回书籍章数（①书库同步），再追加③页结果行
                    # 校验栏只放这本书的汇总；正常的书不着色，只有异常的书整行标红
                    n, b, cnt, ck_txt, ck_bad = payload
                    self._set_book_chaps(b, cnt)
                    if hasattr(self, "tv_chap"):
                        iid = self.tv_chap.insert(
                            "", "end", tags=("bad",) if ck_bad else (),
                            values=(n, b["title"] or os.path.splitext(b["name"])[0],
                                    str(cnt), ck_txt))
                        self._chap_rows[iid] = b  # 双击这一行 → 单本试分这本书
                elif kind == "prog":
                    cur, total, label = payload
                    self.prog_var.set(0 if not total else cur * 100.0 / total)
                    if label:
                        self.status_var.set(label)
                elif kind == "done":
                    self.on_done(payload)
                elif kind == "call":
                    # 后台协程算完了：它把「必须回主线程做的那一步」放进来
                    # （开弹窗、填表格、弹提示），这里统一执行。
                    fn, args, kwargs = payload
                    try:
                        fn(*args, **kwargs)
                    except Exception as e:      # 回调出错也不能让轮询停摆
                        self.log(self.S["log_task_fail"].format("ui", e))
        except queue.Empty:
            pass
        self.root.after(80, self.poll)

    def ui_call(self, fn, *args):
        """协程里调用：把「必须在主线程做」的事交回 poll() 执行（开窗/填表/弹提示）。

        直接在工作线程里碰 tk 会抛 RuntimeError，所以后台算完一律走这里回主线程。
        """
        self.q.put(("call", (fn, args, {})))

    def set_busy(self, busy):
        self.busy = busy
        self.btn_stop.configure(state="normal" if busy else "disabled")
        self.btn_go.configure(state="disabled" if busy else "normal")
        # 「预览效果」「导出章节树」跟着全局忙闲开关：预览期间（含插图链接
        # 联网校验）再点一次不该叠一个任务
        for b in (getattr(self, "btn_preview", None),
                  getattr(self, "btn_chap_tree", None)):
            if b is not None:
                b.configure(state="disabled" if busy else "normal")
        # 两个试分按钮另有「单本试分是否在跑」这一个条件，统一交给
        # _sync_chap_buttons 算，避免这里和 _set_chap_trying 各写一份判断
        self._sync_chap_buttons()
        # 「跳转异常位置」跟着一起禁用；任务结束后按表里现有的异常行恢复
        self.sync_chap_jump()

    def _sync_chap_buttons(self):
        """统一开关「试分章节 / 试分全部选中」两个按钮。

        置灰条件（满足任一）：全局后台任务在跑（busy，含批量试分、导出、清洗），
        或单本试分正在跑（_chap_trying）。两个按钮永远同进同出 —— 单本试分时
        再点「试分全部选中」会让两批切分并行、结果互相覆盖；批量试分时再点
        「试分章节」同理。

        控件可能正在被 switch_lang 销毁重建，configure 失败直接忽略：
        重建完成后 switch_lang 会再调一次本方法把状态对齐。
        """
        off = bool(getattr(self, "busy", False)) or bool(getattr(self, "_chap_trying", False))
        for b in (getattr(self, "btn_chap_try", None), getattr(self, "btn_chap_all", None)):
            if b is None:
                continue
            try:
                b.configure(state="disabled" if off else "normal")
            except tk.TclError:
                pass

    def _set_chap_trying(self, on):
        """标记「单本试分进行中」并立刻刷新两个按钮。

        刻意不设全局 busy：试分期间「导出」「停止」「预览效果」等按钮保持可用，
        只锁住会产生第二次切分的两个入口。调用方必须保证最终会调 on=False
        （preview_chap 的回调在 finally 里恢复），否则按钮会一直灰着。
        """
        self._chap_trying = bool(on)
        self._sync_chap_buttons()

    def do_stop(self):
        self.cancel = True
        self.status_var.set(self.S["stopping"])

    def _rebuild_ui(self):
        """销毁并重建主界面：语言 / 主题切换共用，保留日志、页签与全部变量状态。"""
        try:
            cur_tab = self.nb.index(self.nb.select())
        except Exception:
            cur_tab = 0
        old_log = ""
        try:
            old_log = self.logbox.get("1.0", "end-1c")
        except Exception:
            pass
        for w in self.root.winfo_children():
            w.destroy()
        # 各 _build 方法幂等；复用 __init__ 创建的 var，勾选/输入值天然保留。
        self.root.title(self.S["w_title"] % (APP_CN, APP_EN, APP_VER))
        self.root.configure(bg=str(BG))
        dark = pal.current_theme() == THEME_DARK
        apply_theme_defaults(self.root)
        apply_window_theme(self.root, dark)
        apply_theme_to_toplevels(self.root, dark)
        self._style()
        self._menu()
        self._top(self.root)
        self._tabs(self.root)
        self._log(self.root)
        self._status(self.root)
        self.status_var.set(self.S["st_ready"])
        self.reload_rows()
        self._fill_chap_pick()
        self._fill_clean_pick()
        # 新建的按钮默认是 normal：把「忙 / 试分中」的置灰状态补回来。
        self._sync_chap_buttons()
        try:
            self.nb.select(cur_tab)
        except Exception:
            self.nb.select(0)
        if old_log:
            self.logbox.insert("end", old_log + "\n")

    def switch_lang(self, lang):
        """窗口内即时切换语言：就地重建全部界面控件（数据留在 self.books）。"""
        if lang == self.lang:
            return
        if self.busy:
            # radiobutton 会先改变量再调命令：拒绝切换时把圆点拨回实际语言。
            self._lang_rb.set(self.lang)
            messagebox.showinfo(self.S["lang_busy"], self.S["lang_busy_msg"])
            return
        self.lang = lang
        self.S = TEXTS[lang]
        self.cfg["lang"] = lang
        core.save_config(self.cfg)
        self._rebuild_ui()
        self.log("✓ Language switched / 语言已切换：%s" % ("English" if lang == EN else "中文"))

    def switch_theme(self, pref, _force=False):
        """切换显示主题：auto 跟随 Windows，light/dark 固定；立即重建界面。"""
        if pref not in (THEME_AUTO, THEME_LIGHT, THEME_DARK):
            pref = THEME_AUTO
        if (not _force and pref == self.ui_theme
                and pal.effective_theme(pref) == pal.current_theme()):
            return
        if self.busy:
            # 同上：菜单变量先被 radiobutton 改掉，拒绝时拨回当前实际偏好。
            self._theme_rb.set(self.ui_theme)
            messagebox.showinfo(self.S["theme_busy"], self.S["theme_busy_msg"])
            return
        self.ui_theme = pref
        self.cfg["ui_theme"] = pref
        core.save_config(self.cfg)
        pal.apply_theme(pref)
        self._rebuild_ui()
        label = {THEME_AUTO: self.S["theme_auto"],
                 THEME_LIGHT: self.S["theme_light"],
                 THEME_DARK: self.S["theme_dark"]}[pref]
        self.log(self.S["log_theme_changed"].format(label))

    def _watch_system_theme(self):
        """自动模式下轮询 Windows 颜色模式；忙时先不重建，等空闲后再跟进。"""
        if (self.ui_theme == THEME_AUTO and not self.busy
                and pal.effective_theme(THEME_AUTO) != pal.current_theme()):
            self.switch_theme(THEME_AUTO, _force=True)
        self.root.after(1000, self._watch_system_theme)

    def on_close(self):
        cfg = self.cfg
        cfg["lastdir"] = self.dir_var.get()
        cfg["outdir"] = self.out_var.get()
        cfg["mode"] = self.mode_var.get()
        core.save_config(cfg)
        # 全局分章规则 / 删章记录改过但还没落盘（比如只改了规则没试分）就补一次
        if self._idx_dirty:
            self._save_books_index()
        # 关窗前收尾事件循环：取消在跑的任务 → 等它们的 finally 跑完（在写的
        # epub/txt 不会留半截）→ 关线程池。必须在 destroy 之前做，否则
        # 协程里再往队列塞事件就没人消费了。
        self.cancel = True
        jzasync.shutdown_runner()
        self.root.destroy()

    def pick_dir(self):
        d = filedialog.askdirectory(initialdir=self.dir_var.get() or None)
        if d:
            self.dir_var.set(d)
            self.out_var.set(d.rstrip("\\/") + self.S["out_suffix"])
            self.do_scan()

    def pick_out(self):
        d = filedialog.askdirectory(initialdir=self.out_var.get() or self.dir_var.get() or None)
        if d:
            self.out_var.set(d)

    def sync_out(self):
        if not self.out_var.get() and self.dir_var.get():
            self.out_var.set(self.dir_var.get().rstrip("\\/") + self.S["out_suffix"])

    def _insert_with_links(self, widget, text):
        """写入只读 Text，并把 http(s) 链接标蓝加下划线、鼠标可点击。"""
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        links = []
        for i, m in enumerate(_URL_RE.finditer(text)):
            tag = "url%d" % i
            widget.tag_add(tag, "1.0 + %d chars" % m.start(),
                           "1.0 + %d chars" % m.end())
            widget.tag_configure(tag, foreground=BLUE, underline=True)
            links.append((tag, m.group(0)))
        widget._links = links
        widget.configure(state="disabled")
        self._bind_link_click(widget)

    def _bind_link_click(self, widget):
        def _hit(event):
            index = "@%d,%d" % (event.x, event.y)
            for tag, url in getattr(widget, "_links", ()):
                try:
                    if tag in widget.tag_names(index):
                        return url
                except tk.TclError:
                    pass
            return None

        def _motion(event):
            widget.configure(cursor="hand2" if _hit(event) else "")

        def _click(event):
            url = _hit(event)
            if url:
                try:
                    webbrowser.open(url)
                except Exception:      # noqa: BLE001 —— 浏览器打不开就忽略
                    pass

        widget.bind("<Motion>", _motion)
        widget.bind("<Button-1>", _click)

    def show_text(self, title, body):
        S = self.S
        w = tk.Toplevel(self.root)
        w.title(title)
        w.configure(bg=BG)
        _center_win(w, 640, 520)  # 说明窗同样按 DPR 缩放并居中
        # 按钮先占位：正文 expand=True 会把后 pack 的按钮挤成 0 高
        ttk.Button(w, text=S["d_close"], style="Soft.TButton",
                   command=w.destroy).pack(side="bottom", pady=px(8))
        t = tk.Text(w, wrap="word", font=FONT, bg=FIELD, fg=INK,
                    padx=px(12), pady=px(10),
                    relief="flat", borderwidth=0, highlightthickness=0)
        self._insert_with_links(t, body)
        t.pack(fill="both", expand=True, padx=px(6), pady=(px(6), 0))

    def _warn_update_status(self):
        """自动替换脚本把结果写在临时状态文件里；失败则下次启动时提示。"""
        status = core.read_update_status()
        launch = core.read_update_marker(core.launch_marker_path())
        if not status and not launch:
            return
        core.clear_update_status()
        core.clear_update_markers()
        if status.startswith("OK"):
            return
        if status:
            msg = self.S["upd_status_fail"].format(status[:400])
        else:
            msg = self.S["upd_launch_fail"].format(launch[:120])
        messagebox.showwarning(self.S["upd_title"], msg)

    def show_about(self):
        """版权与许可：MIT 全文、署名要求、第三方组件、免责。
        用带滚动的窗口而不是 messagebox——内容长了 messagebox 会截断。"""
        S = self.S
        w = tk.Toplevel(self.root)
        w.title(S["about_win"])
        w.configure(bg=BG)
        w.transient(self.root)
        _center_win(w, 700, 600)

        head = tk.Frame(w, bg=CARD, highlightthickness=1,
                        highlightbackground=LINE)
        head.pack(fill="x", padx=px(10), pady=(px(10), px(6)))
        tk.Label(head, text=S["about_title"] % (APP_CN, APP_EN + " " + APP_VER),
                 bg=CARD, fg=INK, font=FONT_B).pack(anchor="w", padx=px(12),
                                                    pady=(px(9), px(1)))
        tk.Label(head, text=S["about_sub"], bg=CARD, fg=MUTED,
                 font=FONT_S).pack(anchor="w", padx=px(12), pady=(0, px(9)))

        full = S["about_body"].format(ver=APP_VER)

        # 底栏先 pack(side="bottom") 占位，再让正文 expand 吃掉剩余高度
        bar = tk.Frame(w, bg=BG)
        bar.pack(side="bottom", fill="x", padx=px(10), pady=px(10))
        ttk.Button(bar, text=S["b_copy_about"], style="Soft.TButton",
                   command=lambda: self._clip(full)).pack(side="left")
        ttk.Button(bar, text=S["b_copy_mit"], style="Soft.TButton",
                   command=lambda: self._clip(MIT_TEXT)).pack(side="left", padx=px(6))
        ttk.Button(bar, text=S["d_close"], style="Soft.TButton",
                   command=w.destroy).pack(side="right")

        body = tk.Frame(w, bg=BG)
        body.pack(fill="both", expand=True, padx=px(10))
        txt = tk.Text(body, wrap="word", font=FONT, bg=FIELD, fg=INK,
                      relief="flat", borderwidth=0, highlightthickness=1,
                      highlightbackground=LINE, highlightcolor=BLUE,
                      padx=px(12), pady=px(10), spacing3=px(2))
        sb = ttk.Scrollbar(body, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        txt.pack(side="left", fill="both", expand=True)
        self._insert_with_links(txt, full)

    def _clip(self, text):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update_idletasks()

    def _log(self, root):
        S = self.S
        f = ttk.LabelFrame(root, text=S["grp_log"], height=px(130),
                           style="Card.TLabelframe")
        f.pack(fill="x", padx=px(8), pady=(0, px(4)))
        f.pack_propagate(False)
        self.logbox = tk.Text(f, height=7, font=FONT_S, bg=FIELD, fg=INK,
                              relief="flat", borderwidth=0, highlightthickness=1,
                              highlightbackground=LINE, highlightcolor=BLUE)
        sb = ttk.Scrollbar(f, orient="vertical", command=self.logbox.yview)
        self.logbox.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y", padx=(0, px(4)), pady=px(4))
        self.logbox.pack(fill="both", expand=True, padx=px(4), pady=px(4))
        self._cardify(f)

    def _status(self, root):
        """状态栏：不用 sunken（那是 3D 凹槽感），改成一条细横线压住。"""
        bar = ttk.Frame(root)
        bar.pack(fill="x", padx=px(8), pady=(0, px(6)))
        ttk.Separator(bar, orient="horizontal").pack(fill="x", pady=(0, px(3)))
        ttk.Label(bar, textvariable=self.status_var, anchor="w",
                  foreground=MUTED, font=FONT_S,
                  padding=(px(2), 0)).pack(fill="x")

    def first_selected(self):
        for b in self.books:
            if b["sel"]:
                return b
        return None

    def selected_books(self):
        """①书库当前勾选的全部书，按入库顺序。"""
        return [b for b in self.books if b.get("sel")]

    @staticmethod
    def _alive(w):
        """控件是否还在：切换语言会把整棵界面树销毁后重建，旧引用会先失效一阵。"""
        try:
            return w is not None and bool(w.winfo_exists())
        except Exception:
            return False
