"""放不下的文档标签：排序、搜索与弹出列表。"""

from __future__ import annotations

from PySide6.QtWidgets import QFrame, QListWidget
from pytestqt.qtbot import QtBot

from psi6.ui.tab_overflow import TabOverflowButton, ordered_documents

ROWS = [("a", "Alpha"), ("b", "Beta"), ("c", "报表")]


def test_empty_recent_keeps_document_order() -> None:
    assert ordered_documents(ROWS, [], "") == list(ROWS)


def test_unknown_recent_keys_sort_last_in_order() -> None:
    """最近使用里不存在的键排在已用键之后，仍按文档顺序。"""

    assert [key for key, _ in ordered_documents(ROWS, ["zzz"], "")] == ["a", "b", "c"]


def test_search_matches_key_and_title_casefold() -> None:
    assert ordered_documents(ROWS, [], "be") == [("b", "Beta")]
    assert ordered_documents(ROWS, [], "alp") == [("a", "Alpha")]
    assert ordered_documents(ROWS, [], "报表") == [("c", "报表")]
    assert ordered_documents(ROWS, [], "  beta ") == [("b", "Beta")]
    assert ordered_documents(ROWS, [], "miss") == []


def test_search_respects_recent_order() -> None:
    """命中结果仍按最近使用排序，不是按文档顺序。"""

    assert [key for key, _ in ordered_documents(ROWS, ["b"], "a")] == ["b", "a"]


def _button(qtbot: QtBot) -> tuple[TabOverflowButton, list[str]]:
    button = TabOverflowButton()
    qtbot.addWidget(button)
    activated: list[str] = []
    button.bind(
        rows=lambda: list(ROWS),
        recent=lambda: ["c"],
        icon_name=lambda _key: "file",
        activate=activated.append,
    )
    return button, activated


def _popup(button: TabOverflowButton) -> QFrame:
    popup = button.findChild(QFrame, "psi6TabOverflowPopup")
    assert popup is not None
    return popup


def _list(popup: QFrame) -> QListWidget:
    listing = popup.findChild(QListWidget, "psi6TabOverflowList")
    assert listing is not None
    return listing


def test_popup_lists_documents_by_recent(qtbot: QtBot) -> None:
    button, _activated = _button(qtbot)
    button.click()

    listing = _list(_popup(button))
    assert [listing.item(index).text() for index in range(listing.count())] == [
        "报表",
        "Alpha",
        "Beta",
    ]


def test_popup_search_filters_live(qtbot: QtBot) -> None:
    button, _activated = _button(qtbot)
    button.click()
    popup = _popup(button)
    listing = _list(popup)

    popup._search.setText("beta")
    assert listing.count() == 1
    assert listing.item(0).text() == "Beta"

    popup._search.setText("")
    assert listing.count() == 3


def test_popup_choose_activates_and_closes(qtbot: QtBot) -> None:
    button, activated = _button(qtbot)
    button.click()
    popup = _popup(button)
    listing = _list(popup)

    popup._choose(listing.item(0))
    assert activated == ["c"]
    assert popup.isVisible() is False
