"""控件内的指示器墨色：勾、减号与开关滑块。"""

from __future__ import annotations

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QVBoxLayout, QWidget
from pytestqt.qtbot import QtBot

from psi6.theme import Tokens
from psi6.theme.apply import apply_theme
from psi6.theme.chrome import cache_dir, chrome_images
from psi6.ui.switch import Switch


def test_on_control_falls_back_to_on_primary() -> None:
    tokens = Tokens.light().resolve_states()
    assert tokens.color_on_control == tokens.color_on_primary


def test_check_and_minus_use_on_control() -> None:
    tokens = Tokens.light().overlay({"color_on_control": "#123456"}).resolve_states()
    images = chrome_images(tokens)
    for key in ("check_on", "minus_on"):
        name = images[key].split(":", 1)[1]
        markup = (cache_dir() / name).read_text(encoding="utf-8")
        assert "#123456" in markup, key


def test_switch_thumb_uses_on_control(qtbot: QtBot, qapp) -> None:
    apply_theme(qapp, Tokens.light().overlay({"color_on_control": "#12ff34"}))
    host = QWidget()
    layout = QVBoxLayout(host)
    switch = Switch(checked=True)
    layout.addWidget(switch)
    qtbot.addWidget(host)
    host.show()
    qtbot.waitExposed(host)

    image = switch.grab().toImage()
    target = QColor("#12ff34")
    hits = sum(
        image.pixelColor(x, y) == target
        for y in range(image.height())
        for x in range(image.width())
    )
    assert hits > 0
