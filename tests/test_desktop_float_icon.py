"""桌面悬浮图标：顶层窗口、点击不抢焦点、主窗口关掉后仍在。

这一组测试的核心是**窗口标志**。「点击不抢前台」靠的是一条
``Qt.WindowType.WindowDoesNotAcceptFocus``，漏了它用户正在打字的程序会被推到后台。
标志本身可以在离屏环境断言；真实的焦点行为在 ``test_desktop_float_native.py``
（仅 Windows，真窗口）。
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QWidget
from pytestqt.qtbot import QtBot

from psi6.runtime.config import ConfigStore
from psi6.ui.actions import ActionSpec, ActionStore
from psi6.ui.floating.desktop_icon import DESKTOP_STATE_FILE, DesktopFloatIcon


def _icon(qtbot: QtBot, **kwargs) -> DesktopFloatIcon:
    icon = DesktopFloatIcon(**kwargs)
    qtbot.addWidget(icon)
    return icon


def _press(widget: QWidget, at: QPoint) -> None:
    widget.mousePressEvent(
        QMouseEvent(
            QEvent.Type.MouseButtonPress,
            QPointF(widget.rect().center()),
            QPointF(at),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
    )


def _move(widget: QWidget, at: QPoint) -> None:
    widget.mouseMoveEvent(
        QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(widget.rect().center()),
            QPointF(at),
            Qt.MouseButton.NoButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
    )


def _release(widget: QWidget, at: QPoint) -> None:
    widget.mouseReleaseEvent(
        QMouseEvent(
            QEvent.Type.MouseButtonRelease,
            QPointF(widget.rect().center()),
            QPointF(at),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
    )


def _click(widget: QWidget) -> None:
    origin = widget.geometry().center()
    _press(widget, origin)
    _release(widget, origin)


def test_is_a_top_level_window(qtbot: QtBot) -> None:
    """它不属于任何窗口：没有 parent，并且是 ``Qt.Window``。"""

    icon = _icon(qtbot)
    assert icon.parent() is None
    assert icon.isWindow()


def test_window_flags_include_does_not_accept_focus(qtbot: QtBot) -> None:
    """漏了这一条，点图标就会把用户正在打字的程序推到后台。"""

    icon = _icon(qtbot)
    flags = icon.windowFlags()
    assert flags & Qt.WindowType.WindowDoesNotAcceptFocus
    assert flags & Qt.WindowType.WindowStaysOnTopHint
    assert flags & Qt.WindowType.Tool
    assert flags & Qt.WindowType.FramelessWindowHint


def test_no_focus_policy(qtbot: QtBot) -> None:
    assert _icon(qtbot).focusPolicy() == Qt.FocusPolicy.NoFocus


def test_does_not_need_a_host(qtbot: QtBot) -> None:
    """签名里没有 host：它不属于任何窗口。"""

    import inspect

    params = inspect.signature(DesktopFloatIcon.__init__).parameters
    assert "host" not in params


def test_click_through_and_draggable_are_exclusive(qtbot: QtBot) -> None:
    with pytest.raises(ValueError, match="穿透"):
        DesktopFloatIcon(click_through=True, draggable=True)


def test_click_through_adds_transparent_input(qtbot: QtBot) -> None:
    icon = _icon(qtbot, click_through=True, draggable=False)
    assert icon.windowFlags() & Qt.WindowType.WindowTransparentForInput
    assert icon.click_through is True


def test_click_through_cannot_be_enabled_while_draggable(qtbot: QtBot) -> None:
    icon = _icon(qtbot, draggable=True)
    with pytest.raises(ValueError, match="穿透"):
        icon.set_click_through(True)


def test_draggable_cannot_be_enabled_while_click_through(qtbot: QtBot) -> None:
    icon = _icon(qtbot, click_through=True, draggable=False)
    with pytest.raises(ValueError, match="穿透"):
        icon.set_draggable(True)


def test_click_without_drag_emits_clicked(qtbot: QtBot) -> None:
    icon = _icon(qtbot)
    icon.show()
    seen: list[str] = []
    icon.clicked.connect(lambda: seen.append("click"))
    _click(icon)
    assert seen == ["click"]


def test_drag_does_not_emit_clicked(qtbot: QtBot) -> None:
    icon = _icon(qtbot, snap_to_edge=False)
    icon.show()
    seen: list[str] = []
    icon.clicked.connect(lambda: seen.append("click"))
    origin = icon.geometry().center()
    _press(icon, origin)
    _move(icon, origin + QPoint(-120, -80))
    _release(icon, origin + QPoint(-120, -80))
    assert seen == []


def test_drag_stays_on_screen(qtbot: QtBot) -> None:
    icon = _icon(qtbot, snap_to_edge=False)
    icon.show()
    origin = icon.geometry().center()
    _press(icon, origin)
    _move(icon, origin + QPoint(-9000, -9000))
    _release(icon, origin + QPoint(-9000, -9000))
    assert icon.bounds().contains(icon.geometry().center())


def test_bounds_uses_a_screen_work_area(qtbot: QtBot) -> None:
    """位置参照是屏幕工作区，不是窗口客户区。"""

    icon = _icon(qtbot)
    bounds = icon.bounds()
    assert bounds.width() > 0
    assert bounds.height() > 0


def test_place_default_lands_in_the_corner(qtbot: QtBot) -> None:
    icon = _icon(qtbot)
    icon.place_default()
    bounds = icon.bounds()
    assert bounds.contains(icon.geometry())


def test_badge_and_loading_keep_size(qtbot: QtBot) -> None:
    icon = _icon(qtbot)
    before = icon.size()
    icon.set_badge("12")
    icon.set_loading(True)
    assert icon.size() == before


def test_state_round_trip(qtbot: QtBot) -> None:
    icon = _icon(qtbot, name="capture")
    icon.set_state({"edge": "left", "offset": 0.4})
    assert icon.anchor.edge == "left"
    assert abs(icon.anchor.offset - 0.4) < 1e-6


def test_set_state_ignores_garbage(qtbot: QtBot) -> None:
    icon = _icon(qtbot)
    icon.set_state({"edge": "nowhere", "offset": None})
    assert icon.anchor.edge == "right"


def test_state_persists_to_its_own_file(qtbot: QtBot, tmp_path) -> None:
    store = ConfigStore(root=tmp_path)
    icon = _icon(qtbot, name="capture")
    icon.set_state({"edge": "top", "offset": 0.6})
    icon.save_state(store, "demo")
    payload = store.load_data("demo", DESKTOP_STATE_FILE)
    assert "capture" in payload

    fresh = _icon(qtbot, name="capture")
    assert fresh.restore_state(store, "demo") is True
    assert fresh.anchor.edge == "top"


def test_restore_state_without_file_returns_false(qtbot: QtBot, tmp_path) -> None:
    store = ConfigStore(root=tmp_path)
    assert _icon(qtbot, name="x").restore_state(store, "demo") is False


def test_name_defaults_to_icon(qtbot: QtBot) -> None:
    assert _icon(qtbot, icon="camera").name == "camera"


def test_expandable_toggles_panel(qtbot: QtBot) -> None:
    store = ActionStore()
    store.add(ActionSpec("a", "甲", icon="copy", callback=lambda: None))
    icon = _icon(qtbot, expandable=True)
    icon.set_actions(store)
    icon.show()
    _click(icon)
    assert icon.is_expanded()
    _click(icon)
    assert not icon.is_expanded()


def test_panel_action_runs_and_collapses(qtbot: QtBot) -> None:
    fired: list[str] = []
    store = ActionStore()
    store.add(ActionSpec("a", "甲", callback=lambda: fired.append("a")))
    icon = _icon(qtbot, expandable=True)
    icon.set_actions(store)
    icon.show()
    icon.expand_panel()
    icon.panel_items()[0].activated.emit("a")
    assert fired == ["a"]
    assert not icon.is_expanded()


def test_click_through_blocks_panel(qtbot: QtBot) -> None:
    """穿透时窗口收不到点击，展开面板没有意义。"""

    store = ActionStore()
    store.add(ActionSpec("a", "甲", callback=lambda: None))
    icon = _icon(qtbot, expandable=True, click_through=True, draggable=False)
    icon.set_actions(store)
    icon.expand_panel()
    assert not icon.is_expanded()


def test_unknown_variant_raises(qtbot: QtBot) -> None:
    with pytest.raises(ValueError, match="variant"):
        DesktopFloatIcon(variant="glass")


def test_unknown_size_raises(qtbot: QtBot) -> None:
    with pytest.raises(ValueError, match="size"):
        DesktopFloatIcon(size="xl")
