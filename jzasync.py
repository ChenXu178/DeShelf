# -*- coding: utf-8 -*-
"""卷帙 DeShelf — asyncio 支撑层（桌面版用）。

界面是 Tkinter：tk 控件只能在主线程碰，而 urllib、磁盘读写、PIL 编码、打开浏览器
渲染这些调用都会把线程堵住。改造后的分工是：

    * AsyncRunner 在一条后台线程里跑一个独立事件循环，主线程用 submit() 投递协程；
    * run_sync() 把仍然阻塞的函数丢进线程池，await 它的返回值；
    * Gate 是 async with 形式的并发闸门（插图联网按它限流）；
    * AsyncQueue 是 asyncio.Queue 的跨线程包装（主线程 put、协程 await get）。

GUI 线程与协程之间不共享任何 tk 对象：协程只往 queue.Queue 里塞事件，主线程的
poll()/after() 照旧消费 —— 与改造前的「后台线程 + 队列」模型完全一致，
所以界面代码几乎不用动，行为也不会变。
"""

import asyncio
import concurrent.futures
import threading
import traceback
from collections import deque

TO_THREAD_TIMEOUT = 5.0     # 等事件循环线程就绪的上限
SHUTDOWN_TIMEOUT = 3.0      # 关窗时等它收尾的上限（超时就随进程一起退出）


async def run_sync(fn, *args, **kwargs):
    """把阻塞函数丢进默认线程池，返回它的结果（不占事件循环线程）。"""
    return await asyncio.to_thread(fn, *args, **kwargs)


def run_blocking(coro):
    """在独立事件循环里把协程跑到结束。

    只给脚本 / 测试用（如 ``App.cleaned_items`` 的同步入口）：界面线程里
    绝不能用它——那等于把异步改回同步，窗口照样会卡住。
    """
    return asyncio.run(coro)


class Gate:
    """并发闸门：async with 进入时占一个名额，退出时归还。

    掉异常、被取消都会走 __aexit__，名额不会漏，避免一次超时把并发永久锁死。
    """

    def __init__(self, limit=1):
        self._sem = asyncio.Semaphore(max(1, int(limit or 1)))

    async def __aenter__(self):
        await self._sem.acquire()
        return self

    async def __aexit__(self, exc_type, exc, tb):
        self._sem.release()
        return False


class AsyncQueue:
    """asyncio.Queue 的跨线程包装：主线程 put()，协程里 await get()。"""

    def __init__(self, loop, queue):
        self._loop = loop
        self._queue = queue

    def put(self, item):
        try:
            self._loop.call_soon_threadsafe(self._queue.put_nowait, item)
        except RuntimeError:
            pass  # 循环已关（窗口正在退出）：丢掉即可，没有接收方了

    async def get(self):
        return await self._queue.get()

    def empty(self):
        return self._queue.empty()


class AsyncRunner:
    """独立事件循环线程。主线程只通过 submit()/call() 与它交互。

    submit() 返回 concurrent.futures.Future，可以 result()/done()/cancel()，
    也可以挂 add_done_callback；协程里的异常一律留痕在 errors 里，
    不会像裸线程那样悄悄消失。
    """

    def __init__(self, name="deshelf-async", max_workers=8):
        self._loop = asyncio.new_event_loop()
        self._ready = threading.Event()
        self._closed = False
        self._tasks = set()
        self._coros = set()
        self._errors = deque(maxlen=32)
        self._max_workers = max(2, int(max_workers or 2))
        self._thread = threading.Thread(target=self._run, name=name, daemon=True)
        self._thread.start()
        self._ready.wait(TO_THREAD_TIMEOUT)

    # ------------------------------------------------------------ 对外接口
    @property
    def loop(self):
        return self._loop

    @property
    def closed(self):
        return self._closed

    @property
    def errors(self):
        """最近若干次协程异常（字符串），给日志页/排障用。"""
        return list(self._errors)

    def submit(self, coro):
        """主线程投递一个协程，立刻返回 Future（不等待结果）。"""
        if self._closed:
            coro.close()
            raise RuntimeError("异步循环已关闭")
        self._coros.add(coro)   # 记着裸协程：Task 还没启动就被取消时由 _drain 关掉
        fut = asyncio.run_coroutine_threadsafe(self._wrap(coro), self._loop)
        self._tasks.add(fut)
        fut.add_done_callback(self._forget)
        return fut

    def call(self, fn, *args):
        """在循环线程里执行一个普通函数，返回 Future。"""
        fut = concurrent.futures.Future()

        def _run():
            if fut.cancelled():
                return
            try:
                fut.set_result(fn(*args))
            except BaseException as e:      # noqa: BLE001 —— 原样转交给调用方
                fut.set_exception(e)

        try:
            self._loop.call_soon_threadsafe(_run)
        except RuntimeError:
            fut.cancel()
        return fut

    def make_queue(self, maxsize=0):
        """建一个绑定在本循环上的 asyncio.Queue，包成跨线程可用的对象。"""
        q = self.call(asyncio.Queue, maxsize).result(TO_THREAD_TIMEOUT)
        return AsyncQueue(self._loop, q)

    def stop(self, timeout=SHUTDOWN_TIMEOUT):
        """收尾：取消所有在跑的任务 → 停循环 → 关线程池 → 关循环。"""
        if self._closed:
            return
        self._closed = True

        def _stop():
            for task in asyncio.all_tasks(self._loop):
                task.cancel()
            self._loop.stop()

        try:
            self._loop.call_soon_threadsafe(_stop)
        except RuntimeError:
            return
        self._thread.join(timeout)

    # ------------------------------------------------------------ 内部
    def _run(self):
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.set_default_executor(concurrent.futures.ThreadPoolExecutor(
                max_workers=self._max_workers, thread_name_prefix="deshelf-io"))
        except Exception:                    # noqa: BLE001 —— 线程池建不出来就用默认的
            pass
        self._ready.set()
        try:
            self._loop.run_forever()
        finally:
            self._drain()

    def _drain(self):
        """循环停下后把剩下的任务取消掉并等它们收尾，再关线程池与循环。

        run_forever() 返回时被取消的任务还没跑完 finally，必须再 run_until_complete
        一次，否则「停止」按钮按下后导出文件可能停在半截。
        """
        try:
            pending = [t for t in asyncio.all_tasks(self._loop) if not t.done()]
            for task in pending:
                task.cancel()
            if pending:
                self._loop.run_until_complete(
                    asyncio.gather(*pending, return_exceptions=True))
            shutdown = getattr(self._loop, "shutdown_default_executor", None)
            if shutdown is not None:
                self._loop.run_until_complete(shutdown())
            self._loop.run_until_complete(self._loop.shutdown_asyncgens())
            # 还没来得及启动就被停掉的协程：手动 close，否则解释器退出时报警告
            for coro in list(self._coros):
                coro.close()
            self._coros.clear()
        except Exception:                    # noqa: BLE001 —— 退出阶段不抛给界面
            pass
        finally:
            try:
                self._loop.close()
            except Exception:                # noqa: BLE001
                pass

    async def _wrap(self, coro):
        self._coros.discard(coro)
        try:
            return await coro
        except asyncio.CancelledError:
            raise
        except Exception:
            self._errors.append(traceback.format_exc())
            raise

    def _forget(self, fut):
        self._tasks.discard(fut)


_runner = None
_runner_lock = threading.Lock()


def get_runner():
    """全进程共用一个事件循环（主窗口、主题窗、封面窗都往这里投任务）。"""
    global _runner
    with _runner_lock:
        if _runner is None or _runner.closed:
            _runner = AsyncRunner()
        return _runner


def shutdown_runner(timeout=SHUTDOWN_TIMEOUT):
    global _runner
    with _runner_lock:
        if _runner is None:
            return
        runner, _runner = _runner, None
    runner.stop(timeout)
