# 更新日志 · Changelog

卷帙 DeShelf 的版本变更记录，最新在前；每个版本先中文、后英文。
Release history for DeShelf, newest first: Chinese, then English.

> 当前版本 / Current: **v1.6.3M** · 项目主页 / Home: [github.com/ChenXu178/DeShelf](https://github.com/ChenXu178/DeShelf)

---

## v1.6.3M

### 中文

这一版补上「看得舒服、更得及时、章名排得好看」三件事：界面支持自动 / 浅色 / 深色主题并跟随 Windows，帮助菜单加入检查更新，可在确认后下载 GitHub 发布包并自动替换重启；EPUB 章节标题把序号与标题文字拆开排版，5 套带装饰的主题连同缩略图一起更新。

**功能新增**

① **界面主题**——「显示 → 主题」新增自动 / 浅色 / 深色三档，默认自动：跟随 Windows 应用模式，读不到注册表时回落浅色；偏好写进 `~/.deshelf_config.json` 的 `ui_theme`。切换会就地重建界面，标题栏、菜单、输入框、日志、正文预览和提示 / 确认弹窗一起换肤；任务忙时拒绝切换并拨回原选项。
② **检查更新**——「帮助 → 检查更新」后台请求 GitHub Releases：`api` 通道取最新 tag、更新说明与 `.exe` 资源，失败或限流自动回退 `releases.atom` 只显示版本与说明。发现新版本后弹出可滚动的详情窗；点「确定」从 GitHub 下载到临时目录（发布资源带 digest 时校验），再生成 PowerShell 替换脚本，等旧 EXE 的两个进程都退出后覆盖、解除锁定并重启；下次启动会提示上次替换是否失败。源码运行没有可替换的 EXE，Atom 兜底通道也没有可靠下载地址，这两种情况只打开发布页手动下载。
③ **EPUB 章名分层**——章节标题在 XHTML 里改成 `<span class="chapter-number">` + `<span class="chapter-title">` 两段；带多级序号的整段算章号，其余算标题，没有序号时仍按原来一行输出。朱印素纸 / 夜航深蓝 / 玫瑰笺 / 海图蓝绿 / 酒红烫金五套主题把章号单独占一行并缩小，去掉序号上的装饰，装饰移到标题两侧；缩略图同步重渲，其它主题排版不变。

**行为变更**

① **联网出口增加检查更新**——默认仍不联网；只有主动点「检查更新」并确认下载时才访问 GitHub。检查更新与插图校验 / 下载、网络封面一样属于用户主动触发，书籍文本不会上传。
② **项目署名更新**——「关于 / 版权与许可」与免责声明明确：本项目是二次修改与分发版本，当前维护者 / 分发者为 ChenXu178（github.com/ChenXu178/DeShelf），原项目由永远的兰兰（Lanlan Eternal）创作于 github.com/podcatcher962/DeShelf，原版权归原作者；原作者不对本分支的修改和行为负责。README 同步采用同一表述。
③ **主题预览与导出一致**——主题预览页现在复用 `write_epub` 的标题结构，大图和缩略图看到的章号 / 标题分层与导出结果一致，不会再出现「预览一套、导出另一套」。

**问题修复与优化**

① **Atom 兜底链接修正**——备用发布页地址从误写的 `releases/lastset` 改回 `releases`。
② **深色模式细节**——系统颜色每秒轮询一次；自动模式下若系统切换会重建界面，忙时等任务结束再跟进；Tk 默认选项、Toplevel 标题栏与 messagebox 都跟着当前主题，避免首帧白底与深色窗口里的白色弹窗。
③ **替换脚本避坑**——同时等待 PyInstaller 引导父进程和 Python 子进程，覆盖失败带退避重试；清掉继承的 `_MEIPASS2` 等引导变量，避免新 EXE 复用旧解压目录报 DLL 错误。

**不兼容变更**

无。

### English

This release rounds out the interface, the update path and EPUB headings: the app supports Auto / Light / Dark display themes and follows Windows, Help gains Check for updates with opt-in download and self-replacement, and EPUB chapter headings split chapter numbers from title text with five decorated themes and their previews refreshed.

**New features**

(1) **Display themes.** “View → Theme” offers Auto / Light / Dark. Auto follows the Windows app mode and falls back to light when the registry value is unavailable; the choice is stored as `ui_theme` in `~/.deshelf_config.json`. Switching rebuilds the UI in place so title bars, menus, input fields, logs, the text preview and message / ask dialogs all follow; switching while a job is busy is refused and the menu reverts.
(2) **Check for updates.** “Help → Check for updates” queries GitHub Releases in the background: the API channel supplies the latest tag, release notes and an `.exe` asset; on failure or rate limiting it falls back to `releases.atom` for version and notes only. A scrollable dialog shows the details; OK downloads from GitHub into a temp folder (verifying the asset digest when present), writes a PowerShell replacement script, waits for both PyInstaller processes, replaces and relaunches the EXE, and reports a failed replacement on the next start. Source mode has no EXE to replace and the Atom fallback has no reliable asset URL, so both just open the release page.
(3) **Layered EPUB chapter headings.** Chapter pages now render `<span class="chapter-number">` and `<span class="chapter-title">` separately; a run of level numbers stays in the number span and the remaining text becomes the title, while headings with no number keep the old single-line output. Cinnabar Seal / Midnight Voyage / Rose Vellum / Sea Chart / Gilded Classics put the number on its own smaller line and move their decorations onto the title; previews were regenerated and other themes are unchanged.

**Behavior changes**

(1) **One more opt-in network path.** Nothing connects by default; GitHub is contacted only when you start “Check for updates” and confirm the download. Update checks join illustration verification / download and cover URLs as user-triggered network access; book text is never uploaded.
(2) **Attribution updated.** “About / Copyright & License” and the disclaimer now state that this is a modified and redistributed fork: current maintainer / distributor ChenXu178 (github.com/ChenXu178/DeShelf), original project by Lanlan Eternal (github.com/podcatcher962/DeShelf) with copyright retained by the original author, who is not responsible for this fork. The READMEs use the same wording.
(3) **Previews match exports.** The theme preview page reuses `write_epub`’s heading markup, so large previews and thumbnails show the same number / title split as the exported EPUB.

**Fixes & optimisations**

(1) **Atom fallback URL fixed.** The backup release page was misspelled `releases/lastset`; it is now `releases`.
(2) **Dark-mode polish.** System colour mode is polled every second; in Auto mode a change rebuilds the UI, deferred while busy. Tk option defaults, Toplevel title bars and message boxes all follow the active theme, avoiding a white first frame or white dialogs in dark mode.
(3) **Safer replacement.** The script waits for both the PyInstaller bootloader parent and the Python child, retries the copy with backoff, and clears inherited `_MEIPASS2`-style variables so the new EXE cannot reuse a stale unpack directory and fail to load Python DLLs.

**Incompatible changes**

None.

---

## v1.6.2M

### 中文

这一版把「清洗 · 预览 · 排版」继续接上：已清洗内容能双击回原文、右键排除误删，批量清洗可挑书预览；主题预览加了 PPI，版面从 10 套扩到 20 套、内置封面从 5 种扩到 10 种；桌面端代码拆成 `core/` 与 `jzui/`，旧源码入口不再保留，EXE 用法不变。

**功能新增**

① **已清洗内容跳原文**——双击「已清洗内容」的任一条，打开正文预览并直接定位、选中对应原文行；原文行号对不上时按内容在附近优先、全文兜底查找，仍找不到就夹到最近位置并提示。从这个入口进的预览不显示「创建章节」，免得把清洗残留误建成章。
② **手动排除清洗**——在「已清洗内容」右键某行选「排除清洗」，该行按原文行号记进 `.deshelf_index.json` 的 `clean_skip`，以后每次清洗都原样保留（标点回贴、断行合并、简繁去重、重复标题都不碰），左右预览也不再标红；同一原文行的多条明细一起移除。底栏「取消排除清洗」一次清空本书全部排除，重新扫描会按源文件接回，索引里的负数 / 重复 / 坏值自动丢弃。
③ **批量清洗挑书预览**——清洗页新增「预览书籍」下拉，只列①书库勾选的书；切换后按新书重跑「预览效果」，忙时先记下待刷新、等当前任务收尾再补上，没勾书则清空左右栏并提示，不再弹窗打断。
④ **主题预览 PPI**——版面主题窗口在宽、高之外多了「PPI」（默认 160，可用 48–1200）：同一像素尺寸下 PPI 越高，CSS 视口越窄、正文相对越大；预览缓存键把 PPI 算进去，缩略图生成脚本也支持 `--ppi`。预览框外加了一圈浅灰衬边，白色主题不再和界面糊在一起。
⑤ **内置主题扩到 20 套**——原有 10 套之外新增夜航深蓝 / 打字稿 / 玫瑰笺 / 页边手记 / 海图蓝绿 / 柠檬印刷 / 竹简钞本 / 终端绿 / 双色胶印 / 酒红烫金；缩略图改为 WebP，旧 PNG 仍作回退。
⑥ **内置封面扩到 10 种**——新增玫瑰笺 / 海图 / 柠檬印刷 / 竹简 / 终端绿五种内置风格；风格切换与一键统一换封面照常生效，自选图与网络封面不受影响。

**行为变更**

① **正文预览始终显示原文**——切分仍在清洗后正文上做，但章节起点与手工建章锚点都经 `src` 映射换回原始文件行；预览逐行显示原文，空行、缩进、特殊空白原样保留。旧索引里按清洗后行号记的手工章会按内容重新定位，不会因清洗规则改动整章错位。
② **「已清洗内容」顺手刷新对比**——弹窗和左右栏共用同一次清洗结果，首次打开就把「清洗前 / 清洗后」填好；关窗时若改过排除记录，会按新结果重跑预览，不用再点一次「预览效果」。
③ **主题字号与词表**——10 套旧主题的 `h2` 统一加了 `font-size: 1.2em`，章名相对正文更醒目（只影响 EPUB）；广告识别补上「校对排版 / 精校书籍 / 仅供试读」。

**问题修复与优化**

① **图标去掉小尺寸帧**——`assets/deshelf.ico` 不再生成 16、24 像素图标，只保留 32/48/64/128/256，避免高分屏下系统挑到模糊的小图。
② **源码分层**——`jzcore.py` 与 `Juanzhi_Desktop.py` 拆成 `core/` 与 `jzui/`，源码和打包都从 `main.py` 进；功能、索引与导出路径不变，清洗一致性测试适配新模块。
③ **文档与版本信息**——README 拆成中英两份，网页「关于」把 EPUB 说明从 2.0 更正为 3.0；当前版本同步到 `v1.6.2M`。

**不兼容变更**

① **旧源码入口失效**——`python Juanzhi_Desktop.py` 和 `import jzcore` 不再可用；源码启动改用 `python main.py`，模块导入改用 `import core` / `import jzui`。打包出的 EXE、`.deshelf_index.json` 与导出文件格式不受影响；仅影响直接调用旧模块的脚本 / 测试，仓库内独立 `_test_*.py` 已移除。
② **预览图文件名变更**——主题缩略图从 `.png` 改成 `.webp`；旧 PNG 仍可读回，但自行生成或引用缩略图的脚本要跟着改。
③ **移除网页版**——`web/DeShelf.html` 与网页版专用测试脚本一并删除，README 只保留桌面版说明；自 v1.6.2M 起不再维护 Web 版。

### English

This release keeps joining the dots across cleaning, preview and layout: cleaned items can jump back to the original text and be excluded by right-click, batch cleaning can preview whichever book you pick, theme previews gain PPI, built-in layouts grow from 10 to 20 and covers from 5 to 10. The desktop code is split into `core/` and `jzui/`; the old source entry points are gone, while the EXE behaves the same.

**New features**

(1) **Cleaned items jump to the source text.** Double-click any row in “已清洗内容” to open the text preview at that original line with the whole line selected. When the recorded line no longer matches, the app looks nearby first and then the whole file, and clamps to the nearest line with a note if nothing matches. This preview hides “New chapter”, so a cleaning remnant cannot be turned into a chapter by accident.
(2) **Manual cleaning exclusions.** Right-click a row and choose “Exclude from cleaning”. The source line is saved as `clean_skip` in `.deshelf_index.json`; every later clean leaves it untouched — punctuation pull-back, paragraph unwrapping, simplified/traditional dedupe and repeated-title cleaning all skip it — and the side-by-side preview stops tinting it. All records for the same source line are removed together. “Clear exclusions” drops every exclusion for the book, rescanning restores them by source path, and bad, duplicate or negative values in the index are discarded.
(3) **Pick the book for batch-clean preview.** A “Preview book” combo on the clean tab lists only books selected on the library tab. Changing it re-runs “Preview”; if a job is busy the refresh is queued, and with no books selected the panes are cleared with a hint instead of a dialog.
(4) **PPI for theme previews.** The theme window adds a PPI field (default 160, range 48–1200) beside width and height: at the same pixel size, a higher PPI means a narrower CSS viewport and relatively larger text. The preview cache key includes PPI and the thumbnail generator accepts `--ppi`. A light-grey mat around the preview keeps white themes from blending into the window.
(5) **20 built-in themes.** On top of the original ten: Midnight Voyage, Typescript, Rose Vellum, Marginalia, Sea Chart, Lemon Press, Bamboo Slip, Terminal, Riso Print and Gilded Classics. Thumbnails move to WebP, with old PNGs still accepted as a fallback.
(6) **10 built-in covers.** Five new styles — Rose, Sea Chart, Lemon Press, Bamboo Slip and Terminal — join the existing five. Style switching and “apply built-in cover to all” work as before, and user-picked or downloaded covers are untouched.

**Behavior changes**

(1) **Text preview always shows the original file.** Splitting still runs on cleaned text, but chapter starts and manual chapter anchors are mapped back to original line numbers via `src`; the preview renders the original text line by line, with blank lines, indentation and unusual whitespace preserved. Old manual-chapter records that used cleaned line numbers are relocated by content, so a changed cleaning rule no longer shifts a whole chapter.
(2) **Opening cleaned items refreshes the comparison.** The dialog and the two preview panes share one cleaning pass, so “before / after” is filled in on first open; closing the dialog after changing exclusions re-runs the preview. No extra click on “Preview” is needed.
(3) **Theme typography and ad patterns.** All ten original themes add `font-size: 1.2em` to `h2`, making chapter titles stand out more against the body (EPUB only). Ad detection also recognises 校对排版 / 精校书籍 / 仅供试读.

**Fixes & optimisations**

(1) **No low-resolution icon frames.** `assets/deshelf.ico` no longer contains 16- and 24-pixel frames; only 32/48/64/128/256 remain, so high-DPI systems cannot pick a blurry small icon.
(2) **Layered source tree.** `jzcore.py` and `Juanzhi_Desktop.py` are split into `core/` and `jzui/`, with `main.py` as the single entry for both source runs and packaging. Behaviour, the index and export paths are unchanged; the cleaning-parity test now imports from `core`.
(3) **Docs and version metadata.** The README is split into Chinese and English files, the web “About” text now says EPUB 3.0 instead of 2.0, and the current version is `v1.6.2M`.

**Incompatible changes**

(1) **Old source entry points are removed.** `python Juanzhi_Desktop.py` and `import jzcore` no longer work; use `python main.py` and `import core` / `import jzui`. The packaged EXE, `.deshelf_index.json` and export formats are unaffected. Only scripts and tests that called the old top-level modules need updating; the standalone `_test_*.py` scripts were removed from the repository.
(2) **Theme thumbnail names changed.** Preview images are now `.webp` instead of `.png`; existing PNGs are still read, but scripts that generate or reference thumbnails need to follow the new suffix.
(3) **Web build removed.** `web/DeShelf.html` and the web-only test scripts are deleted, and both READMEs now describe the desktop build only. The web build is no longer maintained from v1.6.2M.

---

## v1.6.1M

### 中文

这一版把「分章」从只看数字变成能看正文：逐章预览、正则搜索、手动建章 / 删章、异常跳转一次补齐；清洗多了「重复章节标题」与「已清洗内容」窗口，主程序改用 asyncio 编排，插图联网从一条条等改成 6 条一批并发。

**功能新增**

① **分章正文预览**——双击章节（批量列表里双击书名）打开逐行正文窗口，只渲染目标章附近的行、滚动续载；底栏可复制选中行，也能直接「创建章节」。
② **预览内正则搜索**——首次点「搜索」跳到第一个匹配，再点就是下一个（到末尾回到首个），显示「第 N/M 个匹配」；正则写错当场提示，不会静默失败。
③ **手动建章 / 删章**——在预览里挑一行建章（标题自己填），这一行会被保护：段落修复既不把它并走、也不让它吸走上一行，分章锚点一定找得回来；章节列表右键「从目录删除该章节」，标题与正文并入相邻章（一个字不丢，源文件不动），「恢复已删除的章节」可撤销，换了分章规则旧删除记录自动清空。
④ **章节树看得见**——章节列表按卷/部/章逐级缩进（一行里写了多级标题的，切分时先拆成独立条目），单元格标「第 N 级」；新增「跳转异常位置」，红行逐个跳、到末尾回到首个，没有异常时按钮自动置灰；EPUB 的 nav / ncx 目录也按同一棵树逐级嵌套。
⑤ **重复章节标题**（清洗规则，默认开）——连排的同一标题只留第一行，标题里连写的重复章号只留一处；「算不算标题」与智能分章共用一套判据，删掉的行和试分出来的标题不会各说各话。
⑥ **已清洗内容窗口**——逐条列出被删 / 被裁的文字、它在原文里的行号、命中的规则，选中看全文，可复制选中或全部；与「清洗内容汇总.txt」同一套出口。
⑦ **开篇判定简化**——首章之前的所有内容都算开篇，不再逐行猜。
⑧ **程序图标**——`assets/deshelf.ico` 由 `tools/make_icon.py` 生成，EXE 与窗口都带上。

**问题优化**

① **asyncio 改造**——扫描 / 清洗 / 分章 / 导出 / 封面渲染 / 插图联网都跑在独立事件循环线程上，阻塞调用丢进线程池，主线程只消费队列；大批量操作时那几秒「未响应」没有了，行为与旧版一致。
② **插图联网并发**——校验 / 预取 / 下载按 6 条一批并发（环境变量 `JUANZHI_IMG_CONCURRENCY` 可调），批内并发、批间串行，日志顺序与落盘编号仍是正文顺序；单条失败重试 2 次并退避，另有单请求硬上限与整批时间预算，到点收手时已下好的图照常保留。
③ **插图日志逐条化**——每条链接一行：✓ 已保存 / ✓ 图片 / ✗ 跳过（非图片或已失效），带 Content-Type 与原始链接；「清洗内容汇总」里追加「插图：N 张（文件名 ← 原始链接）」。
④ **章节序号认得更准**——中文数字两种读法分开：有位权字按数值读（四百八十二 = 482），没有就逐位拼（第四八二章 = 482，旧版只留最后一位读成 2）；「一百十」= 110 这类省掉「一」的写法按 1 补齐。
⑤ **卷首卷尾与番外**——序章 / 序言 / 楔子 / 引子 / 尾声不报错、不占号；带序号的番外（「第1366章 番外一」）与正文一起连号，无号番外（「番外一 小剧场」）自成一组，还能挂自己的子章节（「番外」→「第一章 …」）；作者的话 / 感言 / 请假条不再打断连号判断。
⑥ **乱码只抹乱码**——旧版整行删，现在只抹掉替换符、私用区字符与不可见控制符，行内其余正文照旧保留，整行都是乱码才删；预览与汇总里只标红被抹掉的那几段。
⑦ **广告与导航词表扩充**——补了知轩藏书、原创书库、最新章节、查看详情、本站长期招收等；翻页导航补「前一页 / 后一页 / 回首页 / 回目录」。
⑧ **细节**——主窗口首次显示即居中；次要按钮配色统一；测试脚本跑完自动清理生成文件。

### English

This release turns chapter splitting from a number into something you can read: per-chapter text preview, regex search, manual chapter creation and removal, jump-to-issue, plus a repeated-title cleaning rule and a cleaned-items window. The desktop app now runs on asyncio, and illustration requests go six at a time instead of one by one.

**New features**

(1) **Chapter text preview.** Double-click a chapter (a book title in the batch list) to open a line-by-line window that renders only the lines around the target chapter and loads more as you scroll; the bottom bar copies the selected line or creates a chapter from it.
(2) **Regex search inside the preview.** The first click jumps to the first match, the next click moves on and wraps around at the end, with a “match N/M” readout; an invalid pattern is reported instead of failing silently.
(3) **Manual chapter create / remove.** Pick any line in the preview and create a chapter there; that line is protected so paragraph repair neither merges it away nor pulls the previous line into it, and the split anchor is always found again. Right-click a chapter in the list to drop it from the TOC — its title and text merge into the neighbouring chapter, nothing is lost and the source file is untouched; “restore removed chapters” undoes it, and changing the split rule clears the old removals.
(4) **Visible chapter tree.** The chapter list indents by part / volume / chapter (a line carrying several levels is split into separate entries first) and marks the level per row; a new “Jump to issue” button steps through the red rows and wraps around, greying out when there is nothing to jump to. The EPUB nav / ncx TOC nests along the same tree.
(5) **Repeated chapter titles** (cleaning rule, on by default). A run of identical consecutive headings keeps only the first, and a chapter number written twice inside one heading is collapsed to one; “is this a heading” uses the same test as splitting, so the lines cleaning deletes and the headings splitting finds cannot disagree.
(6) **Cleaned-items window.** Every removed or trimmed piece of text, its line number in the original file and the rule that matched, with the full text on selection and copy for one row or all; it shares the export used by “清洗内容汇总.txt”.
(7) **Simpler front-matter rule.** Everything before the first chapter counts as front matter — no more guessing line by line.
(8) **App icon.** `assets/deshelf.ico`, generated by `tools/make_icon.py`, is now used by the EXE and the window.

**Fixes & optimisations**

(1) **asyncio throughout.** Scanning, cleaning, splitting, exporting, cover rendering and illustration traffic run on a dedicated event-loop thread, blocking calls go to a thread pool, and the main thread only drains queues; the multi-second “not responding” pauses during large batches are gone, with behaviour unchanged.
(2) **Concurrent illustration requests.** Verification, prefetch and download run six links per batch (tunable with `JUANZHI_IMG_CONCURRENCY`), concurrent inside a batch and serial between batches, so log order and file numbering still follow the text; each link is retried twice with backoff, on top of a per-request hard limit and a whole-task time budget — when the budget runs out, images already fetched are kept.
(3) **One log line per illustration.** ✓ saved / ✓ image / ✗ skipped (not an image or dead), with the Content-Type and the source URL; the cleanup summary now appends “illustrations: N (file ← source link)”.
(4) **Chapter numbers parse more accurately.** Chinese numerals get two readings: with a place unit they accumulate (四百八十二 = 482), without one they concatenate digit by digit (第四八二章 = 482, previously read as 2); elided “一” forms such as 一百十 = 110 are filled in.
(5) **Front and back matter, and extras.** 序章 / 序言 / 楔子 / 引子 / 尾声 no longer count as errors or consume a number; numbered extras (「第1366章 番外一」) stay in the main sequence, while unnumbered ones (「番外一 小剧场」) form their own group and can parent their own sub-chapters; author notes, afterwords and leave notices no longer break the numbering check.
(6) **Mojibake removal strips only the mojibake.** The old rule deleted the whole line; now only replacement characters, private-use characters and invisible control characters are removed, the rest of the line survives, and the line goes only when nothing else is left; the preview and summary tint exactly the removed spans.
(7) **More ad and nav patterns.** Added 知轩藏书, 原创书库, 最新章节, 查看详情, 本站长期招收 and friends; pagination leftovers now include 前一页 / 后一页 / 回首页 / 回目录.
(8) **Details.** The main window is centred on first show, secondary button colours are consistent, and the test scripts clean up after themselves.

---

## v1.6.0M

### 中文

这一版把「插图 + 排版」补齐：正文配图能保留、校验、下载并打进 EPUB，导出前可挑版面主题、逐本配封面；分章多了章节树校验，导出多了文件名格式与清洗汇总。

**功能新增**

① **插图三件套**——勾「含网址的行」后多出「保留插图链接」（按 jpg/jpeg/png/webp/gif 后缀留下正文配图）与「插图链接校验」（逐条请求，只认 Content-Type 真是图片的链接；返回网页的、已失效的照样删）。导出页「下载插图链接」再把图存进「输出目录/插图/书名」，按 001、002… 编号，webp/gif/bmp 统一转 jpg；同时导出 EPUB 时打包进书里，正文链接（含 `<img src>` 写法）自动改指书内路径，`alt` 原样留作图注。单本最多试 300 条，日志里有一行「插图下载中 3/57」的进度。
② **导出文件名可设**——保持原样 / 作者名 - 书名 / [作者名] 书名 / 《书名》作者：作者名 / 自定义格式（`book`、`author` 占位，必须含 `book`）；EPUB、合并 TXT、分章 TXT 目录同时生效，非法字符与空括号自动清掉。
③ **章节树校验**——分章页逐章核对序号：缺章、重复、顺序错误、章号错误、序号提取失败都在「校验」栏标出并标红，书库列表给「校验异常 N 处 · 章节树 N 级」；「导出章节树」把层级（卷/部/章）、解析出的序号链和校验结果写成 txt，分章规则错在哪一眼能看出来。
④ **10 套版面主题**——素笺白 / 和纸暖褐 / 靛蓝典籍 / 朱印素纸 / 墨格硬边 / 青瓷柔雾 / 暖橘夜读 / 报刊排印 / 卡片浮层 / 苍青水墨；导出前按真实正文渲染预览（可调视口宽高），也支持导入自定义 CSS。
⑤ **封面窗口**——逐本设封面：选本地图片、填链接下载网络封面，或换内置风格（素笺 / 靛蓝 / 朱印 / 墨韵 / 极简）；底栏可一次把「内置封面」统一换风格，自选图不受影响。
⑥ **清洗内容汇总**（默认勾选）——在输出目录写「清洗内容汇总.txt」：按书列出每一段被清理的文字、它在**原文**里的行号、命中的规则（自定义规则写规则名或正则）；空行只计数不逐条列，用来回查正文有没有被误删。
⑦ **书库可直接改书名 / 作者**——右键修改，确定后立刻更新列表与索引；导出的文件名、EPUB 元数据、内置封面上的书名都跟着走。
⑧ **桌面版预览标红**——左栏把被清洗掉的内容标红：整行删的整行红，行内只挖掉一段的只标那一段（与网页版同一套标记）。

**问题优化**

① **网址清理认得更全**——以前只认 `http://`、`www.` 这段头，长图链的路径和参数被当成正文放过；现在从命中点吃下整条网址：整行只有网址（多长都算）直接删，网址贴在行尾只裁网址，正文一字不动。
② **含网址的 HTML 标签整块清掉**——`<img src="…">`、`<a href="…">` 这类站点插图标签不再留在正文里，标签外的文字照样保留，清洗汇总里能看到被挖掉的那几段。
③ **插图链接先本地粗筛**——域名首页、目录页、`.html/.php` 这类一眼不是图的链接不再逐个发请求（一本几百条能把导出拖很久）；带查询参数或图片后缀的仍照试，不漏真图。
④ **打包更小更稳**——`build.bat` 一条命令出单文件 EXE；剔除 numpy / OpenBLAS / AVIF 与系统 DLL、重新压缩预览图后，EXE 从约 30 MB 降到**约 15 MB**，同时处理了 IDE 注入 sitecustomize、onefile 双进程占用导致的构建失败。
⑤ **字数列更好读**——中文按「万/亿」（214.7万）、英文按 K/M（2.1M），一万以下保留千位分隔，不再是一长串数字。

### English

Illustrations and layout are now one complete path: pictures found in the text can be kept, verified, downloaded and packed into the EPUB, and before export you can pick a layout theme and set covers book by book; chapter splitting gains a chapter-tree check, and export gains file-name formats plus a cleanup summary.

**New features**

(1) **The illustration trio.** Ticking “Lines with URLs” reveals **Keep illustration links** (picture links by jpg/jpeg/png/webp/gif suffix) and **Verify illustration links** (requests each link and keeps only those whose Content-Type really is an image; HTML pages and dead links are still removed). On the export tab, **Download illustration links** saves them to “output folder/插图/book title” as 001, 002… (webp/gif/bmp converted to jpg); when EPUB is exported as well they are packed into the book and the links in the text — `<img src>` included — are rewritten to the in-EPUB paths, with `alt` kept as a caption. Up to 300 links per book, with a single “downloading illustrations 3/57” progress line in the log.
(2) **Export file names.** Keep as is / Author - Title / [Author] Title / 《Title》by Author / custom format (`book` and `author` placeholders, `book` required). It applies to the EPUB, the merged TXT and the per-chapter TXT folder; illegal characters and empty brackets are stripped.
(3) **Chapter-tree check.** Every chapter number is checked: missing chapters, duplicates, out-of-order, wrong numbers and unparseable ones are flagged in the “Check” column with the row tinted; the library shows “N check issues · chapter tree N levels”. **Export chapter tree** writes the levels (part / volume / chapter), the parsed number chains and the check results to a txt, so a bad split rule is visible at a glance.
(4) **Ten layout themes.** Minimal White, Washi Paper, Indigo Classic, Cinnabar Seal, Ink Grid, Celadon Mist, Amber Lamp, Editorial, Soft Card and Still Ink — previewed with real body text before export (viewport size adjustable), plus custom CSS import.
(5) **Cover window.** Set covers per book: pick a local image, download one from a URL, or switch the built-in style (Paper / Indigo / Vermilion / Ink / Minimal); the bottom bar can re-style every built-in cover at once without touching user-picked images.
(6) **Cleanup summary** (on by default) — writes “清洗内容汇总.txt” into the output folder: per book, every removed piece of text, its line number in the **original** file, and the rule that removed it (custom rules show their name or pattern); blank lines are counted only. It exists to check that no real paragraph was deleted.
(7) **Edit title / author in the library.** Right-click to change either field; the list and the index update immediately, and the export file name, EPUB metadata and generated cover title follow.
(8) **Desktop preview highlights removals.** The left pane tints whatever the cleaning removed — a whole line when the line goes, just the span when only part of it is cut — the same marking the web build uses.

**Fixes & optimisations**

(1) **URL cleaning sees the whole URL.** It used to count only the `http://` / `www.` head, so the path and query of a long image link were treated as body text; now the whole URL is consumed: a URL-only line (however long) is dropped, a URL glued to a line end is trimmed off, and the text itself is never touched.
(2) **HTML tags carrying a URL are stripped.** Site image tags such as `<img src="…">` and `<a href="…">` no longer survive in the body; text outside the tags is kept, and the summary shows exactly which spans were removed.
(3) **Illustration links are filtered locally first.** Domain home pages, directory pages and `.html/.php` links that are obviously not images are no longer requested one by one (hundreds of them could stall an export); links with a query string or an image suffix are still tried, so no real picture is skipped.
(4) **Smaller, sturdier builds.** `build.bat` produces the single-file EXE in one command; dropping numpy / OpenBLAS / AVIF and system DLLs and recompressing the preview PNGs took the EXE from ~30 MB down to **~15 MB**, and the script now survives an IDE-injected sitecustomize and the onefile parent/child lock.
(5) **Readable character counts.** Chinese uses 万/亿 (214.7万), English uses K/M (2.1M), and anything below ten thousand keeps a thousands separator instead of a long digit string.

---

## v1.5.7

### 中文

新增两条**段落修复**规则，专治「一句话没写完就换行」「收尾引号自己占一行」。这类毛病不是阅读器的锅——是盗版站抓取时**按手机屏宽硬断**留下的：一段话被切成十几行，`衣服湿答` / `答的。”`、`”，大宝还觉` / `得午后潮热` 这种断在词中间、字中间的都见过。

① **标点单独占一行（默认关）**：整行只有一个收尾引号、句号或逗号的，接回上一行末尾。**省略号、破折号独占一行一律不动**——290 本真实样本里这类共 153 行，多数是作者故意用它表示沉默、停顿（有一本 25 行全是「……」）；挡掉这些之后，规则只会落在真正的坏行上。默认关闭，是因为它属于"替你改正文"，请先预览再勾。

② **合并句中断行（默认关）**：对按屏宽硬断的文件，勾上后**以空行为段落界**把段内的行接回去。为什么不用「行尾没标点就并下一行」——那个更直觉的判据实测会崩：硬断点经常正好落在句号/问号后面，一张反馈截图里 5 处只并对 1 处。改成空行作界后，两张反馈截图 12 行 → 5 段、11 行 → 4 段，**逐字 9/9 全对**（含断在词中间、引号被挤成单独一行）。

保险：合并后单段超过 3000 字的**跳过不动**——281 个真实盗版 txt 里 63% 压根没有空行分段，硬并会连成一整段（最长一段 7 万字）。跑完报「合并 N 处 / 标点接回上一行 N 处 / N 段过长未合并」，误伤了当场能看出来。两条规则都关着时，也会扫一遍告诉你「另有 N 处标点独占一行、N 段疑似硬断」，不至于什么都没发现。

顺手修掉一处老漏网：「欢迎访问www.xxx.com，请记住本站地址，更多免费小说等你来看！」这种**网址前后都是推广语**的行，以前判成“正文里夹着网址”留了下来。现在只要网址前面不到 6 个字、后面还带着推广词，整行删除。

### English

Two new **paragraph-repair** rules for text where a sentence breaks mid-way and a closing quote sits alone on its own line. This is not the reader's fault — it is what happens when a scraper **hard-wraps at phone width**: one paragraph gets cut into a dozen lines, and the breaks land inside words (`衣服湿答` / `答的。”`) and inside clauses (`”，大宝还觉` / `得午后潮热`).

(1) **Punctuation alone on a line (off by default).** A line holding only a closing quote, a full stop or a comma is pulled back onto the previous line. **Ellipsis and dash lines are never touched** — across 290 real books there are 153 such lines and most are deliberate (one book uses 25 lines of `……` alone to mark silence); excluding them leaves the rule working only on genuinely broken lines. It is off by default because it rewrites prose — preview first.

(2) **Join mid-sentence line breaks (off by default).** For files hard-wrapped at screen width: when enabled, lines inside a paragraph are joined back, using **blank lines as paragraph boundaries**. The intuitive test — "join whenever the line does not end with punctuation" — fails in practice: hard breaks land right after a full stop or question mark often enough that one feedback screenshot scored 1 out of 5. Using blank lines instead, the two feedback screenshots went 12 lines → 5 paragraphs and 11 lines → 4 paragraphs, **9/9 character-for-character correct** (including a break inside a word and a quote pushed onto its own line).

Guard: a merged paragraph longer than 3000 characters is **left untouched** — 63% of 281 real pirated TXT files have no blank-line paragraph separation at all, and joining them blindly produces one giant line (the longest observed: 70,000 characters). The run reports "N line breaks joined / N stray marks pulled back / N paragraphs left alone", so any damage is visible immediately. With both rules off, a scan still tells you "N lines hold punctuation only, N paragraphs look hard-wrapped".

Also fixed an old leak: lines like `欢迎访问www.xxx.com，请记住本站地址，更多免费小说等你来看！` — a URL **surrounded by promo text** — used to be kept as "a URL inside a sentence". Now, if there are fewer than 6 characters before the URL and promo words follow it, the whole line is dropped.

---

## v1.5.6

### 中文

修 iOS 上**「上传不了文件」**——不是上传失败，是**两个入口在 iPhone / iPad 上根本没有反应**。

①**「选择文件夹」点了没动静**：它用的是 File System Access API，而 **Safari 和 iOS 上所有浏览器都没有这个接口**，点击时抛 `TypeError` 被 `catch` 吞掉，看上去就是个死按钮。现在凡是没这个能力的浏览器（iOS 全系、Firefox、移动端），**收起「选择文件夹」、把「选择 TXT 文件」升成主按钮**，不再留一个点不动的按钮。

②**「选择 TXT 文件」弹不出选择器**：原先是 JS 现建一个 `<input type="file">` 就 `.click()`，**没有插进文档**；iOS Safari 对游离节点不打开选择器，而且给 `.onchange` 赋值在 iOS 上不触发，必须用 `addEventListener`。两条都改掉了。

触屏设备上虚线框的文案也从「拖到这里」改成「**点这里选 TXT 文件**」——手机上既没有拖放，也没有目录授权，原来那句话本身就指错了路。

修完用无头浏览器**在页面脚本执行前删掉 `showDirectoryPicker`** 来模拟 iOS（事后删是无效的，`canDir` 在加载时就算完了），逐项断言 14 项全过——包括「点下去之后 input 确实在文档里、parentNode 是 `BODY`」。旧回归照旧：清洗一致性 36 项、网页核心 56 项、分章边界 10 项，全绿。

### English

Fixes **"can't upload a file" on iOS** — the upload never started; both entry points did nothing at all on iPhone and iPad.

(1) **"Choose Folder" was a dead button.** It relies on the File System Access API, which **Safari — and therefore every browser on iOS — does not implement**. The click threw a `TypeError` that a `catch` swallowed, so nothing visible happened. Browsers without that capability (all of iOS, Firefox, mobile) now **hide "Choose Folder" and promote "Choose TXT files" to the primary button** instead of leaving a control that cannot work.

(2) **"Choose TXT files" opened no picker.** The code built an `<input type="file">` in JavaScript and called `.click()` on it **without inserting it into the document**; iOS Safari refuses to open the picker for a detached node, and assigning `.onchange` does not fire there either — it has to be `addEventListener`. Both are fixed.

On touch devices the drop zone now reads "**Tap here to choose TXT files**" rather than "drop files here" — a phone has neither drag-and-drop nor folder authorization, so the old wording pointed the wrong way.

Verified by deleting `showDirectoryPicker` **before the page scripts run** in a headless browser to simulate iOS (deleting it afterwards is useless — `canDir` is computed at load). 14 assertions pass, including "after the click the input really is in the document and its `parentNode` is `BODY`". Earlier suites still green: 36 cleaning-parity, 56 web-core, 10 splitting-edge.

---

## v1.5.5

### 中文

修一个**会整章消失**的分章 bug，**桌面版和网页版都中**（同一份逻辑）。有些 TXT 把标题和正文挤在同一行（`第2章 《华侨文阵》:她身处的是1965年的唐人街。`），旧版有一条「标题行不以句号结尾」的判据（本意是防正文里的「序章内容。」被当成标题），这类行被判成正文、**整章并进前一章**。同一本书里别的章断在逗号处所以没事，看着就像「只有某一章出事」——其实漏哪一章取决于排版在哪儿换行。

拿读者反馈的那本书（81 万字）实测：旧版分出 **81 章**，章号 `1→3→6→7→9→10→15→19…` 一路跳；新版 **106 章**（开篇 + 第 1~105 章），**缺号 0、重复 0、没有误判出来的假章**，正文覆盖 99.5%（差额是 105 个标题行本身的文字）。

同一类写法还有两个出口，一并修了：**①整行超过 50 字标题上限**的（`第31章 …:…` 有 52~55 字）；**②行里混着盗版站的字面 `\r\n`**，把长度撑爆的（第 18、57 章，剥掉后 44~45 字）。三处都改在分章判据里，正文一个字不动。

这个问题是小红书读者 **海盐柠檬** 反馈的 —— 附了书和截图，才定位到这三种写法。谢谢。

### English

Fixes a split bug that could **silently swallow a whole chapter** — it hits **both the desktop and the web build** (one shared implementation). Some TXT files run the chapter heading and the first sentence together on one line (`第2章 《华侨文阵》:她身处的是1965年的唐人街。`). An old guard — "a heading line does not end with a full stop", meant to stop body lines like 「序章内容。」 from being read as headings — treated such a line as body text, so the chapter was merged into the previous one. Neighbouring chapters happened to break at a comma, which is why it looked like a single missing chapter; in fact which chapter you lose depends on where the typesetter wrapped.

Measured on the book a reader reported (810k characters): the old build split it into **81 chapters** with the numbering jumping `1→3→6→7→9→10→15→19…`; the new one gives **106** (a front-matter section plus chapters 1–105) with **zero missing numbers, zero duplicates and no phantom chapters**, covering 99.5% of the body text (the remainder is the text of the 105 heading lines themselves).

Two more exits of the same shape were fixed too: **①** lines longer than the 50-character heading cap (`第31章 …:…` runs 52–55 characters); **②** lines carrying the pirate site’s literal `\r\n` escapes, which inflate the length (chapters 18 and 57, 44–45 characters once stripped). All three live in the split logic; not a character of body text is touched.

Reported by **海盐柠檬** on Xiaohongshu, who sent the book and the screenshots that made all three shapes visible. Thank you.

---

## v1.5.4

### 中文

把「自定义章节正则」讲明白——不再是一句话打发：**①分章页多了「常用写法」按钮**，窗口里按「书的写法」列了 8 条现成规则（第X章/第X折/卷一第X回/纯数字/中文序号/Chapter N/【第X话】/宽版兜底），选中一条点「填入」即可；窗口顶部把「什么时候才需要填」「全局与本书专用两个框的区别」「什么样的行算标题」写清楚。**②使用说明**里补了一整节，含三个常见坑（只写 [0-9] 会把正文行切成标题、只写「第[0-9]+章」漏「第一章」、本书规则别填到全局那格）。两端模板逐条比对，跑测试时若不一致会直接报错。

### English

The custom chapter regex is finally explained, not just mentioned: **①** the chapter pane has a “Templates” dialog listing eight ready-made patterns by “Book looks like” (第X章 / 第X折 / 卷一 第X回 / plain numbers / Chinese ordinals / Chapter N / 【第X话】 / a catch-all) — pick one and hit Fill; the dialog also spells out when you need this at all, how the global and per-book boxes differ, and what line qualifies as a title. **②** the user guide gained a full section with the three classic traps (bare [0-9] turning body lines into titles, 第[0-9]+章 missing 第一章, a per-book rule typed into the global box). The two template tables are compared by the test suite, so they cannot drift apart.

---

## v1.5.3

### 中文

简繁去重的三处收尾（用户截图指出的「第二行还是繁體版」就在这）：**①** `##########  繁體版  ##########` 这类**版本标记行整行删掉**——正文去重后这份标记已经没有意义，留着就是书里的一行垃圾；**②** 站点把乱码**整段追加**在一行上时，长度会差出一大截被旧的长度比挡掉，现在只要短的那行是长那行的完整前缀/后缀就认成同一句；**③** 镜像块里两份**字面一模一样**的行（如日文小标题）以前繁简打分打平就两边都留，正文里于是多出一行，现在只留一份。

### English

Three finishing touches on script-duplicate removal (this is the 「second line is still 繁體版」 from the screenshot): **①** version-marker lines such as `##########  繁體版  ##########` are now dropped entirely — once the duplicate body is gone the label is just a stray line inside the book; **②** when a site appends a chunk of garbage to a line, the length gap used to trip the length-ratio guard — now, if the shorter line is the exact prefix/suffix of the longer one, they count as the same sentence; **③** lines that are byte-identical in both mirrored blocks (e.g. Japanese sub-headings) used to be kept twice when the traditionality score tied — now only one copy survives.

---

## v1.5.2

### 中文

两处修复：**①简繁去重不再漏删**——繁→简字表补齐了 547 个常用字（旧表漏了「妳→你」「暱→昵」「瞭→了」这类，缺一个映射整行就对不上，整块繁体因此留了下来）；再叠两层判据：一边被插了网址/乱码的，按 bigram 包含率认回同一句；整章简繁两份的，按偏移找出成对整块整块删。用户发来的第五章样本：繁体行 138 → 残留 1。**②窗口底色统一**——卡片里的控件一直是灰底（判断控件类型的代码写错了类名，长期空转），白卡上冒出一个个灰方块；现在全线铺白、描边加深、页签条与进度槽配色跟上。

### English

Two fixes: **① script-duplicate removal no longer leaves traditional lines behind** — the T→S character table was missing 547 common characters (no mapping for 妳→你, 暱→昵, 瞭→了 …), and one missing mapping makes a whole line fail to match, so entire traditional blocks survived; it now also matches lines by bigram containment (covers inserted URLs/garbage) and removes whole mirrored blocks by offset. On the user-submitted five-chapter sample: 138 traditional lines → 1 left. **② The window background is finally consistent** — widgets inside cards had kept their grey fill (the widget-type check compared the wrong class names and had silently done nothing for ages), so grey rectangles showed up on white cards; everything is white now, with a deeper hairline and matching tab strip / progress trough.

---

## v1.5.1

### 中文

两处收尾：**①「关于」升级为「版权与许可」窗口**——MIT 全文、署名要求的逐条说明、第三方组件清单、免责条款都在里面，可一键「复制说明全文」或「复制 MIT 全文」。**②主要按键上色**——次级但常用的按键（全选/反选/试分全部/导入导出规则/浏览）改成浅蓝底，主操作仍是实心蓝、执行写盘仍是实心绿，一眼能分出主次。**③顶栏右侧加了语言开关**——中文界面显示 `EN`、英文界面显示 `中文`，不用再去菜单里找「语言」两个字（菜单项也改成了双语「语言 Language」）。

### English

Two finishing touches: **① “About” became a “Copyright & License” window** — the full MIT text, a point-by-point explanation of the attribution requirement, the third-party list and the disclaimer, with one-click “Copy the full text” / “Copy the MIT text”. **② Primary buttons got colour** — secondary-but-frequent actions (select all/invert/try all/import-export rules/browse) now use a light blue fill, while the primary action stays solid blue and the write action stays solid green. **③ A language switch now sits at the right end of the top bar** — it reads `EN` in the Chinese UI and `中文` in the English one, so nobody has to hunt for the word “Language” in a menu (the menu item is bilingual too).

---

## v1.5.0

### 中文

桌面版两件事：**①「添加文件…」**——不必先选整个目录，直接挑几个 txt 进书库（网页版早就有的入口，现在补上了）；可选文件不必在书库目录里，导出的相对路径会显示成 `..\` 开头；手滑加错了，右键「从列表移除（不删文件）」。**②界面重做皮肤**——原来的灰底 + 凹陷分组框是 tkinter 默认主题的老观感，现在换成浅底卡片 + 1px 描边 + 分层按钮（主操作实心蓝、执行实心绿），表格行高与表头也重新配过色。功能逻辑一行没动。

### English

Two desktop-only changes: **① “Add files…”** — pick a few TXT files straight into the library instead of scanning a whole folder (the web build already had this); files outside the library folder are fine, their relative path just starts with `..\`, and a mis-click can be undone via right-click → “Remove from list (file kept)”. **② New skin** — the old grey panels with sunken group boxes were the stock tkinter look; now it is light cards with 1px borders and layered buttons (accent blue for primary, green for the run action), plus retuned table row height and headers. No behaviour changed.

---

## v1.4.0

### 中文

七个改进：**①规则列表可滚动**（窗口小 / 系统缩放 125% 时最后几条不再被裁掉）；**②EPUB 封面**——自动把同目录下的同名图片打包当封面，没有图片就生成一张米色宣纸底的默认封面（竖排楷体书名 + 作者）；**③四套版面主题**（传统书籍 / 现代阅读 / 紧凑省纸 / 大字易读）；**④清洗规则导入导出**——规则包是 JSON，可分享、可自己加正则，不必改代码；**⑤每本书单独的分章正则**（③页「本书规则」，留空用全局）；**⑥高分屏适配**（125%/150% 缩放下界面不再变小）；**⑦修掉几处问题**：批量试分不再卡界面、书库「章节」列从空变成实际章数、书名作者识别更准（方括号作者、多字段同行、隐藏字符）、开头的「书名：/作者：」不再单独占一章。

### English

Seven improvements: the **rule list scrolls** (the last rules are no longer clipped on small windows or at 125% scaling); **EPUB covers** — a same-named image in the same folder is packed as the cover, otherwise a default rice-paper cover with the vertical title is generated; **four layout themes** (classic print / modern reading / compact / large print); **rule packs** import & export as JSON, so you can add your own regexes without touching code; **per-book chapter regex** (the “this book” field in step ③); **HiDPI awareness**; and fixes — batch splitting no longer freezes the window, the chapter column shows real counts, book title/author detection is more accurate, and a leading “Title:/Author:” header no longer becomes its own chapter.

---

## v1.3.4

### 中文

新增清洗规则「**简繁重复行（保留简体）**」——下载的书每章同时有简体和繁体两份时，一键删掉繁体那份：相邻成对、整章重复都能认，标题这类没有字形差异的行也会跟着整块删掉；纯繁体书、简体书里只引用一句繁体，一个字都不动。**默认关闭**，需要时在②勾选，先预览再应用。导出面板另加「另存时加后缀」与「原地覆盖原文件（先备份 `.bak`）」，不再堆一堆 `(1)(2)` 副本。

### English

new cleaning rule **“Duplicate simplified/traditional lines”** — when a book carries both a simplified and a traditional copy of every chapter, drop the traditional one in a single pass. Alternating lines and whole duplicated chapters both work, and lines with no glyph difference (chapter titles) go with their block; traditional-only books, and a lone traditional quotation inside a simplified book, are left completely untouched. **Off by default** — tick it in step ②, preview first, then apply. The export panel also gains “suffix when saving as” and “overwrite originals (with `.bak` backup)” so you stop piling up `(1)(2)` copies.

---

## v1.3.3

### 中文

修复「网址粘在段落末尾时，整段正文被当成广告删掉」——很多盗版站的 TXT 会把网址直接贴在每段末尾（…“你什么时候偷走的？”WwW.zhudao.com），上一版按整行删除，整本书的正文会被洗光。现在先判断这行是不是广告：**整行只有广告才整行删，广告只是粘在段尾就只裁掉那一截**，正文一个字不动；同时「请到」「百度搜索」这类正常对话里也会出现的词不再被单独判成广告。预览里能看清哪一段被裁、哪一行被删。（感谢小红书用户 **@芭比Q** 反馈这个问题）

### English

fixed "a URL glued to the end of a paragraph made the whole paragraph look like an ad" — many pirated TXT dumps append the site URL to every paragraph (…“when did you take it?”WwW.zhudao.com). The previous build removed the whole line, which could wipe out an entire book's text. It now decides first whether the line really is an ad: **a line that is only an ad is removed whole; an ad merely glued to a paragraph tail is trimmed off, leaving the text untouched**. Words that also occur in normal dialogue (「请到」, 「百度搜索」) no longer count as ads on their own, and the preview shows exactly which tail was trimmed and which line was removed. (Thanks to **@芭比Q** for reporting it.)

---

## v1.3.2

### 中文

分章不再依赖先清洗：内置规则库支持**全角数字**（第１５章）与「〇」，章号写成全角也能直接分出章节；网页版「试分章节 / 全部一键分章」改为与桌面版一致，先按当前规则清洗再分章（此前未清洗只能分出 1 章，导出时却是另一个结果）

### English

chapter splitting no longer requires cleaning first: built-in rules now recognise **full-width digits** (第１５章) and 「〇」, so books numbered in full-width digits split correctly out of the box; the online edition's "Try splitting" / "Split all" now match the desktop edition by cleaning with the active rules before splitting (previously an uncleaned book yielded a single chapter while export produced a different result)

---

## v1.3.1

### 中文

修复「全角转半角」误改中文标点的问题：规则现在**只转换全角数字与字母**，中文的逗号、冒号、括号、引号等一律保持原样（此前整本书的「，」会被改成「,」；章号是全角数字的书仍然能正常分章）

### English

fixed "Full-width to half-width" mangling Chinese punctuation: the rule now converts **only full-width digits and letters**, leaving Chinese commas, colons, brackets and quotes untouched (previously every 「，」 in a book became 「,」; books numbered with full-width digits still split into chapters correctly)

---

## v1.3

### 中文

智能分章新增批量操作（Web：全部书籍一键分章并保存；EXE：试分全部选中）与「试分书籍」下拉选单本 · EXE 清洗页新增「应用到所选书籍」批量清洗 · **界面语言窗口内即时切换**（EXE 就地重建，无需重启）· 在线版日志栏默认展开 · 修复「关于」无法打开的占位符 bug

### English

smart chapter splitting now batch-capable (Web: chapter & save all books at once; EXE: try-split all selected) plus a "Book to split" dropdown · EXE Clean tab gains "Apply to selected books" batch cleaning · **in-window instant language switch** (EXE rebuilds in place, no restart) · online edition log panel open by default · fixed "About" dialog failing to open (placeholder bug)

---

## v1.2

### 中文

新增中英双语界面（跟随系统语言，菜单可切换）· 记忆上次输出目录与模式 · 修复原地覆盖缺输出目录时静默跳过的校验

### English

bilingual UI (follows system language, switchable in the menu) · remembers last output folder & mode · fixed silent export skip when no output folder was set for in-place mode

---

## v1.1

### 中文

新增启动开屏海报（淡入淡出，点击可跳过）· 主窗口居中

### English

new animated launch poster (fade in/out, click to skip) · centered main window
