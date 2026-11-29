# -*- coding: utf-8 -*-
"""界面布局探测：逐个切页测量关键控件尺寸，防止出现 1×1 不可见控件。"""
import atexit
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
# 断言里的表头/按钮文案都按中文界面写：固定语言，别被用户配置或上个测试
# （_test_bilingual 会切换语言）带成英文，导致误报失败
os.environ["JUANZHI_LANG"] = "zh"
import tkinter as tk
from tkinter import ttk

import jzcore

# 界面探测也会走「试分章节」，那会顺手把分章规则写回索引：
# 测试不能改用户真实书库的 .deshelf_index.json，这里直接掐掉落盘
jzcore.save_index = lambda *a, **k: True

from Juanzhi_Desktop import App, safe_name, theme_title, _ellipsize, px

fails = []


def check(label, w, minw, minh):
    w.update_idletasks()
    ww, hh = w.winfo_width(), w.winfo_height()
    ok = ww >= minw and hh >= minh
    print(("  [OK]  " if ok else "  [FAIL]") + " %-16s %dx%d (要求 >=%dx%d)" % (label, ww, hh, minw, minh))
    if not ok:
        fails.append(label)


def pump_until(cond, label, timeout=30):
    """等后台协程把结果送回主线程（试分/已清洗内容都改成后台算了）。"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        root.update()
        if cond():
            return True
        time.sleep(0.02)
    fails.append(label)
    print("  [FAIL] %s -> 超时 %ds" % (label, timeout))
    return False


root = tk.Tk()
app = App(root)
root.geometry("1080x720")
root.update_idletasks()
root.update()
time.sleep(0.3)

# 界面探测只需要几本书：样本建在系统临时目录，跑完自动删（不再依赖 _test_core.py 的 _sample）
SAMPLE = tempfile.mkdtemp(prefix="deshelf_ui_")
atexit.register(shutil.rmtree, SAMPLE, ignore_errors=True)
_SAMPLES = {
    "界面样本一.txt": ("界面样本一\n作者：甲\n\n第1章 开始\n"
                  "　　正文第一段，用来测字数与清洗预览。\n"
                  "请收藏本站 www.example.com\n\n"
                  "第2章 继续\n　　正文第二段。\n"),
    "界面样本二.txt": ("《界面样本二》\n作者：乙\n\n第1章 开篇\n"
                  "　　正文甲。\n"
                  "上一页 | 返回目录 | 加入书签\n\n"
                  "第2章 承接\n　　正文乙。\n"),
}
for _name, _text in _SAMPLES.items():
    with open(os.path.join(SAMPLE, _name), "w", encoding="utf-8") as _f:
        _f.write(_text)

n = 0
for f in sorted(os.listdir(SAMPLE)):
    p = os.path.join(SAMPLE, f)
    if f.lower().endswith(".txt"):
        info = jzcore.scan_file(p)
        info["rel"] = f
        app.add_book(info)
        n += 1
root.update()
print("样本载入 %d 本" % n)
check("书库行数", app.tv, 1, 1)
print("  书库实际条目数：%d" % len(app.tv.get_children()))

print("\n== 页1 扫描入库 ==")
app.nb.select(app.tab_lib)
root.update()
check("书库 Treeview", app.tv, 500, 200)
check("停止按钮", app.btn_stop, 30, 12)

print("\n== 页2 批量清洗 ==")
app.nb.select(app.tab_clean)
root.update()
check("规则容器", app.tab_clean, 500, 200)
check("清洗前文本框", app.txt_before, 200, 80)
check("清洗后文本框", app.txt_after, 200, 80)
# 预览已经改成后台线程（含插图校验联网），这里等它跑完再读两栏
app.preview_clean()
_pv_state = str(app.btn_preview.cget("state"))   # 刚点下：任务在后台，按钮已置灰
_pv_deadline = time.time() + 20
while time.time() < _pv_deadline and app.busy:
    root.update()
    time.sleep(0.02)
root.update()
_pv_after = str(app.btn_preview.cget("state"))
if _pv_state != "disabled" or _pv_after != "normal":
    fails.append("预览按钮忙闲状态")
    print("  [FAIL] 预览按钮忙闲状态 %r -> %r" % (_pv_state, _pv_after))
else:
    print("  [OK]   预览按钮忙闲状态 disabled -> normal")
before = app.txt_before.get("1.0", "end-1c")
after = app.txt_after.get("1.0", "end-1c")
print("  预览对比：%r" % app.cmp_var.get())
if not before or not after:
    fails.append("清洗预览无内容")
    print("  [FAIL] 清洗预览无内容")
else:
    print("  [OK]   清洗预览有内容（前 %d 字 / 后 %d 字）" % (len(before), len(after)))

print("\n== 页3 智能分章 ==")
app.nb.select(app.tab_chap)
root.update()
check("章节 Treeview", app.tv_chap, 500, 100)
check("试分书下拉", app.cb_chap, 100, 18)
# 比“本机书库条目数”而不是“本次载入的样本数”：书库会从上次扫描的索引里恢复旧书
if n and len(list(app.cb_chap["values"])) != len(app.books):
    fails.append("试分书下拉未同步书库")
    print("  [FAIL] 试分书下拉未同步书库（书库 %d，下拉 %d）" % (len(app.books), len(list(app.cb_chap["values"]))))
else:
    print("  [OK]   试分书下拉已同步书库（%d 项）" % len(list(app.cb_chap["values"])))
app.preview_chap()
pump_until(lambda: len(app.tv_chap.get_children()) > 0, "试分结果回到表格")
cnt = len(app.tv_chap.get_children())
print("  分章结果：%s" % app.chap_var.get())
if cnt <= 0:
    fails.append("分章列表为空")
    print("  [FAIL] 分章列表为空")
else:
    print("  [OK]   分章列表 %d 行" % cnt)


def uick(label, got, want):
    ok = got == want
    print(("  [OK]  " if ok else "  [FAIL]") + " %s -> %r" % (label, got)
          + ("" if ok else "（期望 %r）" % (want,)))
    if not ok:
        fails.append(label)


print("\n== 页2b 已清洗内容 ==")
app.nb.select(app.tab_clean)
root.update()
check("已清洗内容按钮", app.btn_cleaned, 60, 18)
_ck = {"path": os.path.join(SAMPLE, "界面样本一.txt"), "name": "界面样本一.txt",
       "title": "界面样本一", "author": "甲", "rel": "界面样本一.txt", "sel": True}
_ck_title, _ck_rows, _ck_blank = app.cleaned_items(_ck)
print("  《%s》已清洗内容 %d 条 · 删除空行 %d 行"
      % (_ck_title, len(_ck_rows), _ck_blank))
uick("标题取书名", _ck_title, "界面样本一")
uick("每条都是三列（行号/规则/内容）", [len(r) for r in _ck_rows],
     [3] * len(_ck_rows))
uick("列出被删的推广行",
     any("请收藏本站" in txt for _ln, _r, txt in _ck_rows), True)
uick("每条带规则名",
     any(rule in ("站点宣传行", "含网址的行") for _ln, rule, _t in _ck_rows), True)
uick("空行/空格不列成条目", [r for r in _ck_rows if not r[2].strip()], [])
# 弹窗实测：临时只让样本书处于选中态，免得书库里恢复出来的旧书路径不存在
_saved_sel = [(b, b["sel"]) for b in app.books]
for _b, _s in _saved_sel:
    _b["sel"] = False
app.books.insert(0, _ck)
_before_tops = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
app.show_cleaned_items()
# 点下去到弹窗出来之间按钮要置灰：既防重复点，也让人看得出「点到了」
uick("计算期间按钮置灰", "disabled" in app.btn_cleaned.state(), True)
pump_until(lambda: len([w for w in root.winfo_children()
                        if isinstance(w, tk.Toplevel)]) > len(_before_tops),
           "已清洗内容弹窗弹出")
uick("弹窗出来按钮恢复可点", "disabled" in app.btn_cleaned.state(), False)
_tops = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
uick("点按钮弹出窗口", len(_tops) - len(_before_tops), 1)
_tv = getattr(app, "_cleaned_tv", None)
uick("弹窗里是列表视图", isinstance(_tv, ttk.Treeview), True)
uick("列表列数与明细一致", len(_tv["columns"]) if _tv else 0, 3)
uick("列表表头三项",
     [str(_tv.heading(c)["text"]) for c in _tv["columns"]] if _tv else [],
     ["原文行号", "匹配规则", "文本内容"])
uick("列表行数与明细一致", len(_tv.get_children()) if _tv else 0, len(_ck_rows))
uick("第一行三段齐全",
     [len(_tv.item(i, "values")) for i in (_tv.get_children()[:1] if _tv else [])],
     [3] if _ck_rows else [])


def _btn_styles(win):
    """弹窗里所有 ttk 按钮的 (文字, 样式)，用来核对配色是否与其它弹窗一致。"""
    got = []
    for c in win.winfo_children():
        if c.winfo_class() == "TButton":
            got.append((str(c.cget("text")), str(c.cget("style"))))
        got += _btn_styles(c)
    return got


_popup = [w for w in _tops if w not in _before_tops]
_popup = _popup[0] if _popup else None
uick("已清洗内容的关闭按钮用次级样式",
     ("关闭", "Soft.TButton") in (_btn_styles(_popup) if _popup else []), True)
for _w in _tops:
    if _w not in _before_tops:
        _w.destroy()

# 自定义规则弹窗：确定=主操作（实心蓝），取消=次操作（浅蓝描边）
app.edit_custom()
root.update()
_dlg = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
_dlg = _dlg[-1] if _dlg else None
_btns = _btn_styles(_dlg) if _dlg else []
uick("自定义规则确定用主样式", ("确定", "Accent.TButton") in _btns, True)
uick("自定义规则取消用次样式", ("取消", "Soft.TButton") in _btns, True)
if _dlg:
    _dlg.destroy()
app.books.remove(_ck)
for _b, _s in _saved_sel:
    _b["sel"] = _s

print("\n== 页2c 清洗前/后预览：自动换行 ==")
_t_pre, _t_post = app.txt_before, app.txt_after
uick("清洗前开启自动换行", _t_pre.cget("wrap"), "word")
uick("清洗后开启自动换行", _t_post.cget("wrap"), "word")
uick("两栏换行设置一致", _t_pre.cget("wrap"), _t_post.cget("wrap"))

# 灌一条超长行（中文 + 不可断的长网址）：应折成多行显示，而不是横向溢出被截掉
_long = "中文长行测试" * 12 + " 图片：http://example.com/" + "x" * 120
for _t in (_t_pre, _t_post):
    _t.configure(state="normal")
    _t.delete("1.0", "end")
    _t.insert("1.0", _long)
    _t.configure(state="disabled")
root.update()
root.update_idletasks()


def _disp_lines(t):
    """第一逻辑行实际占了多少个显示行：>1 说明确实折行了。"""
    got = t.count("1.0", "1.end", "displaylines")
    return got[0] if got else 0


uick("清洗前长行折成多行", _disp_lines(_t_pre) > 1, True)
uick("清洗后长行折成多行", _disp_lines(_t_post) > 1, True)

# 窗口变窄 → 折行位置跟着变（显示行数变多），两栏同步自适应
_n0 = (_disp_lines(_t_pre), _disp_lines(_t_post))
_w0 = root.winfo_width()
root.geometry("760x700")
root.update()
root.update_idletasks()
_n1 = (_disp_lines(_t_pre), _disp_lines(_t_post))
uick("变窄后清洗前重新折行", _n1[0] > _n0[0], True)
uick("变窄后清洗后重新折行", _n1[1] > _n0[1], True)
uick("两栏折行行数一致（同宽同字体）", _n1[0], _n1[1])
root.geometry("%dx700" % _w0)
root.update()
root.update_idletasks()

print("\n== 页3b 跳转异常位置 ==")
jump = app.btn_chap_jump


def _jstate():
    return str(jump.cget("state"))


for _iid in app.tv_chap.get_children():   # 清空表格，让初始状态与内容无关
    app.tv_chap.delete(_iid)
app.sync_chap_jump()
uick("列表无异常时置灰", _jstate(), "disabled")
# 造三个异常行（tag=bad 就是列表里「章节树异常」的唯一标记）
fakes = [app.tv_chap.insert("", "end", tags=("bad",), values=(9001, "假异常 A", "0", "第1章缺失"))
         for _ in range(3)]
app.sync_chap_jump()
uick("出现异常后可点", _jstate(), "normal")
app.jump_chap_bad()
uick("首次跳到第一个异常", app.tv_chap.selection(), (fakes[0],))
app.jump_chap_bad()
uick("再点跳到第二个异常", app.tv_chap.selection(), (fakes[1],))
app.jump_chap_bad()
uick("第三次跳到第三个异常", app.tv_chap.selection(), (fakes[2],))
app.jump_chap_bad()
uick("末尾回到第一个（循环）", app.tv_chap.selection(), (fakes[0],))
# 清掉异常行：按钮自动置灰，游标归零（下次从头开始）
for iid in fakes:
    app.tv_chap.delete(iid)
app.sync_chap_jump()
uick("异常清完后置灰", _jstate(), "disabled")
uick("清完后游标归零", app._chap_bad_last, "")

print("\n== 页4 导出分发 ==")
app.nb.select(app.tab_out)
root.update()
check("开始处理按钮", app.btn_go, 60, 18)
check("进度条", app.pb, 200, 10)
check("文件名下拉框", app.cb_name, 80, 18)
check("版面主题按钮", app.btn_theme, 60, 18)
check("封面按钮", app.btn_cover, 60, 18)
pats = app.name_pats()
want_pats = ["", "author - book", "[author] book", app.S["name_pat_book_author"], None]
ok = pats == want_pats
print(("  [OK]  " if ok else "  [FAIL]") + " 文件名预设映射 %r" % (pats,))
if not ok:
    fails.append("文件名预设映射")
app.cfg["name_fmt"] = "author - book"
app._restore_name_opt()
ok = app.cb_name.current() == 1 and app.name_format() == "author - book"
print(("  [OK]  " if ok else "  [FAIL]") + " 文件名预设可恢复")
if not ok:
    fails.append("文件名预设恢复")
app.cfg["name_fmt"] = "《book》·author"
app._restore_name_opt()
ok = app.cb_name.current() == len(app.name_labels) - 1 and \
    app.name_format() == "《book》·author"
print(("  [OK]  " if ok else "  [FAIL]") + " 自定义格式可恢复")
if not ok:
    fails.append("自定义格式恢复")
app.cfg["name_fmt"] = ""
app._restore_name_opt()
ok = app.cb_name.current() == 0 and app.name_format() == ""
print(("  [OK]  " if ok else "  [FAIL]") + " 保持原样时为书名")
if not ok:
    fails.append("保持原样")
got = safe_name(jzcore.apply_name_format("book/author", "斗破/苍穹", "天蚕土豆"), maxlen=80)
ok = got == "斗破苍穹天蚕土豆"
print(("  [OK]  " if ok else "  [FAIL]") + " 文件名非法字符已清掉 -> %r" % got)
if not ok:
    fails.append("文件名非法字符")
# 自定义格式确认后要显示在下拉框里（最后一项换成用户填的模板）
app._custom_fmt = "《book》·author"
app._refresh_name_box()
app.cb_name.set(app.name_labels[-1])
ok = app.cb_name.get() == "《book》·author" and app.name_labels[-1] == "《book》·author"
print(("  [OK]  " if ok else "  [FAIL]") + " 自定义格式显示在下拉框 -> %r" % app.cb_name.get())
if not ok:
    fails.append("自定义格式显示")

print("\n== 页4b 下载插图链接联动 ==")


def _imgdl():
    return ("disabled" in app.cb_imgdl.state(), bool(app.img_dl_var.get()))


app.rule_vars["imgkeep"].set(False)
root.update()
uick("未开「保留插图链接」→ 置灰且不勾", _imgdl(), (True, False))
app.rule_vars["imgkeep"].set(True)
root.update()
uick("勾上「保留插图链接」→ 放开并默认勾选", _imgdl(), (False, True))
app.img_dl_var.set(False)                       # 用户手动取消
root.update()
app.rule_vars["url"].set(False)                 # 换别的规则触发一次刷新
app.rule_vars["url"].set(True)
root.update()
uick("手动取消后不被强制勾回", _imgdl(), (False, False))
app.rule_vars["imgkeep"].set(False)
root.update()
uick("再关掉 → 置灰且清空勾选", _imgdl(), (True, False))
app.rule_vars["imgkeep"].set(True)
root.update()
uick("再次打开 → 又回到默认勾选", _imgdl(), (False, True))
app.rule_vars["imgkeep"].set(False)
root.update()

print("\n== 主题按钮：过长文本用省略号截断 ==")


def ui(label, ok, detail=""):
    print(("  [OK]  " if ok else "  [FAIL]") + " %s%s" % (label, detail))
    if not ok:
        fails.append(label)


font = app._theme_btn_font()
DOT = font.measure("…")
utxt = "abcdef"
for src, limit, want, tag in (
        ("", 200, "", "空串"),
        (utxt, font.measure(utxt), utxt, "刚好放得下"),
        (utxt, font.measure("abc") + DOT, "abc…", "刚好放得下 abc + …"),
        (utxt, 0, "", "宽度为 0"),
        (utxt, max(1, DOT - 1), "", "连省略号都放不下")):
    got = _ellipsize(src, font, limit)
    ui("_ellipsize %s -> %r" % (tag, got), got == want, "" if got == want else "（期望 %r）" % want)

w0 = app.btn_theme.winfo_width()
avail0 = w0 - 2 * px(10) - px(4)
real_id = app.theme_id
fake_long = {"id": "__long__",
             "name": "一个特别特别长的主题名称 For Testing Long Theme Names"}
app.theme_by_id["__long__"] = fake_long
app.theme_id = "__long__"
app._refresh_theme_btn()
root.update()
shown = app.btn_theme.cget("text")
full = theme_title(fake_long, app.S, app.lang)
ui("长主题名被截断", shown != full and shown.endswith("…"), " -> %r" % shown)
ui("截断后仍放得下", font.measure(shown) <= avail0,
   "（%dpx / 可用 %dpx）" % (font.measure(shown), avail0))
ui("保持单行", "\n" not in shown)
ui("按钮宽度没被文字撑大", app.btn_theme.winfo_width() == w0,
   "（%d -> %d）" % (w0, app.btn_theme.winfo_width()))

app._refresh_theme_btn()                       # 重复设同一个主题：文字必须稳定
root.update()
ui("重复刷新不抖动", app.btn_theme.cget("text") == shown)

app.btn_theme.configure(width=6)               # 按钮变窄：截得更短，依旧带省略号
root.update()
app._fit_theme_btn()
root.update()
narrow = app.btn_theme.cget("text")
avail_n = app.btn_theme.winfo_width() - 2 * px(10) - px(4)
ui("窄按钮也带省略号", narrow.endswith("…"), " -> %r" % narrow)
ui("窄按钮不溢出", font.measure(narrow) <= avail_n,
   "（%dpx / 可用 %dpx）" % (font.measure(narrow), avail_n))
ui("窄按钮截得更短", len(narrow) <= len(shown))

app.btn_theme.configure(width=10)              # 复原：文字自动回长
root.update()
app._fit_theme_btn()
root.update()
ui("恢复宽度后文字回长", app.btn_theme.cget("text") == shown)

app.theme_by_id["__short__"] = {"id": "__short__", "name": "短名"}
app.theme_id = "__short__"
app._refresh_theme_btn()
root.update()
ui("短名字不截断", app.btn_theme.cget("text") == "短名",
   " -> %r" % app.btn_theme.cget("text"))
del app.theme_by_id["__long__"], app.theme_by_id["__short__"]
app.theme_id = real_id
app._refresh_theme_btn()
root.update()

print("\n== 按钮配色（无白底、三级层次、文字可读）==")
_st = ttk.Style()


def _buttons(w, out):
    for c in w.winfo_children():
        if c.winfo_class() == "TButton":
            out.append(c)
        _buttons(c, out)


_btns = []
_buttons(root, _btns)
_bg = {}
for _b in _btns:
    _sn = str(_b.cget("style")) or "TButton"
    _bg.setdefault(str(_st.lookup(_sn, "background") or "").upper(), []).append(_sn)
print("  按钮 %d 个，背景分布：%s" % (len(_btns), {k: len(v) for k, v in _bg.items()}))
ui("没有白底按钮", not [k for k in _bg if k in ("", "#FFFFFF", "WHITE")])
ui("主操作按钮存在（Accent / Go）",
   any(s in ("Accent.TButton", "Go.TButton") for v in _bg.values() for s in v))
ui("次操作按钮存在（Soft）", any("Soft.TButton" in v for v in _bg.values()))
ui("兜底样式已着色", str(_st.lookup("TButton", "background")).upper() != "#FFFFFF")


def _lum(hexs):
    """相对亮度（WCAG 2.0），用于算文字与背景的对比度。"""
    h = (hexs or "").lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))

    def f(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _ratio(fg, bg):
    a, b = sorted((_lum(fg), _lum(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


for _name in ("TButton", "Soft.TButton", "Accent.TButton", "Go.TButton"):
    _fg = str(_st.lookup(_name, "foreground"))
    _bgc = str(_st.lookup(_name, "background"))
    _r = _ratio(_fg, _bgc)
    ui("%s 对比度 %.1f:1（>=4.5）" % (_name, _r), _r >= 4.5,
       "  %s on %s" % (_fg, _bgc))

print("\n== 工具函数 ==")
cases = [("第1章/楔子", "第1章楔子"), ("", "未命名"), ("  a/b:c*d?e  ", "abcde")]
for src, want in cases:
    got = safe_name(src)
    ok = got == want
    print(("  [OK]  " if ok else "  [FAIL]") + " safe_name(%r) -> %r" % (src, got))
    if not ok:
        fails.append("safe_name(%r)" % src)

print("\n失败项：%d" % len(fails))
for f in fails:
    print("  -", f)
root.destroy()
sys.exit(1 if fails else 0)
