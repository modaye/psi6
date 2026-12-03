"""贴边工具条：一组悬浮入口排成一列或一行，收起来只剩一个。

它与``FloatingButton`` 的区别是「多个」：一个工具条管若干动作，收起时只显示
一个把手，展开时沿吸附边依次排开。与 ``FloatingButton(expandable=True)`` 的区别
是**位置模型**：工具条的每一项都是自己的入口，不依附某个主按钮；它整体吸附在
窗口边上，展开方向由边决定。

不做停靠、不做分组折叠、不做溢出菜单。这些需要自己的状态矩阵，等真实应用提出。
"""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QEvent, QPoint, QRect, Qt, Signal
from PySide6.QtWidgets import QWidget

from psi6.runtime.config import ConfigStore
from psi6.theme.runtime import token_int
from psi6.ui.actions import ActionSpec, ActionStore
from psi6.ui.floating.floating_button import STATE_FILE, FloatingButton
from psi6.ui.floating.overlay import OverlayManager
from psi6.ui.floating.position import Anchor, Placement, clamp_rect, place

__all__ = ["FloatingToolbar"]

ORIENTATIONS: tuple[str, ...] = ("vertical", "horizontal")


class FloatingToolbar(QWidget):
    """贴边工具条。收起时只剩一个把手，展开时沿边排开。

    它不是按钮的容器布局：每一项都是 ``FloatingButton``，各自以**宿主**为父并按
    绝对位置摆放。这样做是因为工具条会贴边、会翻转到反方向，布局器表达不了这些。

    ``edge`` 决定贴哪条边，也决定展开方向（贴右边就向左展开）。
    """

    activated = Signal(str)
    expansion_changed = Signal(bool)

    # 类级默认值：``orientation`` 校验抛错时，半构造的对象仍会收到
    # ``changeEvent``，那时实例属性还没赋值。
    _handle: FloatingButton | None = None

    def __init__(
        self,
        host: QWidget,
        *,
        name: str = "toolbar",
        text: str = "工具",
        tooltip: str = "快捷工具栏",
        variant: str = "surface",
        size: str = "sm",
        edge: str = "right",
        offset: float = 0.5,
        orientation: str = "vertical",
        expanded: bool = False,
    ) -> None:
        if host is None:
            raise ValueError("FloatingToolbar 必须有一个宿主窗口或页面")
        super().__init__(host)
        self.setObjectName("psi6FloatingToolbar")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.hide()

        resolved_orientation = str(orientation).strip().lower()
        if resolved_orientation not in ORIENTATIONS:
            raise ValueError(f"orientation 只能是 {', '.join(ORIENTATIONS)}，收到 {orientation!r}")
        self._host = host
        self._name = str(name).strip() or "toolbar"
        self._variant = variant
        self._size = size
        self._orientation = resolved_orientation
        self._edge_anchor = Anchor(edge, offset)
        self._expanded = bool(expanded)
        self._actions: list[ActionSpec] = []
        self._items: list[FloatingButton] = []
        self._handle: FloatingButton | None = None
        self._manager = OverlayManager.for_host(host)
        self._manager.register(self)
        self._build_handle(text, tooltip)
        self._build_items()

    # ---- 身份 ----

    @property
    def name(self) -> str:
        return self._name

    @property
    def expanded(self) -> bool:
        return self._expanded

    @property
    def anchor(self) -> Anchor:
        return self._edge_anchor

    def handle(self) -> FloatingButton | None:
        """收起时露出的那个把手。"""

        return self._handle

    def items(self) -> list[FloatingButton]:
        """展开时的每个入口，顺序与 ``set_actions`` 一致。"""

        return list(self._items)

    def action_list(self) -> list[ActionSpec]:
        return list(self._actions)

    # ---- 动作 ----

    def set_actions(self, actions: ActionStore | Sequence[ActionSpec]) -> None:
        source = actions.visible() if isinstance(actions, ActionStore) else list(actions)
        self._actions = [item for item in source if isinstance(item, ActionSpec)]
        self._build_items()
        if self._expanded:
            self._layout_items()

    def add_action(self, action: ActionSpec) -> ActionSpec:
        if not isinstance(action, ActionSpec):
            raise TypeError("FloatingToolbar 只接受 ActionSpec")
        self._actions.append(action)
        self._build_items()
        if self._expanded:
            self._layout_items()
        return action

    def remove_action(self, key: str) -> bool:
        before = len(self._actions)
        self._actions = [item for item in self._actions if item.key != str(key)]
        if len(self._actions) == before:
            return False
        self._build_items()
        if self._expanded:
            self._layout_items()
        return True

    # ---- 展开与收起 ----

    def expand(self) -> None:
        if self._expanded or not self._actions:
            return
        self._expanded = True
        self._layout_items()
        self.expansion_changed.emit(True)

    def collapse(self) -> None:
        if not self._expanded:
            return
        self._expanded = False
        for item in self._items:
            item.hide()
        self.expansion_changed.emit(False)

    def toggle(self) -> None:
        self.collapse() if self._expanded else self.expand()

    def is_expanded(self) -> bool:
        return self._expanded

    # ---- 位置 ----

    def set_anchor(self, anchor: Anchor) -> None:
        self._edge_anchor = anchor
        self._place()

    def state(self) -> dict[str, object]:
        return {
            "edge": self._edge_anchor.edge,
            "offset": round(self._edge_anchor.offset, 4),
            "expanded": self._expanded,
        }

    def set_state(self, payload: object) -> None:
        if not isinstance(payload, dict):
            return
        self._edge_anchor = Anchor.from_dict(payload)
        self._place()
        if bool(payload.get("expanded")):
            self.expand()

    def save_state(self, store: ConfigStore, app_name: str) -> None:
        existing = store.load_data(app_name, STATE_FILE)
        payload: dict[str, object] = dict(existing) if isinstance(existing, dict) else {}
        payload[self._name] = self.state()
        store.save_data(app_name, STATE_FILE, payload)

    def restore_state(self, store: ConfigStore, app_name: str) -> bool:
        payload = store.load_data(app_name, STATE_FILE)
        if not isinstance(payload, dict):
            return False
        entry = payload.get(self._name)
        if not isinstance(entry, dict):
            return False
        self.set_state(entry)
        return True

    def bounds(self) -> QRect:
        return self._manager.bounds()

    # ---- 内部 ----

    def _build_handle(self, text: str, tooltip: str) -> None:
        handle = FloatingButton(
            self._host,
            name=f"{self._name}-handle",
            icon="menu",
            text=text,
            tooltip=tooltip,
            variant=self._variant,
            size=self._size,
            edge=self._edge_anchor.edge,
            offset=self._edge_anchor.offset,
            draggable=False,
        )
        # 先挂到 ``self._handle`` 再 ``show()``：显示会触发 ``_place``，
        # 那里读的正是 ``self._handle``。
        self._handle = handle
        handle.clicked.connect(self.toggle)
        handle.show()

    def _build_items(self) -> None:
        for item in self._items:
            item.hide()
            item.deleteLater()
        self._items = []
        for action in self._actions:
            entry = FloatingButton(
                self._host,
                name=f"{self._name}-{action.key}",
                icon=action.icon or "circle-dot",
                text=action.label(),
                tooltip=action.tooltip or action.label(),
                variant=self._variant,
                size=self._size,
                draggable=False,
            )
            entry.set_enabled_look(action.enabled)
            entry.clicked.connect(lambda name=action.key: self._run(name))
            entry.hide()
            self._items.append(entry)

    def _run(self, key: str) -> None:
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

    def _layout_items(self) -> None:
        """把手在锚点上，各项沿「展开方向」依次排开。"""

        handle = getattr(self, "_handle", None)
        if handle is None:
            return
        base = handle.geometry()
        gap = max(4, token_int("space_sm", 8))
        step = handle.width() + gap
        direction = self._expand_direction()
        bounds = self.bounds()
        for index, item in enumerate(self._items, start=1):
            distance = step * index
            if direction == "up":
                point = QPoint(base.x(), base.y() - distance)
            elif direction == "down":
                point = QPoint(base.x(), base.y() + distance)
            elif direction == "left":
                point = QPoint(base.x() - distance, base.y())
            else:
                point = QPoint(base.x() + distance, base.y())
            rect = clamp_rect(QRect(point, item.size()), bounds)
            item.setGeometry(rect)
            item.show()
            item.raise_()
        handle.raise_()

    def _expand_direction(self) -> str:
        """贴哪条边就朝反方向展开；用 ``orientation`` 约束可选方向。

        贴顶时各项往下排，贴底时往上排，贴右往左，贴左往右——永远朝屏幕内侧。
        """

        if self._orientation == "vertical":
            return "down" if self._edge_anchor.edge == "top" else "up"
        return "left" if self._edge_anchor.edge == "right" else "right"

    def _place(self) -> None:
        handle = getattr(self, "_handle", None)
        if handle is None:
            return
        bounds = self.bounds()
        if bounds.width() <= 0 or bounds.height() <= 0:
            return
        handle.set_anchor(self._edge_anchor)
        point = place(Placement(anchor=self._edge_anchor, size=handle.size(), bounds=bounds))
        handle.setGeometry(QRect(point, handle.size()))
        if self._expanded:
            self._layout_items()

    def _overlay_relayout(self) -> None:
        self._place()
        if self._expanded and not self._items_have_room():
            self.collapse()

    def _items_have_room(self) -> bool:
        """可用空间放不下整条时收起，避免各项叠在一起。"""

        handle = getattr(self, "_handle", None)
        items = getattr(self, "_items", [])
        if handle is None or not items:
            return True
        gap = max(4, token_int("space_sm", 8))
        span = (handle.width() + gap) * (len(items) + 1)
        bounds = self.bounds()
        if self._orientation == "vertical":
            return span <= bounds.height()
        return span <= bounds.width()

    def showEvent(self, event) -> None:  # type: ignore[override]
        self._place()
        super().showEvent(event)

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() in {QEvent.Type.PaletteChange, QEvent.Type.DevicePixelRatioChange}:
            self._place()
