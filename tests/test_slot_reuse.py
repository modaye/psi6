"""格位复用池：更新只改内容不重建，不产生孤儿顶级窗口。"""

from __future__ import annotations

from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget
from pytestqt.qtbot import QtBot

from psi6.ui.banner import Banner
from psi6.ui.check_list import CheckItem, CheckList
from psi6.ui.tag import TagRow
from psi6.ui.workbench import ChangeList


def test_tag_row_reuses_slots_without_rebuilding(qtbot: QtBot) -> None:
    row = TagRow()
    qtbot.addWidget(row)
    row.set_labels(["alpha", "beta", "gamma"])
    first = list(row._tags)
    before = len(QApplication.topLevelWidgets())
    row.set_labels(["delta", "epsilon"])
    assert len(QApplication.topLevelWidgets()) == before
    # 前两个格位是同一批对象，只换了文本；多余格位隐藏而不是销毁。
    assert row._tags[0] is first[0]
    assert row._tags[1] is first[1]
    assert row._tags[0].text() == "delta"
    assert first[2].isHidden()
    row.set_labels([])
    assert row.isHidden()
    assert all(tag.isHidden() for tag in row._pool)


def test_tag_row_click_reads_current_text(qtbot: QtBot) -> None:
    row = TagRow()
    qtbot.addWidget(row)
    seen: list[str] = []
    row.tag_selected.connect(seen.append)
    row.set_labels(["alpha"])
    row.set_labels(["beta"])
    row._tags[0].click()
    assert seen == ["beta"]


def test_check_list_reuses_rows_and_ids(qtbot: QtBot) -> None:
    listing = CheckList()
    qtbot.addWidget(listing)
    listing.set_items([CheckItem("a", "main.py"), CheckItem("b", "env")])
    first_hosts = [slot[0] for slot in listing._pool]
    events: list[tuple[str, bool]] = []
    listing.toggled.connect(lambda key, on: events.append((key, on)))
    before = len(QApplication.topLevelWidgets())
    listing.set_items([CheckItem("c", "new.py", checked=False)])
    assert len(QApplication.topLevelWidgets()) == before
    # 格位复用：第一个行对象没换，id 已换成 c。
    assert listing._pool[0][0] is first_hosts[0]
    assert first_hosts[1].isHidden()
    listing.set_checked("c", True)
    assert events == [("c", True)]
    assert listing.checked_ids() == ["c"]


def test_banner_action_slots_swap_hooks(qtbot: QtBot) -> None:
    host = QWidget()
    qtbot.addWidget(host)
    layout = QVBoxLayout(host)
    banner = Banner()
    layout.addWidget(banner)
    hits: list[str] = []
    banner.set_notice("第一条", actions=[("旧动作", lambda: hits.append("old"))])
    slots = list(banner._action_slots)
    before = len(QApplication.topLevelWidgets())
    banner.set_notice("第二条", actions=[("新动作", lambda: hits.append("new"))])
    assert len(QApplication.topLevelWidgets()) == before
    assert banner._actions[0] is slots[0]
    banner._actions[0].click()
    assert hits == ["new"]
    banner.clear()
    assert banner._actions == []
    assert all(button.isHidden() for button in banner._action_slots)


def test_change_list_reuses_rows(qtbot: QtBot) -> None:
    changes = ChangeList()
    qtbot.addWidget(changes)
    changes.set_changes([("a.py", "modified"), ("b.py", "added")])
    first = list(changes._rows)
    before = len(QApplication.topLevelWidgets())
    changes.set_changes([("c.py", "deleted")])
    assert len(QApplication.topLevelWidgets()) == before
    assert changes._rows[0] is first[0]
    assert changes._rows[0].path() == "c.py"
    assert changes._rows[0].kind() == "deleted"
    assert first[1].isHidden()
    changes.set_current("c.py")
    assert changes._rows[0].is_selected()
    # 追加时优先复用隐藏格位。
    added = changes.add_change("d.py", kind="added")
    assert added is first[1]
    assert changes._rows[-1].path() == "d.py"
