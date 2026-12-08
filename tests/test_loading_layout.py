"""加载态：圆弧与文字作为一个整体居中。"""

from __future__ import annotations

from PySide6.QtWidgets import QStyle, QStyleOptionButton
from pytestqt.qtbot import QtBot

from psi6.theme.apply import (
    LOAD_MARK_GAP,
    LOAD_MARK_SIZE,
    build_stylesheet,
    psi6_button_stylesheet,
)
from psi6.theme.tokens import Tokens
from psi6.ui.buttons import primary_button, set_loading

_MARK = "_psi6_load_mark"


def test_loading_reserves_one_mark_slot() -> None:
    """加载态的左侧内边距 = 右侧基础内边距 + 圆弧槽位，整组才有对称空间。"""

    tokens = Tokens.light().resolve_states()
    slot = LOAD_MARK_SIZE + LOAD_MARK_GAP
    for kind, base_pad in (
        ("psi6Primary", tokens.space_md),
        ("psi6Danger", tokens.space_md),
        ("psi6Ghost", tokens.space_md),
        ("psi6Link", tokens.space_sm),
    ):
        css = psi6_button_stylesheet(kind, tokens)
        block = css.split('QPushButton[psi6Loading="true"]', 1)[1].split("}", 1)[0]
        assert f"padding-left: {base_pad + slot}px" in block, kind
    base = build_stylesheet(tokens)
    base_block = base.split("QPushButton {", 1)[1].split("}", 1)[0]
    assert f"padding: 0 {tokens.space_md}px" in base_block


def test_loading_group_is_centered(qtbot: QtBot) -> None:
    for text in ("保存", "载入更长的任务名"):
        button = primary_button(text)
        qtbot.addWidget(button)
        button.resize(181, 32)
        button.show()
        qtbot.wait(10)
        set_loading(button, True)
        mark = getattr(button, _MARK)
        assert mark.isVisible()
        assert mark.width() == LOAD_MARK_SIZE

        slot = mark.width() + LOAD_MARK_GAP
        text_width = button.fontMetrics().horizontalAdvance(text)
        pair_center = mark.x() + (slot + text_width) / 2
        assert abs(pair_center - button.width() / 2) <= 1, text
        assert abs(mark.y() + mark.height() / 2 - button.height() / 2) <= 1, text

        set_loading(button, False)
        qtbot.wait(10)


def test_loading_mark_hugs_the_styled_text(qtbot: QtBot) -> None:
    """圆弧右缘到文字左缘正好一个间隙，说明 QSS 预留与绘制位置一致。"""

    text = "保存"
    button = primary_button(text)
    qtbot.addWidget(button)
    button.resize(150, 32)
    button.show()
    qtbot.wait(10)
    set_loading(button, True)
    mark = getattr(button, _MARK)

    option = QStyleOptionButton()
    option.initFrom(button)
    option.text = text
    contents = button.style().subElementRect(
        QStyle.SubElement.SE_PushButtonContents, option, button
    )
    text_width = button.fontMetrics().horizontalAdvance(text)
    text_left = contents.left() + (contents.width() - text_width) / 2
    gap = text_left - (mark.x() + mark.width())
    assert abs(gap - LOAD_MARK_GAP) <= 1.5
