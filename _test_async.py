# -*- coding: utf-8 -*-
"""asyncio 改造的回归测试（桌面版）。

验证「并发版 = 串行版」这条底线：
  ① verify_image_links_async 与 verify_image_links 结果逐键一致
  ② prefetch_images_async 与 prefetch_images 结果逐条一致（含分类与字节）
  ③ download_images_async 落盘编号、文件名、字节与串行版逐张一致
  ④ save_images_async 与 save_images 一致（预取结果落盘）
  ⑤ scan_file_async / text_files_under_async 与同步版等价
  ⑥ jzasync.AsyncRunner：投递、并发、跨线程队列、停止收尾都不卡住
  ⑦ 协程被取消/未启动时不留 RuntimeWarning（协程都 close 掉）

用法：python _test_async.py   （不需要联网；图片走本机临时 HTTP 服务）
"""
import asyncio
import os
import shutil
import struct
import sys
import tempfile
import threading
import time
import zlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import jzasync
import jzcore

SLOW = 0.25      # /slow/ 下每张图的人为延迟
SLOW_N = 6       # 一整批的条数（IMG_CONCURRENCY 默认 6）
SLOW_ALL = 12    # 慢图总条数：两批，用来测「整体超时只跑完第一批」
HITS = {}        # 每个路径被请求了几次（验重试次数）
HITS_LOCK = threading.Lock()
fails = []


def check(name, cond, detail=""):
    if cond:
        print("  [OK]   %s%s" % (name, (" -> %s" % detail) if detail else ""))
    else:
        print("  [FAIL] %s%s" % (name, (" -> %s" % detail) if detail else ""))
        fails.append(name)


def png_bytes(w=6, h=8):
    def chunk(t, d):
        c = t + d
        return struct.pack(">I", len(d)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + b"\x20\x60\xa0" * w for _ in range(h))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def read(path):
    with open(path, "rb") as f:
        return f.read()


def main():
    root = tempfile.mkdtemp(prefix="deshelf_async_")
    for name in ("a.png", "b.png"):
        with open(os.path.join(root, name), "wb") as f:
            f.write(png_bytes())
    with open(os.path.join(root, "page.html"), "w", encoding="utf-8") as f:
        f.write("<html><body>not an image</body></html>")
    with open(os.path.join(root, "flaky.png"), "wb") as f:
        f.write(png_bytes())        # 第一次 503、之后 200：验重试
    slow_dir = os.path.join(root, "slow")
    os.makedirs(slow_dir)
    for i in range(1, SLOW_ALL + 1):
        with open(os.path.join(slow_dir, "%d.png" % i), "wb") as f:
            f.write(png_bytes())

    class Quiet(SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=root, **kw)

        def send_head(self):
            # /slow/ 下的图故意慢一点：用来量「串行排队」与「并发」的差距。
            # 校验只发 HEAD，下载才走 GET，所以延迟加在两者共用的 send_head 上。
            with HITS_LOCK:
                HITS[self.path] = HITS.get(self.path, 0) + 1
                nth = HITS[self.path]
            if "/slow/" in self.path:
                time.sleep(SLOW)
            if "/flaky" in self.path and nth == 1:
                self.send_error(503)      # 第一次故意失败，验证「重试」是否生效
                return None
            return SimpleHTTPRequestHandler.send_head(self)

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
    base = "http://127.0.0.1:%d" % srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    text = ("第一章 开始\n"
            "插图 %s/a.png 与 %s/b.png 都在这里\n"
            "网页 %s/page.html 不算图\n"
            "重复一遍 %s/a.png\n" % (base, base, base, base))

    # ---------------------------------------------------------------- 1/2 校验与预取
    print("\n== 1. 插图链接校验：并发 vs 串行 ==")

    seq = jzcore.verify_image_links(text)
    par = asyncio.run(jzcore.verify_image_links_async(text))
    check("结果逐键一致", seq == par, "%r" % (sorted(par),))

    print("\n== 2. 插图预取：并发 vs 串行 ==")
    s_pre = jzcore.prefetch_images(text)
    a_pre = asyncio.run(jzcore.prefetch_images_async(text))
    check("键一致", set(s_pre) == set(a_pre), "%d 条" % len(a_pre))
    check("值一致（类型/字节）", s_pre == a_pre)

    # ---------------------------------------------------------------- 3/4 下载与落盘
    print("\n== 3. 插图下载：编号与字节必须与串行版一致 ==")
    d1 = os.path.join(root, "out_seq")
    d2 = os.path.join(root, "out_par")
    s_img = jzcore.download_images(text, d1)
    a_img = asyncio.run(jzcore.download_images_async(text, d2))
    check("键一致", set(s_img) == set(a_img))
    check("文件名编号一致",
          {k: os.path.basename(v) for k, v in s_img.items()}
          == {k: os.path.basename(v) for k, v in a_img.items()},
          "%r" % {k: os.path.basename(v) for k, v in a_img.items()})
    check("字节一致", all(read(s_img[k]) == read(a_img[k]) for k in s_img))

    print("\n== 4. 预取结果落盘：save_images 并发 vs 串行 ==")
    sv1 = jzcore.save_images(s_pre, text, os.path.join(root, "save_seq"), {})
    sv2 = asyncio.run(jzcore.save_images_async(
        a_pre, text, os.path.join(root, "save_par"), {}))
    check("文件名一致",
          {k: os.path.basename(v) for k, v in sv1.items()}
          == {k: os.path.basename(v) for k, v in sv2.items()})

    # ---------------------------------------------------------------- 5 文本/扫描
    print("\n== 5. 文本读取与目录扫描 ==")
    src = os.path.join(root, "book.txt")
    with open(src, "w", encoding="utf-8") as f:
        f.write("书名：测试\n作者：某人\n第一章 开始\n正文正文\n")
    check("scan_file 一致", jzcore.scan_file(src) == asyncio.run(
        jzcore.scan_file_async(src)))
    check("text_files_under 一致",
          jzcore.text_files_under(root) == asyncio.run(
              jzcore.text_files_under_async(root)))

    # ---------------------------------------------------------------- 6 AsyncRunner
    print("\n== 6. AsyncRunner：投递 / 并发 / 跨线程队列 / 收尾 ==")
    runner = jzasync.AsyncRunner(max_workers=4)

    async def slow():
        await jzasync.run_sync(time.sleep, 0.2)
        return "done"

    t0 = time.time()
    futs = [runner.submit(slow()) for _ in range(4)]
    got = [f.result(10) for f in futs]
    cost = time.time() - t0
    check("投递结果正确", got == ["done"] * 4)
    check("阻塞调用真并发（4×0.2s < 0.6s）", cost < 0.6, "%.2fs" % cost)

    q = runner.make_queue()
    q.put("hi")

    async def take():
        return await asyncio.wait_for(q.get(), 5)

    check("跨线程队列可用", runner.submit(take()).result(5) == "hi")
    check("call() 在循环线程里执行", runner.call(lambda: "x").result(5) == "x")

    async def long_job():
        await asyncio.sleep(30)

    runner.submit(long_job())
    t0 = time.time()
    runner.stop()
    check("stop 不卡住界面", time.time() - t0 < 4.0, "%.2fs" % (time.time() - t0))

    # ------------------------------------------------- 7 并发校验的实测收益
    print("\n== 7. 插图校验/清洗不再逐条排队 ==")
    slow_text = "".join("%s/slow/%d.png\n" % (base, i) for i in range(1, SLOW_N + 1))
    t0 = time.time()
    jzcore.verify_image_links(slow_text)
    t_seq = time.time() - t0
    t0 = time.time()
    asyncio.run(jzcore.verify_image_links_async(slow_text))
    t_par = time.time() - t0
    print("  串行校验 %.2fs / 并发校验 %.2fs（%d 条）" % (t_seq, t_par, SLOW_N))
    check("并发校验显著快于串行", t_par < t_seq * 0.6,
          "%.2fs vs %.2fs" % (t_par, t_seq))

    t0 = time.time()
    asyncio.run(jzcore.clean_text_async(slow_text, ["url", "imgkeep", "imgcheck"],
                                        {}, None))
    t_clean = time.time() - t0
    check("clean_text_async 内部的校验也已并发", t_clean < t_seq * 0.6,
          "%.2fs（串行版约 %.2fs）" % (t_clean, t_seq))

    # ------------------------------------------------- 8 重试与整体超时
    print("\n== 8. 失败重试与整体超时 ==")
    HITS.clear()
    got = jzcore._img_fetch(base + "/flaky.png", retry=0)
    check("retry=0 时 503 直接失败", got[0] == "", repr(got[0]))
    check("retry=0 只请求一次", HITS.get("/flaky.png") == 1, "%r" % HITS)

    HITS.clear()
    got = jzcore._img_fetch(base + "/flaky.png")
    check("默认策略重试后成功", got[0] == "image/png", repr(got[0]))
    check("重试共请求两次", HITS.get("/flaky.png") == 2, "%r" % HITS)

    HITS.clear()
    jzcore._img_fetch(base + "/nope.png")
    check("404 不重试（只请求一次）", HITS.get("/nope.png") == 1, "%r" % HITS)

    check("预算随条数放大、且有上下限",
          (jzcore.img_task_budget(12) > jzcore.img_task_budget(6)
           and jzcore.img_task_budget(100000) == jzcore.IMG_TASK_MAX
           and jzcore.img_task_budget(12, per_link=1.0) == jzcore.IMG_TASK_MIN),
          "6条=%.0fs 12条=%.0fs 上限=%.0fs" % (
              jzcore.img_task_budget(6), jzcore.img_task_budget(12),
              jzcore.img_task_budget(100000)))

    many = "".join("%s/slow/%d.png\n" % (base, i) for i in range(1, SLOW_ALL + 1))
    st = {}
    t0 = time.time()
    part = asyncio.run(jzcore.verify_image_links_async(
        many, state=st, deadline=time.monotonic() + SLOW * 0.5))
    cost = time.time() - t0
    check("到点收手，不再开新的一批", cost < SLOW * 1.8, "%.2fs" % cost)
    check("只跑完第一批", len(part) == SLOW_N, "%d 条" % len(part))
    check("state 标出超时", bool(st.get("timeout")), "%r" % st)
    check("state 记下处理条数", st.get("done") == SLOW_N, "%r" % st)

    srv.shutdown()
    shutil.rmtree(root, ignore_errors=True)
    print("\n失败项：%d" % len(fails))
    for f in fails:
        print("  -", f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
