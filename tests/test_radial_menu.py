"""轮盘：打开、命中、键盘、子菜单、边界与关闭后的焦点。

这些用例走真实事件路径（``popup_at`` 与鼠标/键盘方法），而不是直接改内部状态：
「看着在左边、点下去却是右边」这类错只有走事件才验得到。
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QKeyEvent, QMouseEvent, QScreen
from PySide6.QtWidgets import QLineEdit, QWidget
from pytestqt.qtbot import QtBot

from psi6.ui.actions import ActionSpec, ActionStore
from psi6.ui.radial.radial_menu import RadialMenu


def _host(qtbot: QtBot) -> QWidget:
    host = QWidget()
    qtbot.addWidget(host)
    host.resize(900, 700)
    host.show()
    qtbot.waitExposed(host)
    # 保持 Python 侧引用：只靠 qtbot 的弱引用，宿主会被回收，
    # 连带把挂在它下面的轮盘一起拆掉。
    _HOSTS.append(host)
    return host


_HOSTS: list[QWidget] = []


def _menu(qtbot: QtBot, count: int = 4, **kwargs) -> tuple[RadialMenu, list[str]]:
    """建一个轮盘。

    不 ``qtbot.addWidget``：``Qt.Popup`` 窗口在 ``hide()`` 时由 Qt 收起并析构，
    qtbot 仍持引用，teardown 再 ``deleteLater`` 就会撞「already deleted」。
    它以宿主为 parent，随宿主一起收尾。
    """

    menu = RadialMenu(_host(qtbot), **kwargs)
    fired: list[str] = []
    for index in range(count):
        key = f"a{index}"
        menu.add_action(
            ActionSpec(key, f"项{index}", icon="copy", callback=lambda name=key: fired.append(name))
        )
    return menu, fired


def _click_slot(menu: RadialMenu, key: str) -> None:
    slot = next(item for item in menu._layout.slots() if item.key == key)
    for kind, button, buttons in (
        (QEvent.Type.MouseButtonPress, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton),
        (QEvent.Type.MouseButtonRelease, Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton),
    ):
        event = QMouseEvent(
            kind,
            QPointF(slot.center),
            QPointF(slot.center),
            button,
            buttons,
            Qt.KeyboardModifier.NoModifier,
        )
        if kind == QEvent.Type.MouseButtonPress:
            menu.mousePressEvent(event)
        else:
            menu.mouseReleaseEvent(event)


def _key(menu: RadialMenu, key: Qt.Key) -> None:
    menu.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, key, Qt.KeyboardModifier.NoModifier))


# ---------- 构造与动作 ----------


def test_parent_is_required() -> None:
    with pytest.raises(ValueError, match="parent"):
        RadialMenu(None)


def test_unknown_variant_raises(qtbot: QtBot) -> None:
    with pytest.raises(ValueError, match="variant"):
        RadialMenu(_host(qtbot), variant="spiral")


def test_capacity_follows_geometry(qtbot: QtBot) -> None:
    menu = RadialMenu(_host(qtbot))
    assert menu.capacity() == 12


def test_adding_beyond_capacity_raises(qtbot: QtBot) -> None:
    menu, _ = _menu(qtbot, count=12)
    with pytest.raises(ValueError, match="容量"):
        menu.add_action(ActionSpec("extra", "多余"))


def test_duplicate_key_raises(qtbot: QtBot) -> None:
    menu, _ = _menu(qtbot, count=2)
    with pytest.raises(ValueError, match="key"):
        menu.add_action(ActionSpec("a0", "重复"))


def test_set_actions_replaces_the_root(qtbot: QtBot) -> None:
    menu, _ = _menu(qtbot, count=2)
    store = ActionStore()
    store.add(ActionSpec("x", "甲"))
    store.add(ActionSpec("y", "乙"))
    store.add(ActionSpec("z", "丙"))
    menu.set_actions(store)
    assert [item.key for item in menu.action_list()] == ["x", "y", "z"]


def test_set_actions_rejects_too_many(qtbot: QtBot) -> None:
    menu = RadialMenu(_host(qtbot))
    too_many = [ActionSpec(f"k{index}", str(index)) for index in range(13)]
    with pytest.raises(ValueError, match="容量"):
        menu.set_actions(too_many)


def test_remove_action(qtbot: QtBot) -> None:
    menu, _ = _menu(qtbot, count=3)
    assert menu.remove_action("a1") is True
    assert menu.remove_action("a1") is False
    assert [item.key for item in menu.action_list()] == ["a0", "a2"]


def test_clear_empties_everything(qtbot: QtBot) -> None:
    menu, _ = _menu(qtbot, count=3)
    menu.clear()
    assert menu.action_list() == []


# ---------- 打开与关闭 ----------


def test_popup_opens_and_emits_once(qtbot: QtBot) -> None:
    menu, _ = _menu(qtbot)
    shown: list[int] = []
    menu.about_to_show.connect(lambda: shown.append(1))
    menu.popup_at(QPoint(450, 350))
    assert menu.is_open()
    assert shown == [1]


def test_popup_does_not_reopen_when_open(qtbot: QtBot) -> None:
    menu, _ = _menu(qtbot)
    shown: list[int] = []
    menu.about_to_show.connect(lambda: shown.append(1))
    menu.popup_at(QPoint(450, 350))
    menu.popup_at(QPoint(460, 360))
    assert shown == [1]


def test_popup_without_actions_does_nothing(qtbot: QtBot) -> None:
    menu = RadialMenu(_host(qtbot))
    menu.popup_at(QPoint(400, 300))
    assert not menu.is_open()


def test_close_is_idempotent(qtbot: QtBot) -> None:
    menu, _ = _menu(qtbot)
    hidden: list[int] = []
    menu.about_to_hide.connect(lambda: hidden.append(1))
    menu.popup_at(QPoint(450, 350))
    menu.close()
    menu.close()
    assert not menu.is_open()
    assert hidden == [1]


def test_escape_closes(qtbot: QtBot) -> None:
    menu, _ = _menu(qtbot)
    menu.popup_at(QPoint(450, 350))
    _key(menu, Qt.Key.Key_Escape)
    assert not menu.is_open()


# ---------- 边界 ----------


def test_window_fits_on_screen_at_each_corner(qtbot: QtBot) -> None:
    """四角打开都不能被裁。只平移，不缩半径。"""

    screen = QScreen.availableGeometry
    del screen
    menu, _ = _menu(qtbot, count=8)
    area = menu.screen().availableGeometry() if menu.screen() else None
    assert area is not None
    for point in (
        QPoint(area.left() + 2, area.top() + 2),
        QPoint(area.left() + area.width() - 2, area.top() + 2),
        QPoint(area.left() + 2, area.top() + area.height() - 2),
        QPoint(area.left() + area.width() - 2, area.top() + area.height() - 2),
    ):
        menu.popup_at(point)
        assert area.contains(menu.geometry()), f"{point} 处窗口被裁：{menu.geometry()}"
        menu.close()


def test_edge_does_not_change_the_radius(qtbot: QtBot):
    """同一个菜单在屏幕中心与角落必须一样大，否则肌肉记忆不成立。"""

    menu, _ = _menu(qtbot, count=8)
    menu.popup_at(QPoint(400, 300))
    center_size = menu.size()
    radius = menu._layout.radius
    menu.close()
    area = menu.screen().availableGeometry() if menu.screen() else None
    assert area is not None
    menu.popup_at(QPoint(area.left() + 1, area.top() + 1))
    assert menu.size() == center_size
    assert menu._layout.radius == radius
    menu.close()


# ---------- 命中与执行 ----------


def test_click_executes_and_closes(qtbot: QtBot) -> None:
    menu, fired = _menu(qtbot, count=4)
    menu.popup_at(QPoint(450, 350))
    triggered: list[str] = []
    menu.triggered.connect(triggered.append)
    _click_slot(menu, "a2")
    assert fired == ["a2"]
    assert triggered == ["a2"]
    assert not menu.is_open()


def test_click_in_dead_zone_closes_without_executing(qtbot: QtBot) -> None:
    menu, fired = _menu(qtbot, count=4)
    menu.popup_at(QPoint(450, 350))
    center = menu._layout.center
    for kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease):
        menu_event = QMouseEvent(
            kind,
            QPointF(center),
            QPointF(center),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton
            if kind == QEvent.Type.MouseButtonPress
            else Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
        if kind == QEvent.Type.MouseButtonPress:
            menu.mousePressEvent(menu_event)
        else:
            menu.mouseReleaseEvent(menu_event)
    assert fired == []
    assert not menu.is_open()


def test_press_one_slot_release_another_does_nothing(qtbot: QtBot) -> None:
    """按下与松开不在同一项时不能执行——那是拖出去取消的意图。"""

    menu, fired = _menu(qtbot, count=4)
    menu.popup_at(QPoint(450, 350))
    first = next(s for s in menu._layout.slots() if s.key == "a0")
    other = next(s for s in menu._layout.slots() if s.key == "a2")
    menu.mousePressEvent(
        QMouseEvent(
            QEvent.Type.MouseButtonPress,
            QPointF(first.center),
            QPointF(first.center),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
    )
    menu.mouseReleaseEvent(
        QMouseEvent(
            QEvent.Type.MouseButtonRelease,
            QPointF(other.center),
            QPointF(other.center),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
    )
    assert fired == []
    assert menu.is_open()


def test_disabled_action_does_not_run(qtbot: QtBot) -> None:
    menu = RadialMenu(_host(qtbot))
    fired: list[str] = []
    menu.add_action(ActionSpec("off", "禁用", callback=lambda: fired.append("off"), enabled=False))
    menu.popup_at(QPoint(450, 350))
    _click_slot(menu, "off")
    assert fired == []


def test_callback_exception_still_closes(qtbot: QtBot) -> None:
    """回调炸了也不能留一个点不掉的浮层盖住错误。"""

    menu = RadialMenu(_host(qtbot))

    def boom() -> None:
        raise RuntimeError("失败")

    menu.add_action(ActionSpec("boom", "炸", callback=boom))
    menu.popup_at(QPoint(450, 350))
    with pytest.raises(RuntimeError, match="失败"):
        _click_slot(menu, "boom")
    assert not menu.is_open()


def test_checkable_action_toggles(qtbot: QtBot) -> None:
    menu = RadialMenu(_host(qtbot))
    action = ActionSpec("bold", "加粗", checkable=True, callback=lambda: None)
    menu.add_action(action)
    menu.popup_at(QPoint(450, 350))
    _click_slot(menu, "bold")
    assert action.checked is True


# ---------- 悬停 ----------


def test_hover_emits_and_tracks(qtbot: QtBot) -> None:
    menu, _ = _menu(qtbot, count=4)
    menu.popup_at(QPoint(450, 350))
    seen: list[str] = []
    menu.hovered.connect(seen.append)
    slot = next(s for s in menu._layout.slots() if s.key == "a1")
    menu.mouseMoveEvent(
        QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(slot.center),
            QPointF(slot.center),
            Qt.MouseButton.NoButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
    )
    assert menu.selected_key() == "a1"
    assert seen == ["a1"]


def test_hover_into_dead_zone_clears(qtbot: QtBot) -> None:
    menu, _ = _menu(qtbot, count=4)
    menu.popup_at(QPoint(450, 350))
    slot = next(s for s in menu._layout.slots() if s.key == "a1")
    menu._set_hover("a1")
    center = menu._layout.center
    menu.mouseMoveEvent(
        QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(center),
            QPointF(center),
            Qt.MouseButton.NoButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
    )
    assert menu.selected_key() is None
    del slot


# ---------- 键盘 ----------


def test_arrow_keys_select_nearest(qtbot: QtBot) -> None:
    menu, _ = _menu(qtbot, count=4)
    menu.popup_at(QPoint(450, 350))
    _key(menu, Qt.Key.Key_Right)
    right = menu.selected_key()
    assert right is not None
    _key(menu, Qt.Key.Key_Down)
    assert menu.selected_key() != right


def test_enter_executes_selected(qtbot: QtBot) -> None:
    menu, fired = _menu(qtbot, count=4)
    menu.popup_at(QPoint(450, 350))
    _key(menu, Qt.Key.Key_Right)
    chosen = menu.selected_key()
    _key(menu, Qt.Key.Key_Return)
    assert fired == [chosen]


def test_enter_without_selection_does_nothing(qtbot: QtBot) -> None:
    menu, fired = _menu(qtbot, count=4)
    menu.popup_at(QPoint(450, 350))
    _key(menu, Qt.Key.Key_Return)
    assert fired == []
    assert menu.is_open()


def test_number_key_executes_by_index(qtbot: QtBot) -> None:
    menu, fired = _menu(qtbot, count=4)
    menu.popup_at(QPoint(450, 350))
    _key(menu, Qt.Key.Key_2)
    assert fired == ["a1"]


def test_tab_cycles(qtbot: QtBot) -> None:
    menu, _ = _menu(qtbot, count=4)
    menu.popup_at(QPoint(450, 350))
    _key(menu, Qt.Key.Key_Tab)
    first = menu.selected_key()
    _key(menu, Qt.Key.Key_Tab)
    second = menu.selected_key()
    assert first != second


# ---------- 焦点 ----------


def test_focus_returns_to_previous_widget(qtbot: QtBot) -> None:
    """「右键 → 选一项 → 继续打字」不能丢光标。"""

    host = _host(qtbot)
    field = QLineEdit(host)
    field.show()
    field.setFocus()
    qtbot.waitUntil(lambda: field.hasFocus())
    menu = RadialMenu(host)
    menu.add_action(ActionSpec("a", "甲", callback=lambda: None))
    menu.popup_at(QPoint(450, 350))
    menu.close()
    qtbot.waitUntil(lambda: field.hasFocus())


# ---------- 子菜单 ----------


def test_submenu_enters_and_returns(qtbot: QtBot) -> None:
    menu = RadialMenu(_host(qtbot))
    menu.add_action(ActionSpec("root", "根", callback=lambda: None))
    menu.add_menu("更多", actions=[ActionSpec("sub1", "乙"), ActionSpec("sub2", "丙")])
    menu.popup_at(QPoint(450, 350))
    entered: list[str] = []
    left: list[str] = []
    menu.submenu_entered.connect(entered.append)
    menu.submenu_left.connect(left.append)
    submenu_key = next(
        item.key for item in menu.action_list() if item.key.startswith("__submenu__")
    )
    menu._execute(submenu_key)
    assert menu.in_submenu()
    assert [item.key for item in menu.action_list()] == ["sub1", "sub2"]
    assert entered == [submenu_key]
    menu.close()
    assert left == [submenu_key]
    assert menu.is_open(), "子菜单里按关闭应该先返回上一层，不是整个关掉"


def test_second_level_submenu_raises(qtbot: QtBot) -> None:
    menu = RadialMenu(_host(qtbot))
    menu.add_menu("更多", actions=[ActionSpec("sub1", "乙")])
    menu.popup_at(QPoint(450, 350))
    submenu_key = next(
        item.key for item in menu.action_list() if item.key.startswith("__submenu__")
    )
    menu._execute(submenu_key)
    with pytest.raises(ValueError, match="一层"):
        menu.add_menu("再深一层")


def test_submenu_duplicate_key_raises(qtbot: QtBot) -> None:
    menu = RadialMenu(_host(qtbot))
    menu.add_action(ActionSpec("root", "根"))
    with pytest.raises(ValueError, match="key"):
        menu.add_menu("更多", actions=[ActionSpec("root", "撞车")])


def test_submenu_action_executes(qtbot: QtBot) -> None:
    menu = RadialMenu(_host(qtbot))
    fired: list[str] = []
    menu.add_menu("更多", actions=[ActionSpec("sub1", "乙", callback=lambda: fired.append("sub1"))])
    menu.popup_at(QPoint(450, 350))
    submenu_key = next(
        item.key for item in menu.action_list() if item.key.startswith("__submenu__")
    )
    menu._execute(submenu_key)
    _click_slot(menu, "sub1")
    assert fired == ["sub1"]
    assert not menu.is_open()
