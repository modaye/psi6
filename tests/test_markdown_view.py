"""MarkdownView：内容往返、代码着色、链接分流和换主题重新着色。"""

from __future__ import annotations

from PySide6.QtCore import QUrl
from PySide6.QtGui import QColor, QTextBlock
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from psi6.theme.apply import apply_theme
from psi6.theme.runtime import token_color
from psi6.theme.tokens import Tokens
from psi6.ui import markdown_view
from psi6.ui.markdown_view import MarkdownView

SAMPLE = """# 发布说明

正文段落，含 `inline` 代码。

```
code line
```

> 引用

[帮助](https://example.com/help)
"""


def _view(qtbot: QtBot, text: str = SAMPLE) -> MarkdownView:
    view = MarkdownView()
    qtbot.addWidget(view)
    view.resize(520, 380)
    view.set_markdown(text)
    return view


def _code_block(view: MarkdownView) -> QTextBlock:
    document = view.document()
    for number in range(document.blockCount()):
        block = document.findBlockByNumber(number)
        if block.text() == "code line":
            return block
    raise AssertionError("找不到代码块")


def _mono_from_tokens(tokens: Tokens) -> list[str]:
    parts = [part.strip().strip("\"'") for part in tokens.font_mono.split(",")]
    return [part for part in parts if part and part != "monospace"]


def test_markdown_round_trips_and_clear(qapp: QApplication, qtbot: QtBot) -> None:
    view = _view(qtbot)
    assert view.markdown() == SAMPLE
    assert "发布说明" in view.toPlainText()

    view.clear()
    assert view.markdown() == ""
    assert view.toPlainText() == ""


def test_headings_are_bold_and_code_uses_sunken_surface(qapp: QApplication, qtbot: QtBot) -> None:
    view = _view(qtbot)
    document = view.document()

    assert document.find("发布说明").charFormat().fontWeight() >= 600

    sunken = QColor(token_color("color_sunken")).name()
    block = _code_block(view)
    assert block.blockFormat().background().color().name() == sunken
    assert list(block.charFormat().fontFamilies()) == _mono_from_tokens(Tokens.light())

    inline = document.find("inline").charFormat()
    assert inline.fontFixedPitch()
    assert inline.background().color().name() == sunken


def test_links_are_themed_and_open_outside(qapp: QApplication, qtbot: QtBot, monkeypatch) -> None:
    view = _view(qtbot)
    seen: list[QUrl] = []
    monkeypatch.setattr(markdown_view, "open_url", seen.append)

    link = view.document().find("帮助").charFormat()
    assert link.foreground().color().name() == token_color("color_primary")

    view.anchorClicked.emit(QUrl("https://example.com/help"))
    assert [url.toString() for url in seen] == ["https://example.com/help"]


def test_relative_links_resolve_against_base_url(
    qapp: QApplication, qtbot: QtBot, monkeypatch
) -> None:
    view = _view(qtbot)
    seen: list[QUrl] = []
    monkeypatch.setattr(markdown_view, "open_url", seen.append)
    view.set_base_url(QUrl("https://example.com/docs/"))

    view.anchorClicked.emit(QUrl("guide.html"))
    assert [url.toString() for url in seen] == ["https://example.com/docs/guide.html"]


def test_fragment_links_stay_inside_the_view(qapp: QApplication, qtbot: QtBot, monkeypatch) -> None:
    view = _view(qtbot)
    seen: list[QUrl] = []
    monkeypatch.setattr(markdown_view, "open_url", seen.append)

    view.anchorClicked.emit(QUrl("#notes"))
    assert seen == []


def test_theme_switch_recolors_code(qapp: QApplication, qtbot: QtBot) -> None:
    apply_theme(qapp, Tokens.light())
    view = _view(qtbot)
    assert (
        _code_block(view).blockFormat().background().color().name()
        == QColor(Tokens.light().color_sunken).name()
    )

    apply_theme(qapp, Tokens.dark())
    block = _code_block(view)
    assert block.blockFormat().background().color().name() == (
        QColor(Tokens.dark().color_sunken).name()
    )
    assert list(block.charFormat().fontFamilies()) == _mono_from_tokens(Tokens.dark())
