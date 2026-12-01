# -*- coding: utf-8 -*-
"""core.store

职责
    持久化：目录索引文件、用户配置、清洗规则包的导入导出。
不负责
    不缓存界面状态、不写导出文件。
依赖
    依赖 core.base 的路径常量与 clean_skip_lines 规整。
公开符号
    RULES_PACK_FORMAT、RULES_PACK_VERSION、compile_custom、export_rules_pack、parse_rules_pack、load_rules_pack、save_rules_pack、custom_to_text、text_to_custom、index_path、load_index、save_index、load_config、save_config
维护提示
    索引与配置都做了坏数据兜底（读到脏字段就当没有，不抛异常）；规则包格式版本号 RULES_PACK_VERSION 决定能否回读旧文件。
"""

import json
import os
import re
from .base import APP_CN, APP_EN, APP_VER, CONFIG_PATH, INDEX_NAME, clean_skip_lines
from .cleaning.rules import RULES


RULES_PACK_FORMAT = "deshelf-rules"


RULES_PACK_VERSION = 1


def compile_custom(rules):
    """把自定义规则编译成 [(正则, 动作, 说明)]，无效项直接跳过（不抛异常）。

    动作：drop = 命中就删掉整行；cut = 只删掉命中的片段，其余保留。
    说明用于「清洗内容汇总」标清理原因：规则有名字就用名字，没有就用正则本身。
    """
    out = []
    for r in rules or []:
        if not isinstance(r, dict):
            continue
        if r.get("enabled") is False:
            continue
        pat = (r.get("pattern") or "").strip()
        if not pat:
            continue
        flags = 0
        if "i" in (r.get("flags") or ""):
            flags |= re.I
        if "m" in (r.get("flags") or ""):
            flags |= re.M
        note = (r.get("name") or "").strip() or pat
        try:
            out.append((re.compile(pat, flags),
                        "cut" if r.get("action") == "cut" else "drop",
                        note[:60]))
        except re.error:
            continue
    return out


def export_rules_pack(enabled, custom, name=""):
    """把当前规则状态打包成可分享的 dict（内置开关 + 自定义规则）。"""
    ids = set(enabled or [])
    builtin = [r["id"] for r in RULES if r["id"] in ids]
    return {
        "format": RULES_PACK_FORMAT,
        "version": RULES_PACK_VERSION,
        "name": name or "我的清洗规则",
        "app": APP_CN + " " + APP_EN + " " + APP_VER,
        "builtin": builtin,
        "custom": [dict(r) for r in (custom or []) if isinstance(r, dict)],
    }


def parse_rules_pack(data):
    """校验并解析规则包，返回 (builtin_ids, custom_list, name)。

    只认 deshelf-rules；内置 id 不认识的忽略，避免旧包在新版里报错。
    """
    if not isinstance(data, dict):
        raise ValueError("规则包内容不是 JSON 对象")
    if data.get("format") != RULES_PACK_FORMAT:
        raise ValueError("不是卷帙规则包：缺少 format=%s" % RULES_PACK_FORMAT)
    known = set(r["id"] for r in RULES)
    ids = [i for i in (data.get("builtin") or []) if i in known]
    cust = []
    bad = 0
    for r in (data.get("custom") or []):
        if not isinstance(r, dict):
            bad += 1
            continue
        if not (r.get("pattern") or "").strip():
            bad += 1
            continue
        try:
            re.compile(r["pattern"])
        except re.error:
            bad += 1
            continue
        item = {"name": str(r.get("name") or "")[:40],
                "pattern": r["pattern"],
                "action": "cut" if r.get("action") == "cut" else "drop",
                "flags": "".join(c for c in str(r.get("flags") or "") if c in "im"),
                "enabled": r.get("enabled") is not False}
        cust.append(item)
    return ids, cust, str(data.get("name") or ""), bad


def load_rules_pack(path):
    """从文件读规则包，返回 (builtin_ids, custom_list, name, bad)。"""
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        raise ValueError("读不了规则包：%s" % e)
    return parse_rules_pack(data)


def save_rules_pack(path, enabled, custom, name=""):
    """把当前规则勾选 + 自定义规则写成一个规则包文件（UTF-8，缩进 1）。

    path     目标文件；已存在则整体覆盖。
    enabled  勾选的规则 id 列表（顺序即界面顺序，写进包里保持可读）。
    custom   自定义规则 [{action, re, note, flags, enabled}]，允许为空。
    name     规则包名字，可为空（空则读回时按文件名显示）。
    返回     写入的路径（便于调用方直接写日志）。
    副作用   写盘；OSError 直接抛给调用方（规则包是用户显式操作，失败必须提示）。
    """
    pack = export_rules_pack(enabled, custom, name)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(pack, f, ensure_ascii=False, indent=1)
    return path


def custom_to_text(custom):
    """把自定义规则写成一行一条的文本，方便用户直接编辑和分享。

    格式：`动作||正则||说明`（说明可空）。动作 drop = 整行删除，cut = 只删命中片段；
    想忽略大小写写成 `drop i`；行首加 # 表示这条临时停用。
    用 || 而不是空格分隔，是为了正则里的前导空格、制表符能原样往返。
    """
    lines = ["# 每行一条：动作||正则||说明（说明可空）",
             "# drop = 整行删除，cut = 只删掉命中的片段；忽略大小写写成 drop i",
             "# 行首加 # 表示这条暂时不用"]
    for r in custom or []:
        if not isinstance(r, dict):
            continue
        act = "cut" if r.get("action") == "cut" else "drop"
        fl = "".join(c for c in str(r.get("flags") or "") if c in "im")
        if fl:
            act += " " + fl
        if r.get("enabled") is False:
            act = "#" + act
        lines.append("%s||%s||%s" % (act, r.get("pattern", ""), r.get("name", "")))
    return "\n".join(lines) + "\n"


def text_to_custom(text):
    """把上面那种文本解析回规则列表；坏行跳过并计数，返回 (rules, skipped)。"""
    rules = []
    bad = 0
    for ln in (text or "").splitlines():
        raw = ln.rstrip()
        if not raw.strip():
            continue
        enabled = True
        if raw.lstrip().startswith("#"):
            trial = raw.lstrip()[1:].lstrip()
            # 只有「#drop||…」这种才是被停用的规则，普通注释行一律跳过
            if re.match(r"^(drop|cut)(?:\s+[imsx]{1,3})?\|\|", trial, re.I):
                enabled = False
                raw = trial
            else:
                continue            # 纯注释行
        raw = raw.strip()
        if "||" in raw:
            parts = raw.split("||")
            head = parts[0].strip()
            pat = parts[1] if len(parts) > 1 else ""
            note = parts[2].strip() if len(parts) > 2 else ""
        else:
            # 手写兼容：`drop 正则`，正则里的空格会被吃掉，建议用 ||
            m = re.match(r"^(drop|cut)\b\s*(.*)$", raw, re.I)
            if not m:
                bad += 1
                continue
            head, pat, note = m.group(1), m.group(2), ""
        m2 = re.match(r"^(drop|cut)(?:\s+([imsx]{1,3}))?$", head, re.I)
        if not m2 or not pat.strip():
            bad += 1
            continue
        try:
            re.compile(pat)
        except re.error:
            bad += 1
            continue
        rules.append({"name": note.strip()[:40], "pattern": pat,
                      "action": m2.group(1).lower(),
                      "flags": (m2.group(2) or "").lower(),
                      "enabled": enabled})
    return rules, bad


def index_path(root):
    """书库索引文件的路径（root 下固定叫 INDEX_NAME，不保证文件存在）。"""
    return os.path.join(root, INDEX_NAME)


def load_index(root):
    """读目录下的索引缓存；文件不存在/内容坏了就当没有（返回 {}）。

    顺手把每本书的「排除清洗」行号（clean_skip）收拾干净：索引可能被手改，
    也可能留着旧版本的脏记录，这里统一去重、丢坏值，读进来的书立刻可用。
    """
    p = index_path(root)
    if not os.path.exists(p):
        return {}
    try:
        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (ValueError, OSError):
        return {}
    if not isinstance(data, dict):
        return {}
    for b in data.get("books") or ():
        if not isinstance(b, dict) or "clean_skip" not in b:
            continue
        skip = clean_skip_lines(b.get("clean_skip"))
        if skip:
            b["clean_skip"] = skip
        else:
            b.pop("clean_skip", None)
    return data


def save_index(root, data):
    """把索引写成 root 下的 JSON（整体覆盖，非原子写）。

    root  书库目录；目录不可写时返回 False 而不是抛异常 —— 索引只是缓存，
          丢了下次扫描能重建，不值得让一次导出因此失败。
    data  {"root":…, "books":[…], "chap_re":…}；原子性靠调用方「先算好再写」。
    返回  True=写成功；False=磁盘满/只读/路径不可用。
    """
    try:
        with open(index_path(root), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        return True
    except OSError:
        return False


def load_config():
    """读用户配置（~/.deshelf_config.json）；缺失或损坏一律返回 {}。

    损坏时静默回退到默认值而不是弹窗：配置只是「上次用的目录/语言」这类偏好，
    读不出来不该挡住程序启动。
    """
    if not os.path.exists(CONFIG_PATH):
        return {}
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (ValueError, OSError):
        return {}


def save_config(cfg):
    """写用户配置；写不进去（只读家目录、磁盘满）静默忽略。

    cfg 是完整配置字典（调用方负责合并旧值），这里不做字段校验。
    """
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=1)
    except OSError:
        pass
