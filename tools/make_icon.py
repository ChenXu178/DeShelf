# -*- coding: utf-8 -*-
"""生成「卷帙 DeShelf」应用图标（单文件 ICO，7 帧）。

设计（24 网格作图，v2「书架 + 抽出一本」）：
  墨黛色圆角方底              —— 阅读器的深色壳
  + 底端一条淡墨架板          —— 书架
  + 板上两本淡墨书脊          —— 架上其余的卷帙，退到背景层
  + 一本纸白的书被抬起、离开架板，带朱砂书签 —— 「DeShelf」：从架上取出、整理上架
  + 书签是朱砂，全图唯一的彩色记忆点

只产出 .ico：EXE 文件图标（卷帙.spec 的 icon=）与运行时窗口图标
（Juanzhi_Desktop.py 的 root.iconbitmap）都用它，不需要额外的 PNG/SVG。

每一帧按 8 倍超采样再 LANCZOS 缩回，16 px 也保持边缘干净。

用法： python tools/make_icon.py
输出： assets/deshelf.ico
"""
import os

from PIL import Image, ImageDraw

# ---------------- 调色板 ----------------
BG = "#16212B"        # 墨黛：近黑的冷调，浅色桌面和深色任务栏上都立得住
PAPER = "#F6F1E6"     # 纸白：被抽出的那一本，全图最亮，抢第一眼
ACCENT = "#C1443A"    # 朱砂：只用在书签一处（对墨黛底对比度 3.2:1）
MUTED = "#6E767B"     # 淡墨：架板与架上其余的卷帙，退到背景层

# ---------------- 几何（24 网格单位） ----------------
GROUND_R = 5.2        # 底板圆角 ≈ 边长 22%，接近 Windows 磁贴观感
SHELF = (3.0, 18.9, 18.0, 1.5)   # 架板：x, y, 宽, 高（左右各留 3.0 安全边）
BOOK_R = 0.6
BOOKS = [                       # 架上两本：同高、紧邻，读作一排书脊而不是柱状图
    (4.8, 7.9, 3.7, 11.0),
    (8.7, 7.9, 3.7, 11.0),
]
PULL = (15.4, 4.3, 4.2, 13.0)   # 被抽出的一本：更高、整本抬离架板 1.6
PULL_R = 0.8
MARK = (16.6, 4.3, 1.8, 4.6)    # 朱砂书签：贴在书的上缘
MARK_R = 0.5
MARK_NOTCH = 1.1                # 书签底端的 V 形缺口（大尺寸才看得见）

OUT_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "assets", "deshelf.ico")
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)
SS = 8  # 超采样倍数


def _render(size):
    n = size * SS
    k = n / 24.0  # 一个网格单位折合多少像素

    def box(rect):
        x, y, w, h = rect
        return [x * k, y * k, (x + w) * k, (y + h) * k]

    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, n, n], radius=GROUND_R * k, fill=BG)

    d.rounded_rectangle(box(SHELF), radius=SHELF[3] / 2 * k, fill=MUTED)
    for b in BOOKS:
        d.rounded_rectangle(box(b), radius=BOOK_R * k, fill=MUTED)

    d.rounded_rectangle(box(PULL), radius=PULL_R * k, fill=PAPER)

    mx, my, mw, mh = MARK
    d.rounded_rectangle(box(MARK), radius=MARK_R * k, fill=ACCENT)
    d.polygon([(mx * k, (my + mh) * k),
               ((mx + mw) * k, (my + mh) * k),
               ((mx + mw / 2) * k, (my + mh - MARK_NOTCH) * k)], fill=PAPER)

    return img.resize((size, size), Image.LANCZOS)


def main():
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)

    frames = {s: _render(s) for s in ICO_SIZES}
    frames[256].save(OUT_PATH, format="ICO",
                     sizes=[(s, s) for s in ICO_SIZES],
                     append_images=[frames[s] for s in ICO_SIZES if s != 256])
    print("icon ->", OUT_PATH)


if __name__ == "__main__":
    main()
