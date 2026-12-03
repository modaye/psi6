"""按住—移动—释放（marking menu）：把轮盘接到一次按住操作上。

这是效率最高的一种用法：按住不放 → 轮盘出来 → 朝某个方向一甩 → 松手直接执行。
不用先把光标移到菜单上再点，方向对了就行。

三件事必须一起处理，否则体验会退化成「又一个弹窗」：

1. **延迟打开**。按下立刻弹轮盘，会让普通拖动与单击都先闪一下菜单。
   所以按下后等 ``hold_ms``，且期间位移没超过拖动阈值，才打开。
2. **事件归属**。按下发生在轮盘显示之前，那些鼠标事件属于触发它的控件。
   所以按住期间由 ``HeldRadial`` 持续把光标位置喂给轮盘，而不是让轮盘自己收事件。
3. **取消**。拖回中心或拖到环外松手只关闭不执行——按住式最容易误触，
   必须有一个「反悔」的动作。
"""

from __future__ import annotations

from PySide6.QtCore import QObject, QPoint, Qt, QTimer, Signal

from psi6.ui.floating.drag import drag_threshold
from psi6.ui.radial.radial_menu import RadialMenu

__all__ = ["HeldRadial", "HOLD_MS"]

HOLD_MS = 180
"""按下多久才算「按住」。太短会和单击抢，太长会显得迟钝。"""


class HeldRadial(QObject):
    """把「按住某处 → 甩向一个方向 → 松手」接到 ``RadialMenu`` 上。

    典型接法是在触发控件上重写三个鼠标事件：

        self._held = HeldRadial(menu, parent=self)
        def mousePressEvent(self, event):
            self._held.press(event.globalPosition().toPoint(), event.button())
        def mouseMoveEvent(self, event):
            self._held.move(event.globalPosition().toPoint())
        def mouseReleaseEvent(self, event):
            self._held.release(event.globalPosition().toPoint())

    ``pressed`` 在「判定为按住并已打开轮盘」时发出；``released`` 给出执行的 key
    （取消时为 ``None``）。触发控件据此决定「这一次不再当成点击」。
    """

    pressed = Signal()
    released = Signal(object)
    cancelled = Signal()

    def __init__(
        self,
        menu: RadialMenu,
        *,
        button: Qt.MouseButton = Qt.MouseButton.RightButton,
        hold_ms: int = HOLD_MS,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent if parent is not None else menu)
        self._menu = menu
        self._button = button
        self._hold_ms = max(0, int(hold_ms))
        self._press_pos: QPoint | None = None
        self._origin = QPoint()
        self._moved = False
        self._active = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._on_hold)

    # ---- 状态 ----

    @property
    def menu(self) -> RadialMenu:
        return self._menu

    def is_active(self) -> bool:
        """轮盘是否已经因为这次按住而打开。"""

        return self._active

    def set_button(self, button: Qt.MouseButton) -> None:
        self._button = button

    def set_hold_ms(self, hold_ms: int) -> None:
        self._hold_ms = max(0, int(hold_ms))

    # ---- 事件 ----

    def press(self, global_pos: QPoint, button: Qt.MouseButton) -> bool:
        """记下按下。返回 ``True`` 表示这次按住可能变成轮盘。

        调用方可以据此决定要不要继续走自己的拖动逻辑：返回 ``True`` 时不要
        同时开始拖动，否则一次按住会既拖控件又开轮盘。
        """

        if button != self._button:
            return False
        if self._active:
            return True
        self._press_pos = QPoint(global_pos)
        self._origin = QPoint(global_pos)
        self._moved = False
        if self._hold_ms <= 0:
            self._on_hold()
        else:
            self._timer.start(self._hold_ms)
        return True

    def move(self, global_pos: QPoint) -> bool:
        """更新光标位置。返回 ``True`` 表示这一次事件已被轮盘消费。"""

        if self._press_pos is None:
            return False
        if not self._active:
            delta = global_pos - self._press_pos
            if delta.manhattanLength() >= drag_threshold():
                self._moved = True
                self._cancel_timer()
            return False
        self._menu.update_pointer(global_pos)
        return True

    def release(self, global_pos: QPoint) -> str | None:
        """松手。返回执行的 key；这次不是按住式交互时返回 ``None``。"""

        if self._press_pos is None:
            return None
        was_active = self._active
        self._cancel_timer()
        self._active = False
        self._press_pos = None
        if not was_active:
            return None
        key = self._menu.release_at(global_pos)
        if key is None:
            self.cancelled.emit()
        self.released.emit(key)
        return key

    def cancel(self) -> None:
        """放弃这一次按住，比如控件被禁用或窗口失活。"""

        self._cancel_timer()
        if self._active:
            self._menu.close()
        self._active = False
        self._press_pos = None
        self.cancelled.emit()

    # ---- 内部 ----

    def _on_hold(self) -> None:
        if self._press_pos is None or self._moved:
            return
        origin = self._origin
        self._active = True
        self._menu.popup_at(origin, tracking=True)
        self.pressed.emit()

    def _cancel_timer(self) -> None:
        if self._timer.isActive():
            self._timer.stop()
