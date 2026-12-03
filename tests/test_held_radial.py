"""按住式轮盘：延迟打开、拖动取消、甩向方向执行、拖回中心取消。"""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QWidget
from pytestqt.qtbot import QtBot

from psi6.ui.actions import ActionSpec
from psi6.ui.floating.held_radial import HeldRadial
from psi6.ui.radial.radial_menu import RadialMenu

_HOSTS: list[QWidget] = []


def _setup(qtbot: QtBot, *, hold_ms: int = 0) -> tuple[HeldRadial, list[str]]:
    host = QWidget()
    qtbot.addWidget(host)
    host.resize(900, 700)
    host.show()
    qtbot.waitExposed(host)
    _HOSTS.append(host)

    menu = RadialMenu(host, title="操作")
    fired: list[str] = []
    for index in range(4):
        key = f"a{index}"
        menu.add_action(
            ActionSpec(key, f"项{index}", icon="copy", callback=lambda name=key: fired.append(name))
        )
    held = HeldRadial(menu, hold_ms=hold_ms)
    return held, fired


def _slot_global(menu: RadialMenu, key: str) -> QPoint:
    slot = next(item for item in menu._layout.slots() if item.key == key)
    return menu.mapToGlobal(slot.center.toPoint())


def test_press_opens_after_hold(qtbot: QtBot) -> None:
    held, _ = _setup(qtbot, hold_ms=0)
    opened: list[int] = []
    held.pressed.connect(lambda: opened.append(1))
    assert held.press(QPoint(400, 300), Qt.MouseButton.RightButton) is True
    assert held.menu.is_open()
    assert held.is_active()
    assert opened == [1]


def test_wrong_button_does_nothing(qtbot: QtBot) -> None:
    held, _ = _setup(qtbot, hold_ms=0)
    assert held.press(QPoint(400, 300), Qt.MouseButton.LeftButton) is False
    assert not held.menu.is_open()


def test_delayed_hold_opens_only_after_timer(qtbot: QtBot) -> None:
    held, _ = _setup(qtbot, hold_ms=120)
    held.press(QPoint(400, 300), Qt.MouseButton.RightButton)
    assert not held.menu.is_open()
    qtbot.waitUntil(lambda: held.menu.is_open(), timeout=2000)


def test_moving_before_hold_cancels_opening(qtbot: QtBot) -> None:
    """先动起来就是拖动/滑动，不该再弹轮盘。"""

    held, _ = _setup(qtbot, hold_ms=120)
    held.press(QPoint(400, 300), Qt.MouseButton.RightButton)
    held.move(QPoint(400 + 40, 300))
    qtbot.wait(250)
    assert not held.menu.is_open()


def test_move_tracks_hover_while_active(qtbot: QtBot) -> None:
    held, _ = _setup(qtbot, hold_ms=0)
    held.press(QPoint(400, 300), Qt.MouseButton.RightButton)
    assert held.is_active()
    target = _slot_global(held.menu, "a1")
    consumed = held.move(target)
    assert consumed is True
    assert held.menu.selected_key() == "a1"


def test_release_executes_the_pointed_item(qtbot: QtBot) -> None:
    held, fired = _setup(qtbot, hold_ms=0)
    held.press(QPoint(400, 300), Qt.MouseButton.RightButton)
    target = _slot_global(held.menu, "a2")
    held.move(target)
    key = held.release(target)
    assert key == "a2"
    assert fired == ["a2"]
    assert not held.menu.is_open()


def test_release_in_center_cancels(qtbot: QtBot) -> None:
    """按住式最容易误触，必须有一个「反悔」的动作：拖回中心松手。"""

    held, fired = _setup(qtbot, hold_ms=0)
    held.press(QPoint(400, 300), Qt.MouseButton.RightButton)
    cancelled: list[int] = []
    held.cancelled.connect(lambda: cancelled.append(1))
    center = held.menu.mapToGlobal(held.menu._layout.center.toPoint())
    key = held.release(center)
    assert key is None
    assert cancelled == [1]
    assert fired == []
    assert not held.menu.is_open()


def test_release_without_press_returns_none(qtbot: QtBot) -> None:
    held, _ = _setup(qtbot, hold_ms=0)
    assert held.release(QPoint(0, 0)) is None


def test_release_after_plain_click_returns_none(qtbot: QtBot) -> None:
    """没等到按住就松手：这是普通点击，不该执行任何项。"""

    held, fired = _setup(qtbot, hold_ms=200)
    held.press(QPoint(400, 300), Qt.MouseButton.RightButton)
    assert held.release(QPoint(400, 300)) is None
    assert fired == []
    assert not held.menu.is_open()


def test_cancel_closes_menu(qtbot: QtBot) -> None:
    held, _ = _setup(qtbot, hold_ms=0)
    held.press(QPoint(400, 300), Qt.MouseButton.RightButton)
    held.cancel()
    assert not held.menu.is_open()
    assert not held.is_active()


def test_button_can_be_changed(qtbot: QtBot) -> None:
    held, _ = _setup(qtbot, hold_ms=0)
    held.set_button(Qt.MouseButton.MiddleButton)
    assert held.press(QPoint(400, 300), Qt.MouseButton.RightButton) is False
    assert held.press(QPoint(400, 300), Qt.MouseButton.MiddleButton) is True


def test_menu_is_marked_as_tracking(qtbot: QtBot) -> None:
    held, _ = _setup(qtbot, hold_ms=0)
    held.press(QPoint(400, 300), Qt.MouseButton.RightButton)
    assert held.menu.is_tracking()
