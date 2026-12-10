# -*- coding: utf-8 -*-
"""jzui.cover_picker

职责
    封面选择窗：内置风格卡片、自动封面生成、换封面（本地图 / 网络图下载）。
不负责
    不画封面本身（core.cover 负责）、不写 EPUB。
依赖
    依赖 core.cover 的绘制与下载、core.export.naming 定文件名、jzui.uiutil 换算尺寸。
公开符号
    COVER_THUMB_W、COVER_THUMB_H、COVER_CARD_PAD、COVER_GRID_GAP、COVER_PICKER_W、COVER_PICKER_H、COVER_URL_W、CoverPicker
维护提示
    自动封面在后台线程里生成，界面只通过 self._poll 轮询结果；换封面会先复制到缓存，避免用户删掉原图后封面丢失。
"""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import core
import jzasync
import base64
import io
import os
import queue
from .palette import (
    BG, CARD, FONT_B, FONT_S, INK, LINE, MUTED, RED, menu_kwargs,
)
from .theme_picker import _cache_dir
from .uiutil import _SCALE, _center_win, _wrap_label, px, safe_name
try:  # 封面卡片的平滑缩放；没有 Pillow 时退回整数抽样
    from PIL import Image as _PILImage
except Exception:
    _PILImage = None

COVER_THUMB_W, COVER_THUMB_H = 132, 184  # 网格里每本书的缩略图上限


COVER_CARD_PAD = 8  # 卡片内留白（单边）


COVER_GRID_GAP = 12  # 卡片之间 / 与窗口边缘的留白


COVER_PICKER_W, COVER_PICKER_H = 900, 720  # 窗口初始尺寸


COVER_URL_W = 560  # 网络封面输入框窗口宽度


def _join_blocks(*parts):
    """把几段正文（标题、前/后一章的正文）用空行接起来，去掉多余的首尾空行。

    「删除章节」只删目录条目：被删章的「标题+正文」就靠它并进上一章正文末尾
    （书开头被删则并到下一章开头），正文一个字都不丢。
    """
    return "\n\n".join(p.strip("\n") for p in parts if p and p.strip())


def _book_key(path):
    """封面映射的键：同一本书换个相对/绝对写法也能对上。"""
    try:
        return os.path.normcase(os.path.abspath(path))
    except Exception:
        return str(path or "")


def _manual_rec(line, title, orig, rows):
    """一条「用户手动创建章节」的索引记录（随书条目落盘，见 core.MANUAL_KEYS）。"""
    try:
        line = int(line)
    except (TypeError, ValueError):
        line = 0
    try:
        rows = int(rows)
    except (TypeError, ValueError):
        rows = 0
    return {"line": max(0, line), "title": (title or "").strip(),
            "text": (orig or "").strip(), "rows": max(0, rows)}


def _chap_protect(adds):
    """手工章节标题行的原文（已 strip）：清洗规则不许删这几行。"""
    return [r.get("text") for r in (adds or ()) if r.get("text")]


def _remap_del(old, new, dels):
    """把删章下标从旧切分结果平移到新结果上（新建章节会让后面的章整体后移）。

    old / new 都是 [(标题, 正文, 起始行号)]。手工建章只会往列表里插条目，
    原有章的顺序与标题都不变，所以按标题顺序配对；不按行号配对是因为手工
    章节的标题行会被清洗规则特意保住，前后两次切分的行号可能整体差一行。
    配不上的（那一章正好被手工章节顶掉了）就丢掉这条删除记录。
    """
    pos, where = 0, {}
    for i, (t, _bd, _ln) in enumerate(old):
        for j in range(pos, len(new)):
            if new[j][0] == t:
                where[i] = j
                pos = j + 1
                break
    return sorted({where[i] for i in dels if i in where})


def _source_from_bytes(data, name="cover.jpg"):
    """把内存里的封面字节读成「可反复缩放」的源，交给 _fit_photo。"""
    if not data:
        return None
    if _PILImage is not None:
        try:
            im = _PILImage.open(io.BytesIO(data))
            im.load()
            return ("pil", im.convert("RGB"))
        except Exception:
            pass
    try:  # 没有 Pillow：落个临时文件让 tk 自己认（只认 PNG/GIF）
        path = os.path.join(_cache_dir(), "cover-view" + os.path.splitext(name)[1])
        with open(path, "wb") as f:
            f.write(data)
        return ("tk", tk.PhotoImage(file=path))
    except Exception:
        return None


def _fit_photo(src, w, h):
    """封面等比缩进 (w, h) 的框里，空缺处补当前卡片底色。

    书封比例不一，硬拉伸会变形；以前固定补纯白，深色主题下四周就露出一圈
    白边。改成卡片同色后，留白与容器连成一片，比例与布局都不用动。
    """
    if src is None:
        return None
    w, h = max(1, int(w)), max(1, int(h))
    kind, obj = src
    if kind == "pil":
        try:
            im = obj.copy()
            im.thumbnail((w, h), getattr(_PILImage, "LANCZOS", 1))
            box = _PILImage.new("RGB", (w, h), str(CARD))
            box.paste(im, ((w - im.size[0]) // 2, (h - im.size[1]) // 2))
            try:
                from PIL import ImageTk
                return ImageTk.PhotoImage(box)
            except Exception:
                buf = io.BytesIO()
                box.save(buf, format="PNG", compress_level=1)
                return tk.PhotoImage(
                    data=base64.b64encode(buf.getvalue()).decode("ascii"))
        except Exception:
            return None
    k = max(1, -(-obj.width() // w), -(-obj.height() // h))  # 向上取整
    return obj.subsample(k, k) if k > 1 else obj


class CoverPicker:
    """导出封面设置窗：网格列出本次要导出的书，右键逐本换封面。

    打开先逐本准备封面（后台协程算一张贴一张，几百本也不会把界面冻住）：
    用户挑过的图 / 下载来的图优先，其次是同名本地图，都没有就按内置风格现画。
    右键菜单三项：「选择封面图片」挑本地图，只把 prepare_cover_image 的结果
    留在内存里；「下载网络封面」填链接自动下载，转成 JPEG 后按书籍文件名存进
    导出目录；没有本地同名封面的书还多一项「更换默认封面」，收着全部内置
    风格，只改这一本。底栏「默认封面」下拉框则把所有内置封面的书统一换风格。
    确定后整份映射交回主窗口，导出 EPUB 时按这里看到的封面原样写进书里。
    """

    def __init__(self, parent, books, covers, outdir, lang, S,
                 style=None, pins=None):
        self.books = list(books)
        self.outdir = (outdir or "").strip()
        self.lang = lang
        self.S = S
        self.result = None
        self.covers = dict(covers or {})  # {书籍路径键: cover_for_book 元组}
        # 内置封面：全局默认风格 + 每本书画它时用的风格（重开窗口据此还原）
        self.style = (style if style in core.cover_style_ids()
                      else core.DEFAULT_COVER_STYLE)
        self.pins = dict(pins or {})  # {书籍键: 内置风格 id}
        self.result_style = self.style
        self.result_pins = dict(self.pins)
        self._style_by_name = {core.cover_style_name(sid, lang): sid
                               for sid in core.cover_style_ids()}
        self._origin = {}  # 序号 -> "local" / "builtin" / "user"
        self._gen = 0  # 批次号：换了风格就作废旧批次的结果
        self._cards = {}  # 序号 -> 卡片控件
        self._thumb = (px(COVER_THUMB_W), px(COVER_THUMB_H))
        self._card_w = self._thumb[0] + 2 * px(COVER_CARD_PAD)
        self._cols = 0
        self._runner = jzasync.get_runner()
        # 待出封面的书：(批次, 序号, 强制风格)。主线程 put、协程 await get
        self._tasks = self._runner.make_queue()
        self._q = queue.Queue()  # 协程算好的封面 → 主线程
        self._dlq = queue.Queue()  # 协程下载回来的封面 → 主线程
        self._nq = queue.Queue()  # 协程要在主线程做的零碎事（提示、改状态栏）
        self._dead = False
        self._build(parent)
        self._runner.submit(self._worker())
        for i in range(len(self.books)):
            self._tasks.put((0, i, None))
        self._poll()

    # -------------------------------------------------------- 界面
    def _build(self, parent):
        S = self.S
        win = self._win = tk.Toplevel(parent)
        win.title(S["cover_pick"])
        win.transient(parent)
        win.configure(bg=BG)
        win.resizable(True, True)
        win.minsize(px(520), px(420))
        win.protocol("WM_DELETE_WINDOW", self._cancel)
        win.bind("<Escape>", lambda _e: self._cancel())
        _center_win(win, COVER_PICKER_W, COVER_PICKER_H)

        bar = ttk.Frame(win)
        bar.pack(side="bottom", fill="x", padx=px(12), pady=px(10))
        ttk.Button(bar, text=S["d_ok"], style="Accent.TButton",
                   command=self._ok).pack(side="right")
        ttk.Button(bar, text=S["d_cancel"], style="Soft.TButton",
                   command=self._cancel).pack(side="right", padx=px(6))
        # 取消左边：默认封面下拉框，一次改掉所有「没有本地封面」的书
        self.style_var = tk.StringVar(
            value=core.cover_style_name(self.style, self.lang))
        self.cb_style = ttk.Combobox(
            bar, state="readonly", width=10, textvariable=self.style_var,
            values=[core.cover_style_name(sid, self.lang)
                    for sid in core.cover_style_ids()])
        self.cb_style.pack(side="right", padx=(px(10), 0))
        self.cb_style.bind("<<ComboboxSelected>>", self._on_style_all)
        ttk.Label(bar, text=S["cover_default"]).pack(side="right")
        # 下载/读图的即时反馈：不弹窗也能看到结果（失败仍走警告框）
        self._status = ttk.Label(win, text="", foreground=MUTED, font=FONT_S)
        self._status.pack(side="bottom", fill="x", padx=px(12))
        # 操作提示放顶部并跟随窗口宽度折行：塞在底栏里，窗口一窄就被挤掉半句
        tip = ttk.Label(win, text=S["cover_pick_hint"], foreground=MUTED,
                        font=FONT_S, justify="left")
        tip.pack(side="top", fill="x", padx=px(12), pady=(px(8), 0))
        tip.bind("<Configure>", _wrap_label)

        wrap = ttk.Frame(win)
        wrap.pack(side="top", fill="both", expand=True,
                  padx=(px(12), px(4)), pady=(px(10), 0))
        vsb = ttk.Scrollbar(wrap, orient="vertical")
        vsb.pack(side="right", fill="y")
        cv = self._cv = tk.Canvas(wrap, bg=BG, highlightthickness=0, bd=0,
                                  yscrollincrement=px(18))
        vsb.configure(command=cv.yview)
        cv.configure(yscrollcommand=vsb.set)
        cv.pack(side="left", fill="both", expand=True)
        inner = self._inner = ttk.Frame(cv)
        self._cv_win = cv.create_window((0, 0), window=inner, anchor="nw")
        cv.bind("<Configure>", self._on_cv_resize)
        cv.bind("<MouseWheel>", self._wheel)
        inner.bind("<MouseWheel>", self._wheel)
        inner.bind("<Configure>",
                   lambda _e: cv.configure(scrollregion=cv.bbox("all")))

        for i, b in enumerate(self.books):
            self._cards[i] = self._make_card(i, b)
        self._arrange()

    def _make_card(self, i, b):
        """一本书一张卡：封面在上，书名、作者依次往下（整块可右键）。"""
        S = self.S
        pad, gap = px(COVER_CARD_PAD), px(COVER_GRID_GAP)
        tw, th = self._thumb
        card = tk.Frame(self._inner, bg=CARD, highlightthickness=1,
                        highlightbackground=LINE, bd=0)
        card.grid(row=0, column=0, padx=gap // 2, pady=gap // 2, sticky="n")
        box = tk.Frame(card, bg=CARD, bd=0, width=tw, height=th)
        box.pack_propagate(False)  # 尺寸固定，图片只往里缩
        box.pack(padx=pad, pady=(pad, px(4)))
        img = tk.Label(box, bd=0, bg=CARD)
        hint = tk.Label(box, bg=CARD, fg=MUTED, font=FONT_S,
                        text=S["cover_preparing"], justify="center",
                        wraplength=tw - px(10))
        hint.place(relx=.5, rely=.5, anchor="center")
        title = tk.Label(card, text=b.get("title") or b.get("name") or "",
                         bg=CARD, fg=INK, font=FONT_B, anchor="w",
                         justify="left", wraplength=tw)
        title.pack(fill="x", padx=pad)
        author = tk.Label(card, text=b.get("author") or "",
                          bg=CARD, fg=MUTED, font=FONT_S, anchor="w",
                          justify="left", wraplength=tw)
        author.pack(fill="x", padx=pad, pady=(0, pad))
        for w in (card, box, img, hint, title, author):
            w.bind("<Button-3>", lambda e, k=i: self._menu(e, k))
            w.bind("<MouseWheel>", self._wheel)
        return {"frame": card, "box": box, "img": img, "hint": hint,
                "title": title, "author": author, "photo": None}

    def _menu(self, e, i):
        """右键菜单：换成本地图片、从网络下载，或（没有本地封面时）换内置风格。"""
        S = self.S
        m = tk.Menu(self._win, tearoff=0, **menu_kwargs())
        m.add_command(label=S["cover_pick_img"],
                      command=lambda: self.pick_image(i))
        m.add_command(label=S["cover_dl"],
                      command=lambda: self.download(i))
        if self._can_set_default(i):  # 有同名本地图的书不给这一项
            sub = tk.Menu(m, tearoff=0, **menu_kwargs())
            for sid in core.cover_style_ids():
                sub.add_command(label=core.cover_style_name(sid, self.lang),
                                command=lambda s=sid, k=i: self.set_default(k, s))
            m.add_cascade(label=S["cover_new_default"], menu=sub)
        try:
            m.tk_popup(e.x_root, e.y_root)
        except tk.TclError:
            pass

    # -------------------------------------------------------- 自动封面
    async def _worker(self):
        """协程：按任务队列逐本出封面（打开时排一轮，换风格再排一轮）。

        每本都要扫同名图、读图、PIL 编码，这段阻塞活整段丢线程池；
        协程只负责排队、作废旧批次，再把结果塞回主线程。
        """
        while not self._dead:
            item = await self._tasks.get()
            if item is None or self._dead:   # 窗口关了：收工
                return
            gen, i, style = item
            if gen < self._gen:  # 已被后来的「统一换风格」作废
                continue
            got = await jzasync.run_sync(self._prepare, i, style)
            if self._dead:
                return
            self._q.put((gen, i, got))

    def _prepare(self, i, style):
        """算一本书这次该用的封面，返回 (封面元组, 来源, 内置风格)。

        来源：user=用户挑过/下载过，local=同名本地图，builtin=内置现画。
        风格换了（style 给了）就把内置封面按新风格重画，别的来源一律不动。
        """
        b = self.books[i]
        key = _book_key(b.get("path"))
        # 同名本地图永远最优先，与 cover_for_book 的 "auto" 一个口径
        found = None
        try:
            found = core.find_cover_image(b.get("path") or "",
                                            b.get("title") or "", self.outdir)
        except Exception:
            found = None
        if found:
            try:
                got = core.prepare_cover_image(found)
            except Exception:
                got = None
            if got:
                return got, "local", None
        pin = self.pins.get(key)
        if pin:
            if style is None:
                got = self.covers.get(key)
                if got is not None:  # 重开窗口：上次画好的直接用
                    return got, "builtin", pin
            return self._make_default(b, style or pin), "builtin", style or pin
        got = self.covers.get(key)
        if got is not None:
            return got, "user", None
        used = style or self.style
        return self._make_default(b, used), "builtin", used

    def _make_default(self, b, sid):
        """按内置风格画一本书的封面；画不出来（没装 Pillow）返回 None。"""
        try:
            return core.make_cover(b.get("title") or "", b.get("author") or "",
                                     style=sid)
        except Exception:
            return None

    def _poll(self):
        """主线程收后台结果：封面一张张贴，下载结果落到卡片上。"""
        if self._dead:
            return
        try:
            while True:
                gen, i, res = self._q.get_nowait()
                if gen != self._gen:  # 旧批次：风格已经换过，丢弃
                    continue
                got, origin, pin = res
                self._origin[i] = origin
                key = _book_key(self.books[i].get("path"))
                if pin:
                    self.pins[key] = pin
                else:
                    self.pins.pop(key, None)
                self._show(i, got)
        except queue.Empty:
            pass
        try:
            while True:
                i, got, dest = self._dlq.get_nowait()
                if got:
                    self._set_user_cover(i, got)
                    self._status.configure(text=self.S["cover_dl_ok"].format(dest))
                else:
                    self._status.configure(text="")
                    messagebox.showwarning(self.S["d_warn"],
                                           self.S["cover_dl_fail"],
                                           parent=self._win)
        except queue.Empty:
            pass
        try:
            while True:
                fn, args, kwargs = self._nq.get_nowait()
                fn(*args, **kwargs)
        except queue.Empty:
            pass
        try:
            self._win.after(80, self._poll)
        except tk.TclError:
            pass

    def _ui(self, fn, *args, **kwargs):
        """协程回主线程做事（弹提示、改状态栏）：塞进队列由 _poll 执行。"""
        self._nq.put((fn, args, kwargs))

    def _show(self, i, got):
        """自动封面到位：有图就贴，没有（没装 Pillow 又找不到同名图）写「无封面」。"""
        card = self._cards.get(i)
        if card is None:
            return
        if got and got[0]:
            self._set_cover(i, got)
            return
        card["img"].place_forget()
        card["hint"].configure(text=self.S["cov_none"], fg=MUTED)
        card["hint"].place(relx=.5, rely=.5, anchor="center")

    def _set_user_cover(self, i, got):
        """用户自己挑的图（本地选图 / 网络下载）：以后统一换风格不再碰它。"""
        self.pins.pop(_book_key(self.books[i].get("path")), None)
        self._origin[i] = "user"
        self._set_cover(i, got)

    def _set_cover(self, i, got):
        """把一本书的封面换成新图：记进映射并刷新卡片缩略图。"""
        b = self.books[i]
        self.covers[_book_key(b.get("path"))] = got
        card = self._cards.get(i)
        if card is None:
            return
        photo = _fit_photo(_source_from_bytes(got[0], got[1]), *self._thumb)
        card["photo"] = photo  # 保住引用，否则 tk 图会被回收掉
        if photo is not None:
            card["hint"].place_forget()
            card["img"].configure(image=photo)
            card["img"].place(relx=.5, rely=.5, anchor="center")
        else:
            card["img"].place_forget()
            card["hint"].configure(text=self.S["cover_img_bad"], fg=RED)
            card["hint"].place(relx=.5, rely=.5, anchor="center")

    # -------------------------------------------------------- 内置封面
    def _can_set_default(self, i):
        """有同名本地图的书不参与「更换默认封面」：本地图永远优先。"""
        if i in self._origin:
            return self._origin[i] != "local"
        b = self.books[i]
        try:
            return not core.find_cover_image(b.get("path") or "",
                                               b.get("title") or "",
                                               self.outdir)
        except Exception:
            return True

    def _on_style_all(self, _e=None):
        """底栏下拉框换风格：所有内置封面的书统一重画，用户挑的图不动。"""
        sid = self._style_by_name.get(self.style_var.get())
        if not sid or sid == self.style:
            return
        self.style = sid
        self.result_style = sid
        self._gen += 1  # 换风格了：旧批次的结果全部作废
        for i in range(len(self.books)):
            origin = self._origin.get(i)
            if origin == "builtin":
                self._tasks.put((self._gen, i, sid))  # 内置封面按新风格重画
            elif origin is None:
                self._tasks.put((self._gen, i, None))  # 还没出图：按新默认重算
        self._status.configure(text=self.S["cover_style_all"].format(
            core.cover_style_name(sid, self.lang)))

    def set_default(self, i, sid):
        """右键给这一本换内置封面：只改这一本，不动其他书。

        PIL 画一张要几十到几百毫秒，丢后台协程画，画好由 _poll 贴到卡片上。
        """
        if not self._can_set_default(i):
            return
        key = _book_key(self.books[i].get("path"))
        self.pins[key] = sid          # 先记下来：之后统一换风格按它重画
        self._origin[i] = "builtin"
        self._status.configure(text=self.S["cover_style_one"].format(
            core.cover_style_name(sid, self.lang)))
        self._runner.submit(self._default_cover_job(i, sid))

    async def _default_cover_job(self, i, sid):
        got = await jzasync.run_sync(self._make_default, self.books[i], sid)
        self._q.put((self._gen, i, (got, "builtin", sid)))

    # -------------------------------------------------------- 换封面
    def pick_image(self, i):
        """从本地挑一张图：只转格式留在内存里，不往磁盘写文件。

        选图后要解码 + 缩放 + 转 JPEG（大照片能到一两秒），放后台协程做，
        选完窗口照样可以点别的。
        """
        S = self.S
        # 只列常见图片格式：选到别的文件也读不出来，不如直接把范围框死
        path = filedialog.askopenfilename(
            parent=self._win, title=S["cover_pick_img"],
            filetypes=[(S["cover_img_filter"],
                        "*.jpg *.jpeg *.png *.gif *.webp *.bmp")])
        if not path:
            return
        self._runner.submit(self._pick_image_job(i, path))

    async def _pick_image_job(self, i, path):
        S = self.S
        got = await jzasync.run_sync(core.prepare_cover_image, path)
        if not got:
            self._ui(messagebox.showwarning, S["d_warn"], S["cover_pick_fail"])
            self._ui(self._status.configure, text="")
            return
        self._q.put((self._gen, i, (got, "user", None)))
        self._ui(self._status.configure, text=os.path.basename(path))

    def download(self, i):
        """下载网络封面：先要链接，确认后下载、转 JPEG，按书籍文件名存进导出目录。"""
        S = self.S
        if not self.outdir:
            messagebox.showwarning(S["d_no_out"], S["d_no_out_msg"],
                                   parent=self._win)
            return
        url = self._ask_url()
        if not url:
            return
        dest = self._cover_dest(self.books[i])
        self._status.configure(text=S["cover_dl_wait"])
        self._runner.submit(self._dl_worker(i, url, dest))

    async def _dl_worker(self, i, url, dest):
        """协程：下载 + 转 JPEG + 写盘（都在线程池里），结果回主线程贴卡片。"""
        try:
            got = await core.download_cover_image_async(url, dest)
        except Exception:
            got = None
        self._dlq.put((i, got, dest))

    def _cover_dest(self, b):
        """导出目录下的封面文件：文件名取书籍文件名，统一 .jpg。"""
        stem = os.path.splitext(b.get("name") or os.path.basename(b.get("path") or ""))[0]
        stem = safe_name(stem, maxlen=80, fallback=self.S["unnamed"])
        return os.path.join(self.outdir, stem + ".jpg")

    def _ask_url(self):
        """图片链接输入框：确认返回链接，取消返回 None。"""
        S = self.S
        w = tk.Toplevel(self._win)
        w.title(S["cover_url_title"])
        w.transient(self._win)
        w.configure(bg=BG)
        w.resizable(False, False)
        got = {"url": None}
        bar = ttk.Frame(w)
        bar.pack(side="bottom", fill="x", padx=px(12), pady=px(10))

        def _ok(_e=None):
            url = var.get().strip()
            if not url:
                messagebox.showwarning(S["d_warn"], S["cover_url_bad"], parent=w)
                return
            got["url"] = url
            w.destroy()

        ttk.Button(bar, text=S["d_ok"], style="Accent.TButton",
                   command=_ok).pack(side="right")
        ttk.Button(bar, text=S["d_cancel"], style="Soft.TButton",
                   command=w.destroy).pack(side="right", padx=px(6))
        row = ttk.Frame(w)
        row.pack(fill="x", padx=px(12), pady=px(12))
        ttk.Label(row, text=S["cover_url_hint"]).pack(side="left")
        var = tk.StringVar()
        e = ttk.Entry(row, textvariable=var, width=52)
        e.pack(side="left", fill="x", expand=True, padx=(px(6), 0))
        e.bind("<Return>", _ok)
        w.bind("<Escape>", lambda _e: w.destroy())
        e.focus_set()
        w.update_idletasks()
        _center_win(w, COVER_URL_W,
                    int(round(w.winfo_reqheight() / max(_SCALE, 0.01))))
        w.grab_set()
        self._win.wait_window(w)
        return got["url"]

    # -------------------------------------------------------- 随窗口重排
    def _on_cv_resize(self, e):
        try:
            self._cv.itemconfigure(self._cv_win, width=e.width)
        except tk.TclError:
            return
        self._arrange(e.width)

    def _arrange(self, width=None):
        """按可用宽度算几列；列数变了才重排一次网格。"""
        if self._dead:
            return
        try:
            w = width or self._cv.winfo_width()
        except tk.TclError:
            return
        gap = px(COVER_GRID_GAP)
        cols = max(1, int(max(1, w) // (self._card_w + gap)))
        if cols == self._cols:
            return
        old, self._cols = self._cols, cols
        for c in range(max(cols, old)):
            on = c < cols
            self._inner.grid_columnconfigure(
                c, weight=1 if on else 0, uniform="cover" if on else "")
        for i in sorted(self._cards):
            self._cards[i]["frame"].grid_configure(
                row=i // cols, column=i % cols)

    def _wheel(self, e):
        """滚轮：一格滚 3 个单位（触控板的小 delta 会按 1 个走）。"""
        try:
            first, last = self._cv.yview()
        except Exception:
            return
        if first <= 0.0 and last >= 1.0:  # 内容不满一屏：不拦滚轮
            return
        delta = getattr(e, "delta", 0) or 0
        step = max(1, int(abs(delta) / 40))
        self._cv.yview_scroll(-step if delta > 0 else step, "units")

    # -------------------------------------------------------- 结果
    def _ok(self):
        self.result = dict(self.covers)
        self.result_style = self.style
        self.result_pins = dict(self.pins)
        self._close()

    def _cancel(self):
        self.result = None
        self._close()

    def _close(self):
        self._dead = True
        self._tasks.put(None)  # 让出封面协程收工
        try:
            self._win.destroy()
        except tk.TclError:
            pass

    def show(self):
        try:
            self._win.grab_set()
            self._win.wait_window()
        except tk.TclError:
            pass
        finally:
            self._dead = True
            self._tasks.put(None)
        return self.result
