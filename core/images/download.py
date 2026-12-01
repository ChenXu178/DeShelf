# -*- coding: utf-8 -*-
"""core.images.download

职责
    插图批量作业：预取、校验、按正文顺序落盘（001.jpg 编号）、转 JPEG、进度与逐条上报。
不负责
    不解析正文、不打包 EPUB。
依赖
    依赖 images.net 抓取、images.links 的链接表与 image_key、core.tasks 的任务预算。
公开符号
    IMG_DIRNAME、IMG_HREF_DIR、IMG_PREFETCH_BYTES、prefetch_images、verify_cache、verify_image_links、save_images、download_images
维护提示
    先并发取、后按顺序写，编号与串行版逐张一致；改动调度必须在 _test_async.py 里比对顺序。
    候选链接不设条数上限：收手条件只有「内存到顶」与「整体预算到点」，两者都由
    IMG_PREFETCH_BYTES / core.tasks.img_task_budget 控制，别再引入按条数截断。
"""

import os
from .codec import _to_jpeg
from .links import (
    IMG_MIMES, _image_ext, _img_content_type, _img_worth_trying,
    image_key, image_links_in_text,
)
from .net import IMG_DL_TIMEOUT, IMG_MAX_BYTES, IMG_TIMEOUT, _img_fetch
from ..tasks import _past, _task_deadline, _task_state


IMG_DIRNAME = "插图"            # 输出目录下放插图的根目录


IMG_HREF_DIR = "images/"        # epub 内部的插图目录（相对 OEBPS）


IMG_PREFETCH_BYTES = 96 * 1024 * 1024   # 校验+下载合并时，预取图暂存在内存里的上限


def _fetch_image(url, timeout=IMG_DL_TIMEOUT):
    """请求一次并判断是不是插图，返回 (Content-Type, 字节, 后缀)。

    不是图（网页、失效、超大）时字节为空串。校验与下载合并时，
    「字节非空」就是「这是插图」的判据。
    """
    ctype, data = _img_fetch(url, timeout, want_body=True, limit=IMG_MAX_BYTES)
    ext = _image_ext(url, ctype, data)
    if not ext:
        return ctype, b"", ""
    return ctype, data, ext


def _download_image(url, timeout=IMG_DL_TIMEOUT):
    """下载一张插图，返回 (字节, 后缀, Content-Type)。

    超时、404、连不上、超过体积上限、以及“200 但返回的是网页”一律返回
    (None, "", ctype)，由调用方跳过这一张 —— 一张图失败不该毁掉整本书的导出；
    第三个值只为日志能写清「为什么跳过」（是网页还是压根没响应）。
    """
    ctype, data, ext = _fetch_image(url, timeout)
    return (data, ext, ctype) if data else (None, "", ctype)


def prefetch_images(text, timeout=IMG_DL_TIMEOUT, stats=None, progress=None, report=None,
                    state=None, deadline=None):
    """把正文候选链接各请求一次，返回 {链接键: (Content-Type, 字节, 后缀)}。

    「插图链接校验」与「下载插图链接」同时开着时用它：一趟请求既拿到图，
    又给出「这是不是插图」的判定，避免校验一次、下载再一次。
    字节为空即不是图。结果可交给 verify_cache / save_images 使用。
    stats 若传入 dict，会写入 links（检查条数）、images（认出张数）、bytes（暂存字节）。
    progress 传入回调时，每处理完一条链接调用一次 progress(已完成, 总数)：
             一张图可能 20 秒才超时，界面上有进度才不会让人以为程序卡住。
    report 传入回调时逐条报状态（界面拿它写日志）：
             report(已完成, 总数, 网址, 是不是图, Content-Type, 文件名)；
             开跑前先以 done=0、网址为空调一次，让界面能先报「共 N 条」。
    state 传入 dict 时写入收尾状态：total / done / timeout（true = 到点收手）。
    deadline 传绝对时刻（time.monotonic 口径）可覆盖默认预算；
             不传就按 img_task_budget() 由链接数算。
    首页/目录页这类一眼不是图的链接先本地拦掉（见 _img_worth_trying），既不浪费请求，
    也不让它们占掉进度条的条数。候选链接不设条数上限：真正的收手条件只有两个 ——
    暂存字节到顶（IMG_PREFETCH_BYTES）或整体预算到点（deadline）。
    """
    urls = [u for u in image_links_in_text(text) if _img_worth_trying(u)]
    total = len(urls)
    st = _task_state(state, total)
    deadline = _task_deadline(total, timeout, 1, deadline)   # 串行版：按 1 条并发折算
    out = {}
    held = 0
    _img_report(report, 0, total, "", True, "", "")      # 开跑通知：只带总数
    for i, url in enumerate(urls, 1):
        if held >= IMG_PREFETCH_BYTES:
            # 图太多的书不硬撑内存：剩下的照旧由清洗校验、由下载另取一次
            break
        if _past(deadline):
            if st is not None:
                st["timeout"] = True
            break
        hit = _fetch_image(url, timeout)
        held += len(hit[1])
        out[image_key(url)] = hit
        _img_report(report, i, total, url, bool(hit[1]), hit[0], "")
        _img_progress(progress, i, total)
    if st is not None:
        st["done"] = len(out)
    if stats is not None:
        stats["links"] = len(out)
        stats["images"] = sum(1 for v in out.values() if v[1])
        stats["bytes"] = held
    return out


def _img_progress(progress, done, total):
    """进度回调的唯一出口：回调是界面代码，出什么错都不该毁掉导出。"""
    if progress is None:
        return
    try:
        progress(done, total)
    except Exception:
        pass


def _img_report(report, done, total, url, ok, ctype, name=""):
    """逐条状态回调的唯一出口：界面代码出错不该毁掉导出。

    done=0 表示「开跑」，此时 url 为空、只带总数；其余情况一条链接一次。
    """
    if report is None:
        return
    try:
        report(done, total, url, ok, ctype, name)
    except Exception:
        pass


def verify_cache(prefetch):
    """把预取结果转成「插图链接校验」的缓存：命中就不再联网。

    值是布尔（是不是图），键与 find_image_links 的缓存一致（image_key）。
    """
    return {k: bool(v[1]) for k, v in (prefetch or {}).items()}


def verify_image_links(text, cache=None, timeout=IMG_TIMEOUT, progress=None, stop=None,
                       state=None, deadline=None):
    """把正文里的候选链接逐条联网核验一遍，返回 {链接键: 是不是图}。

    只发请求、不改文本：结果可直接当 clean_text(img_cache=...) 传进去，
    于是「预览效果」能把联网那一步单独放进子线程、逐条报进度，清洗时不再联网。
    键与 verify_cache(prefetch_images(...)) 完全一致（image_key），两边可互换。
    progress 传入回调时每判完一条调用一次
        progress(已完成, 总数, 网址, 是不是图, Content-Type)；
    stop 传入可调用对象时每条之前问一次，返回真就停下（已判过的结果照样返回）。
    state 传入 dict 时写入收尾状态 total / done / timeout（到点收手为 True）。
    deadline 传绝对时刻（time.monotonic 口径）可覆盖默认的整体预算。
    """
    urls = [u for u in image_links_in_text(text) if _img_worth_trying(u)]
    out = {} if cache is None else cache
    total = len(urls)
    # 预算按「真要去请求的条数」算：命中缓存的不花时间
    todo = len({image_key(u) for u in urls} - set(out))
    st = _task_state(state, total)
    deadline = _task_deadline(todo, timeout, 1, deadline)
    done = 0
    for url in urls:
        if stop is not None and stop():
            break
        if _past(deadline):
            if st is not None:
                st["timeout"] = True
            break
        key = image_key(url)
        if key in out:
            continue
        ctype = _img_content_type(url, timeout)
        ok = ctype in IMG_MIMES
        out[key] = ok
        done += 1
        if progress is not None:
            try:
                progress(done, total, url, ok, ctype)
            except Exception:
                pass
    if st is not None:
        st["done"] = done
    return out


def save_images(prefetch, text, dest_dir, stats=None):
    """按 text 里插图出现的顺序，把已预取的图片落盘，返回 {链接键: 本地路径}。

    只写清洗后仍留在正文里的图：被当广告删掉的行，它的图不再占编号。
    jpg/png 以外（webp、gif、bmp）转成 jpg 再存。
    stats 若传入 dict，会写入 links（候选链接数）与 saved（实际保存张数）。
    """
    urls = image_links_in_text(text)
    if stats is not None:
        stats["links"] = len(urls)
        stats["saved"] = 0
    if not urls or not prefetch:
        return {}
    try:
        os.makedirs(dest_dir, exist_ok=True)
    except OSError:
        return {}
    out = {}
    n = 0
    for url in urls:
        key = image_key(url)
        hit = prefetch.get(key)
        if not hit or not hit[1]:
            continue
        data, ext = _to_jpeg(hit[1], hit[2])     # webp/gif/bmp 统一转 jpg
        n += 1
        path = os.path.join(dest_dir, "%03d%s" % (n, ext))
        try:
            with open(path, "wb") as f:
                f.write(data)
        except OSError:
            n -= 1
            continue
        out[key] = path
    if stats is not None:
        stats["saved"] = len(out)
    return out


def download_images(text, dest_dir, timeout=IMG_DL_TIMEOUT, stats=None, progress=None,
                    report=None, state=None, deadline=None):
    """把正文里的插图按出现顺序下载到 dest_dir，返回 {链接键: 本地路径}。

    候选是行内全部链接（见 image_links_in_text），真图假图由响应头决定。
    dest_dir 通常是「输出目录/插图/书名」，文件按 001.jpg、002.png … 顺序编号，
    同一条链接只下一次。jpg/png 以外（webp、gif、bmp）转成 jpg 再存，
    阅读器支持面更宽。下载失败的链接不进返回值，正文里那条链接就保持原样。
    stats 若传入 dict，会写入 links（候选链接数）与 saved（实际保存张数）。
    progress 传入回调时，每试完一条链接调用一次 progress(已试, 总试数)。
    report 传入回调时逐条报状态（界面拿它写日志）：
           report(已完成, 总数, 网址, 是否成功, Content-Type, 文件名)；
           开跑前先以 done=0、网址为空调一次，让界面能先报「共 N 条」。
    state / deadline 同 prefetch_images：到点收手时 state["timeout"] 为 True，
    已经下好的图照常返回（部分成功好过整批作废）。
    首页/目录页这类一眼不是图的链接先本地拦掉，不浪费请求（同 prefetch_images）。
    """
    urls = [u for u in image_links_in_text(text) if _img_worth_trying(u)]
    if stats is not None:
        stats["links"] = len(urls)
        stats["saved"] = 0
    if not urls:
        return {}
    try:
        os.makedirs(dest_dir, exist_ok=True)
    except OSError:
        return {}
    out = {}
    total = len(urls)
    st = _task_state(state, total)
    deadline = _task_deadline(total, timeout, 1, deadline)
    _img_report(report, 0, total, "", True, "", "")   # 开跑通知：只带总数
    n = 0
    i = 0          # 已处理条数（for 里按 1 基递增）；循环外先给个值，收尾要用
    # 不设条数上限：候选有多少就试多少，只由整体预算（deadline）决定何时收手
    for i, url in enumerate(urls, 1):
        if _past(deadline):
            if st is not None:
                st["timeout"] = True
            break
        data, ext, ctype = _download_image(url, timeout)
        saved = ""
        if data:
            data, ext = _to_jpeg(data, ext)      # webp/gif/bmp 统一转 jpg
            path = os.path.join(dest_dir, "%03d%s" % (n + 1, ext))
            try:
                with open(path, "wb") as f:
                    f.write(data)
                n += 1
                out[image_key(url)] = path
                saved = os.path.basename(path)
            except OSError:
                pass                             # 写不进去就跳过这一张
        _img_report(report, i, total, url, bool(saved), ctype, saved)
        _img_progress(progress, i, total)
    if st is not None:
        st["done"] = i
    if stats is not None:
        stats["saved"] = len(out)
    return out
