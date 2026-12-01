# -*- coding: utf-8 -*-
"""core.cleaning —— 正文清洗子系统。

职责
    rules 是数据层（正则表、规则清单、默认勾选、繁简对照表）；
    para / dedupe / ads 各自实现一类单条规则；pipeline 是唯一编排入口 clean_text。

不负责
    章节切分与校验（core.chapters）、图片联网（core.images）、界面提示。

依赖
    本包只依赖 core.base / core.titles 与标准库；被 core.aio、core.scan、
    core.chapters 等上层使用；core 内部的横切层 aio 最后才引用它。

公开符号
    （无）本文件刻意不 re-export 任何符号：请按需从具体模块显式导入，
    避免子包变成第二个万能门面、让依赖关系重新糊成一片。

维护提示
    新增一类清洗规则时：数据放 rules，单条实现放 para/dedupe/ads 之一，
    再在 pipeline 的规则分派里挂上；三处不同步会导致「勾了规则但没生效」。
"""
