"""品牌标记槽位：注册名、QPixmap / QIcon 与 SVG 文件。"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QIcon, QPixmap
from pytestqt.qtbot import QtBot

from psi6.ui.app_shell import NavDestination, Sidebar


def _sidebar(qtbot: QtBot) -> Sidebar:
    sidebar = Sidebar([NavDestination("home", "首页", "home")])
    qtbot.addWidget(sidebar)
    return sidebar


def test_registered_icon_name_keeps_tinted_icon(qtbot: QtBot) -> None:
    sidebar = _sidebar(qtbot)
    sidebar.set_brand("psi6", "caption", "spark")
    assert sidebar._brand_icon.name() == "spark"
    assert not sidebar._brand_icon.isHidden()
    assert sidebar._brand_image.isHidden()


def test_svg_path_renders_fixed_color_logo(qtbot: QtBot, tmp_path: Path) -> None:
    svg = tmp_path / "brand.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20" viewBox="0 0 40 20">'
        '<rect width="40" height="20" fill="#fd5108"/></svg>',
        encoding="utf-8",
    )
    sidebar = _sidebar(qtbot)
    sidebar.set_brand("PwC", "brand", str(svg))
    pix = sidebar._brand_image.pixmap()
    assert not pix.isNull()
    assert not sidebar._brand_image.isHidden()
    assert sidebar._brand_icon.isHidden()
    ratio = max(1.0, pix.devicePixelRatioF())
    assert round(pix.width() / ratio) == 24
    assert round(pix.height() / ratio) == 12
    image = pix.toImage()
    assert image.pixelColor(image.width() // 2, image.height() // 2) == QColor("#fd5108")


def test_viewbox_only_svg_keeps_aspect(qtbot: QtBot, tmp_path: Path) -> None:
    svg = tmp_path / "viewbox.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 30">'
        '<rect width="60" height="30" fill="#000000"/></svg>',
        encoding="utf-8",
    )
    sidebar = _sidebar(qtbot)
    sidebar.set_brand("PwC", "", str(svg))
    pix = sidebar._brand_image.pixmap()
    assert not pix.isNull()
    ratio = max(1.0, pix.devicePixelRatioF())
    assert (round(pix.width() / ratio), round(pix.height() / ratio)) == (24, 12)


def test_pixmap_is_scaled_with_aspect(qtbot: QtBot) -> None:
    source = QPixmap(48, 24)
    source.fill(QColor("#fd5108"))
    sidebar = _sidebar(qtbot)
    sidebar.set_brand("PwC", "", source)
    pix = sidebar._brand_image.pixmap()
    ratio = max(1.0, pix.devicePixelRatioF())
    assert (round(pix.width() / ratio), round(pix.height() / ratio)) == (24, 12)


def test_qicon_is_accepted(qtbot: QtBot) -> None:
    source = QPixmap(QSize(32, 32))
    source.fill(QColor("#000000"))
    sidebar = _sidebar(qtbot)
    sidebar.set_brand("PwC", "", QIcon(source))
    assert not sidebar._brand_image.pixmap().isNull()
    assert sidebar._brand_icon.isHidden()


def test_switching_back_to_named_icon_hides_image(qtbot: QtBot) -> None:
    source = QPixmap(24, 24)
    source.fill(QColor("#fd5108"))
    sidebar = _sidebar(qtbot)
    sidebar.set_brand("PwC", "", source)
    sidebar.set_brand("psi6", "", "spark")
    assert sidebar._brand_image.isHidden()
    assert sidebar._brand_icon.name() == "spark"
    assert not sidebar._brand_icon.isHidden()


def test_missing_file_raises(qtbot: QtBot, tmp_path: Path) -> None:
    sidebar = _sidebar(qtbot)
    with pytest.raises(FileNotFoundError, match="品牌图标文件不存在"):
        sidebar.set_brand("PwC", "", str(tmp_path / "missing.svg"))
