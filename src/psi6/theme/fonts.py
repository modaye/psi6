"""字体：由 token 生成 QFont，并登记主题自带的字体文件。"""

from __future__ import annotations

import re

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

from psi6.theme.tokens import Tokens

_FAMILY_RE = re.compile(r'"[^"]*"|\'[^\']*\'|[^,]+')


def font_families(declaration: str) -> list[str]:
    """把 ``"A", "B", sans-serif`` 拆成 Qt 用的字体族回退列表。"""

    return [item.strip().strip("\"'") for item in _FAMILY_RE.findall(declaration) if item.strip()]


def build_font(tokens: Tokens) -> QFont:
    """由 ``font_family`` / ``font_size`` / ``font_weight_body`` 造应用字体。

    ``font_size`` 是像素，直接用 ``setPixelSize``。字重也写进 ``QFont``：全局
    QSS 不再用通用 ``QWidget`` 规则重写字体，字号/字重都靠应用字体继承。
    """

    font = QFont()
    families = font_families(tokens.font_family)
    if families:
        font.setFamilies(families)
    font.setPixelSize(max(1, int(tokens.font_size)))
    # CSS 字重收成 Qt 的百位枚举（450 -> Medium），避免非法枚举值直接抛错。
    step = max(100, min(900, round(int(tokens.font_weight_body) / 100) * 100))
    font.setWeight(QFont.Weight(step))
    return font


_FONT_FILES_KEY = "psi6LoadedFontFiles"


def register_font_files(app: QApplication, files: tuple[str, ...]) -> list[str]:
    """把主题自带的字体文件登记进 ``QFontDatabase``，同一套文件只登记一次。

    返回本次新登记的字体族名；文件无效时静默跳过，不影响其他字体。
    """

    if not files:
        return []
    key = "\n".join(files)
    if app.property(_FONT_FILES_KEY) == key:
        return []
    loaded: list[str] = []
    for path in files:
        font_id = QFontDatabase.addApplicationFont(str(path))
        if font_id != -1:
            loaded.extend(QFontDatabase.applicationFontFamilies(font_id))
    app.setProperty(_FONT_FILES_KEY, key)
    return loaded
