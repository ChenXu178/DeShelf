# -*- coding: utf-8 -*-
"""core.chapters —— 章节子系统。

职责
    numbering 中文数字与章号解析；split 按规则切章（含原文行号定位）；
    manual 手工章节记录与原文行定位；check 层级推断、校验与章节树/目录节点。

不负责
    清洗正文（core.cleaning）、导出文件（core.export）、界面上的列表与跳转。

依赖
    titles 提供「什么算标题」的统一判据；check 依赖 numbering 与 core.base 的转义；
    export.epub 反过来依赖本包的 chapter_toc_nodes（导出层在上，方向单向）。

公开符号
    （无）本文件不 re-export，按需从具体模块导入。

维护提示
    分章结果里的行号必须始终指「原文行」，清洗后行号的换算是 pipeline 的 src
    映射负责的；两套坐标混用会让跳转落到别的行。
"""
