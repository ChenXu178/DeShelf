# -*- coding: utf-8 -*-
"""jzui.i18n

职责
    中英双语文案表与语言选择：界面所有可见文字的出处。
不负责
    不涉及布局与控件；不读写界面状态（语言选择结果由调用方保存）。
依赖
    只依赖标准库 os；被界面各模块与 jzui.entry 使用。
公开符号
    ZH、EN、HELP_ZH、HELP_EN、DISC_ZH、DISC_EN、ABOUT_ZH、ABOUT_EN、MIT_TEXT、TEXTS、pick_lang、fmt_count
维护提示
    TEXTS 的键是对外契约：界面按 f"{...}" 取值，缺键会显示原始键名而不是崩，但用户能看到。新增文案请中英同时加，并核对 web/DeShelf.html 的对应文案。
"""

import core
import os

ZH = "zh"


EN = "en"


HELP_ZH = """卷帙 DeShelf 使用说明

【1 扫描入库】
  选择一个目录后点「扫描」，程序会递归查找其中所有 .txt 文件，
  自动识别编码（GBK / UTF-8 / UTF-16）、统计字数、按内容指纹标出重复文件。
  原文件始终保持原地不动，卷帙只记录索引，不会把书搬进自己的库。

【2 批量清洗】
  勾选需要的规则，点「预览效果」可以对比清洗前后的文本。
  常用组合：含网址的行 + 站点宣传行 + 翻页导航残留 + 乱码行 + 压缩连续空行。
  「删除所有空行」与「压缩连续空行」建议二选一，前者把全文压成不分段的一片。
  「重复章节标题」把连排的同一标题只留第一条（中间只有空行/空格也算连排），
  并把标题里写了两遍的章号收成一处：「第2章 第2章 单灵根」→「第2章 单灵根」；
  标题按「章节節回卷篇集部」与序章/楔子/番外这类关键字认，与智能分章同一套判据。
  勾选「含网址的行」后，下面会多出「保留插图链接」「插图链接校验」两条：
  前者按后缀（jpg/jpeg/png/webp/gif）留下正文里的配图链接，后者还会逐条请求一次，
  只保留响应头 Content-Type 确实是图片的链接（返回网页的、失效的照样删掉）；
  图链如果落在站点宣传行里，随那一行一起删。

【3 智能分章】
  内置中文网文章节规则库，可识别「第1章 / 第一百二十三章 / 卷三 / 序章 / 番外」等写法。
  如果书的标题写法不在里面（比如「第一折」「01」「卷一 第3回」），整本会被当成一章，
  这时才需要自己填「章节正则」：

  · 上面那格（章节正则）对所有书生效；下面那格（本书专用规则）只对「试分书籍」里
    选中的那本生效，优先级更高。一旦填了自定义正则，内置规则库就不再参与，
    所以规则要把这本书的每种标题写法都盖住。
  · 判定方式：只看行首；行长不超过 50 字、且不以「。」结尾的行才算标题；
    命中的整行原文就是章节标题（不用在正则里写「提取」）。
  · 不会写不要紧：点输入框右边的「常用写法」，里面按「书的写法」列了 8 条现成的，
    选中一条点「填入」，回分章页点「试分章节」看章节列表；数不对就换一条再试。

  三个常见坑：
    只写 [0-9] —— 正文里「1998 年…」开头的行会被切成标题，记得带上「章/回/折」这类字；
    只写「第[0-9]+章」—— 书里混着「第一章」就漏，字符集里 0-9 与 零一二三… 都要有；
    本书专用规则别填到上面那格 —— 那会影响所有书。

【4 导出分发】
  清洗结果去向：
    输出到新目录 — 原文件一个字节都不动，最安全
    原地覆盖 — 先备份为 .bak 再写回，省空间但有风险
    仅导出 — 不落盘整理后的 TXT，只生成导出文件
  导出格式可多选：EPUB（兼容绝大多数阅读器）、合并 TXT、分章 TXT。
  文件名决定导出文件（EPUB、合并 TXT、分章 TXT 目录）叫什么：
  保持原样（默认，用书名）/ 作者名 - 书名 / [作者名] 书名 / 《书名》作者：作者名 /
  自定义格式。自定义格式用 book 表示书名、author 表示作者名，必须含 book，
  例如《book》 author；生成的名称会自动去掉 \\ / : * ? " < > | 等非法字符。
  「下载插图链接」需先在批量清洗里勾「保留插图链接」，否则一直置灰：
  勾上后正文里的插图会下载到「输出目录/插图/书名」，按 001、002… 顺序命名
  （webp/gif/bmp 会转成 jpg 再存，阅读器支持面更宽）；
  没有图片后缀的链接（如 images?q=tbn:…）也会请求一次，是不是图以响应头为准；
  同时导出 EPUB 时，插图会一并打包进 epub，正文里的链接（含 <img> 标签写法）
  自动替换成 epub 内的插图路径；<img … alt="…"> 的 alt 会原样保留，
  并在插图下方作为图注显示。
  若清洗页的「插图链接校验」也勾着，开始处理时两者合并成一趟请求：取图的同时
  就完成校验，不会同一批链接先校验一遍、下载时再请求一遍。
  「生成清洗内容汇总」（默认勾选）会在输出目录写一份「清洗内容汇总.txt」：
  按书籍分类列出被清洗掉的每一段文字，并标出它在原文件里的行号，
  以及这条内容命中的是哪条规则（自定义规则写明规则名或正则）；
  空行不逐条列出，只统计删掉了几行。用来回查有没有把正文当广告误删 ——
  与清洗页的标红预览是一回事，只是留成文件，便于按书逐条核对。

【小提示】
  · 双击书库中的行可切换勾选；右键可修改书名 / 作者、打开文件位置。
  · 扫描结果会缓存在目录下的 .deshelf_index.json，下次打开秒载入。
  · 导出到手机后，用支持本地导入的阅读器打开 EPUB 即可带目录阅读。
"""


HELP_EN = """DeShelf User Guide

[1] Scan Library
  Pick a folder and click Scan. DeShelf recursively finds every .txt file,
  detects the encoding (GBK / UTF-8 / UTF-16), counts characters and flags
  duplicates by content fingerprint. Your originals never move — only an
  index is stored.

[2] Batch Clean
  Tick the rules you need and hit Preview to compare before/after text.
  A common combo: URL lines + site promos + pagination leftovers +
  corrupted lines + collapse blank runs.
  “Delete all blank lines” and “Collapse blank runs” are alternatives —
  pick one; the former squeezes the whole book into an unbroken block.
  “Repeated chapter titles” keeps only the first of a run of identical headings
  (blank lines and spaces between them do not count as content), and collapses a
  chapter number written twice inside the heading: “第2章 第2章 单灵根” becomes
  “第2章 单灵根”. Headings are recognised with the same keywords the chapter
  splitter uses (章 节 節 回 卷 篇 集 部, 序章, 楔子, 番外).
  Ticking “Lines with URLs” reveals two more: “Keep illustration links” keeps
  picture links by suffix (jpg/jpeg/png/webp/gif), and “Verify illustration links”
  additionally requests each link and keeps only those whose Content-Type really
  is an image (HTML pages and dead links are still deleted). A link sitting on a
  site-promo line is removed with that line.

[3] Smart Chapter Split
  Built-in Chinese web-novel patterns match lines like 第1章 / 第一百二十三章 /
  卷三 / 序章 / 番外. If a book uses something else (e.g. 第一折 / 01 / 卷一 第3回)
  the whole file becomes one chapter — that is when a custom chapter regex is needed:

  · The upper box applies to every book; the lower box applies only to the book picked
    in “Book to split”, and wins over the upper one. Once any custom regex is filled in,
    the built-in library is no longer used — so the pattern must cover every heading form
    the book uses.
  · A line qualifies when it matches from its start, is at most 50 characters long and
    does not end with “。”; the whole line becomes the chapter title (no capture groups
    needed).
  · Not sure how to write one? Press “Templates” next to the box — eight ready-made
    patterns listed by “Book looks like”. Pick one, press Fill, then “Try Split”.

  Three traps:
    [0-9] alone — body lines starting with “1998 …” become titles; keep 章/回/折 in it;
    第[0-9]+章 alone — misses 第一章; include both 0-9 and 零一二三…;
    do not put a per-book rule in the upper (global) box — it would hit every book.

[4] Export
  Where cleaned text goes:
    New folder  — originals stay byte-identical, safest
    Overwrite   — .bak backup first, saves space but touches files
    Export only — keep no cleaned TXT, just generated files
  Formats (multi-select): EPUB (TOC, most readers), merged TXT,
  per-chapter TXT.
  “File name” names the exported files
  (EPUB, merged TXT, per-chapter folder): keep as is (default, the title) /
  Author - Title / [Author] Title / 《Title》by Author / custom format.
  A custom format uses book for the title and author for the author and must
  contain book, e.g. 《book》 author; \\ / : * ? " < > | are stripped.
  “Download illustration links” stays greyed out until “Keep illustration
  links” is ticked on the cleaning page. Once ticked, illustrations are saved
  to “output folder/插图/book title” as 001, 002… (webp/gif/bmp are converted
  to jpg); links without an image suffix (e.g. images?q=tbn:…) are requested
  too — the Content-Type decides;
  when EPUB is also exported
  they are packed into the epub and the links in the text (including <img>
  tags) are replaced with the in-epub image paths. The alt text of an
  <img alt="…"> is kept and printed as a caption under the picture.
  If “Verify illustration links” is on as well, the two share a single
  request per link — downloading decides verification, no double fetch.
  “Write a cleanup summary” (on by default) saves “清洗内容汇总.txt” in the
  output folder: per book, every removed piece of text, its line number in the
  ORIGINAL text, and which rule removed it (custom rules show their name or
  pattern). Blank lines are not listed one by one, only counted, so you can
  check that no real paragraph was deleted as an ad.

[Tips]
  · Double-click a library row to toggle selection; right-click to edit the title / author
    or for file actions.
  · Scan results are cached in .deshelf_index.json next to the folder —
    reopening loads instantly.
  · Send EPUBs to your phone and open them in any local-import reader.
"""


DISC_ZH = """免责声明

卷帙 DeShelf 是一款以本地处理为主的文本整理工具：默认不联网、不上传，
也不提供、不存储任何书籍内容，仅对用户本机已有的文件做清洗、分章与格式转换。
只有你主动勾选「插图链接校验」「下载插图链接」，或使用「下载网络封面」时，
程序才会按你给出的链接联网取回插图信息或图片本身，且只保存在你自己的电脑上。

本项目为二次修改与分发版本：当前维护者 / 分发者为 ChenXu178，
项目主页 https://github.com/ChenXu178/DeShelf ；
原项目由原始作者「永远的兰兰 (Lanlan Eternal)」创作于
https://github.com/podcatcher962/DeShelf ，原版权归原作者所有。
原始作者与当前维护者 / 分发者身份不同；原作者不对本分支的修改与行为负责，
本分支的问题由当前维护者 / 分发者处理。

用户应确保其处理的文件拥有合法来源并仅用于个人学习研究，
因使用本工具产生的任何版权或法律问题，由使用者自行承担。

本软件按「现状」提供，作者不对数据丢失或损坏承担责任。
请在执行「原地覆盖」前确认已做好备份。
"""


DISC_EN = """Disclaimer

DeShelf is a local-first text-organizing tool: by default it does not connect
to the network or upload anything, and it never hosts or stores book content.
It only cleans, splits and converts files that already exist on your machine.
Network access happens solely when you tick “Verify illustration links” or
“Download illustration links”, or use “Download cover from URL” — it then
fetches image info or the images themselves and keeps them on your computer.

This project is a modified and redistributed fork. The current maintainer and
distributor is ChenXu178, and the project homepage is
https://github.com/ChenXu178/DeShelf . The original project was created by the
original author Lanlan Eternal at https://github.com/podcatcher962/DeShelf ,
and its copyright remains with the original author. The original author and the
current maintainer / distributor are distinct parties: the original author is
not responsible for the modifications or behaviour of this fork; issues with
this fork are handled by the current maintainer / distributor.

Users are responsible for ensuring the files they process have a legal
source and are used for personal study only. Any copyright or legal issue
arising from the use of this tool is the sole responsibility of the user.

The software is provided “as is”. The author accepts no liability for data
loss or damage. Please confirm you have a backup before using “Overwrite”.
"""


ABOUT_ZH = """版权与许可 · Copyright & License

卷帙 DeShelf {ver}
本地 TXT 整理工具：扫描 · 清洗 · 分章 · 导出 EPUB / TXT。
正文与文件只在本机处理、不上传；仅在你勾选插图校验 / 下载插图，
或使用「下载网络封面」时，才按你给出的链接联网取图。

【项目与作者】
当前项目：卷帙 DeShelf（二次修改与分发版本）
当前维护者 / 分发者：ChenXu178
项目主页：https://github.com/ChenXu178/DeShelf

原项目 / 原始作者：
卷帙 DeShelf © 2026 永远的兰兰 (Lanlan Eternal)
原仓库：https://github.com/podcatcher962/DeShelf
本项目基于原项目进行二次修改与分发。原始作者只创作并保留原项目版权，
不参与本分支的修改、维护与支持；本分支的问题由当前维护者 / 分发者负责。
按 MIT 许可要求，原项目的版权声明与许可文本在下方完整保留。

【开源许可：MIT License】
本软件以 MIT 许可发布。任何人均可免费使用、复制、修改、合并、发布、再授权
乃至销售本软件的副本，包括商业用途；不用付费，也不用事先告知原作者或当前维护者。

MIT 只有一条硬性条件——保留作者署名：
· 任何副本或实质性部分中，必须保留版权声明与完整的 MIT 许可文本
  （即源码仓库根目录的 LICENSE 文件；点下方「复制 MIT 全文」可取原文）。
· 你可以改代码、改软件名、闭源分发，但不能删掉
  「Copyright (c) 2026 Lanlan Eternal」，也不能把作者改成自己的名字后
  声称原创。
· 二次分发（含打包进你自己的产品）时，请在「关于」页或随附文档中
  保留本署名与 MIT 许可全文。

引用或推荐时建议注明：
当前分支由 ChenXu178 修改与分发（https://github.com/ChenXu178/DeShelf）；
原项目卷帙 DeShelf © 2026 永远的兰兰 (Lanlan Eternal)，MIT License
（https://github.com/podcatcher962/DeShelf）。

【第三方组件】
运行时（随 EXE 一并打包）：
· Python 3.15 —— PSF License Agreement
· Tcl/Tk 9.0（tkinter）—— BSD-style License（图形界面）
· Pillow（PIL）—— MIT-CMU License（封面绘制、主题缩略图）
· html2image —— MIT License（把版面主题渲成预览图）
  随之打包的依赖：requests、websocket-client（Apache-2.0）；
  urllib3、charset-normalizer（MIT）；certifi（MPL-2.0）；idna（BSD-3-Clause）
构建期（不参与运行）：
· PyInstaller —— GPL-2.0 with bootloader exception
  该例外允许把打包出的程序以 MIT 等任意许可分发，成品 EXE 不受 GPL 约束。
比对数据（只用来判断两行是否为同一段，不改写正文）：
· OpenCC 繁→简对照表 —— Apache License 2.0
· zhconv 的 zh2Hans 字表 —— GPL-2.0-or-later（仅取其中 547 对单字映射）

主题预览由你本机已装的 Chrome / Edge / Chromium 渲染一张截图，浏览器本身
不由本软件打包或分发。封面与界面所用楷体是 Windows 自带字体（simkai.ttf）：
本软件不打包、不分发任何字体文件；换到其它系统会自动回退到可用字体。
各组件的完整许可声明见仓库根目录的 THIRD-PARTY-NOTICES.md。

【免责】
软件按「现状」提供，不附带任何明示或暗示的担保。清洗与分章规则可能误删或
误判内容；桌面版「原地覆盖」会自动生成 .bak 备份，但仍建议处理前自行备份。
因使用本工具造成的数据丢失、版权或法律纠纷，由使用者自行承担。
"""


ABOUT_EN = """Copyright & License

DeShelf {ver}
A local TXT organizer: scan · clean · split · export EPUB / TXT.
Text and files are processed on your machine and never uploaded; the network
is used only for opted-in illustration verification / download or
“Download cover from URL”.

[ Project & attribution ]
Current project: DeShelf (a modified and redistributed fork)
Current maintainer / distributor: ChenXu178
Project homepage: https://github.com/ChenXu178/DeShelf

Original project / original author:
DeShelf © 2026 Lanlan Eternal
Original repository: https://github.com/podcatcher962/DeShelf
This project is a modified and redistributed version of the original project.
The original author created the original work and retains its copyright, but
does not maintain or support this fork; issues with this fork are the
responsibility of the current maintainer / distributor. The original copyright
notice and license text are kept in full below, as required by the MIT License.

[ License: MIT ]
This software is released under the MIT License. Anyone may use, copy, modify,
merge, publish, sublicense and/or sell copies of it — including commercially —
free of charge and without asking the original author or the current maintainer
first.

MIT has exactly one hard requirement: keep the author's attribution.
· Every copy, or substantial portion of the Software, must retain the copyright
  notice and the full MIT permission notice (the LICENSE file at the repository
  root; “Copy the MIT text” below gives you the exact wording).
· You may change the code, rename the app, or ship it closed-source — but you
  may not remove “Copyright (c) 2026 Lanlan Eternal”, and you may not put your
  own name on it and claim it as original work.
· When redistributing (including bundling it into your own product), keep this
  attribution and the MIT text in the About screen or the bundled docs.

Suggested credit: This fork is modified and distributed by ChenXu178
(https://github.com/ChenXu178/DeShelf); original project DeShelf © 2026
Lanlan Eternal, MIT License (https://github.com/podcatcher962/DeShelf).

[ Third-party components ]
Runtime (bundled into the EXE):
· Python 3.15 — PSF License Agreement
· Tcl/Tk 9.0 (tkinter) — BSD-style License (GUI)
· Pillow (PIL) — MIT-CMU License (covers and theme thumbnails)
· html2image — MIT License (renders CSS layout themes to preview images)
  its bundled dependencies: requests, websocket-client (Apache-2.0);
  urllib3, charset-normalizer (MIT); certifi (MPL-2.0); idna (BSD-3-Clause)
Build time only (not part of the runtime):
· PyInstaller — GPL-2.0 with bootloader exception, which lets the built EXE be
  distributed under any licence, MIT included.
Comparison data (only to decide whether two lines are the same passage; the
text itself is never rewritten):
· OpenCC traditional→simplified table — Apache License 2.0
· zhconv zh2Hans table — GPL-2.0-or-later (547 single-character pairs only)

Theme previews are rendered by the Chrome / Edge / Chromium already installed on
your machine; no browser is bundled or redistributed. The KaiTi font used by
covers and the UI ships with Windows (simkai.ttf): no font file is bundled or
redistributed, and other systems fall back to an available font.
Full notices: THIRD-PARTY-NOTICES.md at the repository root.

[ Disclaimer ]
Provided “as is”, without warranty of any kind. Cleaning and chapter rules may
drop or misjudge content; “Overwrite” on the desktop always writes a .bak
backup, but please keep your own backup anyway. Any data loss, copyright or
legal issue arising from use of this tool is the user's responsibility.
"""


MIT_TEXT = """MIT License

Copyright (c) 2026 Lanlan Eternal

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""


TEXTS = {
    ZH: {
        # 窗口 / 菜单
        "w_title": "%s %s %s",
        "m_file": "文件", "m_lib": "书库", "m_view": "显示", "m_lang": "语言 Language",
        "m_theme": "主题", "theme_auto": "自动", "theme_light": "浅色", "theme_dark": "深色",
        "m_help": "帮助",
        "theme_busy": "正在处理中",
        "theme_busy_msg": "请等待当前任务完成后再切换主题。",
        "log_theme_changed": "显示主题已切换：{0}",
        "m_pick_dir": "选择目录…", "m_rescan": "重新扫描",
        "m_rescan_fresh": "重新扫描（忽略缓存）", "m_quit": "退出",
        "m_sel_all": "全选", "m_sel_none": "全不选", "m_invert": "反选",
        "m_sel_dup": "只选重复文件", "m_export_csv": "导出书单 CSV",
        "m_usage": "使用说明", "m_disclaimer": "免责声明", "m_about": "关于",
        "m_check_update": "检查更新",
        "lang_busy": "正在处理中",
        "lang_busy_msg": "请等待当前任务完成后再切换语言。",
        # 顶部栏
        "lib_dir": "书库目录：", "browse": "浏览…", "scan": "扫描",
        "b_add_files": "添加文件…", "d_pick_files": "选择要加入书库的文本文件",
        "b_rescan": "重新扫描",
        "flt_txt": "文本文件", "flt_all": "所有文件",
        "st_add_files": "已添加 {0} 个文件{1}",
        "log_add_files": "  已添加 {0} 个文件；跳过 {1} 个（重复或读不了）",
        "log_root_fallback": "  未选书库目录，已改用该文件所在目录：{0}",
        "log_add_skip_only": "（跳过 {0} 个）",
        "stop": "停止",
        # 页标签
        "tab1": " 1 扫描入库 ", "tab2": " 2 批量清洗 ",
        "tab3": " 3 智能分章 ", "tab4": " 4 导出分发 ",
        # 页1 书库
        "lib_hint": "  双击行可切换勾选，右键可修改书名/作者、打开文件位置",
        "lib_info": "共 {0} 本 · 已选 {1} 本",
        "lib_info_dup": " · 重复 {0} 本",
        "col_title": "书名", "col_author": "作者", "col_chars": "字数",
        "col_enc": "编码", "col_chap": "章节", "col_size": "大小", "col_rel": "相对路径",
        # 页2 清洗
        "grp_rules": "清洗规则（共 {0} 条 · 可滚动）", "b_all_rules": "全选规则", "b_def_rules": "恢复默认",
        "rule_more": "▼ 下面还有 {0} 条没显示，用滚轮往下翻",
        "b_imp_rules": "导入规则…", "b_exp_rules": "导出规则…", "b_edit_rules": "自定义…",
        "d_ok": "确定", "d_cancel": "取消",
        "custom_hint": "每行一条：动作||正则||说明（说明可空）。drop = 删掉整行，cut = 只删掉命中的片段；想忽略大小写写成 drop i；行首加 # 表示这条暂时不用。",
        "log_rules_loaded": "已载入规则包「{2}」：内置 {0} 条、自定义 {1} 条",
        "log_rules_bad": "；跳过 {0} 条无效规则",
        "log_rules_saved": "规则已导出到 {0}",
        "log_rules_edit": "自定义规则已更新：{0} 条",
        "b_preview": "预览效果",
        "lab_clean_pick": "预览书籍：",
        "clean_pick_empty": "无已选书籍：请先在①扫描入库勾选要清洗的书",
        "clean_pick_ready": "已选择《{0}》，点「预览效果」查看清洗结果",
        "clean_pick_stale": "已切换书籍，正在刷新预览…",
        "b_cleaned": "已清洗内容",
        "cleaned_title": "已清洗内容 · 《{0}》",
        "cleaned_head": "共 {0} 条清理记录 · 删除空行 {1} 行（空行与空格不逐条列出）",
        "cleaned_col_line": "原文行号",
        "cleaned_col_rule": "匹配规则",
        "cleaned_col_text": "文本内容",
        "cleaned_detail": "选中内容：{0}",
        "cleaned_detail_none": "选中一行可在此查看完整内容；双击打开原文预览并定位",
        "cleaned_copy_sel": "复制选中",
        "cleaned_copy_all": "复制全部",
        "cleaned_copy_none": "未选择内容",
        "cleaned_copied": "已复制 {0} 条",
        "cleaned_menu_exclude": "排除清洗",
        "cleaned_excl_ok": "已排除第 {0} 行（共 {1} 条），后续清洗会跳过它",
        "cleaned_excl_bad": "这一行没有可用的原文行号，无法排除",
        "cleaned_excl_exist": "第 {0} 行已经在排除列表里了，后续清洗会跳过它",
        "cleaned_excl_clear": "取消排除清洗",
        "cleaned_excl_cleared": "已取消全部排除（{0} 行），关闭窗口后预览按新结果重算",
        "b_clean_apply": "应用到所选书籍",
        "d_rule_none": "未选择清洗规则", "d_rule_none_msg": "请至少勾选一条清洗规则后再应用。",
        "prog_clean": "清洗 {0}/{1}：《{2}》",
        "st_clean_done": "已清洗 {0} 本 · 共删除 {1} 行",
        "log_clean_done": "批量清洗完成：{0} 本 · 删除 {1} 行",
        "clean_hint": "  对下拉框所选书籍试跑：左边原文（被清洗的部分标红）、右边清洗后",
        "col_pre": "清洗前", "col_post": "清洗后",
        "cmp_var": "删除 {0} 行，{1} → {2} 字",
        "cmp_var_cut": "删除 {0} 行、另 {3} 行只裁了行尾网址，{1} → {2} 字",
        "cmp_jsdup": "（其中简繁重复 {0} 行）",
        "cmp_dupchap": "（重复章节标题 {0} 行、重复序号 {1} 处）",
        "cmp_img": "，保留插图链接 {0} 行",
        "cmp_merge": "，合并断行 {0} 处",
        "cmp_glue": "，标点接回上一行 {0} 处",
        "cmp_wrap_skip": "（{0} 段过长未合并）",
        "cmp_hint_lone": "；另有 {0} 处标点独占一行，勾选「标点单独占一行」即可修复",
        "cmp_hint_wrap": "；另有 {0} 段疑似句中硬断，勾选「合并句中断行」可合并",
        # 页3 分章
        "re_label": "章节正则（留空使用内置中文规则库）：",
        "b_try": "试分章节",
        "b_try_all": "试分全部选中",
        "lab_chap_pick": "试分书籍：",
        "chap_pick_hint": "选单本试分；「试分全部选中」处理①书库勾选的全部书",
        "chap_pick_empty": "无已选书籍：请先在①扫描入库勾选要试分的书",
        "chap_hint": "内置可识别：第1章 / 第一百二十三章 / 第四八二章（逐位写法）/ 卷三 / "
                     "Chapter 5 / 序章 / 楔子 / 番外 / 后记；"
                     "填写自定义正则后将只使用自定义规则。不会写？点右边「常用写法」挑一条。",
        # 「常用写法」窗口
        "re_help": "常用写法",
        "re_help_title": "自定义章节正则 · 常用写法",
        "re_help_intro": (
            "什么时候要填：内置只认「第X章/节/回」「卷X」「序章/楔子/尾声/番外」。如果这本书的标题是"
            "「第一折」「01」「卷一 第3回」这类写法，内置认不出，整本就会被当成一章。\n\n"
            "两个框的区别：上面那格对所有书生效；下面那格只对「试分书籍」里选中的那本生效，优先用它。"
            "只要填了自定义正则，内置规则库就不再参与——所以规则要把这本书的每种标题写法都盖住。\n\n"
            "判定方式：只看行首；行长不超过 50 字、且不以「。」结尾的行才算标题；命中的整行原文就是章节标题。\n\n"
            "怎么用：下面按「书的写法」挑一条 → 点「填入」→ 回分章页点「试分章节」看结果，"
            "章节数不对就换一条，或者照着改字符集。"),
        "re_tpl_col": "书的写法",
        "re_tpl_re": "填这条正则",
        "re_fill_global": "填入上面的全局正则",
        "re_fill_book": "填入本书专用规则",
        "re_no_book": "先在「试分书籍」里选一本书，再填本书专用规则。",
        "re_close": "关闭",
        "col_chap_title": "章节标题",
        "col_c_book": "书名", "col_c_chaps": "章节",
        "col_chap_check": "校验",
        "chap_ck_bad": " · 校验异常 {0} 处",
        "chap_ck_books": " · 校验异常 {0} 本",
        "chap_tree": " · 章节树 {0} 级",
        "chap_ck_lv": "第{0}级",
        "b_chap_tree": "导出章节树",
        "b_chap_jump": "跳转异常位置",
        "tr_book": "书籍：{0}",
        "tr_src": "源文件：{0}",
        "tr_split": "切分：{0} 章 · 正文 {1} 字 · 章节树 {2} 级",
        "tr_check": "校验：{0}",
        "tree_suffix": "_章节树",
        "d_export_ok": "导出成功",
        "d_export_ok_msg": "章节树已导出到：\n{0}",
        "d_export_fail": "导出失败",
        "d_tree_outdir": "未设置输出目录",
        "d_tree_outdir_msg": "请先到「导出分发」页选择输出目录，再导出章节树。",
        "log_tree_export": "已导出章节树：{0}",
        # 分章列表右键：删章只记在本书的删除清单里，源文件不动
        "m_chap_del": "从目录删除该章节",
        "m_chap_del_undo": "恢复已删除的章节",
        "d_chap_del": "删除章节",
        "d_chap_del_msg": "确定把「{1}」从《{0}》的目录里去掉吗？\n\n"
                          "这一章的标题和正文会并到上一章正文末尾"
                          "（它是第一章时并到下一章开头），正文不会丢失；"
                          "源文件也不改动，右键菜单「恢复已删除的章节」可随时撤销。",
        "d_chap_del_last": "全书只剩这一条目录了：删掉就没有章节承载正文了。\n"
                           "要合并正文请先改分章规则或重新扫描。",
        "log_chap_del": "已从目录去掉「{0}」，正文并入相邻章，本书剩余 {1} 章",
        "log_chap_del_undo": "已恢复《{0}》被删除的 {1} 章",
        "log_chap_del_reset": "分章规则已变更，之前的删章记录已清空（章节列表按新规则重排）",
        "chap_del_sum": " · 已从目录去掉 {0} 章",
        "chap_res": "点「试分章节」查看结果",
        "chap_all_done": "试分 {0} 本：共 {1} 章，异常 {2} 本（见日志）",
        "chap_dbl_hint": "　双击任意一行进入该书单本试分",
        # 双击某一章 → 逐行正文窗口（只渲染目标章附近的若干行，滚动续载）
        "chap_win_title": "正文预览 · {0}",
        "chap_win_meta": "{0} · 第 {1}/{2} 章 · 全书 {3} 行",
        "chap_win_loaded": "已载入第 {0}–{1} 行 / 共 {2} 行",
        # 从「已清洗内容」跳到原文预览：行号对不上时按内容兜底
        "chap_locate_shifted": "原文行号已变化，已按内容就近定位",
        "chap_locate_guess": "未找到对应原文，已定位到最近位置",
        # 预览窗口底栏：选中一行后才能复制/建章
        "chap_win_copy": "复制",
        "chap_win_new": "创建章节",
        "chap_win_copied": "已复制",
        # 预览窗口右上角：正则搜索（首次点 = 跳到首个匹配，再点 = 下一个，循环）
        "chap_find_re": "正则",
        "chap_find_btn": "搜索",
        "chap_find_next": "下一个",
        "chap_find_clear": "清除",
        "chap_find_hit": "第 {0}/{1} 个匹配",
        "chap_find_none": "没有匹配结果",
        "chap_find_bad": "正则表达式无效：{0}",
        "chap_find_more": "（已达上限 {0} 个）",
        "chap_new_title": "创建章节",
        "chap_new_hint": "章节标题",
        "chap_new_empty": "章节标题不能为空。",
        "log_chap_add": "已在《{0}》第 {1} 行创建章节「{2}」，本书现有 {3} 章",
        "chap_read_hint": "　双击任意一章查看正文",
        "chap_sum": "《{0}》共切出 {1} 章，正文合计 {2} 字",
        "prog_chap": "试分中 {0}/{1}：《{2}》",
        "st_chap_done": "试分完成：{0} 本成功 · 共 {1} 章 · 异常 {2} 本",
        # 页4 导出
        "grp_where": "清洗结果的去向",
        "r_new": "输出到新目录（原文件不动，推荐）",
        "r_inplace": "原地覆盖（先备份为 .bak）",
        "r_none": "仅导出，不保存整理后的 TXT",
        "grp_fmt": "导出格式（可多选）",
        "f_epub": "EPUB（带目录，推荐）",
        "f_merge": "合并 TXT（整本一个文件）",
        "f_split": "分章 TXT（一章一个文件）",
        # 「文件名」下拉框：除「保持原样」外，选项都映射成一个 book/author 模板
        "f_name": "文件名",
        "name_keep": "保持原样",
        "name_author_title": "作者名 - 书名",
        "name_bracket": "[作者名] 书名",
        "name_book_author": "《书名》作者：作者名",
        "name_custom": "自定义格式",
        "name_pat_book_author": "《book》作者：author",
        "name_custom_title": "自定义文件名格式",
        "name_custom_hint": "用 book 代表书名、author 代表作者名，例如：《book》author\n"
                            "格式必须包含 book 占位符，且不能出现 \\ / : * ? \" < > |\n"
                            "这些文件名非法字符。",
        "name_custom_bad": "格式里必须包含 book 占位符。",
        "name_custom_bad_char": "文件名里不能使用这些字符：{0}",
        "name_custom_demo": "《book》author",
        "name_fmt_label": "格式模板",
        "name_preview": "预览：{0}",
        "name_preview_title": "示例书名",
        "name_preview_author": "示例作者",
        "f_theme": "版面主题",
        "theme_pick": "选择版面主题",
        "theme_pick_hint": "点击右侧缩略图切换左侧预览；"
                           "确定后用于导出 EPUB。",
        "theme_rendering": "正在渲染预览…",
        "theme_fail": "无法渲染预览：{0}",
        "theme_no_img": "无预览图",
        "theme_img_bad": "预览图打不开",
        "theme_stale": "预览图待更新",
        "theme_vp_w": "宽", "theme_vp_h": "高", "theme_vp_apply": "应用",
        "theme_vp_ppi": "PPI",
        "theme_import": "导入自定义CSS", "theme_custom": "自定义CSS",
        "theme_custom_pick": "选择自定义 CSS 文件",
        "theme_custom_bad": "这个 CSS 读不出来：{0}",
        "theme_all_files": "所有文件",
        "theme_need_browser": "预览需要浏览器\n请安装 Chrome 或 Edge 后重试",
        "theme_no_browser_title": "缺少可用的浏览器",
        "theme_no_browser": "渲染主题预览需要本机安装 Chrome / Edge 等 "
                            "Chromium 内核的浏览器。\n\n"
                            "请安装其中一个后重新打开这个窗口。\n"
                            "若浏览器装在别处，可设置环境变量\n"
                            "HTML2IMAGE_TOGGLE_ENV_VAR_LOOKUP=1\n"
                            "HTML2IMAGE_CHROME_EXE=<浏览器完整路径>",
        "theme_none": "没有在 styles 下找到任何 .css 主题文件。",
        "cov_none": "无封面",
        # 封面设置窗口：逐本设置导出封面（右键菜单换图）
        "cover_btn": "封面",
        "cover_btn_n": "已设置 {0} 本",
        "cover_pick": "设置导出封面",
        "cover_pick_hint": "右键封面：选择本地图片 / 下载网络封面；"
                           "确定后按这里的封面导出 EPUB。",
        "cover_pick_img": "选择封面图片",
        "cover_dl": "下载网络封面",
        # 内置封面：底栏下拉框统一换风格，右键给单本换
        "cover_default": "默认封面",
        "cover_new_default": "更换默认封面",
        "cover_style_all": "内置封面已统一为「{0}」",
        "cover_style_one": "内置封面已换成「{0}」",
        "cover_url_title": "下载网络封面",
        "cover_url_hint": "图片链接",
        "cover_url_bad": "请先填入图片链接。",
        "cover_dl_wait": "正在下载封面…",
        "cover_dl_ok": "封面已保存到：{0}",
        "cover_dl_fail": "封面下载失败：链接不是图片，或者打不开。",
        "cover_pick_fail": "这张图片读不出来，换一张试试。",
        "cover_preparing": "正在准备封面…",
        "cover_img_bad": "封面图打不开",
        "cover_img_filter": "图片文件",
        "cover_no_books": "没有已勾选的书籍",
        "cover_no_books_msg": "请先在书库中勾选要导出的书，再设置封面。",
        "log_cover_set": "封面设置已更新：{0} 本",
        "f_imgdl": "下载插图链接",
        "f_summary": "生成清洗内容汇总（按书籍分类，含原文行号）",
        "grp_out": "输出目录",
        "b_go": "开始处理",
        "out_note": "处理期间请勿关闭窗口。大批量任务建议先选少量书试跑。",
        "out_suffix": "_卷帙整理",
        # 日志 / 状态
        "grp_log": "运行日志", "st_ready": "就绪", "stopping": "正在停止…",
        "log_scan_start": "开始扫描：{0}",
        "log_found": "发现 {0} 个文本文件，开始读取…",
        "log_skip": "  跳过 {0}（{1}）",
        "prog_scan": "扫描中 {0}/{1}",
        "log_idx_load": "已从索引载入 {0} 本（{1}）{2}",
        "log_idx_stale": "，{0} 本已失效建议重新扫描",
        "log_idx_missing": "提示：索引中有 {0} 个文件已不存在，建议点「重新扫描」。",
        "st_scan_done": "扫描完成：{0} / {1} 本",
        "st_chap_read": "正在读取《{0}》…",
        "st_chap_busy": "试分正在进行，请等当前任务结束",
        "chap_trunc": "（表格只列前 {0} 章，导出不受影响）",
        "log_scan_done": "扫描完成，共 {0} 本。{1}",
        "log_stopped": "（已停止）",
        "log_run_done": "处理完成：成功 {0} 本，失败 {1} 本",
        "st_run_done": "处理完成：成功 {0} 本，失败 {1} 本",
        "prog_run": "处理中 {0}/{1}：{2}",
        "prog_done": "处理完成",
        "log_per_book": "[{0}/{1}] {2}：{3} 章，清洗删除 {4} 行",
        "log_book_fail": "[{0}/{1}] {2} 失败：{3}",
        "log_img_start": "《{0}》插图：共 {1} 条候选链接，开始逐条处理…",
        "log_img_one_ok": "[{0}/{1}] ✓ 已保存 {2} · {3} · {4}",
        "log_img_one_img": "[{0}/{1}] ✓ 图片 · {2} · {3}",
        "log_img_one_bad": "[{0}/{1}] ✗ 跳过（非图片或已失效） · {2} · {3}",
        "log_img_prefetch": "  插图链接：检查 {0} 条，认出 {1} 张",
        "log_img_save": "  插图已保存 {0} 张 → {1}",
        "log_img_skip": "  另有 {0} 条链接不是图片或打不开，已跳过",
        "log_img_fail": "  插图下载失败：{0}",
        "log_img_timeout": "插图任务整体超时：已处理 {0}/{1} 条，剩余跳过（网络恢复后重跑即可）",
        "log_summary_ok": "清洗内容汇总已写入 {0}（{1} 本 · {2} 条 · 删除空行 {3} 行）",
        "log_summary_fail": "清洗内容汇总写入失败：{0}",
        "log_summary_noout": "未设置输出目录，已跳过清洗内容汇总",
        "sum_note_snapshot": "沿用清洗页的快照，没有逐条明细（重新批量清洗后再处理即可记录）",
        "sum_note_fail": "处理失败：{0}",
        "log_outdir_fail": "无法创建输出目录：{0}",
        "log_open_fail": "无法打开资源管理器：{0}",
        "log_file_fail": "无法打开文件：{0}",
        "log_csv_ok": "书单已导出：{0}",
        "log_dup_sel": "已选中 {0} 个重复文件，可在书库中取消保留项的勾选后清理。",
        "log_out_final": "原地覆盖",
        "log_chap_start": "开始批量试分：共 {0} 本 · 清洗规则 {1} 条 · 章节规则 {2}",
        "log_chap_builtin": "内置规则库",
        "log_chap_per_book": "[{0}/{1}]《{2}》切出 {3} 章，正文 {4} 字",
        "log_chap_book_fail": "[{0}/{1}]《{2}》试分失败：{3}",
        "log_chap_done": "批量试分完成：{0} 本成功 · {1} 本异常 · 共 {2} 章",
        "log_chap_jump_stop": "已停止批量试分，转到《{0}》单本试分",
        "book_re": "本书规则", "book_re_clr": "改用全局",
        "book_re_on": "✔ 本书用专用规则", "book_re_hint": "留空 = 用上面的全局正则",
        # 对话框
        "d_info": "提示", "d_warn": "警告", "d_error": "错误", "d_confirm": "确认",
        "d_close": "关闭",
        "d_dir_invalid": "目录无效", "d_dir_invalid_msg": "请先选择一个存在的目录。",
        "d_no_sel": "未选择", "d_no_sel_msg": "请先在书库中勾选至少一本书。",
        "d_no_dup": "没有重复", "d_no_dup_msg": "当前书库中未发现内容完全相同的文件。",
        "d_no_out": "缺少输出目录", "d_no_out_msg": "请先选择输出目录。",
        "d_nothing": "无事可做",
        "d_nothing_msg": "你选择了「仅导出」却又没有勾选任何导出格式。",
        "d_confirm_ip": "确认原地覆盖",
        "d_confirm_ip_msg": "将把清洗后的内容写回 {0} 个原文件，每个原文件会先备份为 .bak。\n\n"
                            "此操作会改动你的原始文件，确定继续吗？",
        "d_re_bad": "正则无效", "d_re_bad_msg": "自定义章节正则无效，请检查语法。",
        "d_preview_fail": "预览失败", "d_chap_fail": "分章失败",
        "d_export_fail": "导出失败",
        # 预览时的插图链接校验：逐条进日志（后台线程 → 队列 → 日志框）
        "log_imgchk_start": "插图链接校验：开始逐条核验，每条结果占一行…",
        "log_imgchk_ok": "[{0}/{1}] ✓ 图片 · {2} · {3}",
        "log_imgchk_bad": "[{0}/{1}] ✗ 非图片或已失效 · {2} · {3}",
        "log_imgchk_done": "插图链接校验完成：{0} 条中 {1} 条是图片",
        "log_preview_fail": "预览失败：{0}",
        "log_task_fail": "后台任务 {0} 出错：{1}",
        # CSV
        "csv_hdr": "书名,作者,字数,编码,大小,相对路径",
        "csv_name": "书单.csv", "csv_type": "CSV 文件",
        # 关于 / 帮助
        "about_title": "关于 %s %s",
        "about_what": "本地文本整理工具：扫描 · 清洗 · 分章 · 导出\n"
                      "文件只在本机处理、不上传；仅在你勾选插图校验 / 下载插图时联网取图。\n"
                      "当前分支由 ChenXu178 基于 podcatcher962/DeShelf 二次修改与分发。",
        "about_repo": "项目主页（当前维护者 / 分发者 ChenXu178）：\n"
                      "https://github.com/ChenXu178/DeShelf\n"
                      "原项目（原始作者 永远的兰兰 / Lanlan Eternal）：\n"
                      "https://github.com/podcatcher962/DeShelf\n"
                      "查看最新版：\n"
                      "https://github.com/ChenXu178/DeShelf/releases",
        "usage_title": "使用说明", "disclaimer_title": "免责声明",
        "help_text": HELP_ZH, "disclaimer_text": DISC_ZH,
        "about_win": "版权与许可",
        "about_sub": "本地处理 · 扫描 · 清洗 · 分章 · 导出 · 可选联网取图",
        "about_body": ABOUT_ZH,
        "b_copy_about": "复制说明全文", "b_copy_mit": "复制 MIT 全文",
        # 检查更新
        "upd_title": "检查更新",
        "upd_checking": "正在检查更新…",
        "upd_check_fail": "检查更新失败：{0}",
        "upd_no_update": "当前已是最新版本（{0}）。",
        "upd_bad_version": "无法识别的版本号：{0}",
        "upd_found_title": "发现新版本 {0}",
        "upd_current": "当前版本：{0}",
        "upd_latest": "最新版本：{0}",
        "upd_notes": "更新内容：",
        "upd_api_hint": "点击「确定」下载更新包，程序将自动替换并重启。",
        "upd_atom_hint": "API 暂时不可用，已通过备用通道检测；点击「确定」将打开发布页面手动下载。",
        "upd_downloading": "正在下载更新包…",
        "upd_restarting": "下载完成，正在替换并重启…",
        "upd_progress": "更新包下载：{0}%",
        "upd_download_fail": "下载更新失败：{0}",
        "upd_prepare_fail": "准备更新失败：{0}",
        "upd_source_mode": "源码运行模式不支持自动替换主程序，已打开发布页面供手动下载。",
        "upd_open_fail": "无法打开发布页面：{0}",
        "upd_status_fail": "上次自动更新未完成：\n{0}\n\n请到发布页手动下载安装：\nhttps://github.com/ChenXu178/DeShelf/releases",
        "upd_launch_fail": "上次下载完成后，替换脚本未能自动启动（{0}）。\n\n请到发布页手动下载安装：\nhttps://github.com/ChenXu178/DeShelf/releases",
        # 右键菜单
        "m_open_loc": "打开文件位置", "m_open_note": "用记事本打开",
        "m_copy_path": "复制完整路径",
        "m_remove_book": "从列表移除（不删文件）",
        "m_edit_title": "修改书名", "m_edit_author": "修改作者",
        "d_edit_title": "修改书名", "d_edit_author": "修改作者",
        "edit_hint_title": "确定后立即更新列表与索引；留空则显示文件名。",
        "edit_hint_author": "确定后立即更新列表与索引；留空表示作者未知。",
        "log_meta_saved": "  已更新{0}：{1}",
        "st_meta_saved": "已更新{0}：{1}",
        "meta_untitled": "（使用文件名）", "meta_no_author": "（未知）",
        "log_book_removed": "  已从列表移除：{0}",
        # 通用
        "unnamed": "未命名",
    },
    EN: {
        "w_title": "%s %s %s",
        "m_file": "File", "m_lib": "Library", "m_view": "View", "m_lang": "Language 语言",
        "m_theme": "Theme", "theme_auto": "Auto", "theme_light": "Light", "theme_dark": "Dark",
        "m_help": "Help",
        "theme_busy": "Busy",
        "theme_busy_msg": "Please wait for the current task to finish before changing the theme.",
        "log_theme_changed": "Display theme changed: {0}",
        "m_pick_dir": "Choose folder…", "m_rescan": "Rescan",
        "m_rescan_fresh": "Rescan (ignore cache)", "m_quit": "Exit",
        "m_sel_all": "Select all", "m_sel_none": "Select none", "m_invert": "Invert",
        "m_sel_dup": "Select duplicates only", "m_export_csv": "Export list as CSV",
        "m_usage": "User guide", "m_disclaimer": "Disclaimer", "m_about": "About",
        "m_check_update": "Check for updates",
        "lang_busy": "Busy",
        "lang_busy_msg": "Please wait for the current task to finish before switching language.",
        "lib_dir": "Library folder:", "browse": "Browse…", "scan": "Scan",
        "b_add_files": "Add files…", "d_pick_files": "Choose text files to add",
        "b_rescan": "Rescan",
        "flt_txt": "Text files", "flt_all": "All files",
        "st_add_files": "Added {0} file(s){1}",
        "log_add_files": "  Added {0} file(s); skipped {1} (duplicate or unreadable)",
        "log_root_fallback": "  No library folder set — using the file's folder: {0}",
        "log_add_skip_only": " ({0} skipped)",
        "stop": "Stop",
        "tab1": " 1 Scan Library ", "tab2": " 2 Batch Clean ",
        "tab3": " 3 Split Chapters ", "tab4": " 4 Export ",
        "lib_hint": "  Double-click a row to toggle; right-click to edit title/author or open the file",
        "lib_info": "{0} books · {1} selected",
        "lib_info_dup": " · {0} duplicated",
        "col_title": "Title", "col_author": "Author", "col_chars": "Chars",
        "col_enc": "Encoding", "col_chap": "Chap", "col_size": "Size", "col_rel": "Path",
        "grp_rules": "Cleaning rules ({0} · scrollable)", "b_all_rules": "Check all", "b_def_rules": "Reset",
        "rule_more": "▼ {0} more rule(s) below — scroll down",
        "b_imp_rules": "Import…", "b_exp_rules": "Export…", "b_edit_rules": "Custom…",
        "d_ok": "OK", "d_cancel": "Cancel",
        "custom_hint": "One rule per line: action||regex||note. drop = remove the whole line, cut = remove only the match; add i after the action to ignore case; start with # to disable.",
        "log_rules_loaded": "Loaded rule pack \"{2}\": {0} built-in, {1} custom",
        "log_rules_bad": "; skipped {0} invalid rules",
        "log_rules_saved": "Rules exported to {0}",
        "log_rules_edit": "Custom rules updated: {0}",
        "b_preview": "Preview",
        "lab_clean_pick": "Preview book:",
        "clean_pick_empty": "No books selected \u2014 select some on the Scan Library tab first",
        "clean_pick_ready": "Selected \u201c{0}\u201d \u2014 click Preview to see the cleaning result",
        "clean_pick_stale": "Book changed \u2014 refreshing the preview\u2026",
        "b_cleaned": "Cleaned items",
        "cleaned_title": "Cleaned items \u00b7 {0}",
        "cleaned_head": "{0} removed item(s) \u00b7 {1} blank line(s) removed "
                        "(blank lines and spaces are not listed one by one)",
        "cleaned_col_line": "Src line",
        "cleaned_col_rule": "Matched rule",
        "cleaned_col_text": "Removed text",
        "cleaned_detail": "Selected: {0}",
        "cleaned_detail_none": "Select a row to see its full text here; "
                               "double-click opens the original preview at that line",
        "cleaned_copy_sel": "Copy selected",
        "cleaned_copy_all": "Copy all",
        "cleaned_copy_none": "Nothing selected",
        "cleaned_copied": "{0} item(s) copied",
        "cleaned_menu_exclude": "Exclude from cleaning",
        "cleaned_excl_ok": "Line {0} excluded ({1} row(s)); future cleans will skip it",
        "cleaned_excl_bad": "This row has no source line number to exclude",
        "cleaned_excl_exist": "Line {0} is already excluded; future cleans skip it",
        "cleaned_excl_clear": "Clear exclusions",
        "cleaned_excl_cleared": "All {0} exclusion(s) cleared; "
                                "the preview re-runs when this window closes",
        "b_clean_apply": "Apply to selected books",
        "d_rule_none": "No cleaning rule", "d_rule_none_msg": "Tick at least one cleaning rule first.",
        "prog_clean": "Cleaning {0}/{1}: {2}",
        "st_clean_done": "Cleaned {0} books · {1} lines removed",
        "log_clean_done": "Batch clean done: {0} books · {1} lines removed",
        "clean_hint": "  Dry-run on the book selected above: original left (removed parts in red), cleaned right",
        "col_pre": "Original", "col_post": "Cleaned",
        "cmp_var": "{0} lines removed, {1} → {2} chars",
        "cmp_var_cut": "{0} lines removed, {3} more only had a trailing URL trimmed, {1} → {2} chars",
        "cmp_jsdup": " ({0} of them were script duplicates)",
        "cmp_dupchap": " ({0} repeated chapter title(s), {1} repeated chapter number(s))",
        "cmp_img": ", {0} illustration links kept",
        "cmp_merge": ", {0} line breaks joined",
        "cmp_glue": ", {0} punctuation marks pulled back up",
        "cmp_wrap_skip": " ({0} paragraphs left alone: too long)",
        "cmp_hint_lone": "; {0} more lines hold punctuation only \u2014 tick \u201cPunctuation alone on a line\u201d to fix",
        "cmp_hint_wrap": "; {0} more paragraphs look hard-wrapped \u2014 tick \u201cJoin mid-sentence line breaks\u201d to merge",
        "re_label": "Chapter regex (blank = built-in Chinese rules):",
        "b_try": "Try Split",
        "b_try_all": "Try Split (all selected)",
        "lab_chap_pick": "Book to split:",
        "chap_pick_hint": "Pick a book here; \"Try Split (all selected)\" acts on every book ticked in ①Library",
        "chap_pick_empty": "No books selected \u2014 tick the books to split on the Scan Library tab first",
        "chap_hint": "Built-in patterns match 第1章 / 第一百二十三章 / 第四八二章 (digit-by-digit) / "
                     "卷三 / Chapter 5 / 序章 / 楔子 / 番外 / 后记; a custom regex replaces the "
                     "built-ins. Need help? Press “Templates”.",
        "re_help": "Templates",
        "re_help_title": "Custom chapter regex · templates",
        "re_help_intro": (
            "When you need this: the built-ins only know 第X章/节/回, 卷X and 序章/楔子/尾声/番外. "
            "If the book uses 第一折 / 01 / 卷一 第3回 and so on, they miss it and the whole file "
            "becomes a single chapter.\n\n"
            "Two boxes: the upper one applies to every book; the lower one applies only to the book "
            "picked in “Book to split” and wins over the upper one. Once any custom regex is filled in, "
            "the built-in library is no longer used — so the pattern must cover every heading form.\n\n"
            "A line qualifies when it matches from its start, is at most 50 characters long and does not "
            "end with “。”; the whole line becomes the chapter title.\n\n"
            "How to use: pick a template below → press Fill → back on the chapter pane press "
            "“Try Split”; if the chapter count looks wrong, try another one or adjust the classes."),
        "re_tpl_col": "Book looks like",
        "re_tpl_re": "Use this regex",
        "re_fill_global": "Fill global regex",
        "re_fill_book": "Fill this book's rule",
        "re_no_book": "Pick a book under “Book to split” first, then fill the per-book rule.",
        "re_close": "Close",
        "col_chap_title": "Chapter Title",
        "col_c_book": "Book", "col_c_chaps": "Chapters",
        "col_chap_check": "Check",
        "chap_ck_bad": " · {0} check issue(s)",
        "chap_ck_books": " · {0} book(s) with issues",
        "chap_tree": " · {0}-level chapter tree",
        "chap_ck_lv": "Level {0}",
        "b_chap_tree": "Export tree",
        "b_chap_jump": "Jump to issue",
        "tr_book": "Book: {0}",
        "tr_src": "Source: {0}",
        "tr_split": "Split: {0} chapters · {1} chars · chapter tree {2} level(s)",
        "tr_check": "Check: {0}",
        "tree_suffix": "_chapter_tree",
        "d_export_ok": "Exported",
        "d_export_ok_msg": "Chapter tree exported to:\n{0}",
        "d_export_fail": "Export failed",
        "d_tree_outdir": "No output folder",
        "d_tree_outdir_msg": "Please choose an output folder on the \u201cExport\u201d page first.",
        "log_tree_export": "Chapter tree exported: {0}",
        "m_chap_del": "Remove this chapter from TOC",
        "m_chap_del_undo": "Restore deleted chapters",
        "d_chap_del": "Delete chapter",
        "d_chap_del_msg": "Remove \u201c{1}\u201d from the TOC of \u201c{0}\u201d?\n\n"
                          "Its title and text are appended to the end of the previous chapter "
                          "(to the start of the next one when it is the first chapter), so no "
                          "text is lost. The source file is untouched \u2014 use \u201cRestore "
                          "deleted chapters\u201d in the right-click menu to undo.",
        "d_chap_del_last": "This is the only TOC entry left: removing it would leave no chapter "
                           "to carry the text.\nChange the chapter rule or rescan first.",
        "log_chap_del": "Removed \u201c{0}\u201d from the TOC (text merged into a neighbour), "
                        "{1} chapter(s) left",
        "log_chap_del_undo": "Restored {1} deleted chapter(s) of \u201c{0}\u201d",
        "log_chap_del_reset": "Chapter rule changed \u2014 previous chapter deletions were cleared "
                              "(the list is rebuilt with the new rule)",
        "chap_del_sum": " \u00b7 {0} removed from TOC",
        "chap_res": "Click \u201cTry Split\u201d to preview",
        "chap_all_done": "Tried {0} books: {1} chapters in total, {2} failed (see log)",
        "chap_dbl_hint": "  double-click a row to open that book",
        "chap_win_title": "Text preview \u00b7 {0}",
        "chap_win_meta": "{0} \u00b7 chapter {1}/{2} \u00b7 {3} lines in total",
        "chap_win_loaded": "Lines {0}\u2013{1} of {2} loaded",
        "chap_locate_shifted": "Original line moved; located by content nearby",
        "chap_locate_guess": "Original position not found; jumped to the nearest line",
        "chap_win_copy": "Copy",
        "chap_win_new": "New chapter",
        "chap_win_copied": "Copied",
        "chap_find_re": "Regex",
        "chap_find_btn": "Search",
        "chap_find_next": "Next",
        "chap_find_clear": "Clear",
        "chap_find_hit": "Match {0}/{1}",
        "chap_find_none": "No matches",
        "chap_find_bad": "Invalid regular expression: {0}",
        "chap_find_more": " (capped at {0})",
        "chap_new_title": "Create chapter",
        "chap_new_hint": "Chapter title",
        "chap_new_empty": "The chapter title cannot be empty.",
        "log_chap_add": "Created chapter \u201c{2}\u201d at line {1} of \u201c{0}\u201d; "
                        "{3} chapter(s) now",
        "chap_read_hint": "  double-click a chapter to read its text",
        "chap_sum": "\u201c{0}\u201d: {1} chapters, {2} chars total",
        "prog_chap": "Splitting {0}/{1}: {2}",
        "st_chap_done": "Split done: {0} books · {1} chapters · {2} failed",
        "log_chap_start": "Batch split started: {0} books · {1} cleaning rules · chapter regex: {2}",
        "log_chap_builtin": "built-in rule set",
        "log_chap_per_book": "[{0}/{1}] {2}: {3} chapters, {4} chars",
        "log_chap_book_fail": "[{0}/{1}] {2} failed: {3}",
        "log_chap_done": "Batch split done: {0} books ok · {1} failed · {2} chapters in total",
        "log_chap_jump_stop": "Batch split stopped \u2014 opening \u201c{0}\u201d",
        "book_re": "This book", "book_re_clr": "Use global",
        "book_re_on": "✔ Own rule for this book", "book_re_hint": "Empty = use the global regex above",
        "grp_where": "Where Cleaned Text Goes",
        "r_new": "Output to a new folder (originals untouched, recommended)",
        "r_inplace": "Overwrite in place (.bak backup first)",
        "r_none": "Export only — don't save cleaned TXT",
        "grp_fmt": "Export Formats (multi-select)",
        "f_epub": "EPUB (with TOC, recommended)",
        "f_merge": "Merged TXT (one file per book)",
        "f_split": "Per-chapter TXT (one file per chapter)",
        "f_name": "File name",
        "name_keep": "Keep as is",
        "name_author_title": "Author - Title",
        "name_bracket": "[Author] Title",
        "name_book_author": "《Title》by Author",
        "name_custom": "Custom format",
        "name_pat_book_author": "《book》by author",
        "name_custom_title": "Custom File Name Format",
        "name_custom_hint": "Use book for the title and author for the author, "
                            "e.g. 《book》by author\nThe format must contain the book "
                            "placeholder and must not use \\ / : * ? \" < > |\n"
                            "these illegal file-name characters.",
        "name_custom_bad": "The format must contain the book placeholder.",
        "name_custom_bad_char": "These characters cannot be used in a file name: {0}",
        "name_custom_demo": "《book》by author",
        "name_fmt_label": "Format template",
        "name_preview": "Preview: {0}",
        "name_preview_title": "Sample Title",
        "name_preview_author": "Sample Author",
        "f_theme": "Layout",
        "theme_pick": "Choose Layout Theme",
        "theme_pick_hint": "Click a thumbnail to preview it on the left; "
                           "the choice is used for EPUB export.",
        "theme_rendering": "Rendering preview…",
        "theme_fail": "Cannot render the preview: {0}",
        "theme_no_img": "No preview image",
        "theme_img_bad": "Preview image unreadable",
        "theme_stale": "preview out of date",
        "theme_vp_w": "W", "theme_vp_h": "H", "theme_vp_apply": "Apply",
        "theme_vp_ppi": "PPI",
        "theme_import": "Import custom CSS", "theme_custom": "Custom CSS",
        "theme_custom_pick": "Choose a custom CSS file",
        "theme_custom_bad": "This CSS can't be read: {0}",
        "theme_all_files": "All files",
        "theme_need_browser": "Preview needs a browser\n"
                              "install Chrome or Edge and retry",
        "theme_no_browser_title": "No browser found",
        "theme_no_browser": "Rendering theme previews needs a Chromium-based "
                            "browser (Chrome / Edge).\n\nInstall one and reopen "
                            "this window.\nIf it lives elsewhere, set\n"
                            "HTML2IMAGE_TOGGLE_ENV_VAR_LOOKUP=1\n"
                            "HTML2IMAGE_CHROME_EXE=<full path to the browser>",
        "theme_none": "No .css theme files found under styles.",
        "cov_none": "No cover",
        "cover_btn": "Cover",
        "cover_btn_n": "{0} cover(s) set",
        "cover_pick": "Set Export Covers",
        "cover_pick_hint": "Right-click a cover: choose a local image / download from URL; "
                           "EPUB export uses exactly these covers.",
        "cover_pick_img": "Choose cover image",
        "cover_dl": "Download cover from URL",
        "cover_default": "Default cover",
        "cover_new_default": "Change default cover",
        "cover_style_all": "Built-in covers set to \"{0}\"",
        "cover_style_one": "Built-in cover set to \"{0}\"",
        "cover_url_title": "Download Cover",
        "cover_url_hint": "Image URL",
        "cover_url_bad": "Enter an image URL first.",
        "cover_dl_wait": "Downloading cover…",
        "cover_dl_ok": "Cover saved to: {0}",
        "cover_dl_fail": "Download failed: the link is not an image, or cannot be opened.",
        "cover_pick_fail": "This image cannot be read - try another one.",
        "cover_preparing": "Preparing cover…",
        "cover_img_bad": "Cover image unreadable",
        "cover_img_filter": "Image files",
        "cover_no_books": "No books selected",
        "cover_no_books_msg": "Select the books to export in the library first.",
        "log_cover_set": "Covers updated: {0}",
        "f_imgdl": "Download illustration links",
        "f_summary": "Write a cleanup summary (by book, with original line numbers)",
        "grp_out": "Output Folder",
        "b_go": "Start",
        "out_note": "Keep the window open while processing. For large batches, try a few books first.",
        "out_suffix": "_DeShelf",
        "grp_log": "Log", "st_ready": "Ready", "stopping": "Stopping…",
        "log_scan_start": "Scanning: {0}",
        "log_found": "Found {0} text files, reading…",
        "log_skip": "  Skipped {0} ({1})",
        "prog_scan": "Scanning {0}/{1}",
        "log_idx_load": "Loaded {0} books from index ({1}){2}",
        "log_idx_stale": ", {0} stale — rescan advised",
        "log_idx_missing": "{0} files in the index no longer exist — click \u201cRescan\u201d.",
        "st_scan_done": "Scan done: {0}/{1}",
        "st_chap_read": "Reading {0}…",
        "st_chap_busy": "A split is still running — wait for it to finish",
        "chap_trunc": " (table shows the first {0} chapters; export is unaffected)",
        "log_scan_done": "Scan finished: {0} books.{1}",
        "log_stopped": " (stopped)",
        "log_run_done": "Done: {0} ok, {1} failed",
        "st_run_done": "Done: {0} ok, {1} failed",
        "prog_run": "Processing {0}/{1}: {2}",
        "prog_done": "Done",
        "log_per_book": "[{0}/{1}] {2}: {3} chapters, {4} lines removed",
        "log_book_fail": "[{0}/{1}] {2} failed: {3}",
        "log_img_start": "{0}: {1} candidate link(s), handling them one by one\u2026",
        "log_img_one_ok": "[{0}/{1}] \u2713 saved {2} \u00b7 {3} \u00b7 {4}",
        "log_img_one_img": "[{0}/{1}] \u2713 image \u00b7 {2} \u00b7 {3}",
        "log_img_one_bad": "[{0}/{1}] \u2717 skipped (not an image / dead) \u00b7 {2} \u00b7 {3}",
        "log_img_prefetch": "  Illustration links: {0} checked, {1} image(s) found",
        "log_img_save": "  {0} illustration(s) saved to {1}",
        "log_img_skip": "  {0} link(s) were not images or unreachable — skipped",
        "log_img_fail": "  Illustration download failed: {0}",
        "log_img_timeout": "Image task timed out: {0}/{1} processed, the rest skipped "
                           "(rerun when the network recovers)",
        "log_summary_ok": "Cleanup summary written to {0} ({1} book(s) · {2} record(s) · "
                          "{3} blank line(s) removed)",
        "log_summary_fail": "Cannot write the cleanup summary: {0}",
        "log_summary_noout": "No output folder set — cleanup summary skipped",
        "sum_note_snapshot": "reused the snapshot from the Batch Clean tab — no per-item detail "
                             "(clean the books again to record it)",
        "sum_note_fail": "processing failed: {0}",
        "log_outdir_fail": "Cannot create output folder: {0}",
        "log_open_fail": "Cannot open Explorer: {0}",
        "log_file_fail": "Cannot open file: {0}",
        "log_csv_ok": "List exported: {0}",
        "log_dup_sel": "Selected {0} duplicates — uncheck the copies you keep, then process.",
        "log_out_final": "overwritten in place",
        "d_info": "Info", "d_warn": "Warning", "d_error": "Error", "d_confirm": "Confirm",
        "d_close": "Close",
        "d_dir_invalid": "Invalid Folder", "d_dir_invalid_msg": "Please choose an existing folder.",
        "d_no_sel": "Nothing Selected", "d_no_sel_msg": "Select at least one book in the library first.",
        "d_no_dup": "No Duplicates",
        "d_no_dup_msg": "No content-identical files found in the library.",
        "d_no_out": "Output Folder Needed", "d_no_out_msg": "Please choose an output folder.",
        "d_nothing": "Nothing to Do",
        "d_nothing_msg": "You picked \u201cExport only\u201d but selected no format.",
        "d_confirm_ip": "Confirm Overwrite",
        "d_confirm_ip_msg": "Cleaned text will be written back to {0} original files, each backed "
                            "up as .bak first.\n\nThis modifies your original files. Continue?",
        "d_re_bad": "Invalid Regex", "d_re_bad_msg": "Custom chapter regex is invalid — check the syntax.",
        "d_preview_fail": "Preview Failed", "d_chap_fail": "Split Failed",
        "d_export_fail": "Export Failed",
        # Illustration link check during preview: one log line per link
        "log_imgchk_start": "Verifying illustration links: one request per link, one line each\u2026",
        "log_imgchk_ok": "[{0}/{1}] \u2713 image \u00b7 {2} \u00b7 {3}",
        "log_imgchk_bad": "[{0}/{1}] \u2717 not an image / dead link \u00b7 {2} \u00b7 {3}",
        "log_imgchk_done": "Illustration links checked: {1} of {0} are images",
        "log_preview_fail": "Preview failed: {0}",
        "log_task_fail": "Background task {0} failed: {1}",
        "csv_hdr": "Title,Author,Chars,Encoding,Size,Path",
        "csv_name": "library_list.csv", "csv_type": "CSV files",
        "about_title": "About %s %s",
        "about_what": "A local TXT organizer: scan · clean · split · export\n"
                      "Files never leave your computer; the network is used only "
                      "for opt-in illustration check / download.\n"
                      "This fork is modified and distributed by ChenXu178, "
                      "based on podcatcher962/DeShelf.",
        "about_repo": "Project homepage (current maintainer / distributor ChenXu178):\n"
                      "https://github.com/ChenXu178/DeShelf\n"
                      "Original project (original author Lanlan Eternal):\n"
                      "https://github.com/podcatcher962/DeShelf\n"
                      "Latest release:\n"
                      "https://github.com/ChenXu178/DeShelf/releases",
        "usage_title": "User Guide", "disclaimer_title": "Disclaimer",
        "help_text": HELP_EN, "disclaimer_text": DISC_EN,
        "about_win": "Copyright & License",
        "about_sub": "Local by default · scan · clean · split · export · opt-in image download",
        "about_body": ABOUT_EN,
        "b_copy_about": "Copy the full text", "b_copy_mit": "Copy the MIT text",
        # Update check
        "upd_title": "Check for updates",
        "upd_checking": "Checking for updates…",
        "upd_check_fail": "Update check failed: {0}",
        "upd_no_update": "You are up to date ({0}).",
        "upd_bad_version": "Unrecognized version: {0}",
        "upd_found_title": "New version {0} available",
        "upd_current": "Current version: {0}",
        "upd_latest": "Latest version: {0}",
        "upd_notes": "Release notes:",
        "upd_api_hint": "Click OK to download the update; the app will replace itself and restart.",
        "upd_atom_hint": "The API is unavailable, so the fallback channel was used. "
                         "Click OK to open the release page and download manually.",
        "upd_downloading": "Downloading the update…",
        "upd_restarting": "Download complete — replacing and restarting…",
        "upd_progress": "Downloading update: {0}%",
        "upd_download_fail": "Failed to download the update: {0}",
        "upd_prepare_fail": "Failed to prepare the update: {0}",
        "upd_source_mode": "Automatic replacement is unavailable in source mode. "
                           "The release page has been opened for a manual download.",
        "upd_open_fail": "Could not open the release page: {0}",
        "upd_status_fail": "The last automatic update did not finish:\n{0}\n\n"
                           "Please download and install manually from:\n"
                           "https://github.com/ChenXu178/DeShelf/releases",
        "upd_launch_fail": "The replacement script could not be started after "
                           "the last download ({0}).\n\n"
                           "Please download and install manually from:\n"
                           "https://github.com/ChenXu178/DeShelf/releases",
        "m_open_loc": "Open file location", "m_open_note": "Open with Notepad",
        "m_copy_path": "Copy full path",
        "m_remove_book": "Remove from list (file kept)",
        "m_edit_title": "Edit title", "m_edit_author": "Edit author",
        "d_edit_title": "Edit title", "d_edit_author": "Edit author",
        "edit_hint_title": "Saved to the list and index on OK; leave blank to show the file name.",
        "edit_hint_author": "Saved to the list and index on OK; leave blank if unknown.",
        "log_meta_saved": "  {0} updated: {1}",
        "st_meta_saved": "{0} updated: {1}",
        "meta_untitled": "(file name)", "meta_no_author": "(unknown)",
        "log_book_removed": "  Removed from list: {0}",
        "unnamed": "Untitled",
    },
}


def _sys_lang():
    """按 Windows 界面语言判断默认界面语言（不抛异常）。"""
    try:
        import ctypes
        lid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        return ZH if (lid & 0x3FF) == 0x04 else EN  # 0x0804/0x0404/0x0004 = Chinese
    except Exception:
        return ZH


def pick_lang():
    """优先级：环境变量 JUANZHI_LANG > 配置文件 lang > 系统语言。"""
    env = os.environ.get("JUANZHI_LANG")
    if env in (ZH, EN):
        return env
    cfg = core.load_config()
    if cfg.get("lang") in (ZH, EN):
        return cfg["lang"]
    return _sys_lang()


def _short_num(v):
    """保留一位小数；整数不显示 .0（2.0万 → 2万）。"""
    s = "%.1f" % v
    return s[:-2] if s.endswith(".0") else s


def fmt_count(n, lang=ZH):
    """书库「字数」列的人读写法。

    中文按「万 / 亿」计（214.7万、1.2亿，列头已写明「字数」，不再重复「字」），
    英文按 K / M 缩写（2.1M）；阈值以下保留千位分隔（9,999），免得短数字被
    缩写出 0.5万 这种更差精度的写法。
    """
    if n is None:
        return "-"
    try:
        n = int(n)
    except (TypeError, ValueError):
        return str(n)
    if n < 0:
        return "-"
    if lang == ZH:
        if n >= 99995000:
            # 9999.5 万往上四舍五入会顶到 10000 万，此时按「亿」写更好读
            return _short_num(n / 100000000.0) + "亿"
        if n >= 10000:
            return _short_num(n / 10000.0) + "万"
    else:
        if n >= 1000000:
            return _short_num(n / 1000000.0) + "M"
        if n >= 1000:
            # 999,950 以上四舍五入会变成 1000.0K，直接进位成 1M 更好读
            if n >= 999950:
                return _short_num(n / 1000000.0) + "M"
            return _short_num(n / 1000.0) + "K"
    return "{:,}".format(n)
