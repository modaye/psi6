"""页头的品牌行：官方标志和项目名排成一行，标志按高度等比显示。"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtGui import QColor, QPixmap
from pytestqt.qtbot import QtBot

from psi6.ui.brand import BrandMark
from psi6.ui.chrome import PageHeader
from psi6.ui.icon import Icon


def _logo(tmp_path: Path) -> str:
    svg = tmp_path / "logo.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 16 70 34">'
        '<rect x="0" y="16" width="70" height="34" fill="#fd5108"/></svg>',
        encoding="utf-8",
    )
    return str(svg)


def test_logo_sits_left_of_project_name(qtbot: QtBot, tmp_path: Path) -> None:
    header = PageHeader("租金收入明细", eyebrow="LEASE INCOME ToD", logo=_logo(tmp_path))
    qtbot.addWidget(header)
    mark = header.findChild(BrandMark)
    assert mark is not None
    pix = mark.pixmap()
    ratio = max(1.0, pix.devicePixelRatioF())
    # 70×34 的横版标志按 18px 高缩放，宽度随比例（37px），不压成方块。
    assert (round(pix.width() / ratio), round(pix.height() / ratio)) == (37, 18)
    assert not header._eyebrow.isHidden()
    assert header.findChild(Icon) is None


def test_logo_wins_over_icon(qtbot: QtBot, tmp_path: Path) -> None:
    header = PageHeader("标题", icon="grid", eyebrow="PROJECT", logo=_logo(tmp_path))
    qtbot.addWidget(header)
    assert header.findChild(Icon) is None
    assert header.findChild(BrandMark) is not None


def test_icon_only_header_keeps_line_icon(qtbot: QtBot) -> None:
    header = PageHeader("标题", eyebrow="COMPONENTS", icon="grid")
    qtbot.addWidget(header)
    assert header.findChild(BrandMark) is None
    assert header.findChild(Icon) is not None


def test_pixmap_logo_is_scaled_by_height(qtbot: QtBot) -> None:
    source = QPixmap(60, 30)
    source.fill(QColor("#fd5108"))
    header = PageHeader("标题", eyebrow="PROJECT", logo=source)
    qtbot.addWidget(header)
    mark = header.findChild(BrandMark)
    assert mark is not None
    pix = mark.pixmap()
    ratio = max(1.0, pix.devicePixelRatioF())
    assert (round(pix.width() / ratio), round(pix.height() / ratio)) == (36, 18)


def test_missing_logo_file_raises(qtbot: QtBot, tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="品牌图标文件不存在"):
        PageHeader("标题", eyebrow="PROJECT", logo=str(tmp_path / "missing.svg"))
