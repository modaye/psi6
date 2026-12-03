"""窗口内的悬浮入口：常驻、可拖动、贴边、可展开。

它是**宿主的子控件**，不是独立窗口。所以它不需要 ``setWindowFlags``，也不需要
半透明窗口：宿主移动、缩放、隐藏、销毁时它自动跟着走，少掉一整类平台差异。

要「主窗口关掉后还在」用 ``DesktopFloatIcon``，它才是顶层窗口。
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

from PySide6.QtCore import QEvent, QPoint, QRect, Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QWidget

from psi6.runtime.config import ConfigStore
from psi6.theme.runtime import token_int
from psi6.ui.actions import ActionSpec, ActionStore
from psi6.ui.floating.drag import DragTracker, slide_to
from psi6.ui.floating.overlay import OverlayManager
from psi6.ui.floating.position import Anchor, Placement, anchor_for, clamp_rect, place
from psi6.ui.floating.surface import FloatSurface

__all__ = ["EXPAND_DIRECTIONS", "FloatingButton", "STATE_FILE"]

EXPAND_DIRECTIONS: tuple[str, ...] = ("up", "down", "left", "right", "fan")
STATE_FILE = "floats.json"


class _ActionDot(FloatSurface):
    """展开面板里的一项：与主按钮同款圆形，点了执行对应动作。"""

    activated = Signal(str)

    def __init__(self, action: ActionSpec, *, size: str, variant: str, parent: QWidget) -> None:
        super().__init__(
            icon=action.icon or "circle-dot", size=size, variant=variant, parent=parent
        )
        self.setObjectName("psi6FloatPanelItem")
        self._action = action
        self.setToolTip(action.label())
        self.setAccessibleName(action.label())
        self.set_enabled_look(action.enabled)
        self.hide()

    @property
    def action(self) -> ActionSpec:
        return self._action

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if not self._enabled_look or self._loading:
            return
        self.activated.emit(self._action.key)


class FloatingButton(FloatSurface):
    """宿主窗口里的浮动圆按钮。

    交互只有两种结局：**点击**（未超过系统拖动阈值）或**拖动**（超过阈值后跟随鼠标，
    松手吸附到最近的边）。中间不存在「既算点又算拖」的模糊地带——那正是这类控件
    最常见的 bug。

    ``expandable=True`` 时点一下展开一组动作；此时**不发** ``clicked``，
    只有点了面板里的某一项才发 ``activated(key)``。一个信号不装两种含义。
    """

    clicked = Signal()
    activated = Signal(str)
    moved = Signal(object)
    expansion_changed = Signal(bool)

    def __init__(
        self,
        host: QWidget,
        *,
        name: str = "",
        icon: str = "spark",
        text: str = "",
        tooltip: str = "",
        variant: str = "surface",
        size: str = "md",
        edge: str = "right",
        offset: float = 1.0,
        draggable: bool = True,
        snap_to_edge: bool = True,
        expandable: bool = False,
        expand: str = "",
    ) -> None:
        if host is None:
            raise ValueError("FloatingButton 必须有一个宿主窗口或页面")
        super().__init__(icon=icon, size=size, variant=variant, parent=host)
        self._host = host
        self._name = str(name).strip()
        self._text = str(text)
        self._tooltip = str(tooltip)
        self._draggable = bool(draggable)
        self._snap_to_edge = bool(snap_to_edge)
        self._expandable = bool(expandable)
        self._expand_request = str(expand)
        self._actions: list[ActionSpec] = []
        self._expanded = False
        self._panel: list[_ActionDot] = []

        self._manager = OverlayManager.for_host(host)
        self._manager.register(self)
        self._anchor = Anchor(edge, offset)
        self._drag = DragTracker(self, bounds=self.bounds)
        self.apply_metrics()
        self._place_from_anchor()
        self._apply_tooltip()
        self.setAccessibleName(self._accessible_text())
        self.hide()

    # ---- 身份 ----

    @property
    def name(self) -> str:
        """持久化主键。为空时从图标派生，并在同宿主内去重。"""

        if not self._name:
            self._name = self._derive_name()
        return self._name

    @property
    def anchor(self) -> Anchor:
        return self._anchor

    @property
    def expanded(self) -> bool:
        return self._expanded

    @property
    def draggable(self) -> bool:
        return self._draggable

    def set_text(self, text: str) -> None:
        self._text = str(text)
        self.setAccessibleName(self._accessible_text())
        self._apply_tooltip()

    def set_tooltip(self, text: str) -> None:
        self._tooltip = str(text)
        self._apply_tooltip()
        self.setAccessibleName(self._accessible_text())

    def set_draggable(self, value: bool) -> None:
        self._draggable = bool(value)

    def set_snap_to_edge(self, value: bool) -> None:
        self._snap_to_edge = bool(value)

    # ---- 动作 ----

    def set_actions(self, actions: ActionStore | Sequence[ActionSpec]) -> None:
        """接受 ``ActionStore`` 或 ``ActionSpec`` 序列。隐藏项不进入面板。"""

        if isinstance(actions, ActionStore):
            self._actions = actions.visible()
        else:
            self._actions = [
                item for item in actions if isinstance(item, ActionSpec) and item.visible
            ]
        self._rebuild_panel()

    def add_action(self, action: ActionSpec) -> ActionSpec:
        if not isinstance(action, ActionSpec):
            raise TypeError("FloatingButton 只接受 ActionSpec")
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
        """当前面板里的控件。测试与无障碍检查用。"""

        return list(self._panel)

    # ---- 位置 ----

    def set_anchor(self, anchor: Anchor) -> None:
        self._anchor = anchor
        self._place_from_anchor()

    def bounds(self) -> QRect:
        """可放置区域。由 ``OverlayManager`` 给出，已扣掉间距与状态栏。"""

        return self._manager.bounds()

    def state(self) -> dict[str, Any]:
        return {
            "edge": self._anchor.edge,
            "offset": round(self._anchor.offset, 4),
            "expanded": self._expanded,
        }

    def set_state(self, payload: object) -> None:
        """恢复位置。非法字段跳过，不抛错。"""

        if not isinstance(payload, dict):
            return
        self._anchor = Anchor.from_dict(payload)
        self._place_from_anchor()
        if bool(payload.get("expanded")) and self._expandable:
            self.expand_panel()

    def save_state(self, store: ConfigStore, app_name: str) -> None:
        """把锚点写进 ``floats.json``，按 ``name`` 分键，与其它浮动件共存。"""

        existing = store.load_data(app_name, STATE_FILE)
        payload: dict[str, Any] = dict(existing) if isinstance(existing, dict) else {}
        payload[self.name] = self.state()
        store.save_data(app_name, STATE_FILE, payload)

    def restore_state(self, store: ConfigStore, app_name: str) -> bool:
        payload = store.load_data(app_name, STATE_FILE)
        if not isinstance(payload, dict):
            return False
        entry = payload.get(self.name)
        if not isinstance(entry, dict):
            return False
        self.set_state(entry)
        return True

    # ---- 鼠标 ----

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if not self._enabled_look or self._loading:
            event.accept()
            return
        if self._draggable and self._drag.press(event):
            # 按下时不折叠面板：这一次可能是「点自己收起」，折叠会把它变成
            # 「先收起再展开」，第二次点击就关不掉。真的开始拖动时才收，见 move。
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
        """松手后吸附最近边并把锚点写回。减少动效时直接到位。"""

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
        self._anchor = anchor_for(rect, self.bounds()) if self._snap_to_edge else self._anchor
        if self._expanded:
            self.collapse_panel()
        else:
            self._hide_panel()
        self.moved.emit(self._anchor)

    def _place_from_anchor(self) -> None:
        bounds = self.bounds()
        if bounds.width() <= 0 or bounds.height() <= 0:
            return
        point = place(Placement(anchor=self._anchor, size=self.size(), bounds=bounds))
        self.setGeometry(QRect(point, self.size()))

    def _overlay_relayout(self) -> None:
        """宿主缩放、换屏或换密度时由 ``OverlayManager`` 叫到。"""

        self.apply_metrics()
        self._place_from_anchor()
        if self._expanded:
            self.collapse_panel()

    # ---- 展开面板 ----

    def _layout_panel(self) -> None:
        self._rebuild_panel()
        origin = self.pos()
        positions = self._panel_positions(origin)
        for item, point in zip(self._panel, positions, strict=False):
            # 不夹到宿主边界：面板项是独立的视觉延伸，夹取会把它们全部叠在同一点。
            # 让它们按方向排到宿主外面，由调用方保证宿主够大。
            item.setGeometry(QRect(point, item.size()))
            item.show()
            item.raise_()
        self.raise_()

    def _panel_positions(self, origin: QPoint) -> list[QPoint]:
        """每一项的左上角。线性方向直接排开，``fan`` 沿弧线。"""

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
        """空串按吸附边反推：贴右边就往左展开，贴底就往上展开。"""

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
        """按当前动作重建面板项。旧项隐藏后删掉，避免残留点击热区。"""

        for item in self._panel:
            item.hide()
            item.deleteLater()
        self._panel = []
        if not self._expandable:
            return
        for action in self._actions:
            item = _ActionDot(
                action,
                size=self.size_name,
                variant=self.variant,
                parent=self._host,
            )
            item.activated.connect(self._run_panel_action)
            self._panel.append(item)

    def _run_panel_action(self, key: str) -> None:
        """面板项被点击：收起面板，再执行动作。

        先收起再执行，让回调里弹出的对话框或 Toast 不会被面板挡住。
        """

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

    # ---- 其他 ----

    def _apply_tooltip(self) -> None:
        self.setToolTip(self._tooltip or self._text)

    def _accessible_text(self) -> str:
        return self._text or self._tooltip or self._name or "悬浮入口"

    def _derive_name(self) -> str:
        """从图标派生，并避开同宿主已用的键。"""

        base = self._icon_name or "float"
        used = {
            str(getattr(widget, "_name", ""))
            for widget in self._manager.members()
            if getattr(widget, "_name", "")
        }
        if base not in used:
            return base
        index = 2
        while f"{base}-{index}" in used:
            index += 1
        return f"{base}-{index}"

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.EnabledChange:
            self.set_enabled_look(self.isEnabled())

    def hideEvent(self, event) -> None:  # type: ignore[override]
        self.collapse_panel()
        super().hideEvent(event)
