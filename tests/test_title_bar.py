"""自绘标题栏：标题、图标、最大化状态与拖出最大化的几何。"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, QSize, Qt
from PySide6.QtWidgets import QWidget
from pytestqt.qtbot import QtBot

from psi6.ui.title_bar import TitleBar, drag_origin_after_restore


def _bar(qtbot: QtBot) -> tuple[QWidget, TitleBar]:
    from PySide6.QtWidgets import QVBoxLayout

    host = QWidget()
    host.resize(480, 360)
    bar = TitleBar(host, title="psi6", parent=host)
    column = QVBoxLayout(host)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(0)
    column.addWidget(bar)
    column.addStretch(1)
    host.setProperty("psi6TitleBar", bar)
    qtbot.addWidget(host)
    return host, bar


def test_title_and_icon_setters(qtbot: QtBot) -> None:
    _host, bar = _bar(qtbot)
    assert bar._title.text() == "psi6"
    assert bar.icon_name == "grid"

    bar.set_title("索引")
    bar.set_icon("folder")
    assert bar._title.text() == "索引"
    assert bar.icon_name == "folder"


def test_max_button_follows_window_state(qtbot: QtBot) -> None:
    host, bar = _bar(qtbot)
    bar.sync_max_button()
    assert bar._max.toolTip() == "最大化"

    host.showMaximized()
    bar.sync_max_button()
    assert bar._max.toolTip() == "还原"

    host.showNormal()
    bar.sync_max_button()
    assert bar._max.toolTip() == "最大化"


def test_toggle_max_button_switches_state(qtbot: QtBot) -> None:
    host, bar = _bar(qtbot)
    host.show()
    qtbot.waitExposed(host)

    bar._max.click()
    assert host.isMaximized() is True
    assert bar._max.toolTip() == "还原"

    bar._max.click()
    assert host.isMaximized() is False
    assert bar._max.toolTip() == "最大化"


def test_double_click_toggles_max(qtbot: QtBot) -> None:
    host, bar = _bar(qtbot)
    host.show()
    qtbot.waitExposed(host)

    bar.mouseDoubleClickEvent(_double_click(bar))
    assert host.isMaximized() is True
    bar.mouseDoubleClickEvent(_double_click(bar))
    assert host.isMaximized() is False


def _double_click(bar: TitleBar):
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent

    point = QPointF(bar.width() / 2, bar.height() / 2)
    return QMouseEvent(
        QEvent.Type.MouseButtonDblClick,
        point,
        point,
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )


def test_controls_rect_covers_all_three_buttons(qtbot: QtBot) -> None:
    host, bar = _bar(qtbot)
    host.show()
    qtbot.waitExposed(host)

    rect = bar.controls_rect_in(host)
    assert rect.contains(bar._min.mapTo(host, QPoint(0, 0)))
    assert rect.contains(bar._close.mapTo(host, QPoint(bar._close.width(), bar._close.height())))
    assert rect.width() >= bar._min.width() + bar._max.width() + bar._close.width()


def test_drag_origin_after_restore_clamps_ratio() -> None:
    """光标按比例落在还原窗口的标题栏上；比例越界时收在 0..1。"""

    origin = drag_origin_after_restore(QPoint(1000, 500), QSize(400, 300), 0.5, 12)
    assert origin == QPoint(1000 - 200, 500 - 12)

    assert drag_origin_after_restore(QPoint(1000, 500), QSize(400, 300), 2.0, 12).x() == 600
    assert drag_origin_after_restore(QPoint(1000, 500), QSize(400, 300), -1.0, 12).x() == 1000
    # 宽度至少为 1，避免除零。
    assert drag_origin_after_restore(QPoint(50, 60), QSize(0, 0), 0.5, 10) == QPoint(50, 50)


def _mouse(bar: TitleBar, kind: QEvent.Type, local: QPoint, button=Qt.MouseButton.LeftButton):
    """合成鼠标事件；全局坐标按标题栏当前在屏幕上的位置换算。"""

    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QMouseEvent

    local_point = QPointF(local)
    global_point = QPointF(bar.mapToGlobal(local))
    return QMouseEvent(
        kind, local_point, global_point, button, button, Qt.KeyboardModifier.NoModifier
    )


def test_press_drag_release_moves_host(qtbot: QtBot) -> None:
    host, bar = _bar(qtbot)
    host.move(100, 100)
    host.show()
    qtbot.waitExposed(host)

    bar.mousePressEvent(_mouse(bar, QEvent.Type.MouseButtonPress, QPoint(60, 10)))
    # 偏移 = 光标全局坐标 - 宿主外框左上角；offscreen 下外框可比内容多 2px 边。
    expected_offset = bar.mapToGlobal(QPoint(60, 10)) - host.frameGeometry().topLeft()
    assert bar._drag_offset == expected_offset

    move = _mouse(bar, QEvent.Type.MouseMove, QPoint(140, 30))
    bar.mouseMoveEvent(move)
    assert host.frameGeometry().topLeft() == move.globalPosition().toPoint() - expected_offset

    bar.mouseReleaseEvent(_mouse(bar, QEvent.Type.MouseButtonRelease, QPoint(140, 30)))
    assert bar._drag_offset is None


def test_drag_out_of_maximized_restores_under_cursor(qtbot: QtBot) -> None:
    """从最大化拖出：窗口还原，左上角对齐到光标按比例的位置。"""

    host, bar = _bar(qtbot)
    host.showMaximized()
    bar.sync_max_button()
    assert host.isMaximized() is True

    bar.mousePressEvent(_mouse(bar, QEvent.Type.MouseButtonPress, QPoint(60, 10)))
    move = _mouse(bar, QEvent.Type.MouseMove, QPoint(140, 30))
    bar.mouseMoveEvent(move)
    assert host.isMaximized() is False
    assert bar._max.toolTip() == "最大化"
    # 还原后标题栏仍在光标下：纵向对齐按下的本地高度，横向按比例落在窗口内。
    origin = host.frameGeometry().topLeft()
    assert origin.y() == move.globalPosition().toPoint().y() - 10
    cursor_x = move.globalPosition().toPoint().x() - origin.x()
    assert 0 <= cursor_x <= host.frameGeometry().width()


def test_right_button_press_falls_through(qtbot: QtBot) -> None:
    """右键不进入拖动，标题栏留给上下文菜单。"""

    host, bar = _bar(qtbot)
    host.show()
    qtbot.waitExposed(host)

    bar.mousePressEvent(
        _mouse(bar, QEvent.Type.MouseButtonPress, QPoint(60, 10), Qt.MouseButton.RightButton)
    )
    assert bar._drag_offset is None


def test_close_button_hover_uses_on_primary_ink(qtbot: QtBot) -> None:
    """关闭按钮悬停变红底，图标墨色切到 ``on_primary``。"""

    _host, bar = _bar(qtbot)
    assert bar.eventFilter(bar._close, QEvent(QEvent.Type.HoverEnter)) is False
    assert bar._close.property("psi6IconColor") != ""
    assert bar.eventFilter(bar._close, QEvent(QEvent.Type.HoverLeave)) is False
    assert bar._close.property("psi6IconColor") == ""
