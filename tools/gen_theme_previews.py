# -*- coding: utf-8 -*-
"""把 styles 下的每套主题渲染成同名预览图（主题列表用）。

预览图就是与 CSS 同名的 .webp：01-minimal.css -> 01-minimal.webp。
渲染用的是 core.theme_preview_html 给出的页面（与 write_epub 写进
xhtml 的 h2 / p / div.pic 结构一致）+ html2image 无头浏览器截图。

主程序打开「选择版面主题」时直接读这些 webp，不必逐张起浏览器；所以
改完 CSS 重跑一次本脚本即可（--missing 只补缺图与过期图）。

尺寸与 PPI 默认取 core.THEME_PREVIEW_SIZE / THEME_PREVIEW_PPI：主程序按主题窗口
的大小等比缩放这些图，尺寸给得大一些，窗口拉大时才不糊。PPI 与主题窗口里那个
PPI 输入框同义（设备像素比 = PPI / 96），想让缩略图与左侧大图的排版比例一致，
两边的 PPI 就要填同一个数。

注意：--missing 只看「图比 CSS 旧」，换 --size / --ppi 后要整批重渲
（不加 --missing 即可）。

截图先落成临时 PNG，统一量化成 256 色再编码成有损 WebP（见 shrink_webp）：
主题预览只是缩略图，颜色和内容都不复杂，用 quality=25 / method=6 就能把
单张压到约 30 KB，中文细笔画仍清楚；打包进 EXE 时不会再被压缩，省下的
字节数基本等于 EXE 小多少。旧版同名 PNG 会在 --recompress 时转成 WebP。

用法:
    python tools/gen_theme_previews.py             # 全部重渲
    python tools/gen_theme_previews.py --missing   # 只补缺图和过期图
    python tools/gen_theme_previews.py --recompress  # 只重压已有图（不起浏览器）
    python tools/gen_theme_previews.py 01-minimal 05-grid 10-ink
    python tools/gen_theme_previews.py --size 480x782
    python tools/gen_theme_previews.py --size 824x1648 --ppi 300

依赖模块（拆分后）
    core.theme                                  主题枚举与 CSS 读取
    core.theme_preview                          预览 HTML 与无头渲染
    core.base                                   app_root 定位 styles 目录
"""
import argparse
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import core                                   # noqa: E402


# 预览图是「文字 + 版面」的截图，颜色和内容都不复杂：先压到 256 色，再用
# 有损 WebP quality=25 编码。q20 字边开始发虚、q30 体积又明显上来，25 是
# 体积/观感的平衡点；method=6 只影响编码速度与压缩率，不改变画质档位。
_PALETTE_COLORS = 256
_WEBP_QUALITY = 25
_WEBP_METHOD = 6


def shrink_webp(path, out_path=None):
    """把预览图量化成 256 色并重编码成有损 WebP，返回 (原字节数, 新字节数)。

    out_path 给了就写过去并删掉源文件（临时 PNG / 旧 PNG 迁移用）；没给则
    原地覆盖，且只在确实变小时才覆盖 —— 万一同尺寸的图重编码后反而更大，
    保留原图（浏览器直接出的 WebP 已经很小时会走这条分支）。
    """
    from PIL import Image                     # 只有这一处需要 Pillow，延后导入

    old = os.path.getsize(path)
    im = Image.open(path)
    if im.mode == "P":                        # 旧版调色板 PNG：保留它的色表
        q = im
    else:
        if im.mode not in ("RGB", "L"):
            im = im.convert("RGB")            # 截图不透明，丢掉 alpha 即可
        q = im.quantize(colors=_PALETTE_COLORS, method=Image.MEDIANCUT,
                        dither=Image.FLOYDSTEINBERG)

    dest = out_path or path
    tmp = dest + ".tmp"
    try:
        q.save(tmp, "WEBP", quality=_WEBP_QUALITY, method=_WEBP_METHOD)
        new = os.path.getsize(tmp)
        if out_path and out_path != path:
            os.replace(tmp, dest)             # 格式迁移：无论大小都要换成 WebP
            try:
                os.remove(path)
            except OSError:
                pass
        elif new < old:
            os.replace(tmp, dest)
        else:
            new = old
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return old, new


def parse_size(s):
    try:
        w, h = s.lower().replace("*", "x").split("x")
        return int(w), int(h)
    except Exception:
        raise argparse.ArgumentTypeError("尺寸要写成 宽x高，例如 224x306")


def parse_ppi(s):
    """PPI 只收数字（可带小数）；区间留给 main 统一夹取并提示。"""
    try:
        val = float(s)
    except Exception:
        raise argparse.ArgumentTypeError("PPI 要写成数字，例如 300")
    if val <= 0:
        raise argparse.ArgumentTypeError("PPI 必须大于 0")
    return val


def pick(themes, wanted):
    """按「文件名 / 去掉扩展名」挑主题；写错名字要能看见。"""
    if not wanted:
        return themes, []
    keys = [w.lower() for w in wanted]
    got = [t for t in themes
           if t["id"].lower() in keys
           or os.path.splitext(t["id"])[0].lower() in keys]
    miss = [w for w, k in zip(wanted, keys)
            if not any(k in (t["id"].lower(),
                             os.path.splitext(t["id"])[0].lower())
                       for t in themes)]
    return got, miss


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="生成主题预览图（与 CSS 同名的 .webp）")
    ap.add_argument("names", nargs="*", help="只生成这几套（文件名可省 .css）")
    ap.add_argument("--size", type=parse_size, default=core.THEME_PREVIEW_SIZE,
                    help="预览图尺寸，默认 %dx%d"
                         % core.THEME_PREVIEW_SIZE)
    ap.add_argument("--ppi", type=parse_ppi, default=None,
                    help="渲染 PPI（设备像素比 = PPI/%d），默认 %g；"
                         "与主程序预览框的 PPI 输入框同义"
                         % (core.CSS_DPI, core.THEME_PREVIEW_PPI))
    ap.add_argument("--missing", action="store_true",
                    help="只补缺失的、以及比 CSS 旧的图")
    ap.add_argument("--recompress", action="store_true",
                    help="只把已有预览图重编码成有损 WebP（quality=25）；旧 PNG 会转成 WebP，不启动浏览器")
    args = ap.parse_args(argv)

    themes = core.list_themes()
    if not themes:
        print("没有找到主题：%s 下没有 .css 文件。" % core.styles_dir())
        return 1

    # PPI 与主程序预览框同一套夹取：给得离谱时按有效值渲染并说明
    want_ppi = core.THEME_PREVIEW_PPI if args.ppi is None else args.ppi
    ppi = core.clamp_ppi(want_ppi)
    if abs(ppi - float(want_ppi)) > 1e-6:
        print("PPI %g 超出可用区间 %d~%d，按 %g 处理。"
              % (want_ppi, core.THEME_PPI_MIN, core.THEME_PPI_MAX, ppi))

    targets, miss = pick(themes, args.names)
    for w in miss:
        print("[跳过] 没有这套主题：%s" % w)
    if not targets:
        print("没有要生成的主题。")
        return 1

    if args.recompress:
        total_old = total_new = done = 0
        for t in targets:
            webp = core.theme_thumb_path(t["path"])
            src = t.get("preview") or webp
            if not os.path.isfile(src):
                print("[跳过] 还没有预览图：%s" % os.path.basename(webp))
                continue
            old, new = shrink_webp(src, None if src == webp else webp)
            total_old += old
            total_new += new
            done += 1
            print("%-22s %6.1f KB -> %6.1f KB%s" % (
                os.path.basename(webp), old / 1024, new / 1024,
                "" if new < old else "（未变小，保留原图）"))
        if not done:
            print("没有可重压的图。")
            return 1
        print("完成：%d 张，%.1f KB -> %.1f KB（省 %.1f KB）" % (
            done, total_old / 1024, total_new / 1024,
            (total_old - total_new) / 1024))
        return 0

    # --missing 时先筛一遍，剩下的才值得起浏览器
    todo = []
    fresh = 0
    for t in targets:
        thumb = t.get("preview") or core.theme_thumb_path(t["path"])
        if args.missing and os.path.isfile(thumb) and not t.get("stale"):
            fresh += 1
            continue
        todo.append(t)
    if fresh:
        print("%d 套已有最新的预览图，跳过。" % fresh)
    if not todo:
        print("全部已是最新，无需生成。")
        return 0

    w, h = args.size
    dip, dpr = core.theme_viewport((w, h), ppi)
    print("主题目录：%s" % core.styles_dir())
    print("预览尺寸：%dx%d，PPI %g（视口 %dx%d，像素比 %.4g），共 %d 套待生成"
          % (w, h, ppi, dip[0], dip[1], dpr, len(todo)))
    renderer = None
    fails = 0
    t_all = time.time()
    for i, t in enumerate(todo, 1):
        out = core.theme_thumb_path(t["path"])
        raw = out + ".raw.png"
        t0 = time.time()
        try:
            renderer = renderer or core.make_renderer(os.path.dirname(out))
            try:
                core.render_theme_thumb(t, size=(w, h), renderer=renderer,
                                        ppi=ppi, raw_path=raw)
                old, new = shrink_webp(raw, out)
            finally:
                if os.path.exists(raw):
                    os.remove(raw)
        except core.NoBrowser:
            print("找不到可用的浏览器，没法渲染预览图。")
            print("请先安装 Chrome / Edge 等 Chromium 内核浏览器；"
                  "若装在别处，可设置环境变量")
            print("HTML2IMAGE_TOGGLE_ENV_VAR_LOOKUP=1 与 "
                  "HTML2IMAGE_CHROME_EXE=<浏览器完整路径>。")
            return 1
        except Exception as e:
            fails += 1
            print("[%d/%d] %s 失败：%s" % (i, len(todo), t["id"], e))
            continue
        print("[%d/%d] %s -> %s  (%.1fs, %.1f KB -> %.1f KB)" % (
            i, len(todo), t["id"], os.path.basename(out), time.time() - t0,
            old / 1024, new / 1024))

    print("完成：%d 张，用时 %.1fs%s" % (
        len(todo) - fails, time.time() - t_all,
        "，%d 张失败" % fails if fails else ""))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
