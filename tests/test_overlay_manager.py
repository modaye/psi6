"""浮动层：边界只由经理给出，层级不能压住忙碌层与通知层。"""

from __future__ import annotations

from PySide6.QtCore import QRect
from PySide6.QtWidgets import QWidget
from pytestqt.qtbot import QtBot

from psi6.theme.runtime import token_int
from psi6.ui.floating.overlay import OverlayManager


def test_for_host_is_cached_per_window(qtbot: QtBot) -> None:
    host = QWidget()
    qtbot.addWidget(host)
    first = OverlayManager.for_host(host)
    assert OverlayManager.for_host(host) is first
    assert OverlayManager.peek(host) is first


def test_peek_does_not_create(qtbot: QtBot) -> None:
    host = QWidget()
    qtbot.addWidget(host)
    assert OverlayManager.peek(host) is None


def test_bounds_excludes_margin(qtbot: QtBot) -> None:
    host = QWidget()
    qtbot.addWidget(host)
    host.resize(800, 600)
    manager = OverlayManager.for_host(host)
    gap = manager.margin()
    assert gap == token_int("space_md", 12)
    bounds = manager.bounds()
    assert bounds.left() == gap
    assert bounds.top() == gap
    assert bounds.width() == 800 - 2 * gap


def test_bounds_shrinks_to_zero_when_host_tiny(qtbot: QtBot) -> None:
    host = QWidget()
    qtbot.addWidget(host)
    host.resize(10, 10)
    manager = OverlayManager.for_host(host)
    bounds = manager.bounds()
    assert bounds.width() == 0
    assert bounds.height() == 0


def test_bounds_reserve_status_bar(qtbot: QtBot) -> None:
    """有可见状态栏时底边要让开，通知与按钮不压在进度上。"""

    from psi6.ui.desktop_window import DesktopWindow

    window = DesktopWindow(title="状态栏")
    qtbot.addWidget(window)
    window.resize(800, 600)
    window.show()
    bar = window.statusBar()
    bar.show()
    manager = OverlayManager.for_host(window)
    without_bar = 600 - 2 * manager.margin()
    assert manager.bounds().height() <= without_bar


def test_register_and_unregister(qtbot: QtBot) -> None:
    host = QWidget()
    qtbot.addWidget(host)
    child = QWidget(host)
    manager = OverlayManager.for_host(host)
    manager.register(child)
    assert manager.members() == [child]
    manager.unregister(child)
    assert manager.members() == []


def test_register_is_idempotent(qtbot: QtBot) -> None:
    host = QWidget()
    qtbot.addWidget(host)
    child = QWidget(host)
    manager = OverlayManager.for_host(host)
    manager.register(child)
    manager.register(child)
    assert manager.members() == [child]


def test_destroyed_member_drops_out(qtbot: QtBot) -> None:
    host = QWidget()
    qtbot.addWidget(host)
    child = QWidget(host)
    manager = OverlayManager.for_host(host)
    manager.register(child)
    child.deleteLater()
    qtbot.waitUntil(lambda: manager.members() == [])


def test_reserved_bottom_reports_visible_member_height(qtbot: QtBot) -> None:
    host = QWidget()
    qtbot.addWidget(host)
    host.resize(400, 400)
    host.show()
    qtbot.waitExposed(host)
    child = QWidget(host)
    child.setGeometry(QRect(300, 300, 48, 48))
    child.show()
    manager = OverlayManager.for_host(host)
    manager.register(child)
    reserved = manager.reserved_bottom()
    assert reserved >= 48


def test_reserved_bottom_is_zero_without_members(qtbot: QtBot) -> None:
    host = QWidget()
    qtbot.addWidget(host)
    host.resize(400, 400)
    assert OverlayManager.for_host(host).reserved_bottom() == 0


def test_host_resize_notifies_members(qtbot: QtBot) -> None:
    """宿主缩放时，浮动件必须被叫到，否则会跑到客户区外面。"""

    host = QWidget()
    qtbot.addWidget(host)
    host.resize(600, 400)
    calls: list[int] = []

    class Probe(QWidget):
        def _overlay_relayout(self) -> None:
            calls.append(1)

    child = Probe(host)
    OverlayManager.for_host(host).register(child)
    host.show()
    qtbot.waitExposed(host)
    OverlayManager.for_host(host)._notify_layout()  # Show 事件已经叫过一次
    called_on_show = len(calls)
    host.resize(300, 200)
    qtbot.waitUntil(lambda: len(calls) > called_on_show)
