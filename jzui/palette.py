# -*- coding: utf-8 -*-
"""jzui.palette

职责
    界面配色、字体与品牌常量：所有颜色值的唯一出处；浅色/深色主题切换的入口。
不负责
    不建控件、不画样式（ttk 样式表在 jzui/app/layout.py）。
依赖
    只依赖 core 的应用标识；被 jzui 全部界面模块读取。
公开符号
    APP_CN、APP_EN、APP_VER、AUTHOR、
    THEME_AUTO/THEME_LIGHT/THEME_DARK、apply_theme、preference、current_theme、effective_theme、menu_kwargs、
    BG、CARD、FIELD、LINE、MAT_BG、MAT_LINE、INK、MUTED、BLUE、BLUE_D、
    GREEN、GREEN_D、GREEN_BTN、GREEN_BTN_D、RED、HOVER、PRESS、PAPER、
    FONT、FONT_S、FONT_B、MONO
维护提示
    颜色以 _Color 对象导出，tkinter 取值时自动转成当前主题对应的色值；
    新增颜色请同时写进 _LIGHT 和 _DARK 两张表。改色值请保持按钮文字与底色的对比度。
"""

import os

import core

APP_CN = core.APP_CN
APP_EN = core.APP_EN
APP_VER = core.APP_VER
AUTHOR = "© 永远的兰兰 · Lanlan Eternal"

THEME_AUTO = "auto"
THEME_LIGHT = "light"
THEME_DARK = "dark"

# 浅色：沿用原有色值，保证未切主题时界面逐像素不变。
_LIGHT = {
    "BG": "#F5F6F8",
    "CARD": "#FFFFFF",
    "FIELD": "#FFFFFF",
    "LINE": "#D3D8DE",
    "MAT_BG": "#E4E8ED",
    "MAT_LINE": "#AEB7C2",
    "INK": "#232629",
    "MUTED": "#5F6670",
    "MUTED_2": "#777777",
    "MUTED_3": "#666666",
    "DISABLED_FG": "#A8ADB4",
    "BLUE": "#2F6FB0",
    "BLUE_D": "#24598F",
    "GREEN": "#2E8B57",
    "GREEN_D": "#237043",
    "GREEN_BTN": "#2A804F",
    "GREEN_BTN_D": "#22703F",
    "RED": "#C0392B",
    "HOVER": "#E8EBEF",
    "PRESS": "#DDE2E7",
    "BTN_BG": "#E9EEF4",
    "BTN_BORDER": "#C0CBD6",
    "BTN_DISABLED": "#F2F3F5",
    "BTN_PRESSED": "#D2DCE7",
    "BTN_ACTIVE": "#DEE6EF",
    "BTN_ACTIVE_BORDER": "#A9B8C7",
    "ON_ACCENT": "#FFFFFF",
    "ON_ACCENT_DISABLED": "#F0F2F4",
    "ON_GO": "#FFFFFF",
    "SOFT_BG": "#D7E6F8",
    "SOFT_FG": "#174D85",
    "SOFT_BORDER": "#9DC0E4",
    "SOFT_DISABLED": "#EDF1F5",
    "SOFT_PRESSED": "#BCD4EF",
    "SOFT_ACTIVE": "#C8DEF6",
    "SOFT_DISABLED_FG": "#9BAAB8",
    "SOFT_ACTIVE_BORDER": "#7FA9D6",
    "TAB_BG": "#E9EDF2",
    "TAB_ACTIVE": "#F1F4F8",
    "TAB_FG": "#5F6670",
    "HEAD_BG": "#E7EAED",
    "HEAD_FG": "#3C4147",
    "HEAD_ACTIVE": "#DFE3E7",
    "SELECT_BG": "#D6E4F2",
    "TROUGH": "#EBEEF2",
    "SCROLL_BG": "#D3D7DC",
    "SCROLL_ACTIVE": "#C3C8CE",
    "PAPER": "#FFFFFF",
    "SUCCESS": "#2E7D32",
    "WARN": "#C05621",
    "ROW_NUM": "#A8ADB4",
    "HIT_BG": "#FFEFB8",
    "HIT_CUR_BG": "#FFC24D",
}

# 深色：不是简单反色，而是按「底层-卡片-输入-描边」四层重新配过，
# 保证卡片能从窗口底色里浮出来、描边在暗背景上仍看得见。
_DARK = {
    "BG": "#14171A",
    "CARD": "#1D2126",
    "FIELD": "#12161A",
    "LINE": "#343B44",
    "MAT_BG": "#101317",
    "MAT_LINE": "#3D4651",
    "INK": "#E6EAF0",
    "MUTED": "#A3ADB8",
    "MUTED_2": "#8E98A3",
    "MUTED_3": "#87919C",
    "DISABLED_FG": "#6B747D",
    "BLUE": "#5AA9E6",
    "BLUE_D": "#3E8CC7",
    "GREEN": "#5BC98A",
    "GREEN_D": "#3FA46E",
    "GREEN_BTN": "#2E8B62",
    "GREEN_BTN_D": "#23704C",
    "RED": "#FF7B72",
    "HOVER": "#2F3740",
    "PRESS": "#39434D",
    "BTN_BG": "#2A3139",
    "BTN_BORDER": "#414B56",
    "BTN_DISABLED": "#242A30",
    "BTN_PRESSED": "#39434E",
    "BTN_ACTIVE": "#333C45",
    "BTN_ACTIVE_BORDER": "#52606E",
    "ON_ACCENT": "#0B1620",
    "ON_ACCENT_DISABLED": "#B9C2CB",
    "ON_GO": "#FFFFFF",
    "SOFT_BG": "#253C50",
    "SOFT_FG": "#A9D8FF",
    "SOFT_BORDER": "#3E6484",
    "SOFT_DISABLED": "#252B31",
    "SOFT_PRESSED": "#2E4D65",
    "SOFT_ACTIVE": "#294457",
    "SOFT_DISABLED_FG": "#6B7884",
    "SOFT_ACTIVE_BORDER": "#527DA2",
    "TAB_BG": "#262D34",
    "TAB_ACTIVE": "#303841",
    "TAB_FG": "#A3ADB8",
    "HEAD_BG": "#282F36",
    "HEAD_FG": "#CDD5DE",
    "HEAD_ACTIVE": "#323A43",
    "SELECT_BG": "#2F516E",
    "TROUGH": "#272D33",
    "SCROLL_BG": "#3C454F",
    "SCROLL_ACTIVE": "#4B5661",
    "PAPER": "#FFFFFF",
    "SUCCESS": "#63C98A",
    "WARN": "#FF9E7A",
    "ROW_NUM": "#717B85",
    "HIT_BG": "#6B5A18",
    "HIT_CUR_BG": "#A96B00",
}

_VALUES = {THEME_LIGHT: _LIGHT, THEME_DARK: _DARK}
_pref = THEME_AUTO
_current = THEME_LIGHT


class _Color:
    """动态色值：模块常量在 import 时只绑定一次，取值时才读当前主题。"""

    __slots__ = ("_name",)

    def __init__(self, name):
        self._name = name

    def __str__(self):
        return _VALUES[_current][self._name]

    def __repr__(self):
        return str(self)

    def __format__(self, spec):
        return format(str(self), spec)


BG = _Color("BG")
CARD = _Color("CARD")
FIELD = _Color("FIELD")
LINE = _Color("LINE")
MAT_BG = _Color("MAT_BG")
MAT_LINE = _Color("MAT_LINE")
INK = _Color("INK")
MUTED = _Color("MUTED")
MUTED_2 = _Color("MUTED_2")
MUTED_3 = _Color("MUTED_3")
DISABLED_FG = _Color("DISABLED_FG")
BLUE = _Color("BLUE")
BLUE_D = _Color("BLUE_D")
GREEN = _Color("GREEN")
GREEN_D = _Color("GREEN_D")
GREEN_BTN = _Color("GREEN_BTN")
GREEN_BTN_D = _Color("GREEN_BTN_D")
RED = _Color("RED")
HOVER = _Color("HOVER")
PRESS = _Color("PRESS")
BTN_BG = _Color("BTN_BG")
BTN_BORDER = _Color("BTN_BORDER")
BTN_DISABLED = _Color("BTN_DISABLED")
BTN_PRESSED = _Color("BTN_PRESSED")
BTN_ACTIVE = _Color("BTN_ACTIVE")
BTN_ACTIVE_BORDER = _Color("BTN_ACTIVE_BORDER")
ON_ACCENT = _Color("ON_ACCENT")
ON_ACCENT_DISABLED = _Color("ON_ACCENT_DISABLED")
ON_GO = _Color("ON_GO")
SOFT_BG = _Color("SOFT_BG")
SOFT_FG = _Color("SOFT_FG")
SOFT_BORDER = _Color("SOFT_BORDER")
SOFT_DISABLED = _Color("SOFT_DISABLED")
SOFT_PRESSED = _Color("SOFT_PRESSED")
SOFT_ACTIVE = _Color("SOFT_ACTIVE")
SOFT_DISABLED_FG = _Color("SOFT_DISABLED_FG")
SOFT_ACTIVE_BORDER = _Color("SOFT_ACTIVE_BORDER")
TAB_BG = _Color("TAB_BG")
TAB_ACTIVE = _Color("TAB_ACTIVE")
TAB_FG = _Color("TAB_FG")
HEAD_BG = _Color("HEAD_BG")
HEAD_FG = _Color("HEAD_FG")
HEAD_ACTIVE = _Color("HEAD_ACTIVE")
SELECT_BG = _Color("SELECT_BG")
TROUGH = _Color("TROUGH")
SCROLL_BG = _Color("SCROLL_BG")
SCROLL_ACTIVE = _Color("SCROLL_ACTIVE")
PAPER = _Color("PAPER")
SUCCESS = _Color("SUCCESS")
WARN = _Color("WARN")
ROW_NUM = _Color("ROW_NUM")
HIT_BG = _Color("HIT_BG")
HIT_CUR_BG = _Color("HIT_CUR_BG")

FONT = ("Microsoft YaHei UI", 9)
FONT_S = ("Microsoft YaHei UI", 8)
FONT_B = ("Microsoft YaHei UI", 9, "bold")
MONO = ("Consolas", 9)


def detect_windows_theme():
    """读 Windows「应用模式」：0=深色，1=浅色；读不到一律浅色。

    老版本 Windows（无 Personalize\\AppsUseLightTheme）、非 Windows 平台、
    注册表被策略锁住等情况都会走 except，返回浅色作为安全回退。
    """
    if os.name != "nt":
        return THEME_LIGHT
    key = None
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
        value, _kind = winreg.QueryValueEx(key, "AppsUseLightTheme")
        return THEME_LIGHT if int(value) else THEME_DARK
    except Exception:
        return THEME_LIGHT
    finally:
        if key is not None:
            try:
                winreg.CloseKey(key)
            except Exception:
                pass


def effective_theme(pref=None):
    """把「自动」解析成当前实际使用的浅色/深色。"""
    p = _pref if pref is None else pref
    if p == THEME_DARK:
        return THEME_DARK
    if p == THEME_LIGHT:
        return THEME_LIGHT
    return detect_windows_theme()


def apply_theme(pref):
    """设置主题偏好并立即生效；返回实际主题（浅色或深色）。"""
    global _pref, _current
    _pref = pref if pref in (THEME_AUTO, THEME_LIGHT, THEME_DARK) else THEME_AUTO
    _current = effective_theme(_pref)
    return _current


def preference():
    return _pref


def current_theme():
    return _current


def menu_kwargs():
    """tk.Menu 的统一配色；每次调用都取当前主题的色值。"""
    return {
        "bg": str(CARD),
        "fg": str(INK),
        "activebackground": str(BLUE),
        "activeforeground": str(ON_GO),
        "disabledforeground": str(MUTED),
        "selectcolor": str(BLUE),
        "borderwidth": 0,
    }
