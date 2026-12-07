"""导航标签的选中墨色只跟着当前项，由标签自己的属性驱动。"""

from __future__ import annotations

from PySide6.QtWidgets import QLabel
from pytestqt.qtbot import QtBot

from psi6.theme.apply import psi6_button_stylesheet
from psi6.theme.tokens import Tokens
from psi6.ui.app_shell import AppShell, NavDestination


def _nav_css(tokens: Tokens | None = None) -> str:
    return psi6_button_stylesheet("psi6NavItem", tokens or Tokens.light(), focus_ring=False)


def test_checked_descendant_selector_is_gone() -> None:
    """后代选择器里的 ``:checked`` 对每一项都成立，不能用来区分选中。"""

    assert "QPushButton:checked QLabel#psi6NavLabel" not in _nav_css()


def test_selected_label_uses_text_ink() -> None:
    tokens = Tokens.light()
    css = _nav_css(tokens)
    marker = 'QLabel#psi6NavLabel[psi6Selected="on"]'
    assert marker in css
    rule = css[css.index(marker) :]
    rule = rule[: rule.index("}")]
    assert f"color: {tokens.color_text};" in rule
    assert f"font-weight: {tokens.font_weight_title};" in rule


def test_nav_label_ink_follows_selection(qtbot: QtBot) -> None:
    shell = AppShell(
        [
            NavDestination("a", "甲", "grid"),
            NavDestination("b", "乙", "film"),
        ]
    )
    shell.add_page("a", QLabel("a"))
    shell.add_page("b", QLabel("b"))
    qtbot.addWidget(shell)
    first = shell.sidebar._buttons["a"].findChild(QLabel, "psi6NavLabel")
    second = shell.sidebar._buttons["b"].findChild(QLabel, "psi6NavLabel")
    assert first is not None and second is not None
    assert first.property("psi6Selected") == "on"
    assert second.property("psi6Selected") == "off"
    shell.show_page("b")
    assert first.property("psi6Selected") == "off"
    assert second.property("psi6Selected") == "on"
    shell.show_page("a")
    assert first.property("psi6Selected") == "on"
    assert second.property("psi6Selected") == "off"
