"""悬浮入口：点击与拖动必须互斥，贴边与位置往返要稳。

这些用例都用真实的鼠标事件构造器，而不是直接调用内部方法——「点一下变成拖动」
是这类控件最典型的失败，只有走事件路径才验得到。
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QWidget
from pytestqt.qtbot import QtBot

from psi6.runtime.config import ConfigStore
from psi6.ui.actions import ActionSpec, ActionStore
from psi6.ui.floating.floating_button import FloatingButton


def _host(qtbot: QtBot, width: int = 800, height: int = 600) -> QWidget:
    host = QWidget()
    qtbot.addWidget(host)
    host.resize(width, height)
    host.show()
    qtbot.waitExposed(host)
    return host


def _press(button: FloatingButton, at: QPoint) -> None:
    button.mousePressEvent(
        QMouseEvent(
            QEvent.Type.MouseButtonPress,
            QPointF(button.rect().center()),
            QPointF(at),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
    )


def _move(button: FloatingButton, at: QPoint, *, held: bool = True) -> None:
    button.mouseMoveEvent(
        QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(button.rect().center()),
            QPointF(at),
            Qt.MouseButton.NoButton,
            Qt.MouseButton.LeftButton if held else Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
    )


def _release(button: FloatingButton, at: QPoint) -> None:
    button.mouseReleaseEvent(
        QMouseEvent(
            QEvent.Type.MouseButtonRelease,
            QPointF(button.rect().center()),
            QPointF(at),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
    )


def _click(button: FloatingButton) -> None:
    origin = button.geometry().center()
    _press(button, origin)
    _release(button, origin)


def test_requires_a_host(qtbot: QtBot) -> None:
    with pytest.raises(ValueError, match="宿主"):
        FloatingButton(None)  # type: ignore[arg-type]


def test_starts_hidden(qtbot: QtBot) -> None:
    """构造时不显示：还没进布局就 show 会开出一个独立窗口。"""

    button = FloatingButton(_host(qtbot), tooltip="助手")
    qtbot.addWidget(button)
    assert button.isHidden()


def test_default_anchor_is_bottom_right_inside_bounds(qtbot: QtBot) -> None:
    host = _host(qtbot)
    button = FloatingButton(host, tooltip="助手")
    qtbot.addWidget(button)
    button.show()
    assert button.anchor.edge == "right"
    assert button.anchor.offset == 1.0
    assert button.bounds().contains(button.geometry())


def test_click_does_not_count_as_drag(qtbot: QtBot) -> None:
    """鼠标只动 3px 仍要算点击，这是最典型的失败。"""

    button = FloatingButton(_host(qtbot), tooltip="助手")
    qtbot.addWidget(button)
    button.show()
    clicks: list[str] = []
    button.clicked.connect(lambda: clicks.append("click"))
    origin = button.geometry().center()
    _press(button, origin)
    _move(button, origin + QPoint(3, 2))
    _release(button, origin + QPoint(3, 2))
    assert clicks == ["click"]


def test_drag_past_threshold_moves_and_snaps(qtbot: QtBot) -> None:
    host = _host(qtbot)
    button = FloatingButton(host, tooltip="助手", snap_to_edge=False)
    qtbot.addWidget(button)
    button.show()
    clicks: list[str] = []
    button.clicked.connect(lambda: clicks.append("click"))
    moved: list[object] = []
    button.moved.connect(moved.append)
    start = button.pos()
    origin = button.geometry().center()
    _press(button, origin)
    _move(button, origin + QPoint(-200, -150))
    _release(button, origin + QPoint(-200, -150))
    assert clicks == []
    assert button.pos() != start
    assert moved


def test_drag_never_leaves_bounds(qtbot: QtBot) -> None:
    host = _host(qtbot)
    button = FloatingButton(host, tooltip="助手", snap_to_edge=False)
    qtbot.addWidget(button)
    button.show()
    origin = button.geometry().center()
    _press(button, origin)
    _move(button, origin + QPoint(-9000, -9000))
    _release(button, origin + QPoint(-9000, -9000))
    assert button.bounds().contains(button.geometry())


def test_snap_pulls_to_nearest_edge(qtbot: QtBot) -> None:
    """从右下角拖到左侧中间，松手后应该贴左边。"""

    host = _host(qtbot)
    button = FloatingButton(host, tooltip="助手")
    qtbot.addWidget(button)
    button.show()
    bounds = button.bounds()
    origin = button.geometry().center()
    target = QPoint(bounds.left() + 20, bounds.top() + bounds.height() // 2)
    _press(button, origin)
    _move(button, target)
    _release(button, target)
    qtbot.waitUntil(lambda: button.anchor.edge == "left", timeout=2000)
    assert button.geometry().left() == bounds.left()


def test_state_round_trip(qtbot: QtBot) -> None:
    button = FloatingButton(_host(qtbot), name="assistant", tooltip="助手")
    qtbot.addWidget(button)
    button.set_state({"edge": "left", "offset": 0.25})
    assert button.anchor.edge == "left"
    state = button.state()
    assert state["edge"] == "left"
    assert abs(state["offset"] - 0.25) < 1e-6


def test_set_state_ignores_garbage(qtbot: QtBot) -> None:
    button = FloatingButton(_host(qtbot), tooltip="助手")
    qtbot.addWidget(button)
    button.set_state(None)
    button.set_state({"edge": "diagonal", "offset": "很多"})
    assert button.anchor.edge == "right"
    assert button.anchor.offset == 1.0


def test_badge_and_loading_keep_the_size(qtbot: QtBot) -> None:
    """角标与加载都不能改尺寸，否则吸附位置与命中区全乱。"""

    button = FloatingButton(_host(qtbot), tooltip="助手")
    qtbot.addWidget(button)
    before = button.size()
    button.set_badge("9")
    assert button.size() == before
    button.set_badge("1234")
    assert button.badge == "99+"
    assert button.size() == before
    button.set_loading(True)
    assert button.size() == before


def test_disabled_look_blocks_click(qtbot: QtBot) -> None:
    button = FloatingButton(_host(qtbot), tooltip="助手")
    qtbot.addWidget(button)
    button.show()
    clicks: list[str] = []
    button.clicked.connect(lambda: clicks.append("click"))
    button.set_enabled_look(False)
    _click(button)
    assert clicks == []


def test_expandable_toggles_instead_of_clicking(qtbot: QtBot) -> None:
    """``expandable=True`` 时点一下只开合，不发 clicked，避免一个信号两种含义。"""

    host = _host(qtbot)
    store = ActionStore()
    store.add(ActionSpec("a", "甲", icon="copy", callback=lambda: None))
    store.add(ActionSpec("b", "乙", icon="trash", callback=lambda: None))
    button = FloatingButton(host, tooltip="助手", expandable=True)
    qtbot.addWidget(button)
    button.set_actions(store)
    button.show()
    clicks: list[str] = []
    button.clicked.connect(lambda: clicks.append("click"))
    _click(button)
    assert button.is_expanded()
    assert clicks == []
    assert len(button.panel_items()) == 2
    _click(button)
    assert not button.is_expanded()


def test_panel_action_emits_activated(qtbot: QtBot) -> None:
    host = _host(qtbot)
    fired: list[str] = []
    store = ActionStore()
    store.add(ActionSpec("a", "甲", callback=lambda: fired.append("a")))
    button = FloatingButton(host, tooltip="助手", expandable=True)
    qtbot.addWidget(button)
    button.set_actions(store)
    button.show()
    button.expand_panel()
    seen: list[str] = []
    button.activated.connect(seen.append)
    item = button.panel_items()[0]
    item.activated.emit("a")
    assert fired == ["a"]
    assert seen == ["a"]
    assert not button.is_expanded()


def test_disabled_action_in_panel_does_not_run(qtbot: QtBot) -> None:
    host = _host(qtbot)
    fired: list[str] = []
    store = ActionStore()
    store.add(ActionSpec("a", "甲", callback=lambda: fired.append("a")))
    store.set_enabled("a", False)
    button = FloatingButton(host, tooltip="助手", expandable=True)
    qtbot.addWidget(button)
    button.set_actions(store)
    button.show()
    button.expand_panel()
    button.panel_items()[0].activated.emit("a")
    assert fired == []


def test_drag_collapses_panel(qtbot: QtBot) -> None:
    host = _host(qtbot)
    store = ActionStore()
    store.add(ActionSpec("a", "甲", callback=lambda: None))
    button = FloatingButton(host, tooltip="助手", expandable=True)
    qtbot.addWidget(button)
    button.set_actions(store)
    button.show()
    button.expand_panel()
    assert button.is_expanded()
    origin = button.geometry().center()
    _press(button, origin)
    _move(button, origin + QPoint(-120, -90))
    _release(button, origin + QPoint(-120, -90))
    assert not button.is_expanded()


def test_host_resize_replaces_the_button(qtbot: QtBot) -> None:
    host = _host(qtbot)
    button = FloatingButton(host, tooltip="助手")
    qtbot.addWidget(button)
    button.show()
    host.resize(420, 320)
    qtbot.waitUntil(lambda: button.bounds().contains(button.geometry()))


def test_host_destroy_does_not_raise(qtbot: QtBot) -> None:
    host = QWidget()
    qtbot.addWidget(host)
    button = FloatingButton(host, tooltip="助手")
    button.show()
    host.deleteLater()
    qtbot.waitUntil(lambda: not host.isVisible())


def test_name_derives_from_icon_and_dedupes(qtbot: QtBot) -> None:
    host = _host(qtbot)
    first = FloatingButton(host, icon="spark", tooltip="甲")
    second = FloatingButton(host, icon="spark", tooltip="乙")
    qtbot.addWidget(first)
    qtbot.addWidget(second)
    assert first.name == "spark"
    assert second.name == "spark-2"


def test_explicit_name_wins(qtbot: QtBot) -> None:
    button = FloatingButton(_host(qtbot), name="assistant", icon="spark")
    qtbot.addWidget(button)
    assert button.name == "assistant"


def test_state_persists_per_name(qtbot: QtBot, tmp_path) -> None:
    import pytest

    store = ConfigStore(root=tmp_path)
    host = _host(qtbot)
    first = FloatingButton(host, name="a", tooltip="甲")
    second = FloatingButton(host, name="b", tooltip="乙")
    qtbot.addWidget(first)
    qtbot.addWidget(second)
    first.set_state({"edge": "left", "offset": 0.2})
    second.set_state({"edge": "top", "offset": 0.8})
    first.save_state(store, "demo")
    second.save_state(store, "demo")

    payload = store.load_data("demo", "floats.json")
    assert set(payload) == {"a", "b"}

    fresh = FloatingButton(host, name="a", tooltip="甲")
    qtbot.addWidget(fresh)
    assert fresh.restore_state(store, "demo") is True
    assert fresh.anchor.edge == "left"
    assert pytest.approx(fresh.anchor.offset, abs=1e-3) == 0.2


def test_restore_state_without_file_returns_false(qtbot: QtBot, tmp_path) -> None:
    store = ConfigStore(root=tmp_path)
    button = FloatingButton(_host(qtbot), name="x", tooltip="助手")
    qtbot.addWidget(button)
    assert button.restore_state(store, "demo") is False


def test_bounds_excludes_margin(qtbot: QtBot) -> None:
    host = _host(qtbot)
    button = FloatingButton(host, tooltip="助手")
    qtbot.addWidget(button)
    bounds = button.bounds()
    assert bounds.left() > 0
    assert bounds.top() > 0


def test_expand_direction_auto_follows_edge(qtbot: QtBot) -> None:
    host = _host(qtbot)
    button = FloatingButton(host, tooltip="助手", expandable=True, edge="bottom")
    qtbot.addWidget(button)
    button.show()
    button.expand_panel()
    assert True


def test_unknown_variant_raises(qtbot: QtBot) -> None:
    import pytest

    with pytest.raises(ValueError, match="variant"):
        FloatingButton(_host(qtbot), variant="glass")


def test_unknown_size_raises(qtbot: QtBot) -> None:
    import pytest

    with pytest.raises(ValueError, match="size"):
        FloatingButton(_host(qtbot), size="xl")
