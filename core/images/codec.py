# -*- coding: utf-8 -*-
"""core.images.codec

职责
    图像字节工具：格式识别、MIME 对照表、统一转 JPEG、封面图缩放。
不负责
    不联网、不认识正文、不决定文件名。
依赖
    PIL 为可选延迟依赖；被 images.links / images.download / cover / export.epub 使用。
公开符号
    image_mime、prepare_cover_image
维护提示
    PIL 缺失时一律降级（保留原格式或返回 None），不能抛异常——这是「没装 Pillow 也能跑」的保证点。
"""

import io
import os
import tempfile


_IMG_MIME_BY_EXT = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
                    ".gif": "image/gif", ".webp": "image/webp", ".bmp": "image/bmp"}


_IMG_EXT_BY_MIME = {m: e for e, m in _IMG_MIME_BY_EXT.items()}


_IMG_KNOWN_EXT = tuple(_IMG_MIME_BY_EXT)


def image_mime(name):
    return _IMG_MIME_BY_EXT.get(os.path.splitext(name or "")[1].lower(), "image/jpeg")


def _sniff_image_ext(data):
    """按文件头认格式：比 Content-Type 可靠（不少站点直接返回 octet-stream）。"""
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    if data[:2] == b"BM":
        return ".bmp"
    return ""


def _to_jpeg(data, ext, quality=88):
    """jpg/jpeg/png 以外的格式（webp、gif、bmp）统一转成 jpg，返回 (字节, 后缀)。

    转换直接借用 prepare_cover_image（它内部就是 PIL 转 JPEG）；没有 Pillow 时
    它返回 None，这里就保留原格式 —— 格式支持面窄总比把图丢了强。
    """
    if ext in (".jpg", ".jpeg", ".png"):
        return data, ext
    path = None
    got = None
    try:
        fd, path = tempfile.mkstemp(suffix=ext)
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        got = prepare_cover_image(path, quality=quality)
    except Exception:
        got = None
    finally:
        if path:
            try:
                os.remove(path)
            except OSError:
                pass
    if not got:
        return data, ext
    return got[0], ".jpg"


def prepare_cover_image(path, max_side=1600, quality=88):
    """把找到的封面图统一转成 JPEG，返回 (data, name, media_type, w, h)。

    阅读器对 webp/gif/bmp 支持参差，统一 JPEG 最省事；顺带把超大图缩到
    max_side 内，免得一张封面把 epub 撑到几 MB。PIL 不可用时 jpg/png 原样嵌入。
    """
    try:
        from PIL import Image
    except Exception:
        Image = None
    if Image is not None:
        try:
            im = Image.open(path)
            im.load()
            if im.mode != "RGB":
                im = im.convert("RGB")
            w, h = im.size
            if max(w, h) > max_side:
                k = float(max_side) / max(w, h)
                im = im.resize((max(1, int(w * k)), max(1, int(h * k))),
                               Image.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=quality, optimize=True)
            return buf.getvalue(), "cover.jpg", "image/jpeg", im.size[0], im.size[1]
        except Exception:      # 打不开/存不了（文件损坏、缺解码插件）：往下走原样嵌入
            pass
    ext = os.path.splitext(path)[1].lower()
    if ext not in (".jpg", ".jpeg", ".png"):
        return None
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return None
    if not data:
        return None
    jpg = ext in (".jpg", ".jpeg")
    return (data, "cover.jpg" if jpg else "cover.png",
            "image/jpeg" if jpg else "image/png", 0, 0)
