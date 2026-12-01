# -*- coding: utf-8 -*-
"""core.tasks

职责
    批量联网任务的调度预算：按链接数与并发数折算总时长、维护任务状态、提供并发闸门与分块。
不负责
    不发请求、不认识插图。
依赖
    依赖 core.images.net 的超时常量；被 images.download 与 core.aio 使用。
公开符号
    IMG_CONCURRENCY、IMG_TASK_MIN、IMG_TASK_MAX、IMG_TASK_SLACK、img_task_budget
维护提示
    同步版与协程版共用一个预算公式，改公式等于同时改两条执行路径；_Gate 是 async with 形式的信号量，异常/取消都会归还名额。
"""

import asyncio
import os
import time
from .images.net import IMG_DL_TIMEOUT, IMG_HARD_SLACK, IMG_RETRY, IMG_RETRY_BACKOFF


IMG_TASK_MIN = 30.0      # 下限：一本书只有一两张图时也不至于卡得太紧


IMG_TASK_MAX = 900.0     # 上限（15 分钟）：再久不如让用户看清原因后重跑


IMG_TASK_SLACK = 1.2     # 折算后的余量系数


def _img_concurrency():
    """插图联网并发数：默认 6 条一批，可用环境变量 JUANZHI_IMG_CONCURRENCY 调。

    机房带宽好、链接又多时可以调大；站点限流或网络差时调小。上限拦一下，
    免得一口气开几百个连接把路由器打崩。
    """
    try:
        n = int(os.environ.get("JUANZHI_IMG_CONCURRENCY", "6") or 6)
    except (TypeError, ValueError):
        return 6
    return max(1, min(32, n))


IMG_CONCURRENCY = _img_concurrency()   # 一批同时请求几条链接（并发上限）


def img_task_budget(n_links, per_link=IMG_DL_TIMEOUT, concurrency=None):
    """一次批量插图任务的总时长预算（秒）。

    依据是最坏情况：每条链接都可能耗满「单次硬上限 × (1 + 重试次数) + 退避」
    （见 IMG_HARD_SLACK / IMG_RETRY / IMG_RETRY_BACKOFF），按并发折算成批数，
    再乘 IMG_TASK_SLACK 留出余量，最后夹在 [IMG_TASK_MIN, IMG_TASK_MAX] 内 ——
    既不会因为一张图慢就把整本判死，也不会出现「理论上要跑半小时」的任务
    一直挂在那里没人管。

    n_links 传「真要发请求的链接数」（已过滤掉首页/目录页）。
    """
    conc = max(1, int(concurrency or IMG_CONCURRENCY))
    n = max(1, int(n_links))
    batches = (n + conc - 1) // conc
    # 单条最坏耗时 = 每次尝试的硬上限 ×(1+重试次数) + 退避总和
    per_try = per_link * IMG_HARD_SLACK
    per_item = per_try * (IMG_RETRY + 1) + IMG_RETRY_BACKOFF * IMG_RETRY
    return max(IMG_TASK_MIN, min(IMG_TASK_MAX, batches * per_item * IMG_TASK_SLACK))


def _task_deadline(n_links, per_link, concurrency=None, deadline=None):
    """算本次任务的绝对截止时刻（time.monotonic 口径）；调用方给了就用它的。"""
    if deadline is not None:
        return deadline
    return time.monotonic() + img_task_budget(n_links, per_link, concurrency)


def _task_state(state, total):
    """给调用方一个能看懂的收尾状态：处理了几条、是不是到点收手。"""
    if state is None:
        return None
    state.setdefault("total", total)
    state.setdefault("done", 0)
    state.setdefault("timeout", False)
    return state


def _past(deadline):
    """整体预算是否已经用完（deadline 为 None 表示不设上限）。"""
    return deadline is not None and time.monotonic() > deadline


class _Gate:
    """并发闸门（async with 限流）：退出时归还名额，异常/取消都不会漏。"""

    def __init__(self, limit=IMG_CONCURRENCY):
        self._sem = asyncio.Semaphore(max(1, int(limit or 1)))

    async def __aenter__(self):
        await self._sem.acquire()
        return self

    async def __aexit__(self, exc_type, exc, tb):
        self._sem.release()
        return False
