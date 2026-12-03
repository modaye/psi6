"""光标处的轮盘命令选择器。

窗口模型是 ``Qt.Popup``：点外部自动关，不进任务栏，也不抢应用的前台。**不加**
``Qt.Tool``——它在部分平台会随应用失活而隐藏，轮盘会「自己消失但状态没清」。
也**不加** ``WA_ShowWithoutActivating``，因为轮盘要接方向键与 Enter。

绘制与命中共用 ``RadialLayout`` 的同一份结果（见 ``radial.layout``），
所以「看着在左边、点下去却是右边」这类错在结构上不可能发生。

坐标系约定：布局的 ``center`` 用的是**窗口坐标**（窗口左上为原点），
``RadialLayout`` 的所有槽位路径也在窗口坐标里。这样 ``event.position()`` 可以
直接喂给 ``slot_at``，不需要来回换算。
"""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt, Signal
from PySide6.QtGui import (
    QCursor,
    QGuiApplication,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QScreen,
)
from PySide6.QtWidgets import QApplication, QWidget

from psi6.theme.runtime import metrics_scale, token_int
from psi6.ui import motion
from psi6.ui.actions import ActionSpec, ActionStore
from psi6.ui.radial.layout import (
    RadialLayout,
    base_center,
    base_item,
    base_radius,
    capacity_for,
    resolve_variant,
)
from psi6.ui.radial.radial_painter import RadialPainter, SlotVisual

__all__ = ["RadialMenu"]

_SUBMENU_LIMIT = 1
"""子菜单只支持一层。无限级菜单的返回栈与位置记忆成本远超收益。"""


class RadialMenu(QWidget):
    """在光标处弹出的环形菜单。

    交互有两条路径，都通过同一套槽位几何：

    - 鼠标：移到某项高亮，点击执行；点中心或按 Esc 关闭。
    - 键盘：方向键选角度最近的项，Enter 执行，Esc 关闭（子菜单里先返回上一层）。

    关闭后焦点会还回打开前的控件，所以「右键 → 选一项 → 继续打字」不会丢光标。
    """

    about_to_show = Signal()
    about_to_hide = Signal()
    hovered = Signal(str)
    triggered = Signal(str)
    submenu_entered = Signal(str)
    submenu_left = Signal(str)

    def __init__(
        self,
        parent: QWidget | None,
        *,
        title: str = "",
        variant: str = "ring",
        radius: int = 0,
        item_size: int = 0,
        center_size: int = 0,
        animation: bool = True,
        dismiss_on_outside_click: bool = True,
        close_on_leave: bool = False,
    ) -> None:
        if parent is None:
            raise ValueError("RadialMenu 必须有一个 parent：它继承主题，并随宿主一起销毁")
        super().__init__(parent)
        self.setObjectName("psi6RadialMenu")
        self._variant = resolve_variant(variant)
        self._title = str(title)
        self._radius_override = max(0, int(radius))
        self._item_override = max(0, int(item_size))
        self._center_override = max(0, int(center_size))
        self._animation = bool(animation)
        self._dismiss_outside = bool(dismiss_on_outside_click)
        self._close_on_leave = bool(close_on_leave)

        self._root_actions: list[ActionSpec] = []
        self._submenus: dict[str, tuple[str, list[ActionSpec]]] = {}
        self._stack: list[str] = []
        self._open = False
        self._executing = False
        self._hover_key: str | None = None
        self._press_key: str | None = None
        self._hidden_emitted = False
        self._tracking = False
        self._return_focus: QWidget | None = None
        self._layout = self._build_layout(self._visible_actions())
        self._painter = RadialPainter(variant=self._variant)
        self._apply_window()

    # ---- 窗口 ----

    def _apply_window(self) -> None:
        self.setWindowFlags(Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setAccessibleName("快捷轮盘")

    # ---- 动作 ----

    def add_action(self, action: ActionSpec) -> ActionSpec:
        """加一项。超出容量时抛错，提示改用子菜单。"""

        if not isinstance(action, ActionSpec):
            raise TypeError("RadialMenu 只接受 ActionSpec")
        if any(item.key == action.key for item in self._all_actions()):
            raise ValueError(f"轮盘里已经有 key={action.key} 的项")
        if len(self._visible_actions()) + 1 > self.capacity():
            raise ValueError(
                f"轮盘放不下第 {len(self._visible_actions()) + 1} 项："
                f"当前容量 {self.capacity()}，改用 add_menu 分组"
            )
        self._current_list().append(action)
        self._refresh()
        return action

    def set_actions(self, actions: ActionStore | Sequence[ActionSpec]) -> None:
        """批量替换根层动作。子菜单一起清掉。"""

        source = actions.visible() if isinstance(actions, ActionStore) else list(actions)
        cleaned = [item for item in source if isinstance(item, ActionSpec)]
        if len(cleaned) > self.capacity():
            raise ValueError(
                f"轮盘放不下 {len(cleaned)} 项：当前容量 {self.capacity()}，改用 add_menu 分组"
            )
        self._root_actions = cleaned
        self._submenus.clear()
        self._stack.clear()
        self._refresh()

    def add_menu(
        self,
        text: str,
        *,
        icon: str = "menu",
        actions: Sequence[ActionSpec] = (),
    ) -> ActionSpec:
        """加一个子菜单项。只支持一层，再嵌套会抛错。

        ``actions`` 里的项 key 必须与整个菜单内其它 key 都不同：
        ``triggered`` 只给出 key，重名就无法判断来源。
        """

        if self._stack:
            raise ValueError("轮盘只支持一层子菜单")
        children = list(actions)
        seen = {item.key for item in self._all_actions()}
        for child in children:
            if not isinstance(child, ActionSpec):
                raise TypeError("子菜单里只能是 ActionSpec")
            if child.key in seen:
                raise ValueError(f"轮盘里已经有 key={child.key} 的项")
            seen.add(child.key)
        key = f"__submenu__{len(self._submenus)}"
        spec = ActionSpec(key, text, icon=icon)
        self._submenus[key] = (str(text), children)
        self._root_actions.append(spec)
        self._refresh()
        return spec

    def remove_action(self, key: str) -> bool:
        current = self._current_list()
        remaining = [item for item in current if item.key != key]
        if len(remaining) == len(current):
            return False
        current[:] = remaining
        if not self._stack:
            self._root_actions = current
        self._refresh()
        return True

    def clear(self) -> None:
        self._root_actions = []
        self._submenus.clear()
        self._stack.clear()
        self._refresh()

    def capacity(self) -> int:
        """当前几何下最多能放几项。由半径、项尺寸与形态上限共同决定。"""

        layout = self._build_layout(self._visible_actions())
        return capacity_for(
            self._variant,
            radius=layout.radius,
            item_size=layout.item_size,
            gap=max(4, token_int("space_sm", 8)),
        )

    def action_list(self) -> list[ActionSpec]:
        """当前这一层的动作。不要叫 ``actions``：``QWidget`` 已有同名方法。"""

        return list(self._visible_actions())

    # ---- 打开与关闭 ----

    def popup_at(self, global_pos: QPoint, *, tracking: bool = False) -> None:
        """在全局坐标打开。先算边界修正再显示，不会「先闪一下再挪位」。

        ``tracking=True`` 是按住式的入口：调用方会在鼠标按下时打开轮盘，之后靠
        ``update_pointer`` 喂光标位置，松手时调 ``release_at``。这种模式下轮盘
        不自己处理点击事件——按下发生在轮盘打开之前，事件的归属在调用方那边。
        """

        if self._open:
            return
        if not self._visible_actions():
            return
        self.setFixedSize(self._window_extent(), self._window_extent())
        center, origin = self._resolve_geometry(global_pos)
        self._layout = self._build_layout(self._visible_actions(), center=center)
        self._remember_focus()
        self._open = True
        self._executing = False
        self._tracking = bool(tracking)
        self._hover_key = None
        self._press_key = None
        self._hidden_emitted = False
        self.move(origin)
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus(Qt.FocusReason.PopupFocusReason)
        self.about_to_show.emit()
        if self._animation:
            self.setWindowOpacity(0.0)
            motion.animate(self, "windowOpacity", 0.0, 1.0, speed="normal", curve="emphasized")
        else:
            self.setWindowOpacity(1.0)

    def popup_at_cursor(self) -> None:
        """在当前光标位置打开。"""

        self.popup_at(QCursor.pos())

    def close(self) -> bool:  # type: ignore[override]
        """关闭（幂等）。子菜单里先返回上一层。"""

        if not self._open:
            return True
        if self._stack:
            self._leave_submenu()
            return True
        self._teardown()
        return True

    def is_open(self) -> bool:
        return self._open

    def selected_key(self) -> str | None:
        return self._hover_key

    def in_submenu(self) -> bool:
        return bool(self._stack)

    def is_tracking(self) -> bool:
        """是否处于按住式（held-open）模式。"""

        return self._tracking

    # ---- 按住式交互 ----

    def update_pointer(self, global_pos: QPoint) -> str | None:
        """按住式模式下把光标位置喂进来，返回当前选中的 key。

        调用方在鼠标按住期间持续调用它。轮盘自己收不到这些事件——按下发生时
        它还没显示，事件的归属在触发它的那个控件上。
        """

        if not self._open:
            return None
        local = self.mapFromGlobal(global_pos)
        slot = self._layout.slot_at(QPointF(local))
        self._set_hover(slot.key if slot is not None else None)
        return self._hover_key

    def release_at(self, global_pos: QPoint) -> str | None:
        """按住式模式下松手：执行当前指向的项并关闭，返回执行的 key。

        落在死区或环外时只关闭不执行——这是「按住后拖回中心取消」的手感。
        """

        if not self._open:
            return None
        self.update_pointer(global_pos)
        key = self._hover_key
        if key is None:
            self._teardown()
            return None
        self._execute(key)
        return key

    # ---- 鼠标 ----

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if not self._open or self._executing:
            return
        slot = self._layout.slot_at(event.position())
        self._set_hover(slot.key if slot is not None else None)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton or not self._open:
            return
        point = event.position()
        if self._layout.in_dead_zone(point):
            self._press_key = None
            return
        slot = self._layout.slot_at(point)
        self._press_key = slot.key if slot is not None else None
        if slot is not None:
            self._set_hover(slot.key)
        self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton or not self._open:
            return
        point = event.position()
        pressed = self._press_key
        self._press_key = None
        self.update()
        if self._layout.in_dead_zone(point):
            if self._stack:
                self._leave_submenu()
            elif self._dismiss_outside:
                self._teardown()
            return
        slot = self._layout.slot_at(point)
        if slot is None or slot.key != pressed:
            return
        self._execute(slot.key)

    def leaveEvent(self, event: QEvent) -> None:  # type: ignore[override]
        if self._close_on_leave:
            self._teardown()
        super().leaveEvent(event)

    # ---- 键盘 ----

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if key == Qt.Key.Key_Escape:
            if self._stack:
                self._leave_submenu()
            else:
                self._teardown()
            event.accept()
            return
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            if self._hover_key is not None:
                self._execute(self._hover_key)
            event.accept()
            return
        direction_map: dict[Qt.Key, str] = {
            Qt.Key.Key_Up: "up",
            Qt.Key.Key_Right: "right",
            Qt.Key.Key_Down: "down",
            Qt.Key.Key_Left: "left",
        }
        direction = direction_map.get(Qt.Key(key))
        if direction is not None:
            slot = self._layout.slot_for_direction(direction)
            if slot is not None:
                self._set_hover(slot.key)
            event.accept()
            return
        if Qt.Key.Key_1 <= key <= Qt.Key.Key_9:
            index = key - Qt.Key.Key_0 - 1
            visible = self._visible_actions()
            if 0 <= index < len(visible):
                self._execute(visible[index].key)
            event.accept()
            return
        if key in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab):
            self._cycle(-1 if key == Qt.Key.Key_Backtab else 1)
            event.accept()
            return
        super().keyPressEvent(event)

    def _cycle(self, step: int) -> None:
        """Tab / Shift+Tab 按槽位顺序移动。"""

        keys = [item.key for item in self._visible_actions()]
        if not keys:
            return
        hovered = self._hover_key
        if hovered is None or hovered not in keys:
            index = 0 if step > 0 else len(keys) - 1
        else:
            index = (keys.index(hovered) + step) % len(keys)
        self._set_hover(keys[index])

    # ---- 绘制 ----

    def paintEvent(self, event: QPaintEvent) -> None:  # type: ignore[override]
        del event
        slots = self._layout.slots()
        if not slots:
            return
        visuals = tuple(self._visual_for(action, slots) for action in self._visible_actions())
        self._sync_painter()
        ratio = max(1.0, float(self.devicePixelRatioF()))
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            self._painter.paint(
                painter,
                layout=self._layout,
                visuals=visuals,
                hovered=self._hover_key,
                widget_ratio=ratio,
            )

    def _sync_painter(self) -> None:
        """中心文案与返回箭头随时可能变，绘制前同步一次。"""

        self._painter.variant = self._variant
        self._painter.center_is_back = bool(self._stack)
        active = self._active_action()
        if self._stack:
            title = self._submenus[self._stack[-1]][0]
            self._painter.center_text = active.tooltip if active and active.tooltip else title
        else:
            fallback = active.tooltip if active and active.tooltip else self._title
            self._painter.center_text = fallback
        self._painter.center_icon = ""

    def _visual_for(self, action: ActionSpec, slots) -> SlotVisual:
        slot = next((item for item in slots if item.key == action.key), slots[0])
        return SlotVisual(
            slot=slot,
            label=action.label(),
            icon=action.icon,
            selected=self._hover_key == action.key,
            pressed=self._press_key == action.key,
            enabled=action.enabled,
            checked=action.checked,
            danger=action.danger,
        )

    # ---- 内部：动作集合 ----

    def _all_actions(self) -> list[ActionSpec]:
        result = list(self._root_actions)
        for _title, children in self._submenus.values():
            result.extend(children)
        return result

    def _current_list(self) -> list[ActionSpec]:
        """当前层的可变列表。子菜单里是子列表本身，不是副本。"""

        if not self._stack:
            return self._root_actions
        entry = self._submenus.get(self._stack[-1])
        return entry[1] if entry is not None else []

    def _visible_actions(self) -> list[ActionSpec]:
        return [item for item in self._current_list() if item.visible]

    def _active_action(self) -> ActionSpec | None:
        if self._hover_key is None:
            return None
        return next((item for item in self._visible_actions() if item.key == self._hover_key), None)

    def _refresh(self) -> None:
        """动作变了就重算布局。已经打开时按当前中心重算。"""

        center = self._layout.center if self._open else QPointF()
        self._layout = self._build_layout(self._visible_actions(), center=center)
        if self._open:
            self._resize_window()
            self.update()

    # ---- 内部：几何 ----

    def _build_layout(
        self, actions: Sequence[ActionSpec], *, center: QPointF | None = None
    ) -> RadialLayout:
        scale = metrics_scale()
        radius = self._radius_override or round(base_radius(self._variant) * scale)
        item = self._item_override or round(base_item(self._variant) * scale)
        center_size = self._center_override or round(base_center(self._variant) * scale)
        return RadialLayout(
            variant=self._variant,
            radius=radius,
            item_size=item,
            center_size=center_size,
            keys=tuple(action.key for action in actions),
            center=self._center_point() if center is None else center,
        )

    def _window_extent(self) -> int:
        """窗口边长。半径与项尺寸来自 token，不依赖已经算好的布局。

        不能读 ``self._layout``：初始布局是空动作集，半径虽然对、但窗口尺寸要在
        建布局之前定下来，否则会先按错尺寸 ``show()`` 再改，出现一次闪动。
        """

        scale = metrics_scale()
        radius = self._radius_override or round(base_radius(self._variant) * scale)
        item = self._item_override or round(base_item(self._variant) * scale)
        reach = radius + item / 2
        return int(reach * 2 + max(8, token_int("space_md", 12)) * 2)

    def _resolve_geometry(self, global_pos: QPoint) -> tuple[QPointF, QPoint]:
        """算出布局中心（窗口坐标）与窗口左上角（全局坐标）。

        中心在屏幕边缘时**整体平移**，不缩半径、不旋转：同一个 8 项菜单在屏幕
        中心与角落必须长得一样，肌肉记忆才成立。
        """

        extent = self._window_extent()
        center = QPointF(extent / 2, extent / 2)
        origin = QPoint(global_pos.x() - extent // 2, global_pos.y() - extent // 2)

        screen = self._screen_at(global_pos)
        if screen is None:
            return center, origin
        area = screen.availableGeometry()
        # 只夹窗口左上角，等价于平移中心，且保证整窗落在可用区内。
        min_x = area.left()
        max_x = area.left() + area.width() - extent
        min_y = area.top()
        max_y = area.top() + area.height() - extent
        origin.setX(min_x if max_x < min_x else min(max(origin.x(), min_x), max_x))
        origin.setY(min_y if max_y < min_y else min(max(origin.y(), min_y), max_y))
        return center, origin

    def _resize_window(self) -> None:
        extent = self._window_extent()
        if self.width() != extent or self.height() != extent:
            self.setFixedSize(extent, extent)
            self._layout = self._build_layout(
                self._visible_actions(),
                center=QPointF(extent / 2, extent / 2),
            )

    def _center_point(self) -> QPointF:
        """窗口中心。所有布局都以它为圆心。"""

        extent = self._window_extent()
        return QPointF(extent / 2, extent / 2)

    def _screen_at(self, global_pos: QPoint) -> QScreen | None:
        if QGuiApplication.instance() is None:
            return None
        return QGuiApplication.screenAt(global_pos) or QGuiApplication.primaryScreen()

    def _set_hover(self, key: str | None) -> None:
        if key == self._hover_key:
            return
        self._hover_key = key
        if key is not None:
            self.hovered.emit(key)
        self.update()

    # ---- 内部：执行与层级 ----

    def _execute(self, key: str) -> None:
        """执行一项。子菜单项进入下一层；正常项跑回调后关闭。

        回调抛异常时仍要关闭轮盘——一个用户点不掉的浮层盖住错误，比错误本身更糟。
        """

        if self._executing:
            return
        entry = self._submenus.get(key)
        if entry is not None:
            self._enter_submenu(key)
            return
        action = next((item for item in self._visible_actions() if item.key == key), None)
        if action is None or not action.enabled:
            return
        self._executing = True
        try:
            if action.checkable:
                action.checked = not action.checked
            callback = action.callback
            if callback is not None:
                callback()
            self.triggered.emit(key)
        finally:
            self._executing = False
            self._stack.clear()
            self._teardown()

    def _enter_submenu(self, key: str) -> None:
        entry = self._submenus.get(key)
        if entry is None:
            return
        if len(self._stack) >= _SUBMENU_LIMIT:
            raise ValueError("轮盘只支持一层子菜单")
        self._stack.append(key)
        self._hover_key = None
        self._layout = self._build_layout(self._visible_actions(), center=self._layout.center)
        self.update()
        self.submenu_entered.emit(key)

    def _leave_submenu(self) -> None:
        if not self._stack:
            return
        key = self._stack.pop()
        self._hover_key = None
        self._layout = self._build_layout(self._visible_actions(), center=self._layout.center)
        self.update()
        self.submenu_left.emit(key)

    def _teardown(self) -> None:
        """统一的收尾：隐藏、还焦点、发 ``about_to_hide``。重复调用安全。

        信号在这里显式发一次、并用 ``_closed_signal`` 记账，而不是依赖
        ``hideEvent``：``show()`` 在某些平台（如 offscreen）没有真正产生
        ``QShowEvent``，``hide()`` 也就不会配成一对 ``HideEvent``。信号不能
        取决于窗口系统是否配合。
        """

        if not self._open:
            return
        self._open = False
        self._executing = False
        self._hover_key = None
        self._press_key = None
        self.hide()
        self._restore_focus()
        self._emit_hidden()

    def _emit_hidden(self) -> None:
        if self._hidden_emitted:
            return
        self._hidden_emitted = True
        self.about_to_hide.emit()

    # ---- 焦点 ----

    def _remember_focus(self) -> None:
        current = QApplication.focusWidget()
        self._return_focus = None if current is None or current is self else current

    def _restore_focus(self) -> None:
        target = self._return_focus
        self._return_focus = None
        if target is None:
            return
        try:
            if target.isVisible() and target.isEnabled():
                target.setFocus()
        except RuntimeError:
            return

    def hideEvent(self, event) -> None:  # type: ignore[override]
        """被系统关掉（例如点外部）时也要还焦点并发一次 ``about_to_hide``。"""

        was_open = self._open
        self._open = False
        self._executing = False
        self._hover_key = None
        self._press_key = None
        self._restore_focus()
        super().hideEvent(event)
        if was_open:
            self._emit_hidden()
