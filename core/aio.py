# -*- coding: utf-8 -*-
"""core.aio

职责
    asyncio 编排层：把阻塞实现丢线程池、按批并发、进度回调仍在事件循环线程触发。
不负责
    不含任何业务判据；同步实现在各自模块里，本模块只做调度与封装。
依赖
    依赖 core 内几乎全部业务模块与 tasks 的预算工具；被 jzui 层调用。
公开符号
    run_io、load_text_async、scan_file_async、file_md5_async、text_files_under_async、clean_text_async、split_chapters_async、split_chapters_located_async、write_text_async、write_text_crlf_async、load_index_async、save_index_async、load_config_async、save_config_async、load_rules_pack_async、save_rules_pack_async、save_txt_async、write_epub_async、write_clean_summary_async、make_cover_async、cover_for_book_async、prepare_cover_image_async、download_cover_image_async、prefetch_images_async、verify_image_links_async、download_images_async、save_images_async、check_latest_async、download_update_async、prepare_replacement_async、launch_updater_async
维护提示
    批内并发、批间串行的目的只有一个：日志与落盘编号仍按正文顺序，所以结果必须与同步版逐字一致（见 _test_async.py 的顺序比对）。
"""

import asyncio
import os
from .base import _chunks, _write_bytes, _write_text_crlf, _write_text_file
from .chapters.split import split_chapters, split_chapters_located
from .cleaning.pipeline import clean_text
from .cover import (
    COVER_SIZE, DEFAULT_COVER_STYLE, cover_for_book, download_cover_image,
    make_cover,
)
from .export.epub import write_epub
from .export.summary import write_clean_summary
from .export.txt import save_txt
from .images.codec import _to_jpeg, prepare_cover_image
from .images.download import (
    IMG_PREFETCH_BYTES, _download_image, _fetch_image,
    _img_progress, _img_report, save_images,
)
from .images.links import IMG_MIMES, _img_worth_trying, image_key, image_links_in_text
from .images.net import IMG_DL_TIMEOUT, IMG_TIMEOUT, _img_fetch
from .scan import scan_file
from .store import (
    load_config, load_index, load_rules_pack, save_config,
    save_index, save_rules_pack,
)
from .tasks import IMG_CONCURRENCY, _Gate, _past, _task_deadline, _task_state
from .textio import file_md5, load_text, text_files_under
from .theme import DEFAULT_THEME
from .update import (
    check_latest, download_update, launch_updater, prepare_replacement,
)


async def run_io(fn, *args, **kwargs):
    """把任意阻塞函数丢进默认线程池执行，返回它的结果。"""
    return await asyncio.to_thread(fn, *args, **kwargs)


async def load_text_async(path):
    """load_text 的协程版：整本读盘 + 解码不占事件循环线程。"""
    return await run_io(load_text, path)


async def scan_file_async(path, with_text=False):
    """scan_file 的协程版：md5 + 编码识别 + 字数统计一起丢进线程池。"""
    return await run_io(scan_file, path, with_text)


async def file_md5_async(path):
    """file_md5 的协程版：整本读盘算 md5 丢线程池，大文件不卡界面。"""
    return await run_io(file_md5, path)


async def text_files_under_async(root):
    """text_files_under 的协程版：目录很大时 os.walk 也不该卡住界面。"""
    return await run_io(text_files_under, root)


async def clean_text_async(text, enabled, stats=None, custom=None, img_cache=None,
                           **kwargs):
    """clean_text 的协程版：整段 CPU 计算丢进线程池，循环还能处理别的任务。

    开了「插图链接校验」却没传 img_cache 时，先把这批链接**并发**校验好再洗：
    否则 clean_text 会在工作线程里一条一条排队请求（老的串行行为），
    几十条链接就是几十次串行等待 —— 「试分章节」「已清洗内容」这些不经过
    导出流程的入口正是走这条路。

    参数与返回值同同步版 clean_text（返回 (清洗后文本, 删除行数)），
    额外支持 want_src / protect_lines / skip_lines 等透传参数。
    """
    if img_cache is None and enabled and "imgcheck" in enabled:
        img_cache = await verify_image_links_async(text)
    return await run_io(clean_text, text, enabled, stats, custom,
                        img_cache=img_cache, **kwargs)


async def split_chapters_async(*args, **kwargs):
    """split_chapters 的协程版：正则在后台算，返回 [(标题, 正文)]。

    参数原样透传（text, custom, manual），与同步版逐字节同结果。
    """
    return await run_io(split_chapters, *args, **kwargs)


async def split_chapters_located_async(*args, **kwargs):
    """split_chapters_located 的协程版：返回带原文行号的 [(标题, 正文, 行号)]。"""
    return await run_io(split_chapters_located, *args, **kwargs)


async def write_text_async(path, text):
    """整篇正文落盘（UTF-8 / LF）。"""
    return await run_io(_write_text_file, path, text)


async def write_text_crlf_async(path, text):
    """章节树这类给人看的报告落盘（UTF-8 / CRLF，与改造前一致）。"""
    return await run_io(_write_text_crlf, path, text)


async def load_index_async(root):
    """load_index 的协程版：读书库索引，缺失或损坏返回 {}（不抛异常）。"""
    return await run_io(load_index, root)


async def save_index_async(root, data):
    """save_index 的协程版：写索引，返回 True/False 表示是否写成功。"""
    return await run_io(save_index, root, data)


async def load_config_async():
    """load_config 的协程版：读用户配置，缺失或损坏返回 {}。"""
    return await run_io(load_config)


async def save_config_async(cfg):
    """save_config 的协程版：写用户配置，写不进去静默忽略。"""
    return await run_io(save_config, cfg)


async def load_rules_pack_async(path):
    """load_rules_pack 的协程版：读规则包，格式不对抛 ValueError。"""
    return await run_io(load_rules_pack, path)


async def save_rules_pack_async(path, enabled, custom, name=""):
    """save_rules_pack 的协程版：写规则包，返回写入路径。"""
    return await run_io(save_rules_pack, path, enabled, custom, name)


async def save_txt_async(chapters, path, merge=True):
    """save_txt 的协程版：写合并本或分章目录，返回落盘路径。"""
    return await run_io(save_txt, chapters, path, merge)


async def write_epub_async(path, title, author, chapters, cover=None,
                           theme=DEFAULT_THEME, images=None, lang="zh"):
    """write_epub 的协程版：写整本 EPUB（打包时内存与磁盘都在线程池里）。

    cover 为 cover_for_book / make_cover 的返回值，None 表示不带封面；
    images 为 {链接键: 本地图片路径}，None 表示正文里不放插图。
    """
    return await run_io(write_epub, path, title, author, chapters,
                        cover, theme, images, lang)


async def write_clean_summary_async(path, books, rules=None, lang="zh", custom=None):
    """write_clean_summary 的协程版：写「清洗内容汇总.txt」，返回写入路径。"""
    return await run_io(write_clean_summary, path, books, rules, lang, custom)


async def make_cover_async(title, author="", size=COVER_SIZE,
                           style=DEFAULT_COVER_STYLE):
    """make_cover 的协程版：画一张内置封面，返回与同步版同结构的元组。"""
    return await run_io(make_cover, title, author, size, style)


async def cover_for_book_async(txt_path, title, author="", mode="auto",
                               outdir="", style=DEFAULT_COVER_STYLE):
    """cover_for_book 的协程版：按 auto/local/builtin 模式取封面，找不到返回 None。"""
    return await run_io(cover_for_book, txt_path, title, author, mode, outdir, style)


async def prepare_cover_image_async(path, max_side=1600, quality=88):
    """prepare_cover_image 的协程版：把封面图统一转 JPEG，PIL 缺失时返回 None。"""
    return await run_io(prepare_cover_image, path, max_side, quality)


async def download_cover_image_async(url, dest_path, timeout=IMG_DL_TIMEOUT):
    """download_cover_image 的协程版：下载网络封面到 dest_path，失败返回 None。"""
    return await run_io(download_cover_image, url, dest_path, timeout)


async def _img_fetch_async(url, timeout=IMG_TIMEOUT, want_body=False, limit=0):
    """_img_fetch 的协程版：urlopen 是阻塞调用，交给线程池。"""
    return await run_io(_img_fetch, url, timeout, want_body, limit)


async def _img_content_type_async(url, timeout=IMG_TIMEOUT):
    return (await _img_fetch_async(url, timeout))[0]


async def _is_image_url_async(url, timeout=IMG_TIMEOUT):
    return await _img_content_type_async(url, timeout) in IMG_MIMES


async def _fetch_image_async(url, timeout=IMG_DL_TIMEOUT):
    """请求并判定是不是插图，返回 (Content-Type, 字节, 后缀)，语义同 _fetch_image。"""
    return await run_io(_fetch_image, url, timeout)


async def _download_image_async(url, timeout=IMG_DL_TIMEOUT):
    return await run_io(_download_image, url, timeout)


async def prefetch_images_async(text, timeout=IMG_DL_TIMEOUT, stats=None,
                               progress=None, report=None,
                               concurrency=IMG_CONCURRENCY,
                               state=None, deadline=None):
    """prefetch_images 的协程版：一批链接同时请求，其余行为（顺序、内存上限、
    进度与逐条日志、stats 字段）与同步版完全一致。

    调度：把候选链接切成 concurrency 条一批，批内 asyncio.gather 并发、
    批与批之间串行；结果按「批内顺序」回填，所以日志顺序与落盘编号不随
    网络快慢而变。整体到点（deadline）后不再发新请求，
    已拿到的结果照常返回，state["timeout"] 置真。
    """
    urls = [u for u in image_links_in_text(text) if _img_worth_trying(u)]
    total = len(urls)
    st = _task_state(state, total)
    deadline = _task_deadline(total, timeout, concurrency, deadline)
    out = {}
    held = 0
    gate = _Gate(concurrency)
    done = 0
    _img_report(report, 0, total, "", True, "", "")      # 开跑通知：只带总数

    async def one(url):
        if _past(deadline):              # 排到队尾时预算已经用完：这一条不再发
            return None
        async with gate:                                  # 限流：同时在飞的请求数有上限
            return url, await _fetch_image_async(url, timeout)

    for chunk in _chunks(urls, concurrency):
        if held >= IMG_PREFETCH_BYTES:
            # 图太多的书不硬撑内存：剩下的照旧由清洗校验、由下载另取一次
            break
        if _past(deadline):
            if st is not None:
                st["timeout"] = True
            break
        for item in await asyncio.gather(*(one(u) for u in chunk)):
            if item is None:             # 到点被跳过的那几条
                if st is not None:
                    st["timeout"] = True
                continue
            url, hit = item
            held += len(hit[1])
            out[image_key(url)] = hit
            done += 1
            _img_report(report, done, total, url, bool(hit[1]), hit[0], "")
            _img_progress(progress, done, total)
    if st is not None:
        st["done"] = len(out)
    if stats is not None:
        stats["links"] = len(out)
        stats["images"] = sum(1 for v in out.values() if v[1])
        stats["bytes"] = held
    return out


async def verify_image_links_async(text, cache=None, timeout=IMG_TIMEOUT,
                                   progress=None, stop=None,
                                   concurrency=IMG_CONCURRENCY,
                                   state=None, deadline=None):
    """verify_image_links 的协程版：一批链接并发校验，进度回调仍在事件循环里
    按正文顺序逐个触发；stop() 在每批之前问一次，按「停止」不会再多发请求。

    调度同 prefetch_images_async（批内 gather 并发、批间串行）；
    整体预算按待校验条数折算，到点后不再发新请求，state["timeout"] 置真。
    """
    urls = [u for u in image_links_in_text(text) if _img_worth_trying(u)]
    out = {} if cache is None else cache
    pending = []
    seen = set()
    for url in urls:
        key = image_key(url)
        if key in out or key in seen:      # 同一条链接只校验一次（同同步版）
            continue
        seen.add(key)
        pending.append((key, url))
    total = len(pending)
    st = _task_state(state, total)      # 只算真要去请求的：命中缓存的不占时间
    deadline = _task_deadline(total, timeout, concurrency, deadline)
    done = 0
    gate = _Gate(concurrency)

    async def one(key, url):
        if _past(deadline):
            return None
        async with gate:
            return key, url, await _img_content_type_async(url, timeout)

    for chunk in _chunks(pending, concurrency):
        if stop is not None and stop():
            break
        if _past(deadline):
            if st is not None:
                st["timeout"] = True
            break
        for item in await asyncio.gather(*(one(k, u) for k, u in chunk)):
            if item is None:                 # 到点被跳过的那几条
                if st is not None:
                    st["timeout"] = True
                continue
            key, url, ctype = item
            ok = ctype in IMG_MIMES
            out[key] = ok
            done += 1
            if progress is not None:
                try:
                    progress(done, total, url, ok, ctype)
                except Exception:          # 回调是界面代码，出错不该毁掉校验
                    pass
    if st is not None:
        st["done"] = done
    return out


async def download_images_async(text, dest_dir, timeout=IMG_DL_TIMEOUT, stats=None,
                                progress=None, report=None,
                                concurrency=IMG_CONCURRENCY,
                                state=None, deadline=None):
    """download_images 的协程版。

    先并发下载、再按正文顺序落盘：001.jpg、002.png … 的编号和串行版逐张一致，
    网络那一段的等待时间则按并发数缩短。转码（webp/gif/bmp → jpg）与写盘同样
    走线程池，不会把事件循环卡在 PIL 或磁盘上。

    调度同 prefetch_images_async；整体到点后不再发新请求，已下好的图照常返回，
    state["timeout"] 置真（部分成功好过整批作废）。
    """
    urls = [u for u in image_links_in_text(text) if _img_worth_trying(u)]
    if stats is not None:
        stats["links"] = len(urls)      # 与串行版一致：记全部候选，不是截断后的
        stats["saved"] = 0
    if not urls:
        return {}
    try:
        os.makedirs(dest_dir, exist_ok=True)
    except OSError:
        return {}
    out = {}
    # 不设条数上限：候选有多少就试多少，何时收手只由整体预算（deadline）决定
    total = len(urls)
    st = _task_state(state, total)
    deadline = _task_deadline(total, timeout, concurrency, deadline)
    _img_report(report, 0, total, "", True, "", "")     # 开跑通知：只带总数
    gate = _Gate(concurrency)
    done = 0
    n = 0

    async def one(url):
        if _past(deadline):
            return None
        async with gate:
            return url, await _download_image_async(url, timeout)

    for chunk in _chunks(urls, concurrency):
        if _past(deadline):
            if st is not None:
                st["timeout"] = True
            break
        for item in await asyncio.gather(*(one(u) for u in chunk)):
            if item is None:            # 到点被跳过的那几条
                if st is not None:
                    st["timeout"] = True
                continue
            url, (data, ext, ctype) = item
            saved = ""
            if data:
                data, ext = await run_io(_to_jpeg, data, ext)   # 统一转 jpg
                path = os.path.join(dest_dir, "%03d%s" % (n + 1, ext))
                try:
                    await run_io(_write_bytes, path, data)
                    n += 1
                    out[image_key(url)] = path
                    saved = os.path.basename(path)
                except OSError:
                    pass                       # 写不进去就跳过这一张
            done += 1
            _img_report(report, done, total, url, bool(saved), ctype, saved)
            _img_progress(progress, done, total)
    if st is not None:
        st["done"] = done
    if stats is not None:
        stats["saved"] = len(out)
    return out


async def save_images_async(prefetch, text, dest_dir, stats=None):
    """save_images 的协程版：只有写盘，整段丢线程池，编号顺序与同步版一致。"""
    return await run_io(save_images, prefetch, text, dest_dir, stats)


async def check_latest_async(current_version=None):
    """检查最新发布信息：API → Atom 兜底，整段联网丢线程池。"""
    if current_version is None:
        return await run_io(check_latest)
    return await run_io(check_latest, current_version)


async def download_update_async(url, digest="", progress=None):
    """下载更新包；progress 由下载线程调用，不得在其中碰 tk 控件。"""
    return await run_io(download_update, url, digest, None, progress)


async def prepare_replacement_async(package, target=None, pids=None):
    """生成「等本进程退出 → 覆盖 EXE → 重启」的替换脚本。"""
    return await run_io(prepare_replacement, package, target, pids)


async def launch_updater_async(script):
    """脱离主进程启动替换脚本。"""
    return await run_io(launch_updater, script)
