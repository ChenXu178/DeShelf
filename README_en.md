# 卷帙 DeShelf

**[English](README_en.md)** · [简体中文](README.md) · [Changelog](CHANGELOG.md)

> Local TXT organizer — scan · clean · split · **export EPUB / TXT**
>
> Current version **v1.6.3M**. See [CHANGELOG.md](CHANGELOG.md) for every release.
>
> Since **v1.6.2M**, **the web build is no longer maintained**; the rest of this README covers the desktop build only.

## What it is

DeShelf turns a pile of raw TXT files into books you can actually read: it detects the encoding, strips site ads and mojibake, splits chapters, and exports an EPUB with a nested table of contents. It **never downloads books, never uploads your text and is not a reader** — it only works on files already on your machine. The network is used only when you choose “Check for updates”, tick “Verify illustration links” / “Download illustration links”, or paste a cover URL.

It fits these cases:

- Hundreds of TXT files with mixed encodings (GBK / UTF-8 / UTF-16) that open as mojibake
- Promo lines (“please bookmark this site”, “to be continued”), URLs, page-nav leftovers and repeated headings in the text
- No chapter structure, or headings written in a dozen different ways
- The same book downloaded more than once
- Batch-styling books, setting covers one by one, then exporting EPUBs for an e-reader

## Features

| Step | What happens |
|---|---|
| **1 Scan** | Recursively scans `.txt` / `.text`, auto-detects encoding (UTF-8 / UTF-8 BOM / UTF-16 / GBK), counts characters (万/亿 or K/M), flags duplicates by content MD5; guesses title and author, and a right-click menu edits them, opens the file location or removes the book from the list (file kept). “Add files…” imports a few books without scanning a folder |
| **2 Clean** | 15 rules. On by default: URL lines, site promos, pagination leftovers, corrupted lines, repeated chapter titles, collapse blank runs, trim line ends, full-width to half-width. Off by default: keep illustration links, verify illustration links, punctuation alone on a line, join mid-sentence breaks, delete all blank lines, paragraph indent, duplicate simplified/traditional lines. Removed lines, trimmed spans and mojibake characters are tinted in the preview; the **cleaned-items window** lists each removal with its source line and matched rule, double-click jumps to the original line and right-click excludes a false positive; custom rules and JSON rule packs are supported |
| **3 Chapters** | Built-in Chinese serial-novel patterns, eight ready-made templates or your own regex (global / per book); multi-level headings (part / volume / chapter) become separate entries; the **chapter-tree check** flags missing chapters, duplicates, out-of-order and wrong numbers, with jump-to-issue and an exportable tree report; the list indents by level and chapters can be removed from the TOC and restored. Double-click any chapter for a **line-by-line text preview** with regex search and “create chapter” from a selected line |
| **4 Export** | EPUB 3 (both nav and NCX TOCs, nested by part / volume / chapter; twenty layout themes or custom CSS with viewport size and PPI; ten built-in covers; illustrations downloaded and packed in, with chapter numbers and title text laid out separately), merged TXT, one file per chapter. Five file-name formats; three destinations (new folder / overwrite with `.bak` backup / export only); an optional “清洗内容汇总.txt” lists everything removed |

Also: remembers the last folder and mode, caches the scan index for instant reload, exports the book list as CSV, imports / exports rule packs as JSON, finds duplicates by content fingerprint, ships a bilingual UI, offers Auto / Light / Dark display themes, and checks for updates from the Help menu.

## Highlights

- **Chapters you can see and edit**: double-click any chapter for a line-by-line view with regex search, and create a chapter from a selected line. A chapter that was split by mistake can be removed from the TOC — its text merges into the neighbour and can be restored at any time.
- **Multi-level TOC with per-chapter checks**: parts / volumes / chapters become separate entries indented by level; missing chapters, duplicates, ordering and wrong numbers are flagged one by one, with jump-to-issue and an exportable tree report.
- **Cleaning you can verify**: 15 rules cover ads, URLs, page navigation, mojibake and duplicated simplified/traditional text. The preview tints whole-line removals, trimmed spans and corrupted characters separately; cleaned items jump back to the source text, and a right-click can exclude a false positive.
- **Chinese serial-novel headings understood**: built-in patterns for 第X章 / 卷X / Chapter N / 序章 / 楔子 / 番外, plus digit-by-digit numerals (`第四八二章`), elided “一” (`一百十`) and unnumbered extras grouped under their own parent.
- **Illustrations kept with the book**: keep, verify and download inline pictures, numbered `001`, `002`… and converted to JPG; they are packed into the EPUB and `alt` becomes the caption.
- **Large jobs keep the window responsive**: scanning, cleaning, splitting, exporting and illustration traffic are orchestrated in the background, with progress and logs visible live.
- **Display themes that follow you**: “View → Theme” offers Auto / Light / Dark. Auto follows the Windows app mode; title bars, menus, input fields, logs, the text preview and dialogs all follow.
- **Updates without hunting**: “Help → Check for updates” reads GitHub Releases; after confirmation it can download, verify, replace and restart the app. If the network fails, the release page still opens for a manual download.

## Quick start

### Desktop (Windows)

Download `DeShelf.exe` from [Releases](https://github.com/ChenXu178/DeShelf/releases) and double-click it — no Python required.

1. Browse to your novels folder → **Scan**
2. Tick rules in **Clean** → **Preview** to see what will be removed or trimmed
3. **Try split** in **Chapters** to check the count and the check column
4. Choose destination, formats, file names, layout theme and covers in **Export** → **Start**
5. (Optional) Use **Help → Check for updates**; after confirmation the app downloads the release, replaces itself and restarts

### Screenshots

The current desktop app:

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

## Configuration

### Config file and cache

- **User config**: `~/.deshelf_config.json` (on Windows `C:\Users\<you>\.deshelf_config.json`). It stores the last folder, output folder and destination, UI language, display theme (`ui_theme`: auto / light / dark), ticked rules, custom rules, whether to write the cleanup summary, theme, cover style and file-name template. Editing it by hand is rarely needed.
- **Library index**: `.deshelf_index.json` inside the library folder, holding title, author, encoding, character count, MD5 and relative path for each book, plus the global / per-book chapter regex, manual chapters and removed-chapter records. It is invalidated by modification time + file size.

### Display theme and updates

- **Display theme**: “View → Theme” selects Auto / Light / Dark. Auto reads the Windows app mode (`AppsUseLightTheme`) and falls back to light when unavailable; switching rebuilds the UI in place and is refused while a job is busy. A system colour change is checked once per second.
- **Check for updates**: “Help → Check for updates” reads the latest tag, notes and `.exe` asset from GitHub Releases. On API failure or rate limiting it falls back to `releases.atom`, shows only the version and notes, and opens the release page for manual download. On the API path, after confirmation the package is saved to a temp folder (its digest is verified when supplied), then a PowerShell script waits for the old processes, replaces the EXE and restarts it; failures are reported on the next start. Source mode has no EXE to replace and only opens the release page.

### Rules and rule packs

- A rule pack is JSON (`format: "deshelf-rules"`, `version: 1`) containing built-in switches and custom rules, so packs can be shared or versioned.
- Custom rules are one per line: `action||regex||note`. `drop` removes the whole line, `cut` removes only the matched span; add `i` for case-insensitive (`drop i`); a leading `#` disables the rule.

### Export options

- **File names**: keep as is / Author - Title / [Author] Title / 《Title》by Author / custom. The custom template uses `book` and `author`, must contain `book`, and illegal characters or empty brackets are cleaned up automatically. It applies to the EPUB, merged TXT and the per-chapter TXT folder.
- **Layout themes**: twenty built-in themes (Minimal White / Washi Paper / Indigo Classic / Cinnabar Seal / Ink Grid / Celadon Mist / Amber Lamp / Editorial / Soft Card / Still Ink / Midnight Voyage / Typescript / Rose Vellum / Marginalia / Sea Chart / Lemon Press / Bamboo Slip / Terminal / Riso Print / Gilded Classics), previewed with real body text (viewport size and PPI adjustable), plus custom CSS import. A `styles/` folder next to the EXE overrides the built-ins. Chapter numbers and title text are rendered separately, with decorated themes putting the number on its own line. Themes affect EPUB only.
- **Covers**: ten built-in styles (Paper / Indigo / Vermilion / Ink / Minimal / Rose / Sea Chart / Lemon Press / Bamboo Slip / Terminal). A same-named image wins first (`<stem>.jpg`, `<stem>.cover.jpg`, `<title>.jpg`, …); you can also pick a local image or download one from a URL per book. Built-in covers are 600×800.
- **In-place overwrite**: the first overwrite renames the original to `.bak`; if a `.bak` already exists it is kept and not replaced. For important libraries, export to a new folder first.

### Illustrations

- Up to 300 links are tried per book; each verification times out after 6 s and each download after 20 s. An image may be at most 16 MB, failures are retried twice with backoff, and each batch has a 30–900 s budget — images already fetched are kept when it runs out.
- Concurrency is 6 by default and can be changed with the `JUANZHI_IMG_CONCURRENCY` environment variable (1–32).
- Images are saved under “output folder/插图/book title” as `001`, `002`…; webp / gif / bmp are converted to JPG and, when an EPUB is exported, packed into the book, with links rewritten to in-book paths and `alt` kept as the caption.

### Runtime and dependencies

- **Desktop**: a single Windows EXE; no Python needed at runtime. Running from source needs Python ≥ 3.9 (developed and packaged with 3.13.17, Tk 8.6). Dependencies in `requirements.txt`: Pillow (covers and theme thumbnails), html2image (drives the local Chrome / Edge / Chromium to render layout previews; no browser is redistributed), PyInstaller (build only).
- **Build**: `build.bat` produces `dist/卷帙.exe` (~14 MB) in one command.

## Known limitations

- **TXT only**: input is limited to `.txt` / `.text`. EPUB / PDF / MOBI and DRM are not supported, and the app never downloads books.
- **Encoding detection is heuristic**: BOM → UTF-16 → strict UTF-8 → GBK. Old files in Big5, Shift-JIS or similar may be read as GBK and come out as mojibake; convert them to UTF-8 first.
- **Chapter detection has limits**: a regular heading must start the line, be at most 50 characters, and not end with “。”. A heading sharing its line with body text is split at the colon (the line may be up to 90 characters, the heading part up to 30). Unusual styles need a custom regex (also capped at 50 characters, and it replaces the built-in library entirely); if a regex still cannot find a heading, create the chapter manually in the text preview.
- **Illustration downloads depend on the site**: hotlink protection, certificates and timeouts can all make them fail.
- **Themes and covers affect EPUB only**: merged TXT and per-chapter TXT carry no styling; the final look depends on the reader's CSS support.
- **Theme previews need a local browser**: without Chrome / Edge / Chromium the large preview fails, but choosing a theme and exporting still work.
- **Updates depend on GitHub**: API rate limits or an offline machine fall back to Atom, where you can only read the notes and download manually. Automatic replacement works only for the Windows EXE, needs a writable install folder and PowerShell, and source mode only opens the release page.
- **Windows EXE only**: there are no native builds for macOS, Linux or phones, and no auto-update for those platforms.
- **Cleaning can over-delete**: preview first, keep the cleanup summary for spot checks, and confirm `.bak` before overwriting originals.

## Tested for this release

Full regression before release (numbers come from the scripts in this repo):

- Python: 212 core / 86 end-to-end / 118 covers / 87 UI / 43 bilingual / 26 async — all pass

## Disclaimer

DeShelf only cleans, splits and converts files already on your machine; it neither provides nor stores any book content. It does not connect to the network by default — network access happens only when you choose “Check for updates”, opt in to illustration verification / download or paste a cover URL, and whatever is fetched stays on your computer. Users must make sure they have the right to process their files; any copyright or legal issue arising from use of the tool is the user's responsibility. The software is provided “as is”; the author is not liable for data loss or damage. Back up before using in-place overwrite.

## License & attribution

This is a **modified and redistributed fork**. The current maintainer / distributor is ChenXu178, and the project homepage is [github.com/ChenXu178/DeShelf](https://github.com/ChenXu178/DeShelf). The original project was created by Lanlan Eternal at [github.com/podcatcher962/DeShelf](https://github.com/podcatcher962/DeShelf), and its copyright remains with the original author. The original author is not responsible for the modifications or behaviour of this fork; issues with this fork are handled by the current maintainer / distributor.

Released under the [MIT License](LICENSE): use, copy, modify, merge and redistribute freely, including commercially — no fee and no need to ask the original author or the current maintainer first.

**The one hard requirement is attribution.** Every copy or substantial portion must retain the copyright notice and the full MIT text (`LICENSE` at the repository root). You may change the code, rename the app or ship it closed-source, but you may not remove `Copyright (c) 2026 Lanlan Eternal`, and you may not put your own name on it and claim it as original work. When redistributing, keep the attribution and licence text in the About screen or the bundled docs.

Suggested credit: `This fork is modified and distributed by ChenXu178 (github.com/ChenXu178/DeShelf); original project DeShelf © 2026 Lanlan Eternal, MIT License (github.com/podcatcher962/DeShelf)`.

Third-party components, fonts and script tables are listed in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md). The in-app “Help → About” screen carries the same text, with one-click copy for the full notice or the MIT wording.

---

**Other languages:** [简体中文](README.md)　**Changelog:** [CHANGELOG.md](CHANGELOG.md)

© Current maintainer / distributor ChenXu178 · Original author Lanlan Eternal
