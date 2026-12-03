"""桌面常驻悬浮图标：顶层窗口、点击不抢焦点、主窗口关掉后仍在。

这就是 pinpix / 截图 / 贴图 / 录屏 那类工具桌面上的圆标。它是一个真正的顶层窗口，
不是「浮在内容上的子控件」。

关键只有一条：``Qt.WindowType.WindowDoesNotAcceptFocus``。它让点击不把前台从用户
正在打字的程序抢走。Qt 在 Windows 上为这条标志设上 ``WS_EX_NOACTIVATE`` 并处理
``WM_MOUSEACTIVATE``；自己手写那两条**反而无效**。所以这个文件里没有 ``ctypes``，
也没有 ``nativeEvent``。

它自己不会让进程活下来。要「主窗口关掉后还有东西在」，用
``App.run(..., float_ball=True)``，或在退出前自行
``setQuitOnLastWindowClosed(False)``。
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

from PySide6.QtCore import QEvent, QPoint, QRect, Qt, Signal
from PySide6.QtGui import QGuiApplication, QMouseEvent, QScreen
from PySide6.QtWidgets import QWidget

from psi6.runtime.config import ConfigStore
from psi6.theme.runtime import token_int
from psi6.ui.actions import ActionSpec, ActionStore
from psi6.ui.floating.drag import DragTracker, slide_to
from psi6.ui.floating.position import Anchor, Placement, anchor_for, clamp_rect, place
from psi6.ui.floating.surface import FloatSurface

__all__ = ["DesktopFloatIcon", "DESKTOP_STATE_FILE", "EXPAND_DIRECTIONS"]

DESKTOP_STATE_FILE = "desktop_floats.json"
EXPAND_DIRECTIONS: tuple[str, ...] = ("up", "down", "left", "right", "fan")


class _DesktopActionDot(FloatSurface):
    """桌面图标展开后的一项。它也是不可激活窗口，点它同样不抢前台。"""

    activated = Signal(str)

    def __init__(self, action: ActionSpec, *, size: str, variant: str) -> None:
        super().__init__(icon=action.icon or "circle-dot", size=size, variant=variant, parent=None)
        self.setObjectName("psi6DesktopFloatItem")
        self._action = action
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setToolTip(action.label())
        self.setAccessibleName(action.label())
        self.set_enabled_look(action.enabled)

    @property
    def action(self) -> ActionSpec:
        return self._action

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if not self._enabled_look or self._loading:
            return
        self.activated.emit(self._action.key)


class DesktopFloatIcon(FloatSurface):
    """桌面常驻的悬浮图标。

    与 ``FloatingButton`` 的区别只有三处，但每一处都改变用法：

    1. 没有宿主：它不属于任何窗口，位置按**屏幕工作区**算。
    2. 主窗口关掉后仍在。
    3. 点击永不抢前台（``WindowDoesNotAcceptFocus``）。

    ``click_through=True`` 会让窗口完全不可命中：点击穿透到下面的程序，但悬停、
    Tooltip 与自定义高亮**一并失效**。这是 Qt 标志的固有限制，不是缺陷。
    """

    clicked = Signal()
    activated = Signal(str)
    moved = Signal(object)
    expansion_changed = Signal(bool)

    def __init__(
        self,
        *,
        name: str = "",
        icon: str = "camera",
        text: str = "",
        tooltip: str = "",
        variant: str = "surface",
        size: str = "md",
        edge: str = "right",
        offset: float = 0.75,
        draggable: bool = True,
        snap_to_edge: bool = True,
        expandable: bool = False,
        expand: str = "",
        click_through: bool = False,
    ) -> None:
        super().__init__(icon=icon, size=size, variant=variant, parent=None)
        self._name = str(name).strip()
        self._text = str(text)
        self._tooltip = str(tooltip)
        self._draggable = bool(draggable)
        self._snap_to_edge = bool(snap_to_edge)
        self._expandable = bool(expandable)
        self._expand_request = str(expand)
        self._click_through = bool(click_through)
        if self._click_through and self._draggable:
            raise ValueError("点击穿透与拖动不能同时开启：穿透后窗口收不到任何鼠标事件")
        self._actions: list[ActionSpec] = []
        self._expanded = False
        self._panel: list[_DesktopActionDot] = []

        self._anchor = Anchor(edge, offset)
        self.apply_metrics()
        self._configure_window()
        self._drag = DragTracker(self, bounds=self.bounds)
        self._place_from_anchor()
        self._apply_tooltip()
        self.setAccessibleName(self._accessible_text())
        app = QGuiApplication.instance()
        if app is not None:
            app.installEventFilter(self)

    # ---- 窗口 ----

    def _configure_window(self) -> None:
        """一条标志替掉全部 Win32 手写：``WindowDoesNotAcceptFocus``。

        不要加 ``Qt.Tool`` 以外的窗口类型，也不要自己写 ``nativeEvent`` 拦
        ``WM_MOUSEACTIVATE`` —— 实测手设 ``WS_EX_NOACTIVATE`` 反而无效。
        """

        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        if self._click_through:
            flags |= Qt.WindowType.WindowTransparentForInput
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

    # ---- 身份 ----

    @property
    def name(self) -> str:
        """持久化主键。为空时从图标派生。"""

        if not self._name:
            self._name = self._icon_name or "desktop-float"
        return self._name

    @property
    def anchor(self) -> Anchor:
        return self._anchor

    @property
    def expanded(self) -> bool:
        return self._expanded

    @property
    def click_through(self) -> bool:
        return self._click_through

    def set_text(self, text: str) -> None:
        self._text = str(text)
        self.setAccessibleName(self._accessible_text())
        self._apply_tooltip()

    def set_tooltip(self, text: str) -> None:
        self._tooltip = str(text)
        self._apply_tooltip()
        self.setAccessibleName(self._accessible_text())

    def set_draggable(self, value: bool) -> None:
        if value and self._click_through:
            raise ValueError("点击穿透时不能开启拖动")
        self._draggable = bool(value)

    def set_click_through(self, value: bool) -> None:
        """切换点击穿透。开启前先关掉拖动，否则收不到鼠标事件。"""

        target = bool(value)
        if target == self._click_through:
            return
        if target and self._draggable:
            raise ValueError("点击穿透与拖动不能同时开启：穿透后窗口收不到任何鼠标事件")
        self._click_through = target
        self._configure_window()
        if self.isVisible():
            # 改窗口标志会重建原生窗口，必须重新显示。
            self.show()

    # ---- 动作 ----

    def set_actions(self, actions: ActionStore | Sequence[ActionSpec]) -> None:
        if isinstance(actions, ActionStore):
            self._actions = actions.visible()
        else:
            self._actions = [
                item for item in actions if isinstance(item, ActionSpec) and item.visible
            ]
        self._rebuild_panel()

    def add_action(self, action: ActionSpec) -> ActionSpec:
        if not isinstance(action, ActionSpec):
            raise TypeError("DesktopFloatIcon 只接受 ActionSpec")
        self._actions.append(action)
        self._rebuild_panel()
        return action

    def remove_action(self, key: str) -> bool:
        before = len(self._actions)
        self._actions = [item for item in self._actions if item.key != str(key)]
        if len(self._actions) == before:
            return False
        self._rebuild_panel()
        return True

    def action_list(self) -> list[ActionSpec]:
        """当前面板里的动作。不要叫 ``actions``：``QWidget`` 已有同名方法。"""

        return list(self._actions)

    def set_expand(self, direction: str) -> None:
        self._expand_request = str(direction)

    def expand_panel(self) -> None:
        if not self._expandable or self._expanded or not self._actions:
            return
        if self._click_through:
            return
        self._expanded = True
        self._layout_panel()
        self.expansion_changed.emit(True)

    def collapse_panel(self) -> None:
        if not self._expanded:
            return
        self._expanded = False
        for item in self._panel:
            item.hide()
        self.expansion_changed.emit(False)

    def is_expanded(self) -> bool:
        return self._expanded

    def panel_items(self) -> list[QWidget]:
        return list(self._panel)

    # ---- 位置 ----

    def bounds(self) -> QRect:
        """图标当前所在屏的可用工作区。不是主屏，也不是「上次那块屏」。"""

        screen = self._current_screen()
        if screen is None:
            return QRect()
        return screen.availableGeometry()

    def _current_screen(self) -> QScreen | None:
        if self.isVisible():
            screen = self.screen()
            if isinstance(screen, QScreen):
                return screen
        app = QGuiApplication.instance()
        if app is None:
            return None
        return QGuiApplication.primaryScreen()

    def place_default(self) -> None:
        """放到主屏工作区右下角。显示之前调用。"""

        app = QGuiApplication.instance()
        screen = QGuiApplication.primaryScreen()
        if app is None or screen is None:
            return
        bounds = screen.availableGeometry()
        gap = max(0, token_int("space_md", 12))
        self.move(
            bounds.left() + bounds.width() - self.width() - gap,
            bounds.top() + bounds.height() - self.height() - gap,
        )
        self._anchor = anchor_for(self.geometry(), bounds)

    def set_anchor(self, anchor: Anchor) -> None:
        self._anchor = anchor
        self._place_from_anchor()

    def state(self) -> dict[str, Any]:
        return {
            "edge": self._anchor.edge,
            "offset": round(self._anchor.offset, 4),
            "expanded": self._expanded,
            "screen": self._screen_key(),
        }

    def set_state(self, payload: object) -> None:
        if not isinstance(payload, dict):
            return
        self._anchor = Anchor.from_dict(payload)
        self._place_from_anchor()

    def save_state(self, store: ConfigStore, app_name: str) -> None:
        existing = store.load_data(app_name, DESKTOP_STATE_FILE)
        payload: dict[str, Any] = dict(existing) if isinstance(existing, dict) else {}
        payload[self.name] = self.state()
        store.save_data(app_name, DESKTOP_STATE_FILE, payload)

    def restore_state(self, store: ConfigStore, app_name: str) -> bool:
        payload = store.load_data(app_name, DESKTOP_STATE_FILE)
        if not isinstance(payload, dict):
            return False
        entry = payload.get(self.name)
        if not isinstance(entry, dict):
            return False
        self.set_state(entry)
        return True

    def _screen_key(self) -> str:
        screen = self._current_screen()
        return screen.name() if isinstance(screen, QScreen) else ""

    def _place_from_anchor(self) -> None:
        bounds = self.bounds()
        if bounds.width() <= 0 or bounds.height() <= 0:
            return
        point = place(Placement(anchor=self._anchor, size=self.size(), bounds=bounds))
        self.setGeometry(QRect(point, self.size()))

    # ---- 鼠标 ----

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if not self._enabled_look or self._loading:
            event.accept()
            return
        if self._draggable and self._drag.press(event):
            # 按下时不折叠：这一次可能是「点自己收起」，先折叠会让第二次点击
            # 变成「先收再开」。真的开始拖动时才收，见 move。
            self._set_pressed(True)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag.is_pressed:
            if self._drag.move(event) and self._expanded:
                self.collapse_panel()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if not self._drag.is_pressed:
            super().mouseReleaseEvent(event)
            return
        outcome = self._drag.release(event)
        self._set_pressed(False)
        if outcome.moved:
            self._settle_after_drag()
        elif outcome.clicked:
            self._handle_click()
        event.accept()

    def _handle_click(self) -> None:
        if self._expandable:
            if self._expanded:
                self.collapse_panel()
            else:
                self.expand_panel()
            return
        self.clicked.emit()

    def _settle_after_drag(self) -> None:
        target = self._snapped_rect()
        slide_to(self, target.topLeft(), on_finish=lambda: self._commit_anchor(target))

    def _snapped_rect(self) -> QRect:
        bounds = self.bounds()
        if not self._snap_to_edge:
            return clamp_rect(self.geometry(), bounds)
        anchor = anchor_for(self.geometry(), bounds)
        point = place(Placement(anchor=anchor, size=self.size(), bounds=bounds))
        return QRect(point, self.size())

    def _commit_anchor(self, rect: QRect) -> None:
        self.setGeometry(rect)
        if self._snap_to_edge:
            self._anchor = anchor_for(rect, self.bounds())
        self._hide_panel()
        self.moved.emit(self._anchor)

    # ---- 展开面板 ----

    def _layout_panel(self) -> None:
        self._rebuild_panel()
        positions = self._panel_positions(self.pos())
        for item, point in zip(self._panel, positions, strict=False):
            # 不夹到屏幕边界：面板项是图标的视觉延伸，夹取会把多个项叠在同一点。
            # 方向与间距已经保证它们沿一条线排开。
            item.setGeometry(QRect(point, item.size()))
            item.show()
            item.raise_()

    def _panel_positions(self, origin: QPoint) -> list[QPoint]:
        gap = max(4, token_int("space_sm", 8))
        step = self.width() + gap
        count = len(self._panel)
        direction = self._resolve_direction()
        points: list[QPoint] = []
        for index in range(1, count + 1):
            distance = step * index
            if direction == "up":
                points.append(QPoint(origin.x(), origin.y() - distance))
            elif direction == "down":
                points.append(QPoint(origin.x(), origin.y() + distance))
            elif direction == "left":
                points.append(QPoint(origin.x() - distance, origin.y()))
            elif direction == "right":
                points.append(QPoint(origin.x() + distance, origin.y()))
            else:
                ratio = 0.0 if count == 1 else (index - 1) / (count - 1)
                angle = math.radians(-45.0 + 90.0 * ratio)
                points.append(
                    QPoint(
                        origin.x() - round(distance * math.cos(angle)),
                        origin.y() - round(distance * math.sin(angle)),
                    )
                )
        return points

    def _resolve_direction(self) -> str:
        value = self._expand_request.strip().lower()
        if value in EXPAND_DIRECTIONS:
            return value
        if value:
            raise ValueError(
                f"expand 只能是空串或 {', '.join(EXPAND_DIRECTIONS)}，收到 {self._expand_request!r}"
            )
        return {"right": "left", "left": "right", "bottom": "up", "top": "down"}.get(
            self._anchor.edge, "up"
        )

    def _rebuild_panel(self) -> None:
        for item in self._panel:
            item.hide()
            item.deleteLater()
        self._panel = []
        if not self._expandable:
            return
        for action in self._actions:
            item = _DesktopActionDot(action, size=self.size_name, variant=self.variant)
            item.activated.connect(self._run_panel_action)
            self._panel.append(item)

    def _run_panel_action(self, key: str) -> None:
        self.collapse_panel()
        for action in self._actions:
            if action.key != key:
                continue
            if not action.is_triggerable():
                return
            if action.checkable:
                action.checked = not action.checked
            callback = action.callback
            if callback is not None:
                callback()
            self.activated.emit(action.key)
            return

    def _hide_panel(self) -> None:
        for item in self._panel:
            item.hide()

    # ---- 生命周期 ----

    def eventFilter(self, watched, event):  # type: ignore[override]
        """屏幕增删、缩放变化时重算位置。图标可能正落在一块已经不存在的屏上。"""

        if event.type() in {
            QEvent.Type.ScreenChangeInternal,
            QEvent.Type.DevicePixelRatioChange,
        }:
            self.apply_metrics()
            self._place_from_anchor()
        return super().eventFilter(watched, event)

    def _apply_metrics(self) -> None:
        self.apply_metrics()

    def _apply_tooltip(self) -> None:
        self.setToolTip(self._tooltip or self._text)

    def _accessible_text(self) -> str:
        return self._text or self._tooltip or self._name or "桌面悬浮图标"

    def keyPressEvent(self, event) -> None:  # type: ignore[override]
        """不可激活窗口收不到键盘；这里只是显式表达「我们不处理键盘」。"""

        event.ignore()

    def closeEvent(self, event) -> None:  # type: ignore[override]
        self.collapse_panel()
        super().closeEvent(event)
