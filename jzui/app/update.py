# -*- coding: utf-8 -*-
"""jzui.app.update

职责
    帮助菜单「检查更新」的界面流程：异步检查、新版本弹窗、下载/替换/重启或打开发布页。
不负责
    不实现版本比较、网络协议、下载与替换细节（全在 core.update）。
依赖
    依赖 core.update 的协程封装、jzasync 的后台调度、palette 的配色与 i18n 文案。
公开接口
    UpdateMixin（check_update 一个入口，其余以下划线开头，均经 self 调用）
共享状态
    _update_busy 在 AppBase.__init__ 里声明；本 mixin 只读写，不自建新状态。
维护提示
    tk 只能在主线程碰：后台协程一律用 self.ui_call 回主线程弹窗/改状态。
"""

import os
import sys
import tkinter as tk
import webbrowser
from tkinter import messagebox, ttk

import core

from ..palette import APP_VER, BG, CARD, FONT, FONT_B, FIELD, INK, LINE, MUTED
from ..uiutil import _center_win, px


class UpdateMixin:
    """检查更新流程。方法名与其余 mixin 不重叠。"""

    def check_update(self):
        if getattr(self, "_update_busy", False):
            return
        self._update_busy = True
        self.status_var.set(self.S["upd_checking"])
        self.run_bg(self._check_update_async())

    def _update_idle(self):
        """后台线程只改普通字段；碰 Tk 的部分交回主线程。"""
        self._update_busy = False
        self.ui_call(self._reset_update_status)

    def _reset_update_status(self):
        try:
            self.status_var.set(self.S["st_ready"])
        except tk.TclError:
            pass

    async def _check_update_async(self):
        S = self.S
        try:
            info = await core.check_latest_async(APP_VER)
        except Exception as exc:      # noqa: BLE001 —— 两类通道都失败，提示用户
            self._update_idle()
            self.ui_call(messagebox.showerror, S["upd_title"],
                         S["upd_check_fail"].format(exc))
            return

        self._update_idle()
        ver = str(info.get("version") or "")
        if core.parse_version(ver) is None:
            self.ui_call(messagebox.showerror, S["upd_title"],
                         S["upd_bad_version"].format(ver))
            return
        if not core.is_newer(ver, APP_VER):
            self.ui_call(messagebox.showinfo, S["upd_title"],
                         S["upd_no_update"].format(APP_VER))
            return
        self.ui_call(self._show_update_dialog, info)

    def _show_update_dialog(self, info):
        """只读 Text 展示版本与更新说明（发布说明可能很长，messagebox 会截断）。"""
        S = self.S
        ver = str(info.get("version") or "")
        w = tk.Toplevel(self.root)
        w.title(S["upd_found_title"].format(ver))
        w.configure(bg=BG)
        w.transient(self.root)
        _center_win(w, 640, 520)

        head = tk.Frame(w, bg=CARD, highlightthickness=1,
                        highlightbackground=LINE)
        head.pack(fill="x", padx=px(10), pady=(px(10), px(6)))
        tk.Label(head, text=S["upd_current"].format(APP_VER), bg=CARD, fg=MUTED,
                 font=FONT).pack(anchor="w", padx=px(12), pady=(px(9), px(1)))
        tk.Label(head, text=S["upd_latest"].format(ver), bg=CARD, fg=INK,
                 font=FONT_B).pack(anchor="w", padx=px(12), pady=(0, px(9)))

        bar = tk.Frame(w, bg=BG)
        bar.pack(side="bottom", fill="x", padx=px(10), pady=px(10))
        ttk.Button(bar, text=S["d_cancel"], style="Soft.TButton",
                   command=w.destroy).pack(side="right")
        ttk.Button(bar, text=S["d_ok"], style="Soft.TButton",
                   command=lambda: self._confirm_update(w, info)
                   ).pack(side="right", padx=(0, px(6)))

        body = tk.Frame(w, bg=BG)
        body.pack(fill="both", expand=True, padx=px(10))
        txt = tk.Text(body, wrap="word", font=FONT, bg=FIELD, fg=INK,
                      relief="flat", borderwidth=0, highlightthickness=1,
                      highlightbackground=LINE, padx=px(12), pady=px(10),
                      spacing3=px(2))
        sb = ttk.Scrollbar(body, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        txt.pack(side="left", fill="both", expand=True)
        hint = (S["upd_atom_hint"] if info.get("source") == "atom"
                else S["upd_api_hint"])
        txt.insert("1.0", "%s\n%s\n\n%s" % (
            S["upd_notes"], str(info.get("notes") or "-").strip() or "-", hint))
        txt.configure(state="disabled")

    def _confirm_update(self, win, info):
        win.destroy()
        S = self.S
        if info.get("source") == "atom":
            # 兜底通道没有可靠的程序包下载地址，按约定打开发布页
            self._open_release_page(core.LATEST_URL)
            return
        if core.current_exe_path() is None:
            messagebox.showinfo(S["upd_title"], S["upd_source_mode"])
            self._open_release_page(str(info.get("html_url") or core.RELEASES_URL))
            return
        self.status_var.set(S["upd_downloading"])
        self.run_bg(self._install_update(info))

    def _open_release_page(self, url):
        try:
            webbrowser.open(url)
        except Exception as exc:      # noqa: BLE001 —— 浏览器打不开也要有提示
            messagebox.showerror(self.S["upd_title"],
                                 self.S["upd_open_fail"].format(exc))

    async def _install_update(self, info):
        """下载 → 生成替换脚本 → 脱离主进程启动 → 关窗退出。"""
        S = self.S
        last = [-5]

        def progress(done, total):
            pct = int(done * 100 / total) if total else 0
            if pct - last[0] >= 5 or pct == 100:
                last[0] = pct
                self.q.put(("logprog", S["upd_progress"].format(pct)))

        try:
            package = await core.download_update_async(
                str(info.get("asset_url") or ""), str(info.get("digest") or ""),
                progress)
        except Exception as exc:      # noqa: BLE001
            self._update_idle()
            self.ui_call(messagebox.showerror, S["upd_title"],
                         S["upd_download_fail"].format(exc))
            return

        try:
            # PyInstaller 单文件版有两层进程：os.getpid() 是 Python 子进程，
            # 引导父进程也会占着 EXE；两个都等退出，复制才不会静默失败。
            pids = [os.getpid()]
            if getattr(sys, "frozen", False):
                pids.append(os.getppid())
            script = await core.prepare_replacement_async(
                package, core.current_exe_path(), pids)
            await core.launch_updater_async(script)
        except Exception as exc:      # noqa: BLE001
            self._update_idle()
            self.ui_call(messagebox.showerror, S["upd_title"],
                         S["upd_prepare_fail"].format(exc))
            return

        self.ui_call(self.status_var.set, S["upd_restarting"])
        # 经 after(0) 交给下一个 Tk 事件：poll() 正在处理队列，直接 destroy
        # 会让 poll 末尾的 after 注册抛 TclError。
        self.ui_call(self.root.after, 0, self.on_close)
