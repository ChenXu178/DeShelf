# -*- coding: utf-8 -*-
"""core.images.net

职责
    插图相关 HTTP 的最底层：一次抓取的重试、硬上限、读取响应体、内容类型。
不负责
    不认识正文、不决定哪条链接值得试、不落盘。
依赖
    仅标准库 urllib；images/links、images/download、core.tasks 依赖它的超时常量。
公开符号
    IMG_TIMEOUT、IMG_UA、IMG_RETRY、IMG_RETRY_BACKOFF、IMG_HARD_SLACK、IMG_READ_CHUNK、IMG_DL_TIMEOUT、IMG_MAX_BYTES
维护提示
    所有函数都是阻塞调用，必须由线程池执行；超时常量被 tasks 用来算整体预算，改小要同步复核预算公式。
"""

import re
import time
import urllib.error
import urllib.request
from ..base import APP_VER


IMG_TIMEOUT = 6.0


IMG_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) DeShelf/%s" % APP_VER


IMG_RETRY = 2              # 重试次数（总尝试 = 1 + IMG_RETRY）；只重试可能是临时故障的


IMG_RETRY_BACKOFF = 0.6    # 退避基数：第 n 次重试前等 base × 2^(n-1) 秒


IMG_HARD_SLACK = 1.5       # 单条请求的总时长硬上限 = socket 超时 × 该系数


IMG_READ_CHUNK = 64 * 1024  # 下载时按块读，便于中途检查硬上限


_IMG_TRAIL = "'\"，。、；,;）)】"


def _img_full_url(url):
    """补全成可请求的地址：正文里的链接常写成 www.xxx.com/a.jpg。"""
    url = (url or "").strip().rstrip(_IMG_TRAIL)
    if re.match(r"^https?://", url, re.I):
        return url
    if url.startswith("//"):        # 协议相对地址：//cdn.xxx.com/a.jpg
        return "http:" + url
    if re.match(r"^(?:www\.|[a-z0-9\-]+\.)", url, re.I):
        return "http://" + url
    return ""


def _read_body(resp, limit, timeout):
    """读正文（最多 limit+1 字节）；超过 timeout × IMG_HARD_SLACK 就放弃，返回 None。

    socket 超时只约束「每一次收发」，遇到细水长流地喂字节的服务器会一直读下去；
    这里按块读、逐块检查总时长，给单张图一个真正的硬上限。
    """
    deadline = time.monotonic() + max(1.0, timeout * IMG_HARD_SLACK)
    buf = bytearray()
    while True:
        if time.monotonic() > deadline:
            return None
        want = min(IMG_READ_CHUNK, max(1, limit + 1 - len(buf)))
        chunk = resp.read(want)
        if not chunk:
            return bytes(buf)
        buf += chunk
        if len(buf) > limit:        # 已经超过体积上限：够判断了，不必读完
            return bytes(buf)


def _img_fetch_once(full, timeout, want_body, limit):
    """跑一趟（HEAD→GET 兜底在内）。

    返回 (结果, 是否值得重试)：结果是 (Content-Type, 正文) 或 None（这趟失败）；
    第二个值表示「换个时间再来可能就好了」（超时、连接被掐、429/5xx），
    404/403 这类确定性失效为 False —— 重试也还是同一个答案。
    """
    headers = {"User-Agent": IMG_UA, "Accept": "image/*,*/*;q=0.8"}
    for method in (("GET",) if want_body else ("HEAD", "GET")):
        try:
            req = urllib.request.Request(full, method=method, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                ctype = (resp.headers.get("Content-Type") or "")
                ctype = ctype.split(";")[0].strip().lower()
                data = _read_body(resp, limit, timeout) if want_body else b""
                if data is None:    # 细水长流撞上硬上限
                    return None, True
                return (ctype, data), False
        except urllib.error.HTTPError as e:
            # 只对“服务器不认 HEAD”的几种状态换 GET；404 之类就是失效
            if method == "HEAD" and e.code in (403, 405, 501):
                continue
            return None, e.code in (408, 429) or 500 <= e.code < 600
        except Exception:
            return None, True       # 超时、DNS 失败、连接被掐断：都可能只是暂时的
    return None, False


def _img_fetch(url, timeout=IMG_TIMEOUT, want_body=False, limit=0, retry=None):
    """请求一次链接，返回 (归一化的 Content-Type, 正文)；失败一律返回 ("", b"")。

    校验与下载共用这一个出口，只是取的东西不同：
    want_body=False（校验）：先 HEAD，服务器不认 HEAD（403/405/501）时退回 GET，
                            拿到响应头就关连接，不会把整张图下下来；
    want_body=True （下载）：直接 GET，最多读 limit 字节正文。

    失败会按 IMG_RETRY 重试，只重试可能是临时故障的（超时 / 连接被掐 / 429 / 5xx），
    且每次退避 IMG_RETRY_BACKOFF × 2^(n-1)：失效站大概率一直失效，不该把时间
    全耗在重试上，所以次数少、间隔递增；是否整体放弃由调用方的总预算决定。
    """
    full = _img_full_url(url)
    if not full:
        return "", b""
    tries = IMG_RETRY if retry is None else max(0, int(retry))
    for attempt in range(tries + 1):
        res, retryable = _img_fetch_once(full, timeout, want_body, limit)
        if res is not None:
            return res
        if not retryable or attempt >= tries:
            break
        time.sleep(IMG_RETRY_BACKOFF * (2 ** attempt))
    return "", b""


IMG_DL_TIMEOUT = 20.0           # 单张图超时；比校验松，图片本身可能很大


IMG_MAX_BYTES = 16 * 1024 * 1024
