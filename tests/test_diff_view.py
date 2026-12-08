"""DiffView：行号推导、块头、整行底色和行内差异高亮。"""

from __future__ import annotations

from PySide6.QtGui import QColor, QTextFormat
from PySide6.QtWidgets import QApplication, QLabel
from pytestqt.qtbot import QtBot

from psi6.theme.apply import apply_theme
from psi6.theme.colors import mix_hex
from psi6.theme.tokens import Tokens
from psi6.ui.diff_view import DiffView

ROWS = [
    ("@", "@@ -10,2 +10,3 @@ def run"),
    (" ", "same()"),
    ("-", "value = 1"),
    ("+", "value = 2"),
    ("+", "print(value)"),
]


def _view(qtbot: QtBot, rows: list[tuple[str, str]] | None = None) -> DiffView:
    view = DiffView()
    qtbot.addWidget(view)
    view.resize(420, 260)
    view.set_lines(ROWS if rows is None else rows)
    return view


def _line_selections(view: DiffView) -> list:
    return [
        selection
        for selection in view.extraSelections()
        if selection.format.property(QTextFormat.Property.FullWidthSelection)
    ]


def _span_selections(view: DiffView) -> list:
    return [
        selection
        for selection in view.extraSelections()
        if not selection.format.property(QTextFormat.Property.FullWidthSelection)
    ]


def _tint(semantic: str, tokens: Tokens, amount: float) -> str:
    color = getattr(tokens, semantic)
    return QColor(mix_hex(color, tokens.color_surface, amount)).name()


def test_line_numbers_follow_hunk_headers(qapp: QApplication, qtbot: QtBot) -> None:
    view = _view(qtbot)
    assert view.rows() == ROWS
    # 块头把两侧接回 10；上下文两边都进位，删除只推旧号，新增只推新号。
    assert view.old_numbers() == [None, 10, 11, None, None]
    assert view.new_numbers() == [None, 10, None, 11, 12]


def test_added_and_removed_lines_are_tinted_full_width(qapp: QApplication, qtbot: QtBot) -> None:
    view = _view(qtbot)
    tokens = Tokens.light()
    lines = _line_selections(view)
    # 块头、删除、两条新增；上下文不着色。
    assert len(lines) == 4
    assert [s.format.background().color().name() for s in lines] == [
        QColor(tokens.color_sunken).name(),
        _tint("color_danger", tokens, 0.90),
        _tint("color_success", tokens, 0.90),
        _tint("color_success", tokens, 0.90),
    ]
    assert lines[1].format.foreground().color().name() == QColor(tokens.color_danger).name()
    assert lines[2].format.foreground().color().name() == QColor(tokens.color_success).name()


def test_paired_lines_highlight_the_changed_span(qapp: QApplication, qtbot: QtBot) -> None:
    view = _view(qtbot, [("-", "value = 1"), ("+", "value = 2")])
    spans = _span_selections(view)
    assert [selection.cursor.selectedText() for selection in spans] == ["1", "2"]
    tokens = Tokens.light()
    assert [s.format.background().color().name() for s in spans] == [
        _tint("color_danger", tokens, 0.68),
        _tint("color_success", tokens, 0.68),
    ]


def test_clear_resets_text_numbers_and_selections(qapp: QApplication, qtbot: QtBot) -> None:
    view = _view(qtbot)
    assert not view._gutter.isHidden()

    view.clear()
    assert view.toPlainText() == ""
    assert view.rows() == []
    assert view.old_numbers() == []
    assert view.extraSelections() == []
    assert view._gutter.isHidden()


def test_long_patches_keep_one_text_view(qapp: QApplication, qtbot: QtBot) -> None:
    rows = [(" ", f"line {number}") for number in range(1500)]
    rows.extend([("-", "old"), ("+", "new")])
    view = _view(qtbot, rows)

    assert view.blockCount() == 1502
    assert view.findChildren(QLabel) == []
    # 两条整行底色加两个行内高亮，没有逐行控件。
    assert len(_line_selections(view)) == 2
    assert len(_span_selections(view)) == 2


def test_theme_switch_recolors_rows(qapp: QApplication, qtbot: QtBot) -> None:
    apply_theme(qapp, Tokens.light())
    view = _view(qtbot)
    apply_theme(qapp, Tokens.dark())

    dark = Tokens.dark()
    colors = [selection.format.background().color().name() for selection in _line_selections(view)]
    assert _tint("color_danger", dark, 0.90) in colors
    assert _tint("color_success", dark, 0.90) in colors
    assert QColor(dark.color_sunken).name() in colors
