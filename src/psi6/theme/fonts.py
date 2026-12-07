"""字体：由 token 生成 QFont。"""

from __future__ import annotations

import re

from PySide6.QtGui import QFont

from psi6.theme.tokens import Tokens

_FAMILY_RE = re.compile(r'"[^"]*"|\'[^\']*\'|[^,]+')


def font_families(declaration: str) -> list[str]:
    """把 ``"A", "B", sans-serif`` 拆成 Qt 用的字体族回退列表。"""

    return [item.strip().strip("\"'") for item in _FAMILY_RE.findall(declaration) if item.strip()]


def build_font(tokens: Tokens) -> QFont:
    """由 ``font_family`` / ``font_size`` 造应用字体。``font_size`` 是像素，直接用 ``setPixelSize``。"""

    font = QFont()
    families = font_families(tokens.font_family)
    if families:
        font.setFamilies(families)
    font.setPixelSize(max(1, int(tokens.font_size)))
    return font
