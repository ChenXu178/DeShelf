# -*- coding: utf-8 -*-
"""core.export —— 导出子系统。

职责
    naming 书名占位符与非法字符处理；txt 合并/分章 TXT 落盘；
    epub 用标准库 zipfile 手写 EPUB 3（nav + NCX 双份目录）；
    summary 生成「清洗内容汇总.txt」。

不负责
    清洗与分章本身（只在需要时调用 chapters/check 取目录节点）；
    界面上的导出选项与进度（jzui.app.export 负责编排与展示）。

依赖
    依赖 core.base 的转义与写盘、core.chapters.check 的目录节点、
    core.images 的插图信息、core.theme 的 CSS；不允许反向依赖 jzui。

公开符号
    （无）本文件不 re-export，按需从具体模块导入。

维护提示
    EPUB 内部的 uid 与 dcterms:modified 每次生成都会变，逐字节比对时先归一化；
    写盘一律 UTF-8，章节树报告沿用 CRLF（与记事本习惯一致）。
"""
