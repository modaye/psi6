"""贴边工具条：收起只剩把手、展开沿边排开、放不下自动收起、位置可存。"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QWidget
from pytestqt.qtbot import QtBot

from psi6.runtime.config import ConfigStore
from psi6.ui.actions import ActionSpec, ActionStore
from psi6.ui.floating.floating_toolbar import FloatingToolbar

_HOSTS: list[QWidget] = []


def _host(qtbot: QtBot, *, width: int = 800, height: int = 600) -> QWidget:
    host = QWidget()
    qtbot.addWidget(host)
    host.resize(width, height)
    host.show()
    qtbot.waitExposed(host)
    _HOSTS.append(host)
    return host


def _toolbar(qtbot: QtBot, count: int = 3, **kwargs) -> tuple[FloatingToolbar, list[str]]:
    toolbar = FloatingToolbar(_host(qtbot), **kwargs)
    fired: list[str] = []
    for index in range(count):
        key = f"t{index}"
        toolbar.add_action(
            ActionSpec(key, f"项{index}", icon="copy", callback=lambda name=key: fired.append(name))
        )
    return toolbar, fired


def test_requires_a_host() -> None:
    with pytest.raises(ValueError, match="宿主"):
        FloatingToolbar(None)  # type: ignore[arg-type]


def test_unknown_orientation_raises(qtbot: QtBot) -> None:
    with pytest.raises(ValueError, match="orientation"):
        FloatingToolbar(_host(qtbot), orientation="diagonal")


def test_starts_collapsed_with_only_a_handle(qtbot: QtBot) -> None:
    toolbar, _ = _toolbar(qtbot, count=3)
    assert toolbar.is_expanded() is False
    handle = toolbar.handle()
    assert handle is not None
    assert all(not item.isVisible() for item in toolbar.items())


def test_expand_shows_all_items(qtbot: QtBot) -> None:
    toolbar, _ = _toolbar(qtbot, count=3)
    toolbar.expand()
    assert toolbar.is_expanded()
    assert all(item.isVisible() for item in toolbar.items())


def test_collapse_hides_items(qtbot: QtBot) -> None:
    toolbar, _ = _toolbar(qtbot, count=3)
    toolbar.expand()
    toolbar.collapse()
    assert not toolbar.is_expanded()
    assert all(not item.isVisible() for item in toolbar.items())


def test_toggle_switches(qtbot: QtBot) -> None:
    toolbar, _ = _toolbar(qtbot, count=2)
    toolbar.toggle()
    assert toolbar.is_expanded()
    toolbar.toggle()
    assert not toolbar.is_expanded()


def test_expand_without_actions_does_nothing(qtbot: QtBot) -> None:
    toolbar = FloatingToolbar(_host(qtbot))
    toolbar.expand()
    assert not toolbar.is_expanded()


def test_items_are_offset_from_the_handle(qtbot: QtBot) -> None:
    """展开时各项不能叠在把手上，否则点到的永远是最后那一项。"""

    toolbar, _ = _toolbar(qtbot, count=3, edge="right", orientation="vertical")
    toolbar.expand()
    handle = toolbar.handle()
    assert handle is not None
    handle_rect = handle.geometry()
    for item in toolbar.items():
        assert item.geometry() != handle_rect
        assert not item.geometry().intersects(handle_rect)


def test_items_do_not_overlap_each_other(qtbot: QtBot) -> None:
    toolbar, _ = _toolbar(qtbot, count=4)
    toolbar.expand()
    rects = [item.geometry() for item in toolbar.items()]
    for index, rect in enumerate(rects):
        for other in rects[index + 1 :]:
            assert not rect.intersects(other)


def test_clicking_an_item_runs_the_action(qtbot: QtBot) -> None:
    toolbar, fired = _toolbar(qtbot, count=2)
    toolbar.expand()
    activated: list[str] = []
    toolbar.activated.connect(activated.append)
    toolbar.items()[1].clicked.emit()
    assert fired == ["t1"]
    assert activated == ["t1"]


def test_disabled_item_does_not_run(qtbot: QtBot) -> None:
    toolbar = FloatingToolbar(_host(qtbot))
    fired: list[str] = []
    toolbar.add_action(ActionSpec("off", "禁用", callback=lambda: fired.append("off")))
    toolbar.set_actions(
        [ActionSpec("off", "禁用", enabled=False, callback=lambda: fired.append("off"))]
    )
    toolbar.expand()
    toolbar.items()[0].clicked.emit()
    assert fired == []


def test_set_actions_replaces_items(qtbot: QtBot) -> None:
    toolbar, _ = _toolbar(qtbot, count=2)
    store = ActionStore()
    store.add(ActionSpec("x", "甲"))
    store.add(ActionSpec("y", "乙"))
    store.add(ActionSpec("z", "丙"))
    toolbar.set_actions(store)
    assert [item.key for item in toolbar.action_list()] == ["x", "y", "z"]
    assert len(toolbar.items()) == 3


def test_remove_action(qtbot: QtBot) -> None:
    toolbar, _ = _toolbar(qtbot, count=3)
    assert toolbar.remove_action("t1") is True
    assert toolbar.remove_action("t1") is False
    assert [item.key for item in toolbar.action_list()] == ["t0", "t2"]


def test_state_round_trip(qtbot: QtBot) -> None:
    toolbar, _ = _toolbar(qtbot, count=1)
    toolbar.set_state({"edge": "left", "offset": 0.3})
    assert toolbar.anchor.edge == "left"
    assert abs(toolbar.anchor.offset - 0.3) < 1e-6


def test_set_state_ignores_garbage(qtbot: QtBot) -> None:
    toolbar, _ = _toolbar(qtbot, count=1)
    toolbar.set_state({"edge": "nowhere", "offset": None})
    assert toolbar.anchor.edge == "right"


def test_state_persists_and_shares_the_file(qtbot: QtBot, tmp_path) -> None:
    """工具条与悬浮按钮共用 ``floats.json``，按名字分键，不互相覆盖。"""

    store = ConfigStore(root=tmp_path)
    host = _host(qtbot)
    toolbar = FloatingToolbar(host, name="tools")
    toolbar.add_action(ActionSpec("a", "甲"))
    toolbar.set_state({"edge": "top", "offset": 0.4})
    toolbar.save_state(store, "demo")

    from psi6.ui.floating.floating_button import FloatingButton

    button = FloatingButton(host, name="assistant", tooltip="助手")
    button.set_state({"edge": "left", "offset": 0.9})
    button.save_state(store, "demo")

    payload = store.load_data("demo", "floats.json")
    assert set(payload) == {"tools", "assistant"}

    fresh = FloatingToolbar(host, name="tools")
    assert fresh.restore_state(store, "demo") is True
    assert fresh.anchor.edge == "top"


def test_restore_without_file_returns_false(qtbot: QtBot, tmp_path) -> None:
    store = ConfigStore(root=tmp_path)
    toolbar = FloatingToolbar(_host(qtbot), name="tools")
    assert toolbar.restore_state(store, "demo") is False


def test_expand_direction_follows_the_edge(qtbot: QtBot) -> None:
    """贴右边就向左展开，贴左边就向右；竖直方向贴顶往下、贴底往上。"""

    right, _ = _toolbar(qtbot, count=2, edge="right", orientation="horizontal")
    right.expand()
    assert right._expand_direction() == "left"
    left, _ = _toolbar(qtbot, count=2, edge="left", orientation="horizontal")
    left.expand()
    assert left._expand_direction() == "right"
    top, _ = _toolbar(qtbot, count=2, edge="top", orientation="vertical")
    top.expand()
    assert top._expand_direction() == "down"
    bottom, _ = _toolbar(qtbot, count=2, edge="bottom", orientation="vertical")
    bottom.expand()
    assert bottom._expand_direction() == "up"


def test_collapses_when_host_is_too_small_for_all_items(qtbot: QtBot) -> None:
    """宿主缩小到放不下整条时收起，避免各项叠在一起。"""

    host = _host(qtbot, width=400, height=400)
    toolbar = FloatingToolbar(host, edge="right", orientation="vertical")
    for index in range(6):
        toolbar.add_action(ActionSpec(f"t{index}", f"项{index}"))
    toolbar.expand()
    assert toolbar.is_expanded()
    host.resize(120, 120)
    qtbot.waitUntil(lambda: not toolbar.is_expanded(), timeout=2000)


def test_handle_click_toggles(qtbot: QtBot) -> None:
    toolbar, _ = _toolbar(qtbot, count=2)
    handle = toolbar.handle()
    assert handle is not None
    handle.show()
    handle.clicked.emit()
    assert toolbar.is_expanded()
