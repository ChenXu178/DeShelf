# -*- mode: python ; coding: utf-8 -*-
"""卷帙 DeShelf 打包配置。

封面渲染要 PIL，而 PIL 会把 numpy（连带 19 MB 的 OpenBLAS）和 AVIF 编解码器
（7.5 MB）一起拖进来 —— 这两个都用不到，排除后 EXE 从 30 MB 回到 17 MB 左右。
"""
import shutil

from PyInstaller.building.datastruct import TOC

# 没有 UPX 时 PyInstaller 只打一行警告就继续，产物会大 30% 左右：这种「整体变大」
# 最容易被误记到最近一次功能改动（比如引入 asyncio）头上，这里显式提醒一次。
if not shutil.which('upx'):
    print('[卷帙] 注意：PATH 里没有 upx.exe，本次构建不做 UPX 压缩，'
          'EXE 会比带 UPX 的构建大 30% 左右。')

# 名字里命中这些就丢掉（只用 JPEG/PNG，不做科学计算）。
# 这里只管二进制和数据文件；纯 Python 模块（PIL.ImageQt 之类）必须写进
# 下面的 excludes，名字过滤对 PYZ 里的模块不生效。
# PIL.imagetk 留着：主题缩略图靠它把 Pillow 图直接交给 Tk，保住就省掉
# 一层 PNG 编解码（丢了也能用，只是慢一点）。
_DROP = ("openblas", "numpy", "scipy", "pandas", "matplotlib", "_avif")


# 系统自带的 CRT：Win10+ 由操作系统提供，不该打进 EXE。原先这些是从
# D:\SDK\OpenJDK\11\bin 误抓进来的（JDK 的 bin 排在 System32 前面）。
_SYSTEM_DLL = ("api-ms-win-", "ucrtbase.dll")


def _keep(entry):
    name = str(entry[0]).lower()
    return not any(k in name for k in _DROP)


def _keep_binary(entry):
    """_DROP 与系统 DLL 两条规则必须同时生效，缺一条就会漏东西。"""
    return _keep(entry) and not str(entry[0]).lower().startswith(_SYSTEM_DLL)


a = Analysis(
    ['Juanzhi_Desktop.py'],
    pathex=[],
    binaries=[],
    # 版面主题是纯数据：打包进 EXE；用户也可在 EXE 同级放 styles 覆盖
    # 应用图标：EXE 的文件图标用下面 EXE(icon=...) 那份，这份是给运行时
    # （root.iconbitmap）取用的副本，源码运行时则直接读 assets 里的原件
    datas=[('styles', 'styles'), ('assets/deshelf.ico', 'assets')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # 纯 Python 模块只能靠 excludes 摘掉（名字要跟文件名一致，大小写敏感）。
    # PIL.ImageQt：只在 Image.py 的 `if TYPE_CHECKING:`（恒为 False）里出现过，
    #   运行时永远不执行，但 modulegraph 仍会把它当静态导入收进来。
    # PIL.ImageShow：只在 Image.show() 里懒导入，本程序不与系统看图器交互。
    # setuptools 一族：html2image 的 chrome_cdp 会 import requests → urllib3，
    # 而 urllib3 里那段 `from backports import zstd` 被 modulegraph 认成了
    # setuptools 自带的 vendored 包，于是整棵 setuptools（含 packaging、
    # distutils、pydoc、_pyrepl、site）被拖进来。3.15 上 urllib3 实际走
    # `from compression import zstd` 分支，且两处都用 try/except ImportError
    # 包着，backports 在运行期根本不会被执行 —— 摘掉它们不影响 html2image。
    excludes=['numpy', 'scipy', 'pandas', 'matplotlib',
              'PIL.ImageQt', 'PIL.ImageShow',
              'setuptools', 'pkg_resources', '_distutils_hack', 'distutils',
              'packaging', 'pydoc', 'pydoc_data', '_pyrepl', 'site',
              '_sitebuiltins',
              # ---- asyncio 改造带进来的、本程序用不到的部分 ----
              # 实测见 tools/size_audit.py（按 PYZ-00.toc 反推，数字是未压缩字节）：
              #   asyncio.unix_events 63.5 KB：asyncio/__init__ 里按 sys.platform 分支
              #     import，Windows 上永远不加载；
              #   concurrent.futures.process + multiprocessing 407 KB：3.13 的
              #     concurrent/futures/__init__.py 把 ProcessPoolExecutor 改成模块级
              #     __getattr__ 懒导入，只有真去拿 ProcessPoolExecutor 才加载——本程序
              #     全程只用 ThreadPoolExecutor（asyncio 的默认执行器也是它）；
              #   xml / xmlrpc 147 KB：唯一入口是 multiprocessing.connection 的 RPC
              #     分支，上面那条排掉后没人引用了；连带 pyexpat.pyd / _elementtree.pyd
              #     也不再收集。
              # 注意别排 concurrent.futures.thread / _base：那是真在用的；
              # 也别排 asyncio.subprocess / streams / sslproto —— asyncio/__init__
              # 无条件 from ... import *，排了 import asyncio 直接炸。
              'asyncio.unix_events',
              'concurrent.futures.process', 'multiprocessing',
              'xml', 'xmlrpc'],
    noarchive=False,
    optimize=2,
)

a.binaries = TOC([b for b in a.binaries if _keep_binary(b)])
a.datas = TOC([d for d in a.datas if _keep(d)])

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='卷帙',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=['_uuid.pyd'],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    # assets/deshelf.ico 由 tools/make_icon.py 生成（24 网格、7 帧，16~256）
    icon='assets/deshelf.ico',
)
