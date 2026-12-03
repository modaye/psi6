"""按下→拖动→松开的判定：点击和拖动只能二选一。

最容易做错的地方是「用户想点，但鼠标抖了两个像素，结果按钮被拖走」。所以只有移动
超过系统拖动阈值才进入拖动，没超过就当成点击。

``FloatBall`` 里的那段逻辑已经验证过，这里抽出来给所有浮动件复用，避免三份略有
不同的实现。它只管状态与几何，不碰样式、不碰业务回调。

用法：

    drag = DragTracker(widget)
    drag.press(event)                  # 返回 True 表示开始跟踪
    drag.move(event)                   # 拖动中会自己 move 控件
    if drag.release(event):            # True = 这一次是点击
        handle_click()
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication, QWidget

from psi6.ui import motion
from psi6.ui.floating.position import clamp_rect

__all__ = ["DragOutcome", "DragTracker", "drag_threshold", "slide_to"]

_DEFAULT_THRESHOLD = 10


def drag_threshold() -> int:
    """系统认作拖动的最小位移。没有 ``QApplication`` 时用 10。"""

    app = QApplication.instance()
    if isinstance(app, QApplication):
        return max(1, int(app.startDragDistance()))
    return _DEFAULT_THRESHOLD


@dataclass(frozen=True)
class DragOutcome:
    """一次松手的结论。"""

    clicked: bool
    moved: bool
    rect: QRect

    @property
    def dragged(self) -> bool:
        """``moved`` 的别名。读起来更像「这次拖动过」。"""

        return self.moved


class DragTracker:
    """挂在**一个**控件上的拖动判定。每个浮动件各持一份。

    ``bounds`` 可以是 ``None``，也可以在拖动过程中变：边界通常要现算（宿主缩放、
    屏幕切换），所以它是个可调用对象而不是固定矩形。传 ``None`` 表示不夹取，
    用于测试或「自己管位置」的场景。
    """

    __slots__ = (
        "_bounds",
        "_dragged",
        "_origin",
        "_pressed",
        "_starting_rect",
        "_threshold",
        "_widget",
    )

    def __init__(
        self,
        widget: QWidget,
        *,
        bounds: object = None,
        threshold: int | None = None,
    ) -> None:
        self._widget = widget
        self._bounds = bounds
        self._threshold = drag_threshold() if threshold is None else max(0, int(threshold))
        self._pressed = False
        self._dragged = False
        self._origin = QPoint()
        self._starting_rect = QRect()

    # ---- 状态 ----

    @property
    def is_pressed(self) -> bool:
        return self._pressed

    @property
    def is_dragging(self) -> bool:
        return self._dragged

    def set_bounds(self, bounds: object) -> None:
        """换边界来源。可以传 ``QRect``，也可以传返回 ``QRect | None`` 的函数。"""

        self._bounds = bounds

    # ---- 事件 ----

    def press(
        self, event: QMouseEvent, *, button: Qt.MouseButton = Qt.MouseButton.LeftButton
    ) -> bool:
        """记下起点并抓住鼠标。不是左键时返回 ``False``，调用方交回父类。"""

        if event.button() != button:
            return False
        self._pressed = True
        self._dragged = False
        self._origin = event.globalPosition().toPoint()
        self._starting_rect = self._widget.geometry()
        self._widget.grabMouse()
        return True

    def move(self, event: QMouseEvent) -> bool:
        """拖动中移动控件。返回 ``True`` 表示这次真的移动过。"""

        if not self._pressed:
            return False
        if not (event.buttons() & Qt.MouseButton.LeftButton):
            return False
        delta = event.globalPosition().toPoint() - self._origin
        if not self._dragged and delta.manhattanLength() >= self._threshold:
            self._dragged = True
        if not self._dragged:
            return False
        target = self._starting_rect.translated(delta)
        bounds = self._current_bounds()
        if bounds is not None:
            target = clamp_rect(target, bounds)
        self._widget.setGeometry(target)
        return True

    def release(self, event: QMouseEvent) -> DragOutcome:
        """松开。返回这一次是点击还是拖动，以及最终矩形。"""

        rect = self._widget.geometry()
        if not self._pressed:
            return DragOutcome(clicked=False, moved=False, rect=rect)
        if QWidget.mouseGrabber() is self._widget:
            self._widget.releaseMouse()
        clicked = not self._dragged and event.button() == Qt.MouseButton.LeftButton
        moved = self._dragged
        self._pressed = False
        self._dragged = False
        return DragOutcome(clicked=clicked, moved=moved, rect=rect)

    def cancel(self) -> None:
        """放弃这一次跟踪，比如窗口失活或控件被禁用。"""

        if QWidget.mouseGrabber() is getattr(self, "_widget", None):
            self._widget.releaseMouse()
        self._pressed = False
        self._dragged = False

    # ---- 内部 ----

    def _current_bounds(self) -> QRect | None:
        source = self._bounds
        if source is None:
            return None
        if isinstance(source, QRect):
            return source
        if callable(source):
            value = source()
            return value if isinstance(value, QRect) else None
        return None


def slide_to(
    widget: QWidget,
    target: QPoint,
    *,
    on_finish: Callable[[], None] | None = None,
) -> None:
    """把控件滑到目标位置。

    ``motion.animate`` 只接数字属性，``pos`` 是 ``QPoint``，所以走
    ``animate_value`` 逐帧算插值。减少动效时直接到位并立即回调。
    """

    start = widget.pos()
    if start == target:
        widget.move(target)
        if on_finish is not None:
            on_finish()
        return

    def apply(ratio: float) -> None:
        widget.move(
            QPoint(
                round(start.x() + (target.x() - start.x()) * ratio),
                round(start.y() + (target.y() - start.y()) * ratio),
            )
        )

    motion.animate_value(
        widget,
        0.0,
        1.0,
        speed="fast",
        curve="enter",
        on_value=apply,
        on_finish=on_finish,
    )
