# -*- coding: utf-8 -*-
"""卷帙清洗逻辑：真机语料回归 + Python / Web 一致性校验。

覆盖那个真实用户反馈的问题：盗版站把网址直接粘在段落末尾，
旧逻辑按整行删除，会把整本书的正文一起删光。

用法（在 Juanzhi/ 下）：
    python tools/test_clean_parity.py
"""
import io
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jzcore  # noqa: E402

RULES = ["url", "site", "nav", "trim", "blank2"]

# —— 真实语料：全部是盗版 TXT 里常见的形态 ——
PARA = ("她听我分析的头头是道，目光里写满了敬佩，等我说完后，歪着头看着桌上那把枪喃喃自语说："
        "“这把枪怎么很面熟？”她忽然意识到了什么，双手拍拍腰上，“嗷”地叫了一声，"
        "冲过来一把夺走了手枪，瞪着我问：“你什么时候偷走的？”")
LONG_URL = ("https://e1.kuangxiangit.com/uploads/chapterimgsnew/382/249214/250218/"
            "1739808797-100401717-112858295.jpg")
CORPUS = "\n".join([
    "阴阳鬼探",
    "",
    "第一章　凶宅",
    "",
    PARA + "WwW.zhudao.com",
    "zhudao.com 【猪猪岛】小说章节更新最快",
    "一秒记住【猪猪岛】手机版阅读网址：m.zhudao.com",
    "“你刚才倒下的时候。”",
    "把客人请到屋里坐下，倒了杯热茶。",
    "你上百度搜索一下就知道我说的是真的。",
    "他去过很多地方，比如那个叫 www.example.com 的站子，后来也走了很久很久才回来，"
    "路上的风景很好，天上的云很低，他一直记着那句话，说要好好活着。",
    "我嘿嘿一笑：“我不是鬼，以前当过兵，对于武器什么的颇为了解。”说着站起身，"
    "比划着关保险的动作WwW.zhudao.com",
    "他点开 www.zhudao.com 看了一眼，又关掉了。",
    "www.zhudao.com",
    "http://www.xxx.net 小说下载网，TXT下载请到本站。",
    "www.zhudao.com 我常去逛的站子，里面什么都有，还能看连载。",
    # 长图链：只认协议头的旧逻辑会把它当成大段正文放过
    LONG_URL,
    '<img src="%s" alt=\'大概是这个姿势\'>' % LONG_URL,
    "图片：%s" % LONG_URL,
    "他笑了笑，把手机收进口袋" + LONG_URL,
    # 推广套话 + 长图链：网址一长，旧逻辑只裁网址、把一句推广语留成正文
    "欢迎关注笔趣阁，畅享百万书库" + LONG_URL,
    "上一页　下一页",
    "第１２章　夜路",
    "",
])

EXPECT = [
    ("长段落保住，只裁网址", PARA in CORPUS),        # 由下面对输出做断言
]


def run_python(text, rules=None, custom=None):
    st = {}
    out, removed = jzcore.clean_text(text, rules or RULES, st, custom,
                                     want_trace=True, want_del=True)
    return {"text": out, "removed": removed, "trimmed": st.get("trimmed", 0),
            "blank": st.get("blank", 0), "trace": st.get("trace", []),
            "dupchap": st.get("dupchap", 0), "dupnum": st.get("dupnum", 0),
            "mark": sorted([[k, [list(t) for t in v]]
                            for k, v in (st.get("mark") or {}).items()])}


def run_web(text, rules=None, custom=None):
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)
    fd, tmp = tempfile.mkstemp(suffix=".txt")
    os.close(fd)
    try:
        io.open(tmp, "w", encoding="utf-8", newline="").write(text)
        args = ["node", os.path.join(here, "_dump_clean.mjs"), tmp,
                json.dumps(rules or RULES)]
        if custom is not None:
            args.append(json.dumps(custom, ensure_ascii=False))
        r = subprocess.run(args, capture_output=True, cwd=root)
        if r.returncode != 0:
            raise SystemExit("node 执行失败：" + r.stderr.decode("utf-8", "ignore")[:400])
        return json.loads(r.stdout.decode("utf-8"))
    finally:
        os.remove(tmp)


def run_web_summary(books, opt):
    """让网页版 Core.buildCleanSummary 生成同一份汇总文本。"""
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)
    fd, tmp = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    try:
        io.open(tmp, "w", encoding="utf-8", newline="").write(
            json.dumps({"books": books, "opt": opt}, ensure_ascii=False))
        r = subprocess.run(
            ["node", os.path.join(here, "_dump_clean.mjs"), tmp, "--summary"],
            capture_output=True, cwd=root,
        )
        if r.returncode != 0:
            raise SystemExit("node 执行失败：" + r.stderr.decode("utf-8", "ignore")[:400])
        return r.stdout.decode("utf-8")
    finally:
        os.remove(tmp)


def run_web_check(titles):
    """让网页版 Core.checkChapters 对同一批标题出校验结果。"""
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)
    fd, tmp = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    try:
        io.open(tmp, "w", encoding="utf-8", newline="").write(
            json.dumps(titles, ensure_ascii=False))
        r = subprocess.run(
            ["node", os.path.join(here, "_dump_clean.mjs"), tmp, "--check"],
            capture_output=True, cwd=root,
        )
        if r.returncode != 0:
            raise SystemExit("node 执行失败：" + r.stderr.decode("utf-8", "ignore")[:400])
        return json.loads(r.stdout.decode("utf-8"))
    finally:
        os.remove(tmp)


def diff_at(a, b):
    """返回第一处不同的 (行号, 桌面, 网页)，失败时打印用。"""
    la, lb = a.split("\n"), b.split("\n")
    for i in range(max(len(la), len(lb))):
        x = la[i] if i < len(la) else "<缺行>"
        y = lb[i] if i < len(lb) else "<缺行>"
        if x != y:
            return (i + 1, x, y)
    return None


# —— 简繁双份语料：盗版站常见形态，繁體版 + 简体版 各一份，其中一行还被插了网址 ——
DUAL = "\n".join([
    "第一章　雨夜",
    "##########  繁體版  ##########",
    "雨停之後，她把窗推開一條縫，讓潮氣散出去。",
    "「妳真的不打算告訴他？」室友靠在門邊問。",
    "她沒回答，只是把濕透的外套掛在椅背上。",
    "桌曆上那頁還停在上週三，紅筆圈著的日期被水泡得發皺。",
    "樓下有人按了兩次門鈴，又走遠了。",
    "她把窗簾拉嚴，屋子裡只剩冰箱低低的嗡鳴聲。",
    "那聲音持續了很久，久到她開始懷疑自己聽錯了。",
    "##########  简体版  ##########",
    "雨停之后，她把窗推开一条缝，让潮气散出去。",
    "「妳真的不打算告诉他？」室友靠在门边问。",
    "她没回答，只是把湿透的外套挂在椅背上www.zwdu.com。",
    "桌历上那页还停在上周三，红笔圈着的日期被水泡得发皱。",
    "楼下有人按了两次门铃，又走远了。",
    "她把窗帘拉严，屋子里只剩冰箱低低的嗡鸣声。",
    "那声音持续了很久，久到她开始怀疑自己听错了。",
])

# 繁体行里被整段追加了乱码：长度差出一大截，但短那行是长那行的完整前缀
DUAL3 = "\n".join([
    "第二章　樓梯",
    "##########  繁體版  ##########",
    "她把濕透的外套掛在椅背上，屋裡只剩冰箱低低的嗡鳴。",
    "樓梯踩上去的每一步都很輕，卻像在這間屋子裡敲了一記悶雷。",
    "【影の通信  ようこそ、復讐を望む者よ】",
    "她把手機放到桌上，螢幕朝下，像在躲什麼。",
    "窗外的雨還在下，打在冷氣機殼上發出細碎的聲響。",
    "那聲音持續了很久，久到她開始懷疑自己聽錯了。",
    "她沒有開燈，摸黑走上二樓，扶手冰得像鐵。",
    "房門關上的那一刻，整棟房子忽然安靜得可怕。",
    "標題我都幫妳想好了：弎氿z灵┈壹⒊叁⑦Т衣泗",
    "##########  简体版  ##########",
    "她把湿透的外套挂在椅背上，屋里只剩冰箱低低的嗡鸣。",
    "楼梯踩上去的每一步都很轻，却像在这间屋子里敲了一记闷雷。",
    "【影の通信  ようこそ、復讐を望む者よ】",
    "她把手机放到桌上，屏幕朝下，像在躲什么。",
    "窗外的雨还在下，打在冷气机壳上发出细碎的声响。",
    "那声音持续了很久，久到她开始怀疑自己听错了。",
    "她没有开灯，摸黑走上二楼，扶手冰得像铁。",
    "房门关上的那一刻，整栋房子忽然安静得可怕。",
    "标题我都帮妳想好了",
])

# 纯简体文本：一行都不许动
SIMPLY = "\n".join([
    "第一章　雨夜",
    "雨停之后，她把窗推开一条缝，让潮气散出去。",
    "「你真的不打算告诉他？」室友靠在门边问。",
    "她没回答，只是把湿透的外套挂在椅背上。",
    "楼下有人按了两次门铃，又走远了。",
])


def js_chap_tpl():
    """取网页版里的 CHAP_TPL（node 求值数组字面量），与 jzcore.CHAP_TPL 比对用。"""
    js = ('const fs=require("fs");'
          'const h=fs.readFileSync(process.argv[1],"utf8");'
          r'const m=h.match(/const CHAP_TPL=\[([\s\S]*?)\n\];/);'
          'if(!m){console.log("[]");process.exit(0);}'
          'console.log(JSON.stringify(eval("["+m[1]+"]")));')
    here = os.path.dirname(os.path.abspath(__file__))
    page = os.path.join(os.path.dirname(here), "web", "DeShelf.html")
    r = subprocess.run(["node", "-e", js, page], capture_output=True)
    if r.returncode != 0:
        raise SystemExit("取网页版模板失败：" + r.stderr.decode("utf-8", "ignore")[:300])
    return json.loads(r.stdout.decode("utf-8") or "[]")


def _trad_left(text):
    out = []
    for ln in text.split("\n"):
        if jzcore._trad_score(ln) >= 2:
            out.append(ln)
    return out


def main():
    ok = fail = 0

    def chk(name, cond, detail=None):
        nonlocal ok, fail
        if cond:
            ok += 1
            print("  OK   " + name)
        else:
            fail += 1
            print("  FAIL " + name + ("  | " + repr(detail) if detail is not None else ""))

    py = run_python(CORPUS)
    web = run_web(CORPUS)
    text = py["text"]
    lines = text.split("\n")

    print("== 正文是否被洗干净 ==")
    chk("长段落完整保留", PARA in text)
    chk("第二段（网址粘在句尾）也保留", "比划着关保险的动作" in text)
    chk("短对话保留", "“你刚才倒下的时候。”" in text)
    chk("正文里提到网址的句子没被删", "他点开" in text)
    chk("“请到”句没被误删", "把客人请到屋里坐下" in text)
    chk("“百度搜索”句没被误删", "你上百度搜索一下" in text)
    chk("网址夹在长句中间原样保留", "比如那个叫 www.example.com 的站子" in text)
    # 行内夹网址、前后都是正文：宁可整行不动，也不删字（删字比留个网址更糟）
    chk("句中夹网址的短句整行保留", "他点开 www.zhudao.com 看了一眼" in text)

    print("== 广告行是否照样删掉 ==")
    chk("网址打头的广告行已删", "小说章节更新最快" not in text)
    chk("推广语在前的广告行已删", "手机版阅读网址" not in text)
    chk("孤零零的网址行已删", "www.zhudao.com\n" not in ("\n".join(lines) + "\n"))
    chk("网址在前、推广语在后的广告行已删", "小说下载网" not in text)
    chk("网址在前、后面接着正文的长句保留", "我常去逛的站子" in text)
    chk("翻页导航已删", "下一页" not in text)
    chk("章节标题保留", "第１２章　夜路" in text)
    chk("长图链独占一行也删掉", LONG_URL not in text)
    chk("含网址的 HTML 标签整块清掉", "<img" not in text and "大概是这个姿势" not in text)
    chk("“图片：”加长图链整行删掉", "图片：" not in text)
    chk("正文粘长图链只裁网址", "他笑了笑，把手机收进口袋" in text)
    chk("推广语 + 长图链整行删掉", "欢迎关注笔趣阁" not in text)
    # 用户反馈：只勾「含网址的行」时，推广语+长图链不能被裁成一句推广语留下
    promo_only = run_python("正文甲。\n欢迎关注笔趣阁，畅享百万书库" + LONG_URL + "\n", ["url"])
    chk("只开「含网址的行」也整行删掉推广+长图链",
        "欢迎关注笔趣阁" not in promo_only["text"], promo_only["text"])

    print("== 计数 ==")
    chk("trimmed 计数正确", py["trimmed"] == 3, py["trimmed"])   # 三段是行尾粘网址
    chk("removed 计数正确", py["removed"] == 9, py["removed"])   # 7 条广告行 + 1 条导航 + 1 条推广语+长图链

    print("== Python / Web 一致性 ==")
    chk("清洗后文本逐字相同", py["text"] == web["text"],
        None if py["text"] == web["text"] else (py["text"][:200], web["text"][:200]))
    chk("removed 相同", py["removed"] == web["removed"], (py["removed"], web["removed"]))
    chk("trimmed 相同", py["trimmed"] == web["trimmed"], (py["trimmed"], web["trimmed"]))
    chk("裁剪位置相同", len(web["cuts"]) == py["trimmed"], web["cuts"])

    print("== 清理明细（原文行号 / 清理原因 / 空行计数） ==")
    chk("明细条数相同", len(py["trace"]) == len(web["trace"]),
        (len(py["trace"]), len(web["trace"])))
    chk("明细逐条相同（含原文行号与命中规则）", py["trace"] == web["trace"],
        next((a, b) for a, b in zip(py["trace"], web["trace"]) if a != b)
        if py["trace"] != web["trace"] else None)
    chk("空行计数相同", py["blank"] == web["blank"], (py["blank"], web["blank"]))
    src_lines = CORPUS.split("\n")
    bad = [e for e in py["trace"] if not 1 <= e["line"] <= len(src_lines)]
    chk("原文行号都落在文件范围内", not bad, bad[:2])
    want_line = src_lines.index("上一页　下一页") + 1
    nav = [e for e in py["trace"] if e["rule"] == "nav"]
    chk("导航行的行号就是原文那一行", len(nav) == 1 and nav[0]["line"] == want_line,
        [(e["line"], e["text"]) for e in nav])
    chk("每条明细都带清理原因", all(e["rule"] for e in py["trace"]),
        [e for e in py["trace"] if not e["rule"]][:2])

    # 自定义规则的说明（label）两端一致
    cust_rules = [{"name": "去掉求票尾巴", "pattern": "求票", "action": "cut",
                   "enabled": True}]
    small = "正文甲，求票求收藏\n上一页\n正文乙。\n"
    pyc = run_python(small, ["nav"], cust_rules)
    webc = run_web(small, ["nav"], cust_rules)
    chk("自定义规则的明细两端相同", pyc["trace"] == webc["trace"],
        (pyc["trace"], webc["trace"]))
    chk("自定义规则写明规则名", bool(pyc["trace"]) and pyc["trace"][0]["label"] == "去掉求票尾巴",
        pyc["trace"][:1])

    print("== 清洗内容汇总（桌面 / 网页同一份文本） ==")
    when = "2026-01-01 00:00:00"
    books_py = [{
        "title": "阴阳鬼探", "author": "某作者", "file": "阴阳鬼探.txt",
        "lines_before": len(src_lines),
        "lines_after": len(py["text"].splitlines()),
        "blank": py["blank"], "entries": py["trace"], "note": "",
    }, {
        "title": "空本", "author": "", "file": "b.txt", "entries": [],
    }]
    books_js = [{
        "title": "阴阳鬼探", "author": "某作者", "file": "阴阳鬼探.txt",
        "linesBefore": books_py[0]["lines_before"],
        "linesAfter": books_py[0]["lines_after"],
        "blank": py["blank"], "entries": web["trace"], "note": "",
    }, {
        "title": "空本", "author": "", "file": "b.txt", "entries": [],
    }]
    for lang in ("zh", "en"):
        s_py = jzcore.summary_text(books_py, RULES, lang, when)
        s_web = run_web_summary(books_js, {"rules": RULES, "lang": lang, "when": when})
        chk("%s 汇总逐字相同" % ("中文" if lang == "zh" else "英文"), s_py == s_web,
            diff_at(s_py, s_web))
    books_c_py = [{"title": "阴阳鬼探", "author": "某作者", "file": "阴阳鬼探.txt",
                   "lines_before": len(small.splitlines()),
                   "lines_after": len(pyc["text"].splitlines()),
                   "blank": pyc["blank"], "entries": pyc["trace"], "note": ""}]
    books_c_js = [{"title": "阴阳鬼探", "author": "某作者", "file": "阴阳鬼探.txt",
                   "linesBefore": len(small.splitlines()),
                   "linesAfter": len(pyc["text"].splitlines()),
                   "blank": pyc["blank"], "entries": webc["trace"], "note": ""}]
    s_py = jzcore.summary_text(books_c_py, ["nav"], "zh", when, cust_rules)
    s_web = run_web_summary(books_c_js,
                            {"rules": ["nav"], "lang": "zh", "when": when,
                             "custom": cust_rules})
    chk("带自定义规则的汇总逐字相同", s_py == s_web, diff_at(s_py, s_web))

    print("== 简繁重复行 ==")
    jd_rules = ["jsdup"]
    jd = run_python(DUAL, jd_rules)
    jd_web = run_web(DUAL, jd_rules)
    left = _trad_left(jd["text"])
    chk("繁体那几行全部删掉", not left, left[:3])
    chk("简体正文一句不少", "雨停之后" in jd["text"] and "怀疑自己听错了" in jd["text"]
        and "冰箱低低的嗡鸣声" in jd["text"])
    chk("版本标记行整行删掉", "繁體版" not in jd["text"] and "简体版" not in jd["text"])
    chk("Python / Web 逐字相同", jd["text"] == jd_web["text"],
        None if jd["text"] == jd_web["text"] else (jd["text"][:200], jd_web["text"][:200]))
    chk("删除计数相同", jd["removed"] == jd_web["removed"], (jd["removed"], jd_web["removed"]))
    jd3 = run_python(DUAL3, jd_rules)
    jd3_web = run_web(DUAL3, jd_rules)
    chk("整段追加乱码的繁体行也删掉", "標題" not in jd3["text"] and "弎氿" not in jd3["text"])
    chk("对应的简体短行留下", "标题我都帮妳想好了" in jd3["text"])
    chk("块内两份一样的行只留一份", jd3["text"].count("影の通信") == 1, jd3["text"].count("影の通信"))
    chk("正文没被误删", "楼梯踩上去的每一步都很轻" in jd3["text"] and "怀疑自己听错了" in jd3["text"])
    chk("DUAL3 Python / Web 逐字相同", jd3["text"] == jd3_web["text"],
        None if jd3["text"] == jd3_web["text"] else (jd3["text"][:200], jd3_web["text"][:200]))
    plain = run_python(SIMPLY, jd_rules)
    chk("纯简体文本一字不动", plain["text"].strip("\n") == SIMPLY and plain["removed"] == 0, plain["removed"])

    print("== 1.6.1M 新增清洗规则（桌面 / 网页） ==")
    dup = "\n".join([
        "第2章 风起",
        "第2章 风起",
        "正文甲。",
        "第2章 风起",
        "",
        "正文乙。",
    ])
    dp, dw = run_python(dup, ["dupchap"]), run_web(dup, ["dupchap"])
    chk("连排重复标题只留第一行",
        dp["text"] == dw["text"] == "第2章 风起\n正文甲。\n第2章 风起\n\n正文乙。\n", dp["text"])
    chk("重复标题计数一致", dp["dupchap"] == dw["dupchap"] == 1,
        (dp["dupchap"], dw["dupchap"]))
    chk("重复标题明细一致", dp["trace"] == dw["trace"], (dp["trace"], dw["trace"]))

    num = "第2章 第2章 单灵根\n正文。\n"
    np_, nw = run_python(num, ["dupchap"]), run_web(num, ["dupchap"])
    chk("标题里连写的同一章号只留一处", np_["text"] == nw["text"] == "第2章 单灵根\n正文。\n",
        np_["text"])
    chk("重复序号计数一致", np_["dupnum"] == nw["dupnum"] == 1, (np_["dupnum"], nw["dupnum"]))
    multi = "第一部 第二卷 第三十一章 起\n正文。\n"
    mp, mw = run_python(multi, ["dupchap"]), run_web(multi, ["dupchap"])
    chk("真多级标题一个字不动", mp["text"] == mw["text"] == multi and mp["dupnum"] == 0,
        (mp["text"], mw["text"]))

    moji = "正文\ufffd继续。\n\ufffd\ufffd\n"
    jp, jw = run_python(moji, ["moji"]), run_web(moji, ["moji"])
    chk("乱码只抹命中的字符，行内正文保留",
        jp["text"] == jw["text"] == "正文继续。\n", (jp["text"], jw["text"]))
    chk("乱码标红区间一致", jp["mark"] == jw["mark"], (jp["mark"], jw["mark"]))
    chk("乱码明细一致", jp["trace"] == jw["trace"], (jp["trace"], jw["trace"]))

    ad = "知轩藏书 最新章节 查看详情\n本站长期招收版主\n回目录\n正文。\n"
    ap, aw = run_python(ad, ["site", "nav"]), run_web(ad, ["site", "nav"])
    chk("新增广告 / 导航词两端同样删除", ap["text"] == aw["text"] == "正文。\n",
        (ap["text"], aw["text"]))

    print("== 1.6.1M 章节校验口径（桌面 / 网页） ==")
    for titles in (
        ["开篇", "序章", "第1章 a", "第2章 b", "尾声"],
        ["第1章 a", "第2章 b", "第3章 c", "番外", "第一章 长生", "第二章 于我"],
        ["第1366章 番外一", "第一章 长生", "第二章 于我", "第1367章 正文"],
    ):
        pc = jzcore.check_chapters(titles)
        wc = run_web_check(titles)
        same = (pc["marks"] == {int(k): v for k, v in wc["marks"].items()}
                and pc["levels"] == wc["levels"] and pc["tree"] == wc["tree"]
                and pc["lv"] == {int(k): v for k, v in wc["lv"].items()}
                and pc["depths"] == {int(k): v for k, v in wc["depths"].items()})
        chk("两端校验一致：" + " / ".join(titles[:2]), same,
            {"py": pc["marks"], "web": wc["marks"]})

    print("== 章节正则模板（桌面 / 网页） ==")
    py_tpl = jzcore.CHAP_TPL
    js_tpl = js_chap_tpl()
    chk("模板 8 条，两端条数一致", len(py_tpl) == 8 and len(js_tpl) == 8, (len(py_tpl), len(js_tpl)))
    chk("模板正则逐条一致", [t[2] for t in py_tpl] == [t[2] for t in js_tpl],
        [(a[2], b[2]) for a, b in zip(py_tpl, js_tpl) if a[2] != b[2]][:2])
    imps = 0
    for t in py_tpl:
        try:
            jzcore.re.compile(t[2])
            imps += 1
        except Exception as e:
            print("    正则无效:", t[2], e)
    chk("每条模板都是合法正则", imps == len(py_tpl), imps)
    # 模板必须真能切开东西：拿第一条去切一段小说，应得到 3 章
    demo = "第一章 起风\n正文甲。\n第二章 落雪\n正文乙。\n第三章 归途\n正文丙。"
    chk("模板 1 能切出 3 章", len(jzcore.split_chapters(demo, py_tpl[0][2])) == 3,
        len(jzcore.split_chapters(demo, py_tpl[0][2])))

    print("\n结果: %d 通过, %d 失败" % (ok, fail))
    return 1 if fail else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
