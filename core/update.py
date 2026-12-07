# -*- coding: utf-8 -*-
"""core.update

职责
    检查新版本、解析发布信息、下载更新包，并准备「退出后替换主程序再重启」。
不负责
    不碰任何界面控件；弹窗、进度提示与任务调度都在 jzui 层。
依赖
    只依赖标准库（urllib / json / re / html / subprocess）与 core.base 的版本号。
公开符号
    OWNER、REPO、RELEASES_URL、ATOM_URL、LATEST_URL、UpdateError、
    parse_version、is_newer、check_latest、download_update、
    current_exe_path、prepare_replacement、launch_updater、cleanup_update、
    update_status_path、read_update_status、clear_update_status、
    launch_marker_path、script_started_path、read_update_marker、clear_update_markers
维护提示
    Atom 用正则而非 xml.etree 解析：打包配置 卷帙.spec 明确排除了 xml，
    换成 ElementTree 会让打包版在兜底通道上直接 ImportError。
"""

import hashlib
import html
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

from .base import APP_VER

OWNER = "ChenXu178"
REPO = "DeShelf"
RELEASES_URL = "https://github.com/%s/%s/releases" % (OWNER, REPO)
ATOM_URL = "https://github.com/%s/%s/releases.atom" % (OWNER, REPO)
# 用户指定的 Atom 兜底跳转地址（原样使用，不改写为 latest）
LATEST_URL = "https://github.com/%s/%s/releases/lastset" % (OWNER, REPO)
API_URL = "https://api.github.com/repos/%s/%s/releases/latest" % (OWNER, REPO)

REQUEST_TIMEOUT = 12
DOWNLOAD_TIMEOUT = 120
DOWNLOAD_CHUNK = 64 * 1024
UPDATE_DIR_PREFIX = "deshelf-update-"

_USER_AGENT = "%s-%s/%s" % (OWNER, REPO, APP_VER)


class UpdateError(Exception):
    """更新流程里可预期的失败（网络、解析、下载、校验、替换）。"""

    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


# ---------------------------------------------------------------- 版本号

# v1.6.2  /  1.6.2  /  1.6.2-beta.1  /  1.6.2+build  /  1.6.2M
# 直接粘在补丁号后面的字母（本项目用的 M）按 semver 的 build metadata 处理：
# 参与显示但不参与优先级比较；只有以 "-" 开头的后缀才是 pre-release。
_VER_RE = re.compile(
    r"^\s*[vV]?(\d+)\.(\d+)\.(\d+)(?:([-+]?)([0-9A-Za-z][0-9A-Za-z.\-]*))?\s*$"
)


def parse_version(text):
    """把版本号解析成可比较的元组；无法识别时返回 None。

    按语义化版本比较：主/次/补丁逐项比，pre-release 低于正式版；
    pre-release 内部按点分段，数字段按数值比且小于非数字段，其余按字典序。
    """
    m = _VER_RE.match(str(text or ""))
    if not m:
        return None
    major, minor, patch, mark, tail = m.groups()
    base = (int(major), int(minor), int(patch))
    if mark == "-" and tail:
        ids = []
        for part in tail.split("."):
            if part.isdigit():
                ids.append((0, int(part), ""))
            else:
                ids.append((1, 0, part))
        return base + (0, tuple(ids))
    return base + (1, ())


def is_newer(remote, current):
    """remote 是否严格高于 current（任一版本无法解析则不算更新）。"""
    r, c = parse_version(remote), parse_version(current)
    return r is not None and c is not None and r > c


# ---------------------------------------------------------------- 发布信息

def _headers(accept):
    return {
        "Accept": accept,
        "User-Agent": _USER_AGENT,  # GitHub 强制要求带 User-Agent
    }


def _request(url, headers, timeout=REQUEST_TIMEOUT):
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except urllib.error.HTTPError as exc:
        raise UpdateError("HTTP %s %s" % (exc.code, exc.reason), exc.code) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise UpdateError(str(exc)) from exc


def _pick_asset(assets):
    """优先取 DeShelf*.exe，其次任意 .exe；没有程序包返回 None。"""
    exe = [a for a in assets or ()
           if isinstance(a, dict) and str(a.get("name") or "").lower().endswith(".exe")]
    for a in exe:
        if "deshelf" in str(a.get("name") or "").lower():
            return a
    return exe[0] if exe else None


def _html_to_text(value):
    """Atom 的 content 是转义过的 HTML，展开成适合 Text 控件显示的纯文本。"""
    s = html.unescape(value or "")
    s = re.sub(r"(?i)<br\s*/?>", "\n", s)
    s = re.sub(r"(?i)</?(p|div|li|h[1-6]|ol|ul|blockquote|tr)\b[^>]*>", "\n", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = re.sub(r"[ \t]+\n", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


_ENTRY_RE = re.compile(r"<entry\b[^>]*>(.*?)</entry\s*>", re.S | re.I)
_TITLE_RE = re.compile(r"<title\b[^>]*>(.*?)</title\s*>", re.S | re.I)
_CONTENT_RE = re.compile(r"<content\b[^>]*>(.*?)</content\s*>", re.S | re.I)
_LINK_RE = re.compile(r"<link\b([^>]*?)/?>", re.I)
_HREF_RE = re.compile(r"""href\s*=\s*["']([^"']+)["']""", re.I)


def _entry_href(block):
    links = _LINK_RE.findall(block)
    for attrs in links:
        if re.search(r"""rel\s*=\s*["']alternate["']""", attrs, re.I):
            m = _HREF_RE.search(attrs)
            if m:
                return m.group(1)
    for attrs in links:
        m = _HREF_RE.search(attrs)
        if m:
            return m.group(1)
    return RELEASES_URL


def parse_atom(raw):
    """从 Atom feed 取第一条发布记录（GitHub 按时间倒序，即最新版）。"""
    text = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw or "")
    entries = _ENTRY_RE.findall(text)
    if not entries:
        raise UpdateError("Atom feed 中没有发布记录")
    first = entries[0]
    tm = _TITLE_RE.search(first)
    cm = _CONTENT_RE.search(first)
    version = html.unescape(re.sub(r"<[^>]+>", "", tm.group(1))).strip() if tm else ""
    if not version:
        raise UpdateError("Atom feed 中的最新版本缺少版本号")
    return {
        "source": "atom",
        "version": version,
        "notes": _html_to_text(cm.group(1)) if cm else "",
        "asset_url": "",
        "asset_name": "",
        "digest": "",
        "html_url": _entry_href(first),
    }


def check_latest(current_version=APP_VER):
    """返回最新发布信息 dict；API 失败（含限流）时退回 Atom feed。

    source == "api" 的条目带 asset_url / digest，可直接下载替换；
    source == "atom" 的条目只有版本与说明，界面层按约定打开发布页。
    """
    api_error = None
    try:
        raw = _request(API_URL, _headers("application/vnd.github.v3+json"))
        data = json.loads(raw.decode("utf-8", "replace"))
        if not isinstance(data, dict):
            raise UpdateError("GitHub API 返回的数据格式不正确")
        version = str(data.get("tag_name") or data.get("name") or "").strip()
        if not version:
            raise UpdateError("GitHub API 返回的数据缺少版本号")
        asset = _pick_asset(data.get("assets"))
        if asset is None or not asset.get("browser_download_url"):
            # 没有可自动下载的程序包时走兜底通道，让用户至少能手动更新
            raise UpdateError("发布信息中没有可下载的程序包（.exe）")
        return {
            "source": "api",
            "version": version,
            "notes": str(data.get("body") or "").strip(),
            "asset_url": asset["browser_download_url"],
            "asset_name": str(asset.get("name") or "DeShelf.exe"),
            "digest": str(asset.get("digest") or ""),
            "html_url": str(data.get("html_url") or RELEASES_URL),
        }
    except Exception as exc:      # noqa: BLE001 —— 限流/断网/字段缺失都转兜底
        api_error = exc

    try:
        raw = _request(ATOM_URL, _headers("application/atom+xml, application/xml;q=0.9, */*;q=0.8"))
        return parse_atom(raw)
    except Exception as exc:      # noqa: BLE001 —— 两条通道都失败才抛给界面
        raise UpdateError("GitHub API：%s；Atom：%s" % (api_error, exc)) from exc


# ---------------------------------------------------------------- 下载与替换

def cleanup_update(path):
    """删掉临时更新包；临时目录建空了也一并清掉。"""
    if not path:
        return
    try:
        os.remove(path)
    except OSError:
        pass
    d = os.path.dirname(path)
    if d and os.path.basename(d).startswith(UPDATE_DIR_PREFIX):
        try:
            os.rmdir(d)
        except OSError:
            pass


def _digest_ok(path, digest):
    if not digest or ":" not in digest:
        return True
    algo, expected = digest.split(":", 1)
    if algo.lower() not in hashlib.algorithms_available:
        return True
    h = hashlib.new(algo)
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(DOWNLOAD_CHUNK), b""):
            h.update(chunk)
    return h.hexdigest().lower() == expected.strip().lower()


def download_update(url, digest="", dest_dir=None, progress=None):
    """把更新包下载到临时目录，可选按发布页给出的 digest 校验。

    progress(done, total) 运行在下载线程里，不能碰 tk 控件。
    """
    if not str(url or "").startswith("https://github.com/"):
        raise UpdateError("下载地址不是 GitHub 发布资源")
    made_dir = not dest_dir
    dest_dir = dest_dir or tempfile.mkdtemp(prefix=UPDATE_DIR_PREFIX)
    name = os.path.basename(urllib.parse.urlsplit(url).path) or "DeShelf.exe"
    name = re.sub(r"[^\w.\-]", "_", name)
    if not name.lower().endswith(".exe"):
        name += ".exe"
    path = os.path.join(dest_dir, name)
    req = urllib.request.Request(url, headers=_headers("application/octet-stream"))
    try:
        with urllib.request.urlopen(req, timeout=DOWNLOAD_TIMEOUT) as resp:
            try:
                total = int(resp.headers.get("Content-Length") or 0)
            except (TypeError, ValueError):
                total = 0
            done = 0
            with open(path, "wb") as f:
                while True:
                    chunk = resp.read(DOWNLOAD_CHUNK)
                    if not chunk:
                        break
                    f.write(chunk)
                    done += len(chunk)
                    if progress:
                        progress(done, total)
        if done == 0:
            raise UpdateError("下载到的更新包为空")
        if not _digest_ok(path, digest):
            raise UpdateError("更新包校验失败，已丢弃下载文件")
        return path
    except UpdateError:
        cleanup_update(path)
        raise
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        cleanup_update(path)
        if made_dir:
            try:
                os.rmdir(dest_dir)
            except OSError:
                pass
        raise UpdateError(str(exc)) from exc
    except Exception:
        cleanup_update(path)
        raise


def current_exe_path():
    """返回正在运行的 EXE 路径；源码运行（python main.py）时返回 None。"""
    if not getattr(sys, "frozen", False):
        return None
    return os.path.abspath(sys.executable)


def update_status_path():
    """替换脚本把成功/失败写在这里，下次启动时界面据此提示。"""
    return os.path.join(tempfile.gettempdir(), "deshelf-update-status.txt")


def read_update_status():
    """读取上次自动更新的结果；没有记录返回空字符串。"""
    try:
        with open(update_status_path(), "r", encoding="utf-8-sig", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return ""


def clear_update_status():
    try:
        os.remove(update_status_path())
    except OSError:
        pass


def launch_marker_path():
    return os.path.join(tempfile.gettempdir(), "deshelf-update-launch.txt")


def script_started_path():
    return os.path.join(tempfile.gettempdir(), "deshelf-update-script-started.txt")


def read_update_marker(path):
    try:
        with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return ""


def clear_update_markers():
    for path in (launch_marker_path(), script_started_path()):
        try:
            os.remove(path)
        except OSError:
            pass


def _ps(value):
    return "'" + str(value).replace("'", "''") + "'"


def prepare_replacement(package, target=None, pids=None):
    """写一段 PowerShell 替换脚本到临时目录，返回脚本路径。

    脚本等所有相关进程退出 → 重试覆盖 EXE → 重新启动 EXE → 写结果状态。

    PyInstaller 单文件版有「引导父进程 + Python 子进程」两层：只等
    os.getpid()（子进程）会在父进程仍占用 EXE 时就开始复制，复制静默失败，
    重开的还是旧版本。因此这里接收 PID 列表，并对复制做带退避的重试。
    """
    target = target or current_exe_path()
    if not target or not os.path.isfile(target):
        raise UpdateError("找不到正在运行的主程序文件，无法自动替换")
    if not package or not os.path.isfile(package):
        raise UpdateError("更新包不存在，无法替换")
    if os.path.normcase(os.path.abspath(package)) == os.path.normcase(os.path.abspath(target)):
        raise UpdateError("更新包与主程序是同一个文件")
    if not os.access(os.path.dirname(target) or ".", os.W_OK):
        raise UpdateError("主程序所在目录不可写，无法自动替换")

    clear_update_status()   # 别把上一次的失败状态带到这次启动
    clear_update_markers()

    if pids is None:
        wait_pids = [os.getpid()]
    elif isinstance(pids, (list, tuple, set)):
        wait_pids = [int(x) for x in pids]
    else:
        wait_pids = [int(pids)]
    if not wait_pids:
        wait_pids = [os.getpid()]

    d = os.path.dirname(os.path.abspath(package))
    script = os.path.join(d, "apply-update.ps1")
    lines = [
        "$src = %s" % _ps(package),
        "$dst = %s" % _ps(target),
        "$pids = @(%s)" % ", ".join(str(x) for x in wait_pids),
        "$status = %s" % _ps(update_status_path()),
        "$started = %s" % _ps(script_started_path()),
        "$launch = %s" % _ps(launch_marker_path()),
        "[System.IO.File]::WriteAllText($started, (Get-Date).ToString('o'))",
        "$deadline = (Get-Date).AddSeconds(90)",
        "foreach ($p in $pids) {",
        "    while ((Get-Process -Id $p -ErrorAction SilentlyContinue) "
        "-and (Get-Date) -lt $deadline) {",
        "        Start-Sleep -Milliseconds 200",
        "    }",
        "}",
        "Start-Sleep -Milliseconds 500",
        "$copied = $false",
        "$err = ''",
        "for ($i = 0; $i -lt 60; $i++) {",
        "    try {",
        "        Copy-Item -LiteralPath $src -Destination $dst -Force -ErrorAction Stop",
        "        $copied = $true",
        "        break",
        "    } catch {",
        "        $err = [string]$_.Exception",
        "        Start-Sleep -Milliseconds 250",
        "    }",
        "}",
        "if ($copied) {",
        "    try {",
        "        Unblock-File -LiteralPath $dst -ErrorAction SilentlyContinue",
        "    } catch {",
        "    }",
        "    # 清掉从旧进程继承的 PyInstaller 引导变量，否则新 EXE 会直接复用",
        "    # 旧进程的 _MEI 解压目录（正在被删除），报 Failed to load Python DLL。",
        "    foreach ($name in @('_MEIPASS2', '_PYI_APPLICATION_HOME_DIR', "
        "'_PYI_ARCHIVE_FILE', '_PYI_PARENT_PROCESS_LEVEL', '_PYI_SPLASH_IPC')) {",
        "        Remove-Item -Path (\"Env:\" + $name) -ErrorAction SilentlyContinue",
        "    }",
        "    try {",
        "        Start-Process -FilePath $dst -ErrorAction Stop",
        "        [System.IO.File]::WriteAllText($status, 'OK')",
        "    } catch {",
        "        [System.IO.File]::WriteAllText($status, "
        "'START_FAILED: ' + [string]$_.Exception)",
        "    }",
        "} else {",
        "    [System.IO.File]::WriteAllText($status, 'COPY_FAILED: ' + $err)",
        "}",
        "Remove-Item -LiteralPath $started -Force -ErrorAction SilentlyContinue",
        "Remove-Item -LiteralPath $launch -Force -ErrorAction SilentlyContinue",
        "Remove-Item -LiteralPath $PSCommandPath -Force -ErrorAction SilentlyContinue",
        "Remove-Item -LiteralPath (Split-Path -Parent $src) -Recurse -Force "
        "-ErrorAction SilentlyContinue",
        "",
    ]
    with open(script, "w", encoding="utf-8-sig", newline="\r\n") as f:
        f.write("\n".join(lines))
    return script


def _clean_frozen_env():
    """去掉从旧 EXE 继承的 PyInstaller 引导变量。

    单文件版会把解压目录写进 `_MEIPASS2` / `_PYI_*` 环境变量；新 EXE 若继承
    这些变量，会误以为自己已经是子进程，直接去旧 `_MEIxxxx` 目录找
    python313.dll，而那个目录正随旧进程退出被删除，于是报 LoadLibrary 失败。
    """
    env = os.environ.copy()
    for key in list(env):
        if key == "_MEIPASS2" or key.startswith("_PYI_"):
            env.pop(key, None)
    return env


def launch_updater(script):
    """脱离主进程启动替换脚本；返回子进程 PID。

    实测 `CREATE_NO_WINDOW` 能让 PowerShell 在主程序退出后继续跑完；之前用
    `DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP` 时，部分环境下子进程随主程序
    一起消失，脚本根本没执行，所以既没替换也没有状态文件。
    """
    if not script or not os.path.isfile(script):
        raise UpdateError("替换脚本不存在")
    with open(launch_marker_path(), "w", encoding="utf-8") as f:
        f.write(str(time.time()))

    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    try:
        proc = subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-WindowStyle", "Hidden", "-File", script],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=flags,
            close_fds=True,
            env=_clean_frozen_env(),
        )
    except OSError as exc:
        raise UpdateError(str(exc)) from exc
    return proc.pid
