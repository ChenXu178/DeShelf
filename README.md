# 卷帙 DeShelf

> 本地 TXT 整理工具 — 扫描 · 清洗 · 分章 · **导出 EPUB / TXT**
>
> **v1.6.1M** · 这一版把「分章」从只看数字变成能看正文：逐章预览、正则搜索、手动建章 / 删章、异常跳转一次补齐；清洗多了「重复章节标题」与「已清洗内容」窗口，主程序改用 asyncio 编排，插图联网从一条条等改成 6 条一批并发。
>
> **功能新增**
>
> ① **分章正文预览**——双击章节（批量列表里双击书名）打开逐行正文窗口，只渲染目标章附近的行、滚动续载；底栏可复制选中行，也能直接「创建章节」。
> ② **预览内正则搜索**——首次点「搜索」跳到第一个匹配，再点就是下一个（到末尾回到首个），显示「第 N/M 个匹配」；正则写错当场提示，不会静默失败。
> ③ **手动建章 / 删章**——在预览里挑一行建章（标题自己填），这一行会被保护：段落修复既不把它并走、也不让它吸走上一行，分章锚点一定找得回来；章节列表右键「从目录删除该章节」，标题与正文并入相邻章（一个字不丢，源文件不动），「恢复已删除的章节」可撤销，换了分章规则旧删除记录自动清空。
> ④ **章节树看得见**——章节列表按卷/部/章逐级缩进（一行里写了多级标题的，切分时先拆成独立条目），单元格标「第 N 级」；新增「跳转异常位置」，红行逐个跳、到末尾回到首个，没有异常时按钮自动置灰；EPUB 的 nav / ncx 目录也按同一棵树逐级嵌套。
> ⑤ **重复章节标题**（清洗规则，默认开）——连排的同一标题只留第一行，标题里连写的重复章号只留一处；「算不算标题」与智能分章共用一套判据，删掉的行和试分出来的标题不会各说各话。
> ⑥ **已清洗内容窗口**——逐条列出被删 / 被裁的文字、它在原文里的行号、命中的规则，选中看全文，可复制选中或全部；与「清洗内容汇总.txt」同一套出口。
> ⑦ **开篇判定简化**——首章之前的所有内容都算开篇，不再逐行猜。
> ⑧ **程序图标**——`assets/deshelf.ico` 由 `tools/make_icon.py` 生成，EXE 与窗口都带上。
>
> **问题优化**
>
> ① **asyncio 改造**——扫描 / 清洗 / 分章 / 导出 / 封面渲染 / 插图联网都跑在独立事件循环线程上，阻塞调用丢进线程池，主线程只消费队列；大批量操作时那几秒「未响应」没有了，行为与旧版一致。
> ② **插图联网并发**——校验 / 预取 / 下载按 6 条一批并发（环境变量 `JUANZHI_IMG_CONCURRENCY` 可调），批内并发、批间串行，日志顺序与落盘编号仍是正文顺序；单条失败重试 2 次并退避，另有单请求硬上限与整批时间预算，到点收手时已下好的图照常保留。
> ③ **插图日志逐条化**——每条链接一行：✓ 已保存 / ✓ 图片 / ✗ 跳过（非图片或已失效），带 Content-Type 与原始链接；「清洗内容汇总」里追加「插图：N 张（文件名 ← 原始链接）」。
> ④ **章节序号认得更准**——中文数字两种读法分开：有位权字按数值读（四百八十二 = 482），没有就逐位拼（第四八二章 = 482，旧版只留最后一位读成 2）；「一百十」= 110 这类省掉「一」的写法按 1 补齐。
> ⑤ **卷首卷尾与番外**——序章 / 序言 / 楔子 / 引子 / 尾声不报错、不占号；带序号的番外（「第1366章 番外一」）与正文一起连号，无号番外（「番外一 小剧场」）自成一组，还能挂自己的子章节（「番外」→「第一章 …」）；作者的话 / 感言 / 请假条不再打断连号判断。
> ⑥ **乱码只抹乱码**——旧版整行删，现在只抹掉替换符、私用区字符与不可见控制符，行内其余正文照旧保留，整行都是乱码才删；预览与汇总里只标红被抹掉的那几段。
> ⑦ **广告与导航词表扩充**——补了知轩藏书、原创书库、最新章节、查看详情、本站长期招收等；翻页导航补「前一页 / 后一页 / 回首页 / 回目录」。
> ⑧ **细节**——主窗口首次显示即居中；次要按钮配色统一；测试脚本跑完自动清理生成文件。
>
> **v1.6.0M** · 这一版把「插图 + 排版」补齐：正文配图能保留、校验、下载并打进 EPUB，导出前可挑版面主题、逐本配封面；分章多了章节树校验，导出多了文件名格式与清洗汇总。
>
> **功能新增**
>
> ① **插图三件套**——勾「含网址的行」后多出「保留插图链接」（按 jpg/jpeg/png/webp/gif 后缀留下正文配图）与「插图链接校验」（逐条请求，只认 Content-Type 真是图片的链接；返回网页的、已失效的照样删）。导出页「下载插图链接」再把图存进「输出目录/插图/书名」，按 001、002… 编号，webp/gif/bmp 统一转 jpg；同时导出 EPUB 时打包进书里，正文链接（含 `<img src>` 写法）自动改指书内路径，`alt` 原样留作图注。单本最多试 300 条，日志里有一行「插图下载中 3/57」的进度。
> ② **导出文件名可设**——保持原样 / 作者名 - 书名 / [作者名] 书名 / 《书名》作者：作者名 / 自定义格式（`book`、`author` 占位，必须含 `book`）；EPUB、合并 TXT、分章 TXT 目录同时生效，非法字符与空括号自动清掉。
> ③ **章节树校验**——分章页逐章核对序号：缺章、重复、顺序错误、章号错误、序号提取失败都在「校验」栏标出并标红，书库列表给「校验异常 N 处 · 章节树 N 级」；「导出章节树」把层级（卷/部/章）、解析出的序号链和校验结果写成 txt，分章规则错在哪一眼能看出来。
> ④ **10 套版面主题**——素笺白 / 和纸暖褐 / 靛蓝典籍 / 朱印素纸 / 墨格硬边 / 青瓷柔雾 / 暖橘夜读 / 报刊排印 / 卡片浮层 / 苍青水墨；导出前按真实正文渲染预览（可调视口宽高），也支持导入自定义 CSS。
> ⑤ **封面窗口**——逐本设封面：选本地图片、填链接下载网络封面，或换内置风格（素笺 / 靛蓝 / 朱印 / 墨韵 / 极简）；底栏可一次把「内置封面」统一换风格，自选图不受影响。
> ⑥ **清洗内容汇总**（默认勾选）——在输出目录写「清洗内容汇总.txt」：按书列出每一段被清理的文字、它在**原文**里的行号、命中的规则（自定义规则写规则名或正则）；空行只计数不逐条列，用来回查正文有没有被误删。
> ⑦ **书库可直接改书名 / 作者**——右键修改，确定后立刻更新列表与索引；导出的文件名、EPUB 元数据、内置封面上的书名都跟着走。
> ⑧ **桌面版预览标红**——左栏把被清洗掉的内容标红：整行删的整行红，行内只挖掉一段的只标那一段（与网页版同一套标记）。
>
> **问题优化**
>
> ① **网址清理认得更全**——以前只认 `http://`、`www.` 这段头，长图链的路径和参数被当成正文放过；现在从命中点吃下整条网址：整行只有网址（多长都算）直接删，网址贴在行尾只裁网址，正文一字不动。
> ② **含网址的 HTML 标签整块清掉**——`<img src="…">`、`<a href="…">` 这类站点插图标签不再留在正文里，标签外的文字照样保留，清洗汇总里能看到被挖掉的那几段。
> ③ **插图链接先本地粗筛**——域名首页、目录页、`.html/.php` 这类一眼不是图的链接不再逐个发请求（一本几百条能把导出拖很久）；带查询参数或图片后缀的仍照试，不漏真图。
> ④ **打包更小更稳**——`build.bat` 一条命令出单文件 EXE；剔除 numpy / OpenBLAS / AVIF 与系统 DLL、重新压缩预览图后，EXE 从约 30 MB 降到**约 15 MB**，同时处理了 IDE 注入 sitecustomize、onefile 双进程占用导致的构建失败。
> ⑤ **字数列更好读**——中文按「万/亿」（214.7万）、英文按 K/M（2.1M），一万以下保留千位分隔，不再是一长串数字。
>
> **v1.5.7** · 新增两条**段落修复**规则，专治「一句话没写完就换行」「收尾引号自己占一行」。这类毛病不是阅读器的锅——是盗版站抓取时**按手机屏宽硬断**留下的：一段话被切成十几行，`衣服湿答` / `答的。”`、`”，大宝还觉` / `得午后潮热` 这种断在词中间、字中间的都见过。
>
> ① **标点单独占一行（默认关）**：整行只有一个收尾引号、句号或逗号的，接回上一行末尾。**省略号、破折号独占一行一律不动**——290 本真实样本里这类共 153 行，多数是作者故意用它表示沉默、停顿（有一本 25 行全是「……」）；挡掉这些之后，规则只会落在真正的坏行上。默认关闭，是因为它属于"替你改正文"，请先预览再勾。
>
> ② **合并句中断行（默认关）**：对按屏宽硬断的文件，勾上后**以空行为段落界**把段内的行接回去。为什么不用「行尾没标点就并下一行」——那个更直觉的判据实测会崩：硬断点经常正好落在句号/问号后面，一张反馈截图里 5 处只并对 1 处。改成空行作界后，两张反馈截图 12 行 → 5 段、11 行 → 4 段，**逐字 9/9 全对**（含断在词中间、引号被挤成单独一行）。
>
> 保险：合并后单段超过 3000 字的**跳过不动**——281 个真实盗版 txt 里 63% 压根没有空行分段，硬并会连成一整段（最长一段 7 万字）。跑完报「合并 N 处 / 标点接回上一行 N 处 / N 段过长未合并」，误伤了当场能看出来。两条规则都关着时，也会扫一遍告诉你「另有 N 处标点独占一行、N 段疑似硬断」，不至于什么都没发现。
>
> 顺手修掉一处老漏网：「欢迎访问www.xxx.com，请记住本站地址，更多免费小说等你来看！」这种**网址前后都是推广语**的行，以前判成“正文里夹着网址”留了下来。现在只要网址前面不到 6 个字、后面还带着推广词，整行删除。
>
> **v1.5.6** · 修 iOS 上**「上传不了文件」**——不是上传失败，是**两个入口在 iPhone / iPad 上根本没有反应**。
>
> ①**「选择文件夹」点了没动静**：它用的是 File System Access API，而 **Safari 和 iOS 上所有浏览器都没有这个接口**，点击时抛 `TypeError` 被 `catch` 吞掉，看上去就是个死按钮。现在凡是没这个能力的浏览器（iOS 全系、Firefox、移动端），**收起「选择文件夹」、把「选择 TXT 文件」升成主按钮**，不再留一个点不动的按钮。
>
> ②**「选择 TXT 文件」弹不出选择器**：原先是 JS 现建一个 `<input type="file">` 就 `.click()`，**没有插进文档**；iOS Safari 对游离节点不打开选择器，而且给 `.onchange` 赋值在 iOS 上不触发，必须用 `addEventListener`。两条都改掉了。
>
> 触屏设备上虚线框的文案也从「拖到这里」改成「**点这里选 TXT 文件**」——手机上既没有拖放，也没有目录授权，原来那句话本身就指错了路。
>
> 修完用无头浏览器**在页面脚本执行前删掉 `showDirectoryPicker`** 来模拟 iOS（事后删是无效的，`canDir` 在加载时就算完了），逐项断言 14 项全过——包括「点下去之后 input 确实在文档里、parentNode 是 `BODY`」。旧回归照旧：清洗一致性 36 项、网页核心 56 项、分章边界 10 项，全绿。
>
> **v1.5.5** · 修一个**会整章消失**的分章 bug，**桌面版和网页版都中**（同一份逻辑）。有些 TXT 把标题和正文挤在同一行（`第2章 《华侨文阵》:她身处的是1965年的唐人街。`），旧版有一条「标题行不以句号结尾」的判据（本意是防正文里的「序章内容。」被当成标题），这类行被判成正文、**整章并进前一章**。同一本书里别的章断在逗号处所以没事，看着就像「只有某一章出事」——其实漏哪一章取决于排版在哪儿换行。
>
> 拿读者反馈的那本书（81 万字）实测：旧版分出 **81 章**，章号 `1→3→6→7→9→10→15→19…` 一路跳；新版 **106 章**（开篇 + 第 1~105 章），**缺号 0、重复 0、没有误判出来的假章**，正文覆盖 99.5%（差额是 105 个标题行本身的文字）。
>
> 同一类写法还有两个出口，一并修了：**①整行超过 50 字标题上限**的（`第31章 …:…` 有 52~55 字）；**②行里混着盗版站的字面 `\r\n`**，把长度撑爆的（第 18、57 章，剥掉后 44~45 字）。三处都改在分章判据里，正文一个字不动。
>
> 这个问题是小红书读者 **海盐柠檬** 反馈的 —— 附了书和截图，才定位到这三种写法。谢谢。
>
> **v1.5.4** · 把「自定义章节正则」讲明白——不再是一句话打发：**①分章页多了「常用写法」按钮**，窗口里按「书的写法」列了 8 条现成规则（第X章/第X折/卷一第X回/纯数字/中文序号/Chapter N/【第X话】/宽版兜底），选中一条点「填入」即可；窗口顶部把「什么时候才需要填」「全局与本书专用两个框的区别」「什么样的行算标题」写清楚。**②使用说明**里补了一整节，含三个常见坑（只写 [0-9] 会把正文行切成标题、只写「第[0-9]+章」漏「第一章」、本书规则别填到全局那格）。两端模板逐条比对，跑测试时若不一致会直接报错。
>
> **v1.5.3** · 简繁去重的三处收尾（用户截图指出的「第二行还是繁體版」就在这）：**①** `##########  繁體版  ##########` 这类**版本标记行整行删掉**——正文去重后这份标记已经没有意义，留着就是书里的一行垃圾；**②** 站点把乱码**整段追加**在一行上时，长度会差出一大截被旧的长度比挡掉，现在只要短的那行是长那行的完整前缀/后缀就认成同一句；**③** 镜像块里两份**字面一模一样**的行（如日文小标题）以前繁简打分打平就两边都留，正文里于是多出一行，现在只留一份。
>
> **v1.5.2** · 两处修复：**①简繁去重不再漏删**——繁→简字表补齐了 547 个常用字（旧表漏了「妳→你」「暱→昵」「瞭→了」这类，缺一个映射整行就对不上，整块繁体因此留了下来）；再叠两层判据：一边被插了网址/乱码的，按 bigram 包含率认回同一句；整章简繁两份的，按偏移找出成对整块整块删。用户发来的第五章样本：繁体行 138 → 残留 1。**②窗口底色统一**——卡片里的控件一直是灰底（判断控件类型的代码写错了类名，长期空转），白卡上冒出一个个灰方块；现在全线铺白、描边加深、页签条与进度槽配色跟上。
>
> **v1.5.1** · 两处收尾：**①「关于」升级为「版权与许可」窗口**——MIT 全文、署名要求的逐条说明、第三方组件清单、免责条款都在里面，可一键「复制说明全文」或「复制 MIT 全文」。**②主要按键上色**——次级但常用的按键（全选/反选/试分全部/导入导出规则/浏览）改成浅蓝底，主操作仍是实心蓝、执行写盘仍是实心绿，一眼能分出主次。**③顶栏右侧加了语言开关**——中文界面显示 `EN`、英文界面显示 `中文`，不用再去菜单里找「语言」两个字（菜单项也改成了双语「语言 Language」）。
>
> **v1.5.0** · 桌面版两件事：**①「添加文件…」**——不必先选整个目录，直接挑几个 txt 进书库（网页版早就有的入口，现在补上了）；可选文件不必在书库目录里，导出的相对路径会显示成 `..\` 开头；手滑加错了，右键「从列表移除（不删文件）」。**②界面重做皮肤**——原来的灰底 + 凹陷分组框是 tkinter 默认主题的老观感，现在换成浅底卡片 + 1px 描边 + 分层按钮（主操作实心蓝、执行实心绿），表格行高与表头也重新配过色。功能逻辑一行没动。

> **v1.4.0** · 七个改进：**①规则列表可滚动**（窗口小 / 系统缩放 125% 时最后几条不再被裁掉）；**②EPUB 封面**——自动把同目录下的同名图片打包当封面，没有图片就生成一张米色宣纸底的默认封面（竖排楷体书名 + 作者）；**③四套版面主题**（传统书籍 / 现代阅读 / 紧凑省纸 / 大字易读）；**④清洗规则导入导出**——规则包是 JSON，可分享、可自己加正则，不必改代码；**⑤每本书单独的分章正则**（③页「本书规则」，留空用全局）；**⑥高分屏适配**（125%/150% 缩放下界面不再变小）；**⑦修掉几处问题**：批量试分不再卡界面、书库「章节」列从空变成实际章数、书名作者识别更准（方括号作者、多字段同行、隐藏字符）、开头的「书名：/作者：」不再单独占一章。
>
> **v1.3.4** · 新增清洗规则「**简繁重复行（保留简体）**」——下载的书每章同时有简体和繁体两份时，一键删掉繁体那份：相邻成对、整章重复都能认，标题这类没有字形差异的行也会跟着整块删掉；纯繁体书、简体书里只引用一句繁体，一个字都不动。**默认关闭**，需要时在②勾选，先预览再应用。导出面板另加「另存时加后缀」与「原地覆盖原文件（先备份 `.bak`）」，不再堆一堆 `(1)(2)` 副本。
>
> **v1.3.3** · 修复「网址粘在段落末尾时，整段正文被当成广告删掉」——很多盗版站的 TXT 会把网址直接贴在每段末尾（…“你什么时候偷走的？”WwW.zhudao.com），上一版按整行删除，整本书的正文会被洗光。现在先判断这行是不是广告：**整行只有广告才整行删，广告只是粘在段尾就只裁掉那一截**，正文一个字不动；同时「请到」「百度搜索」这类正常对话里也会出现的词不再被单独判成广告。预览里能看清哪一段被裁、哪一行被删。（感谢小红书用户 **@芭比Q** 反馈这个问题）
>
> **v1.3.2** · 分章不再依赖先清洗：内置规则库支持**全角数字**（第１５章）与「〇」，章号写成全角也能直接分出章节；网页版「试分章节 / 全部一键分章」改为与桌面版一致，先按当前规则清洗再分章（此前未清洗只能分出 1 章，导出时却是另一个结果）
>
> **v1.3.1** · 修复「全角转半角」误改中文标点的问题：规则现在**只转换全角数字与字母**，中文的逗号、冒号、括号、引号等一律保持原样（此前整本书的「，」会被改成「,」；章号是全角数字的书仍然能正常分章）
>
> **v1.3** · 智能分章新增批量操作（Web：全部书籍一键分章并保存；EXE：试分全部选中）与「试分书籍」下拉选单本 · EXE 清洗页新增「应用到所选书籍」批量清洗 · **界面语言窗口内即时切换**（EXE 就地重建，无需重启）· 在线版日志栏默认展开 · 修复「关于」无法打开的占位符 bug
>
> **v1.2** · 新增中英双语界面（跟随系统语言，菜单可切换）· 记忆上次输出目录与模式 · 修复原地覆盖缺输出目录时静默跳过的校验
>
> **v1.1** · 新增启动开屏海报（淡入淡出，点击可跳过）· 主窗口居中

[中文](#中文) | [English](#english)

---

## 中文

### 它解决什么问题

你硬盘上躺着几百本从各处下载的 TXT：编码有的是 GBK 有的是 UTF-8，打开全是乱码；正文里夹着
"请收藏本站""本章未完"这类推广行；章节没有目录，丢进阅读器里是一整坨；同一个文件还下重了好几份。

卷帙就是把这批"野生 TXT"变成能直接读的书的流水线工具。它**不下载书籍、不上传**，
只处理你本机已有的文件；只有你主动勾选插图校验 / 下载插图时才会联网取图。

### 功能

| 步骤 | 做什么 |
|---|---|
| **1 扫描入库** | 递归扫描目录，自动识别编码（GBK / UTF-8 / UTF-8 BOM / UTF-16），统计字数（按万/亿显示），按内容 MD5 标出重复文件；右键可改书名 / 作者 |
| **2 批量清洗** | 15 条规则：网址行（长网址、含网址的 HTML 标签都认）、**保留插图链接**、**插图链接校验**（默认关，逐条请求确认真是图片）、站点宣传行、翻页导航残留、**乱码行**（只抹乱码字符，整行都是乱码才删）、**重复章节标题**、**标点单独占一行**（默认关，省略号/破折号独占一行不动）、**合并句中断行**（默认关）、空行、首尾空白、全角转半角、段落缩进、**简繁重复行**。预览里被清洗的部分标红，另可开「已清洗内容」窗口逐条核对原文行号、命中规则 |
| **3 智能分章** | 内置中文网文章节规则库，也支持全局 / 本书专用自定义正则；**章节树校验**逐章核对缺章、重复、顺序与章号，可把层级与校验结果导出成 txt，一键跳转异常位置；桌面版列表按卷/部/章缩进，双击任意一章看**逐行正文预览**（正则搜索、选中行建章、右键删章） |
| **4 导出分发** | 导出 EPUB（带多级目录，部/卷/章在阅读器侧边栏逐级展开；10 套版面主题、逐本封面，正文插图可下载并打包进书）、合并 TXT、分章 TXT；文件名可选保持原样 / 作者名 - 书名 / [作者名] 书名 / 《书名》作者：作者名 / 自定义；清洗结果可输出到新目录、原地覆盖（先备份 .bak）或不落盘，并可生成「清洗内容汇总.txt」核对误删 |

其它：目录记忆、扫描索引缓存（秒开）、书单导出 CSV、规则包 JSON 导入导出、按内容指纹找出重复文件。

### 界面预览

v1.6.1M 的主程序界面：

| | |
|---|---|
| **① 扫描入库** | **② 批量清洗** |
| <img src="screenshot/1.扫描入库.png" width="480" alt="扫描入库"> | <img src="screenshot/2.批量清洗.png" width="480" alt="批量清洗"> |
| **③ 智能分章** | **④ 正文预览** |
| <img src="screenshot/3.智能分章.png" width="480" alt="智能分章"> | <img src="screenshot/4.正文预览.png" width="480" alt="正文预览"> |
| **⑤ 导出分发** | **⑥ 版面主题** |
| <img src="screenshot/5.导出分发.png" width="480" alt="导出分发"> | <img src="screenshot/6.主题.png" width="480" alt="版面主题"> |
| **⑦ 封面设置** | |
| <img src="screenshot/7.封面.png" width="480" alt="封面设置"> | |

### 为什么要转 EPUB

EPUB 是卷帙的主要输出格式，也是给电纸书/阅读器看书的推荐格式：

| 好处 | 说明 |
|---|---|
| 电纸书即插即用 | 文石 / 掌阅 / Kobo / 微信读书 / Apple Books 等均直接支持，打开就有章节目录、可跳章 |
| 可划线做笔记 | 支持高亮与批注留心得（笔记存在阅读器侧，换设备不丢） |
| 体积小近一半 | EPUB 是 zip 压缩容器，同一本书通常比 TXT 小 40%~55%，省电纸书存储 |
| 排版规范 | 段落缩进、标题层级完整保留，调字号自动重排，永不失真不乱码 |
| 开放标准 | EPUB 3 为 W3C 国际标准，不会过期，任何设备可长期阅读 |

**推荐流程**：卷帙把野生 TXT 清洗分章 → 导出最终版 EPUB → 放进电纸书精读做笔记。

### 和其它工具的区别

| | 卷帙 | Calibre | epubBuilder | 手机阅读 App |
|---|---|---|---|---|
| 批量处理整个目录 | ✅ 一次几百本 | ⚠️ 偏单本管理 | ❌ 一次做一本 | — |
| 中文编码自动识别 | ✅ 不用手填 | ❌ 默认 UTF-8，需手动指定 GBK | ✅ | 部分支持 |
| 广告行批量清洗 | ✅ 规则化 | ❌ | ❌ | 手动替换规则 |
| 不复制原文件 | ✅ 只写索引，原地不动 | ❌ 会复制进自己的书库 | ✅ | — |
| 带目录 EPUB 导出 | ✅ | ✅ | ✅ | — |
| 体积 | ~15 MB 单文件 | 100 MB+ 安装包 | 13 MB | — |

**卷帙不做阅读器。** 手机上看书交给成熟的阅读 App，卷帙只负责让书变得能顺畅导入。

### 安装

到 [Releases](https://github.com/podcatcher962/DeShelf/releases) 页下载 `DeShelf.exe`（软件中文名「卷帙」，Release 资产统一用英文名以兼容各平台下载），双击运行即可，无需安装 Python。

同页也可下载 **Web 版** `DeShelf.html`（或取源码 `web/DeShelf.html`）：双击本地用，或在线直接打开 👉 **https://podcatcher962.github.io/DeShelf/**

**用 macOS / Linux 或手机？** 桌面版 EXE 目前只出 Windows 版，别的系统直接用上面的网页版就是完整工具。
Mac 上用 Chrome / Edge 打开，可以授权整个文件夹、把结果写回原目录；Safari 和 Firefox 不支持文件夹授权，
会自动降到「文件模式」（逐本处理后下载）。手机也能打开，只是不适合几百本的大书库。

### 使用流程

1. 点「浏览…」选中你的小说目录 → 点「扫描」
2. 在「批量清洗」勾选规则 → 点「预览效果」确认
3. 在「智能分章」点「试分章节」看章节数对不对
4. 在「导出分发」选择去向与格式（可顺手定文件名、版面主题、封面）→ 点「开始处理」

### 技术说明

- Python 3 + Tkinter，打包成单文件 EXE（约 15 MB）；清洗 / 分章 / EPUB 只用到标准库
- 封面绘制与主题缩略图用 Pillow，版面预览用 html2image 调本机已装的 Chrome / Edge 渲染（浏览器不随包分发）
- EPUB 由标准库 `zipfile` 手写（EPUB 3：nav 导航文档 + toc.ncx 双份目录，都按部/卷/章逐级嵌套，新老阅读器都能展开）；主题 CSS 与预览图随包内置，也可在 EXE 同级放 `styles` 覆盖
- 编码识别不依赖 chardet：BOM 判断 → UTF-8 严格解码 → 含 NUL 字节判 UTF-16 → 回落 GBK
- 扫描结果缓存在目录下的 `.deshelf_index.json`，校验 mtime 与体积判断缓存是否过期
- 批量处理用 asyncio 编排（`jzasync.py`）：事件循环跑在独立线程，阻塞调用进线程池，主线程只消费队列；插图联网按 `IMG_CONCURRENCY`（默认 6）分批并发，可随时停止
- 仓库自带 `build.bat` + `卷帙.spec`，一条命令出 EXE；打包时剔除 numpy / OpenBLAS / AVIF 与系统 DLL

### 本版实测

每次发版前跑完整回归，下面是 v1.6.1M 的实际结果（数字来自仓库里的测试脚本，不是估算）：

| 测试 | 覆盖什么 | 结果 |
|---|---|---|
| 核心逻辑 | `_test_core.py`：编码 / 清洗（重复标题、乱码片段）/ 分章（含多级章节树拆条）/ 章节树 / 文件名格式 / EPUB 与 TXT 导出 / 去重指纹 | 212 项通过 |
| 端到端 | `_test_flow.py`：扫描 → 清洗 → 分章 → 导出全流程，含失败分支与异常标红 | 86 项通过 |
| 封面 | `_test_cover.py`：5 套内置封面、同名图、网络图转码、EPUB 引用、插图清单 | 118 项通过 |
| 界面 | `_test_ui.py`：字数显示、文字省略、按钮与弹窗状态 | 87 项通过 |
| 双语词典 | `_test_bilingual.py`：中英 290 键 ×2 对齐、占位符与文案长度 | 43 项通过 |
| 异步编排 | `_test_async.py`：事件循环线程、并发闸门、跨线程队列与超时收手 | 26 项通过 |
| 清洗一致性 | `tools/test_clean_parity.py`：逐条规则比对两端输出，含重复标题 / 乱码片段 / 章节校验口径 | 66 项通过 |
| 网页核心 | `tools/test_web_core.mjs`：分章（含多级章节树拆条与番外分组）/ 清洗 / 简繁 / 主题 / 封面 / EPUB 多级目录 / 导出逻辑 | 153 项通过 |
| 浏览器冒烟 | `tools/smoke_web_browser.mjs`：headless 真浏览器点界面，含多级章节缩进、异常跳转、删章与恢复、已清洗内容窗口、EPUB 目录 | 81 项通过 |
| 真实书 | v1.5.5 的反馈样本（81 万字）：桌面版与网页版各跑一遍，核章号是否连续、有无假章 | 旧 81 章 → 新 106 章，缺号 0 |

两条硬性约束，每次都过：

1. **两端逐字一致**——同一份文本（简繁混排、夹站点噪声、全角数字）在 Python 端与网页端的输出必须完全相同，
   差一个字符即判失败。做法是直接调网页里的清洗函数，与 Python 结果做 diff。
2. **不改坏原有行为**——每加一条规则，都拿上一版结果做对照，确认纯简体文本「一字不动」。

简繁去重这一版拿用户反馈的真实样本（5 章 334 行，每章繁简各一份）实测：

- 繁体行 138 → 清洗后残留 1 行（一句被站点插了乱码的标题，两份里都没有干净版本）；
- 简体行 0 误删；
- 22 000 行耗时 1.21 秒（单线程）。

产物：`卷帙.exe` 约 15 MB（PyInstaller onefile），网页版单文件约 0.3 MB，均为本地运行。

### 免责声明

卷帙是一款以本地处理为主的文本整理工具：默认不联网、不上传，也不提供、不存储任何书籍内容，
仅对用户本机已有的文件做清洗、分章与格式转换。只有你主动勾选「插图链接校验」「下载插图链接」
或使用「下载网络封面」时才会联网取图，取回的内容只保存在你自己的电脑上。使用者应确保所处理文件来源合法，
因使用本工具产生的任何版权或法律问题由使用者自行承担。软件按"现状"提供，
作者不对数据丢失或损坏承担责任；使用"原地覆盖"前请先确认备份。

### 许可与署名

本项目以 [MIT License](LICENSE) 发布：可以自由使用、修改、合并、再分发（含商业用途），不用付费，也不用事先告知。

**唯一硬性条件：保留作者署名。** 任何副本或实质性部分都必须保留版权声明与完整的 MIT 许可文本——也就是仓库根目录的 `LICENSE`。你可以改代码、改软件名、闭源分发，但不能删掉 `Copyright (c) 2026 Lanlan Eternal`，也不能改成自己的名字后声称原创。二次分发（含打包进你自己的产品）时，请在「关于」页或随附文档里保留本署名与 MIT 全文。

引用时建议注明：`卷帙 DeShelf © 2026 永远的兰兰 (Lanlan Eternal)，MIT License`。

第三方组件见 [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)：Python 3.15（PSF License）、Tcl/Tk 9.0（BSD-style）、Pillow（MIT-CMU，封面与主题缩略图）、html2image（MIT，调本机浏览器渲染版面预览，浏览器本身不分发）、PyInstaller（构建期打包，GPL-2.0 with bootloader exception），以及简繁比对用的 OpenCC 字表（Apache-2.0）与 zhconv zh2Hans 字表（GPL-2.0-or-later，补 547 对，仅用于比对）。封面所用楷体是 Windows 自带字体，本项目不打包、不分发任何字体文件。

程序内「帮助 → 关于」有同一份说明，可一键复制全文或 MIT 原文。

### 卷帙 Web 版（同一份 HTML · 本地或在线双栖）

除桌面 EXE 外，卷帙还提供**单文件 HTML 版** `DeShelf.html`（约 0.3 MB 单文件，单击即用、零依赖），
支持两种使用方式：

| 方式 | 怎么用 | 适用范围 |
|---|---|---|
| **本地双击** | 双击 `DeShelf.html` 在 Chrome / Edge 打开 | 全部功能（含目录授权模式） |
| **在线版** | 传到任意 https 静态托管（如 GitHub Pages）后用网址打开 | 全部功能（数据仍留在你的浏览器里） |

**两种模式**自动检测浏览器能力：

| 模式 | 需要 | 能做什么 |
|---|---|---|
| 🅰️ **目录模式**（推荐） | Chrome / Edge · HTTPS 或本地文件 | 点「选择文件夹」授权整目录，扫描+缓存+批量保存到原目录（与桌面版 EXE 共享 `.deshelf_index.json`） |
| 🅱️ **文件模式** | 任何现代浏览器 | 把 TXT 文件或文件夹拖进网页，逐文件处理后下载到本机；无法原地写回 |

**在线版为什么安全**：`DeShelf.html` 是一个**纯前端**程序，打开后所有处理都在你浏览器里跑，
**不会上传你的任何文件**；除了你主动勾选的「插图链接校验」/「下载插图链接」、主动填写的网络封面链接，
以及页面上的匿名访问计数，不与任何服务器通讯。把这份 HTML 放到 GitHub Pages 等 https 静态托管只是给你一个访问入口，
服务器只负责把 HTML 文件送给你，之后的所有读写都发生在你的电脑里。换设备就失效（你的书不在服务器上），
这也是它能做成在线版的根本原因——无版权风险。

**在线版地址（GitHub Pages 托管）**：👉 **https://podcatcher962.github.io/DeShelf/** —— 与本地双击是同一份 HTML，打开即用，无需下载安装。

**桌面 vs Web 该选哪个**：

| | 桌面版 EXE | Web 版 HTML |
|---|---|---|
| 大书库（几百本）批量处理 | ✅ 推荐 | 浏览器内存有限 |
| 原地覆盖 + `.bak` 备份 | ✅ | ❌（下载副本） |
| 整目录写回（覆盖式） | ✅ | ❌（仅下载） |
| 跨平台（Windows / macOS / Linux / 手机） | 仅 Windows | ✅ 任何带现代浏览器的设备 |
| 中文 GBK 自动识别 | ✅ | ✅ |
| 联机分享 / 在线使用 | ❌ | ✅ |
| 纯本地处理（插图 / 封面可联网） | ✅ | ✅ |

如果只是想把几本 TXT 整理成能直接塞进电纸书的 EPUB，**Web 版完全够用**，连 Python 都不用装。
需要批量"原地覆盖写回"原始文件时用桌面版 EXE。

**自检通过**：
- 单测：核心 212 / 端到端 86 / 封面 118 / 界面 87 / 双语 43 / 异步 26 项全过（详见上文「本版实测」）
- 真实浏览器冒烟 81/81（Edge headless · 页面初始化 / 双语切换 / 文件入库 / 清洗 / 已清洗内容 / 分章 / 多级章节缩进 / 异常跳转 / 删章与恢复 / 主题 / 封面 / 插图 / 导出）
- 双语词典 290 键 + 290 键完全对齐

---

## English

> Local TXT organizing tool — scan · clean · split · **export EPUB / TXT**
>
> **v1.6.1M** · This release turns chapter splitting from a number into something you can read: per-chapter text preview, regex search, manual chapter creation and removal, jump-to-issue, plus a repeated-title cleaning rule and a cleaned-items window. The desktop app now runs on asyncio, and illustration requests go six at a time instead of one by one.
>
> **New features**
>
> (1) **Chapter text preview.** Double-click a chapter (a book title in the batch list) to open a line-by-line window that renders only the lines around the target chapter and loads more as you scroll; the bottom bar copies the selected line or creates a chapter from it.
> (2) **Regex search inside the preview.** The first click jumps to the first match, the next click moves on and wraps around at the end, with a “match N/M” readout; an invalid pattern is reported instead of failing silently.
> (3) **Manual chapter create / remove.** Pick any line in the preview and create a chapter there; that line is protected so paragraph repair neither merges it away nor pulls the previous line into it, and the split anchor is always found again. Right-click a chapter in the list to drop it from the TOC — its title and text merge into the neighbouring chapter, nothing is lost and the source file is untouched; “restore removed chapters” undoes it, and changing the split rule clears the old removals.
> (4) **Visible chapter tree.** The chapter list indents by part / volume / chapter (a line carrying several levels is split into separate entries first) and marks the level per row; a new “Jump to issue” button steps through the red rows and wraps around, greying out when there is nothing to jump to. The EPUB nav / ncx TOC nests along the same tree.
> (5) **Repeated chapter titles** (cleaning rule, on by default). A run of identical consecutive headings keeps only the first, and a chapter number written twice inside one heading is collapsed to one; “is this a heading” uses the same test as splitting, so the lines cleaning deletes and the headings splitting finds cannot disagree.
> (6) **Cleaned-items window.** Every removed or trimmed piece of text, its line number in the original file and the rule that matched, with the full text on selection and copy for one row or all; it shares the export used by “清洗内容汇总.txt”.
> (7) **Simpler front-matter rule.** Everything before the first chapter counts as front matter — no more guessing line by line.
> (8) **App icon.** `assets/deshelf.ico`, generated by `tools/make_icon.py`, is now used by the EXE and the window.
>
> **Fixes & optimisations**
>
> (1) **asyncio throughout.** Scanning, cleaning, splitting, exporting, cover rendering and illustration traffic run on a dedicated event-loop thread, blocking calls go to a thread pool, and the main thread only drains queues; the multi-second “not responding” pauses during large batches are gone, with behaviour unchanged.
> (2) **Concurrent illustration requests.** Verification, prefetch and download run six links per batch (tunable with `JUANZHI_IMG_CONCURRENCY`), concurrent inside a batch and serial between batches, so log order and file numbering still follow the text; each link is retried twice with backoff, on top of a per-request hard limit and a whole-task time budget — when the budget runs out, images already fetched are kept.
> (3) **One log line per illustration.** ✓ saved / ✓ image / ✗ skipped (not an image or dead), with the Content-Type and the source URL; the cleanup summary now appends “illustrations: N (file ← source link)”.
> (4) **Chapter numbers parse more accurately.** Chinese numerals get two readings: with a place unit they accumulate (四百八十二 = 482), without one they concatenate digit by digit (第四八二章 = 482, previously read as 2); elided “一” forms such as 一百十 = 110 are filled in.
> (5) **Front and back matter, and extras.** 序章 / 序言 / 楔子 / 引子 / 尾声 no longer count as errors or consume a number; numbered extras (「第1366章 番外一」) stay in the main sequence, while unnumbered ones (「番外一 小剧场」) form their own group and can parent their own sub-chapters; author notes, afterwords and leave notices no longer break the numbering check.
> (6) **Mojibake removal strips only the mojibake.** The old rule deleted the whole line; now only replacement characters, private-use characters and invisible control characters are removed, the rest of the line survives, and the line goes only when nothing else is left; the preview and summary tint exactly the removed spans.
> (7) **More ad and nav patterns.** Added 知轩藏书, 原创书库, 最新章节, 查看详情, 本站长期招收 and friends; pagination leftovers now include 前一页 / 后一页 / 回首页 / 回目录.
> (8) **Details.** The main window is centred on first show, secondary button colours are consistent, and the test scripts clean up after themselves.
>
> **v1.6.0M** · Illustrations and layout are now one complete path: pictures found in the text can be kept, verified, downloaded and packed into the EPUB, and before export you can pick a layout theme and set covers book by book; chapter splitting gains a chapter-tree check, and export gains file-name formats plus a cleanup summary.
>
> **New features**
>
> (1) **The illustration trio.** Ticking “Lines with URLs” reveals **Keep illustration links** (picture links by jpg/jpeg/png/webp/gif suffix) and **Verify illustration links** (requests each link and keeps only those whose Content-Type really is an image; HTML pages and dead links are still removed). On the export tab, **Download illustration links** saves them to “output folder/插图/book title” as 001, 002… (webp/gif/bmp converted to jpg); when EPUB is exported as well they are packed into the book and the links in the text — `<img src>` included — are rewritten to the in-EPUB paths, with `alt` kept as a caption. Up to 300 links per book, with a single “downloading illustrations 3/57” progress line in the log.
> (2) **Export file names.** Keep as is / Author - Title / [Author] Title / 《Title》by Author / custom format (`book` and `author` placeholders, `book` required). It applies to the EPUB, the merged TXT and the per-chapter TXT folder; illegal characters and empty brackets are stripped.
> (3) **Chapter-tree check.** Every chapter number is checked: missing chapters, duplicates, out-of-order, wrong numbers and unparseable ones are flagged in the “Check” column with the row tinted; the library shows “N check issues · chapter tree N levels”. **Export chapter tree** writes the levels (part / volume / chapter), the parsed number chains and the check results to a txt, so a bad split rule is visible at a glance.
> (4) **Ten layout themes.** Minimal White, Washi Paper, Indigo Classic, Cinnabar Seal, Ink Grid, Celadon Mist, Amber Lamp, Editorial, Soft Card and Still Ink — previewed with real body text before export (viewport size adjustable), plus custom CSS import.
> (5) **Cover window.** Set covers per book: pick a local image, download one from a URL, or switch the built-in style (Paper / Indigo / Vermilion / Ink / Minimal); the bottom bar can re-style every built-in cover at once without touching user-picked images.
> (6) **Cleanup summary** (on by default) — writes “清洗内容汇总.txt” into the output folder: per book, every removed piece of text, its line number in the **original** file, and the rule that removed it (custom rules show their name or pattern); blank lines are counted only. It exists to check that no real paragraph was deleted.
> (7) **Edit title / author in the library.** Right-click to change either field; the list and the index update immediately, and the export file name, EPUB metadata and generated cover title follow.
> (8) **Desktop preview highlights removals.** The left pane tints whatever the cleaning removed — a whole line when the line goes, just the span when only part of it is cut — the same marking the web build uses.
>
> **Fixes & optimisations**
>
> (1) **URL cleaning sees the whole URL.** It used to count only the `http://` / `www.` head, so the path and query of a long image link were treated as body text; now the whole URL is consumed: a URL-only line (however long) is dropped, a URL glued to a line end is trimmed off, and the text itself is never touched.
> (2) **HTML tags carrying a URL are stripped.** Site image tags such as `<img src="…">` and `<a href="…">` no longer survive in the body; text outside the tags is kept, and the summary shows exactly which spans were removed.
> (3) **Illustration links are filtered locally first.** Domain home pages, directory pages and `.html/.php` links that are obviously not images are no longer requested one by one (hundreds of them could stall an export); links with a query string or an image suffix are still tried, so no real picture is skipped.
> (4) **Smaller, sturdier builds.** `build.bat` produces the single-file EXE in one command; dropping numpy / OpenBLAS / AVIF and system DLLs and recompressing the preview PNGs took the EXE from ~30 MB down to **~15 MB**, and the script now survives an IDE-injected sitecustomize and the onefile parent/child lock.
> (5) **Readable character counts.** Chinese uses 万/亿 (214.7万), English uses K/M (2.1M), and anything below ten thousand keeps a thousands separator instead of a long digit string.
>
> **v1.5.7** · Two new **paragraph-repair** rules for text where a sentence breaks mid-way and a closing quote sits alone on its own line. This is not the reader's fault — it is what happens when a scraper **hard-wraps at phone width**: one paragraph gets cut into a dozen lines, and the breaks land inside words (`衣服湿答` / `答的。”`) and inside clauses (`”，大宝还觉` / `得午后潮热`).
>
> (1) **Punctuation alone on a line (off by default).** A line holding only a closing quote, a full stop or a comma is pulled back onto the previous line. **Ellipsis and dash lines are never touched** — across 290 real books there are 153 such lines and most are deliberate (one book uses 25 lines of `……` alone to mark silence); excluding them leaves the rule working only on genuinely broken lines. It is off by default because it rewrites prose — preview first.
>
> (2) **Join mid-sentence line breaks (off by default).** For files hard-wrapped at screen width: when enabled, lines inside a paragraph are joined back, using **blank lines as paragraph boundaries**. The intuitive test — "join whenever the line does not end with punctuation" — fails in practice: hard breaks land right after a full stop or question mark often enough that one feedback screenshot scored 1 out of 5. Using blank lines instead, the two feedback screenshots went 12 lines → 5 paragraphs and 11 lines → 4 paragraphs, **9/9 character-for-character correct** (including a break inside a word and a quote pushed onto its own line).
>
> Guard: a merged paragraph longer than 3000 characters is **left untouched** — 63% of 281 real pirated TXT files have no blank-line paragraph separation at all, and joining them blindly produces one giant line (the longest observed: 70,000 characters). The run reports "N line breaks joined / N stray marks pulled back / N paragraphs left alone", so any damage is visible immediately. With both rules off, a scan still tells you "N lines hold punctuation only, N paragraphs look hard-wrapped".
>
> Also fixed an old leak: lines like `欢迎访问www.xxx.com，请记住本站地址，更多免费小说等你来看！` — a URL **surrounded by promo text** — used to be kept as "a URL inside a sentence". Now, if there are fewer than 6 characters before the URL and promo words follow it, the whole line is dropped.
>
> **v1.5.6** · Fixes **"can't upload a file" on iOS** — the upload never started; both entry points did nothing at all on iPhone and iPad.
>
> (1) **"Choose Folder" was a dead button.** It relies on the File System Access API, which **Safari — and therefore every browser on iOS — does not implement**. The click threw a `TypeError` that a `catch` swallowed, so nothing visible happened. Browsers without that capability (all of iOS, Firefox, mobile) now **hide "Choose Folder" and promote "Choose TXT files" to the primary button** instead of leaving a control that cannot work.
>
> (2) **"Choose TXT files" opened no picker.** The code built an `<input type="file">` in JavaScript and called `.click()` on it **without inserting it into the document**; iOS Safari refuses to open the picker for a detached node, and assigning `.onchange` does not fire there either — it has to be `addEventListener`. Both are fixed.
>
> On touch devices the drop zone now reads "**Tap here to choose TXT files**" rather than "drop files here" — a phone has neither drag-and-drop nor folder authorization, so the old wording pointed the wrong way.
>
> Verified by deleting `showDirectoryPicker` **before the page scripts run** in a headless browser to simulate iOS (deleting it afterwards is useless — `canDir` is computed at load). 14 assertions pass, including "after the click the input really is in the document and its `parentNode` is `BODY`". Earlier suites still green: 36 cleaning-parity, 56 web-core, 10 splitting-edge.
>
> **v1.5.5** · Fixes a split bug that could **silently swallow a whole chapter** — it hits **both the desktop and the web build** (one shared implementation). Some TXT files run the chapter heading and the first sentence together on one line (`第2章 《华侨文阵》:她身处的是1965年的唐人街。`). An old guard — "a heading line does not end with a full stop", meant to stop body lines like 「序章内容。」 from being read as headings — treated such a line as body text, so the chapter was merged into the previous one. Neighbouring chapters happened to break at a comma, which is why it looked like a single missing chapter; in fact which chapter you lose depends on where the typesetter wrapped.
>
> Measured on the book a reader reported (810k characters): the old build split it into **81 chapters** with the numbering jumping `1→3→6→7→9→10→15→19…`; the new one gives **106** (a front-matter section plus chapters 1–105) with **zero missing numbers, zero duplicates and no phantom chapters**, covering 99.5% of the body text (the remainder is the text of the 105 heading lines themselves).
>
> Two more exits of the same shape were fixed too: **①** lines longer than the 50-character heading cap (`第31章 …:…` runs 52–55 characters); **②** lines carrying the pirate site’s literal `\r\n` escapes, which inflate the length (chapters 18 and 57, 44–45 characters once stripped). All three live in the split logic; not a character of body text is touched.
>
> Reported by **海盐柠檬** on Xiaohongshu, who sent the book and the screenshots that made all three shapes visible. Thank you.
>
> **v1.5.4** · The custom chapter regex is finally explained, not just mentioned: **①** the chapter pane has a “Templates” dialog listing eight ready-made patterns by “Book looks like” (第X章 / 第X折 / 卷一 第X回 / plain numbers / Chinese ordinals / Chapter N / 【第X话】 / a catch-all) — pick one and hit Fill; the dialog also spells out when you need this at all, how the global and per-book boxes differ, and what line qualifies as a title. **②** the user guide gained a full section with the three classic traps (bare [0-9] turning body lines into titles, 第[0-9]+章 missing 第一章, a per-book rule typed into the global box). The two template tables are compared by the test suite, so they cannot drift apart.
>
> **v1.5.3** · Three finishing touches on script-duplicate removal (this is the 「second line is still 繁體版」 from the screenshot): **①** version-marker lines such as `##########  繁體版  ##########` are now dropped entirely — once the duplicate body is gone the label is just a stray line inside the book; **②** when a site appends a chunk of garbage to a line, the length gap used to trip the length-ratio guard — now, if the shorter line is the exact prefix/suffix of the longer one, they count as the same sentence; **③** lines that are byte-identical in both mirrored blocks (e.g. Japanese sub-headings) used to be kept twice when the traditionality score tied — now only one copy survives.
>
> **v1.5.2** · Two fixes: **① script-duplicate removal no longer leaves traditional lines behind** — the T→S character table was missing 547 common characters (no mapping for 妳→你, 暱→昵, 瞭→了 …), and one missing mapping makes a whole line fail to match, so entire traditional blocks survived; it now also matches lines by bigram containment (covers inserted URLs/garbage) and removes whole mirrored blocks by offset. On the user-submitted five-chapter sample: 138 traditional lines → 1 left. **② The window background is finally consistent** — widgets inside cards had kept their grey fill (the widget-type check compared the wrong class names and had silently done nothing for ages), so grey rectangles showed up on white cards; everything is white now, with a deeper hairline and matching tab strip / progress trough.
>
> **v1.5.1** · Two finishing touches: **① “About” became a “Copyright & License” window** — the full MIT text, a point-by-point explanation of the attribution requirement, the third-party list and the disclaimer, with one-click “Copy the full text” / “Copy the MIT text”. **② Primary buttons got colour** — secondary-but-frequent actions (select all/invert/try all/import-export rules/browse) now use a light blue fill, while the primary action stays solid blue and the write action stays solid green. **③ A language switch now sits at the right end of the top bar** — it reads `EN` in the Chinese UI and `中文` in the English one, so nobody has to hunt for the word “Language” in a menu (the menu item is bilingual too).
>
> **v1.5.0** · Two desktop-only changes: **① “Add files…”** — pick a few TXT files straight into the library instead of scanning a whole folder (the web build already had this); files outside the library folder are fine, their relative path just starts with `..\`, and a mis-click can be undone via right-click → “Remove from list (file kept)”. **② New skin** — the old grey panels with sunken group boxes were the stock tkinter look; now it is light cards with 1px borders and layered buttons (accent blue for primary, green for the run action), plus retuned table row height and headers. No behaviour changed.

> **v1.4.0** · Seven improvements: the **rule list scrolls** (the last rules are no longer clipped on small windows or at 125% scaling); **EPUB covers** — a same-named image in the same folder is packed as the cover, otherwise a default rice-paper cover with the vertical title is generated; **four layout themes** (classic print / modern reading / compact / large print); **rule packs** import & export as JSON, so you can add your own regexes without touching code; **per-book chapter regex** (the “this book” field in step ③); **HiDPI awareness**; and fixes — batch splitting no longer freezes the window, the chapter column shows real counts, book title/author detection is more accurate, and a leading “Title:/Author:” header no longer becomes its own chapter.
>
> **v1.3.4** · new cleaning rule **“Duplicate simplified/traditional lines”** — when a book carries both a simplified and a traditional copy of every chapter, drop the traditional one in a single pass. Alternating lines and whole duplicated chapters both work, and lines with no glyph difference (chapter titles) go with their block; traditional-only books, and a lone traditional quotation inside a simplified book, are left completely untouched. **Off by default** — tick it in step ②, preview first, then apply. The export panel also gains “suffix when saving as” and “overwrite originals (with `.bak` backup)” so you stop piling up `(1)(2)` copies.
>
> **v1.3.3** · fixed "a URL glued to the end of a paragraph made the whole paragraph look like an ad" — many pirated TXT dumps append the site URL to every paragraph (…“when did you take it?”WwW.zhudao.com). The previous build removed the whole line, which could wipe out an entire book's text. It now decides first whether the line really is an ad: **a line that is only an ad is removed whole; an ad merely glued to a paragraph tail is trimmed off, leaving the text untouched**. Words that also occur in normal dialogue (「请到」, 「百度搜索」) no longer count as ads on their own, and the preview shows exactly which tail was trimmed and which line was removed. (Thanks to **@芭比Q** for reporting it.)
>
> **v1.3.2** · chapter splitting no longer requires cleaning first: built-in rules now recognise **full-width digits** (第１５章) and 「〇」, so books numbered in full-width digits split correctly out of the box; the online edition's "Try splitting" / "Split all" now match the desktop edition by cleaning with the active rules before splitting (previously an uncleaned book yielded a single chapter while export produced a different result)
>
> **v1.3.1** · fixed "Full-width to half-width" mangling Chinese punctuation: the rule now converts **only full-width digits and letters**, leaving Chinese commas, colons, brackets and quotes untouched (previously every 「，」 in a book became 「,」; books numbered with full-width digits still split into chapters correctly)
>
> **v1.3** · smart chapter splitting now batch-capable (Web: chapter & save all books at once; EXE: try-split all selected) plus a "Book to split" dropdown · EXE Clean tab gains "Apply to selected books" batch cleaning · **in-window instant language switch** (EXE rebuilds in place, no restart) · online edition log panel open by default · fixed "About" dialog failing to open (placeholder bug)
>
> **v1.2** · bilingual UI (follows system language, switchable in the menu) · remembers last output folder & mode · fixed silent export skip when no output folder was set for in-place mode
>
> **v1.1** · new animated launch poster (fade in/out, click to skip) · centered main window

### What it does

You have hundreds of downloaded TXT files: mixed GBK / UTF-8 encodings that show up as mojibake,
promotional lines like "please bookmark this site" sprinkled through the text, no chapter structure,
and the same book downloaded twice.

DeShelf turns that pile of raw TXT into books you can actually read. It **never downloads books
and never uploads anything** — it only touches files already on your machine. The network is used
only when you opt in to verifying / downloading illustration links.

### Features

| Step | What happens |
|---|---|
| **1 Scan** | Recursively scans a folder, auto-detects encoding (GBK / UTF-8 / UTF-8 BOM / UTF-16), counts characters (shown as 万/亿 or K/M), flags duplicates by content MD5; right-click to edit title / author |
| **2 Clean** | 15 rules: URL lines (long URLs and HTML tags carrying a URL included), **keep illustration links**, **verify illustration links** (off by default; requests each link), site promo lines, page-nav leftovers, **corrupted lines** (only the corrupted characters are stripped; the line goes only when nothing else is left), **repeated chapter titles**, **punctuation alone on a line** (off by default; ellipsis/dash-only lines are never touched), **join mid-sentence line breaks** (off by default), blank lines, trailing spaces, full-width to half-width, paragraph indent, **duplicate simplified/traditional lines**. Removed text is tinted in the preview, and a **cleaned-items window** lists every removal with its source line number and the rule that matched |
| **3 Chapters** | Built-in regex library for Chinese web-novel chapter headings, plus global / per-book custom regex; a **chapter-tree check** flags missing chapters, duplicates, out-of-order and wrong numbers, exports the levels plus check results as txt and can jump to each issue; in the desktop build the list indents by part / volume / chapter and double-clicking a chapter opens a **line-by-line text preview** (regex search, create a chapter from a line, remove a chapter) |
| **4 Export** | EPUB with a nested multi-level table of contents (parts / volumes / chapters expand level by level in the reader sidebar), 10 layout themes, per-book covers and illustrations packed into the book; merged TXT; one file per chapter. Five file-name formats, three destinations (new folder / overwrite with `.bak` / export only), and an optional “清洗内容汇总.txt” listing everything the cleaning removed |

Also: remembers the last folder, caches the scan index for instant reload, exports the book list as CSV,
imports / exports rule packs as JSON, and finds duplicates by content fingerprint.

### Screenshots

The desktop app as of v1.6.1M:

| | |
|---|---|
| **① Scan** | **② Clean** |
| <img src="screenshot/1.扫描入库.png" width="480" alt="Scan"> | <img src="screenshot/2.批量清洗.png" width="480" alt="Clean"> |
| **③ Chapters** | **④ Text preview** |
| <img src="screenshot/3.智能分章.png" width="480" alt="Chapters"> | <img src="screenshot/4.正文预览.png" width="480" alt="Text preview"> |
| **⑤ Export** | **⑥ Layout themes** |
| <img src="screenshot/5.导出分发.png" width="480" alt="Export"> | <img src="screenshot/6.主题.png" width="480" alt="Layout themes"> |
| **⑦ Covers** | |
| <img src="screenshot/7.封面.png" width="480" alt="Covers"> | |

### Why EPUB

EPUB is DeShelf's primary output format and the recommended way to read on e-readers / reading apps:

| Benefit | Detail |
|---|---|
| E-reader ready | Works out of the box on Boox, iReader, Kobo, WeRead, Apple Books, etc. — opens with a real table of contents and chapter jumps |
| Highlight & annotate | Full support for highlighting and margin notes (notes live in the reader, so they survive file changes) |
| Roughly half the size | EPUB is a zip container — the same book is typically 40–55% smaller than TXT |
| Clean typography | Paragraph indents and heading levels are preserved; text reflows at any font size — no mojibake, no distortion |
| Open standard | EPUB 3 is a W3C standard that will never go stale |

**Recommended workflow**: clean & split your raw TXT in DeShelf → export the final EPUB → read and annotate on your e-reader.

### How it differs

| | DeShelf | Calibre | epubBuilder | Reading apps |
|---|---|---|---|---|
| Batch process a whole folder | ✅ hundreds at once | ⚠️ single-book oriented | ❌ one book at a time | — |
| Automatic Chinese encoding detection | ✅ no manual input | ❌ defaults to UTF-8 | ✅ | partial |
| Batch ad-line cleaning | ✅ rule-based | ❌ | ❌ | manual rules |
| Leaves originals in place | ✅ index only | ❌ copies into its own library | ✅ | — |
| EPUB with TOC | ✅ | ✅ | ✅ | — |
| Size | ~15 MB single file | 100 MB+ installer | 13 MB | — |

**DeShelf is not a reader.** Hand the finished EPUB to whichever reading app you like.

### Install

Grab `DeShelf.exe` from the [Releases](https://github.com/podcatcher962/DeShelf/releases) page (the app is named 卷帙 in Chinese; release assets use the English name for cross-platform download) and double-click it. No Python required.

The **Web version** `DeShelf.html` is also on the same Release page (source: `web/DeShelf.html`). Double-click it for local use, or open the online copy at 👉 **https://podcatcher962.github.io/DeShelf/**

**On macOS / Linux or a phone?** The desktop EXE is Windows-only for now; everywhere else the Web version above *is* the full tool. On a Mac, open it in Chrome or Edge to authorize a whole folder and write results back in place. Safari and Firefox have no folder-permission API, so they fall back to file mode (one file in, one result downloaded). Phones work as well, though they are not suited to a library of several hundred books.

### Workflow

1. Browse to your novels folder → **Scan**
2. Tick the cleaning rules → **Preview**
3. **Try split** in the Chapters tab to check the chapter count
4. Choose destination and formats (file name, layout theme and covers are set here too) → **Start**

### Technical notes

- Python 3.15 + Tkinter, shipped as a single-file EXE (~15 MB); cleaning / splitting / EPUB use the standard library only
- Covers and theme thumbnails use Pillow; layout previews use html2image to drive the Chrome / Edge already on your machine (no browser is redistributed)
- EPUB is written by hand with the standard-library `zipfile` (EPUB 3: both a nav document and toc.ncx, nested by part/volume/chapter so new and old readers can expand it); the theme CSS files and their previews are bundled, and a `styles` folder next to the EXE overrides them
- Encoding detection without chardet: BOM check → strict UTF-8 decode → NUL byte test for UTF-16 → fall back to GBK
- Scan results cached in `.deshelf_index.json`, invalidated by mtime and size
- Batch jobs are orchestrated with asyncio (`jzasync.py`): the event loop runs on its own thread, blocking calls go to a thread pool and the main thread only drains queues; illustration traffic runs in batches of `IMG_CONCURRENCY` (6 by default), and a job can be stopped at any time
- `build.bat` + `卷帙.spec` build the EXE in one command; numpy / OpenBLAS / AVIF and system DLLs are stripped

### What was actually tested

The full suite runs before every release; these are the real numbers for v1.6.1M, taken from the
scripts in this repo rather than estimated:

| Suite | What it covers | Result |
|---|---|---|
| Core logic | `_test_core.py` — encoding / cleaning (repeated titles, mojibake spans) / splitting (multi-level chapter trees) / chapter tree / file names / EPUB and TXT export / duplicate fingerprint | 212 checks pass |
| End-to-end | `_test_flow.py` — scan → clean → split → export, including failure branches and tinted rows | 86 checks pass |
| Covers | `_test_cover.py` — five built-in styles, same-named images, URL images, EPUB references, illustration list | 118 checks pass |
| UI | `_test_ui.py` — character counts, ellipsis, button and dialog state | 87 checks pass |
| Bilingual | `_test_bilingual.py` — 290 keys × 2 aligned, placeholders and copy lengths | 43 checks pass |
| Async layer | `_test_async.py` — event-loop thread, concurrency gate, cross-thread queue and budget cut-off | 26 checks pass |
| Clean parity | `tools/test_clean_parity.py` — every rule diffed across both ends, plus repeated titles / mojibake spans / chapter-check parity | 66 checks pass |
| Web core | `tools/test_web_core.mjs` — split (multi-level trees and extra sections) / clean / script-dedupe / themes / covers / nested EPUB TOC / export logic | 153 checks pass |
| Browser smoke | `smoke_web_browser.mjs` — a headless browser clicking the real UI, including multi-level indentation, jump-to-issue, chapter removal and restore, cleaned-items window and EPUB TOC | 81 checks pass |
| Real book | the 810k-character sample from v1.5.5, run through both the desktop and the web core — chapter numbering and phantom-chapter check | 81 chapters → 106, no gaps |

Two hard rules that must hold every time:

1. **Python and the web page agree byte for byte.** The same input (mixed scripts, site-injected
   garbage, full-width digits) must produce identical output; one character off counts as a failure.
   The parity test does this by calling the page's own cleaning function and diffing the result.
2. **Nothing that used to work may break.** Every new rule is checked against the previous build to
   confirm plain simplified text comes out untouched.

The script-duplicate fix was measured on a real user sample (five chapters, 334 lines, one simplified
and one traditional copy of each):

- 138 traditional lines → 1 left after cleaning (a heading with site garbage appended, no clean version
  in either copy);
- 0 simplified lines lost;
- 22,000 lines processed in 1.21 s on a single thread.

Artifacts: `卷帙.exe` ~15 MB (PyInstaller onefile), web version ~0.3 MB as a single file,
both running locally.

### Disclaimer

DeShelf is a local-first text-processing utility. By default it does not connect to the network
and never uploads anything, and it neither provides nor stores any book content — it only cleans,
splits and converts files that already exist on the user's machine. Network access happens only when
you opt in to illustration verification / download or fetch a cover from a URL, and whatever is
fetched stays on your own computer. Users are responsible for
ensuring they have the legal right to process their files. Provided "as is"; the author is not
liable for any data loss. Back up before using in-place overwrite.

### License & attribution

Released under the [MIT License](LICENSE): use, copy, modify, merge and redistribute freely, including commercially — no fee, and no need to ask first.

**The one hard requirement is attribution.** Every copy or substantial portion must retain the copyright notice and the full MIT text (the `LICENSE` file at the repository root). You may change the code, rename the app or ship it closed-source, but you may not remove `Copyright (c) 2026 Lanlan Eternal`, and you may not put your own name on it and claim it as original work. When redistributing (including bundling it into your own product), keep this attribution and the MIT text in the About screen or the bundled docs.

Suggested credit: `DeShelf © 2026 Lanlan Eternal, MIT License`.

Third-party components are listed in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md): Python 3.15 (PSF), Tcl/Tk 9.0 (BSD-style), Pillow (MIT-CMU, covers and theme thumbnails), html2image (MIT; drives your own browser for theme previews — no browser is redistributed), PyInstaller (build time only, GPL-2.0 with bootloader exception), plus the OpenCC tables (Apache-2.0) and zhconv's zh2Hans table (GPL-2.0-or-later, 547 pairs, comparison only). The cover uses KaiTi shipped with Windows — no font file is bundled or redistributed.

The in-app “Help → About” screen carries the same text, with one-click copy for the full notice or the MIT wording.

### DeShelf Web (single-file HTML · local or online)

In addition to the desktop EXE, 卷帙 ships a **single-file HTML** called `DeShelf.html`
(a ~0.3 MB single file, double-click to run, zero dependencies) — usable two ways:

| Mode | How | Scope |
|---|---|---|
| **Local double-click** | Open `DeShelf.html` in Chrome / Edge | All features (including directory mode) |
| **Online version** | Host it on any https static site (e.g. GitHub Pages) and open the URL | All features (data still stays in your browser) |

Two internal modes are auto-detected based on browser capability:

| Mode | Needs | What it can do |
|---|---|---|
| 🅰️ **Directory mode** (recommended) | Chrome / Edge · HTTPS or local file | Click "Choose Folder" to authorize a whole directory: scan, write an index cache, batch-save results into the same directory (shares `.deshelf_index.json` with the desktop EXE) |
| 🅱️ **File mode** | Any modern browser | Drop TXT files or a folder into the page; each book is processed and downloaded to your machine. No in-place writes |

**Why the online version is safe**: `DeShelf.html` is **purely client-side**. After opening,
all processing runs inside your browser — **your files are never uploaded**. Apart from the
illustration check / download you opt into, a cover URL you paste in, and the anonymous visit
counter, the page talks to no server.
Putting it on GitHub Pages or any https static host only gives you a URL to load it. From that point on,
all reads and writes happen on your own computer. Switch devices and the access vanishes (your books
aren't on any server) — that is exactly why this design can be safely hosted online with no copyright risk.

**Online edition (hosted on GitHub Pages)**: 👉 **https://podcatcher962.github.io/DeShelf/** — the exact same HTML as the local file; open and use, no install needed.

**Desktop vs Web — which to pick**:

| | Desktop EXE | Web HTML |
|---|---|---|
| Big batch (hundreds of files) | ✅ Recommended | Limited by browser memory |
| In-place overwrite + `.bak` backup | ✅ | ❌ (downloads only) |
| Whole-directory in-place rewrite | ✅ | ❌ (downloads only) |
| Cross-platform (Win/macOS/Linux/phone) | Windows only | ✅ Any device with a modern browser |
| Auto GBK detection | ✅ | ✅ |
| Share / online use | ❌ | ✅ |
| Local processing by default (images may go online) | ✅ | ✅ |

For most "I have a few TXT files and want a readable EPUB for my e-reader" jobs, **Web is enough** —
no Python, no install. Reach for the desktop EXE only when you need to batch-overwrite original files in place.

**Self-tests passing**:
- Unit tests: 212 core / 86 end-to-end / 118 covers / 87 UI / 43 bilingual / 26 async — all green (details under “What was actually tested”)
- 81/81 real-browser smoke (Edge headless: init / language / file import / clean / cleaned items / chapters / multi-level indentation / jump-to-issue / chapter removal and restore / themes / covers / illustrations / export)
- 290 keys × 2 in the bilingual dictionary, fully aligned

---

© 永远的兰兰 · Lanlan Eternal
