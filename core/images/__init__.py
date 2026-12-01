# -*- coding: utf-8 -*-
"""core.images —— 插图与图片处理子系统。

职责
    net    HTTP 底层（超时/重试/体积上限/URL 补全）；
    codec  图像字节工具（格式识别、MIME 对照、转 JPEG、封面缩放）；
    links  正文里的插图链接识别与规范化；
    download 预取、校验、下载落盘（001.jpg 这类顺序编号）。

不负责
    正文清洗与分章判据；也不决定什么时候联网（由界面选项与 aio 编排决定）。

依赖
    net 只依赖 core.base；links / codec 依赖 net 与规则层；download 依赖前三者与
    core.tasks 的任务预算。全部网络调用都是阻塞实现，异步版在 core.aio。

公开符号
    （无）本文件不 re-export，按需从具体模块导入。

维护提示
    网络相关的新参数请加到 net 并保留「单条硬上限」语义：否则一条慢链接就能
    把整批下载拖到超时；codec 里所有 PIL 用法必须能在没有 Pillow 时降级。
"""
