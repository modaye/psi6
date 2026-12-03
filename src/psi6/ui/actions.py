"""跨组件的动作模型：一处维护文字、图标、启用与回调。

轮盘、悬浮入口、右键菜单和命令面板都需要「同一批动作」。各处各存一份会立刻不同步：
在菜单里禁用了某项，轮盘里还能点。这一层只描述动作，不绘制任何东西。

``ActionSpec`` 是可变对象，``ActionStore`` 是它的容器并发 ``changed`` / ``triggered``。
本模块只依赖 ``QtCore``：无界面进程也能用它描述任务动作，不必先起一个窗口。
转换成 ``MenuAction`` / ``Command`` 的导入放在方法里，避免为了一个数据类把
``QtWidgets`` 拉进来。
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from PySide6.QtCore import QObject, Signal

__all__ = ["ActionSpec", "ActionStore"]


class ActionSpec:
    """一个动作的全部可读属性。同一个实例可以同时交给多个组件。

    字段是可变的：``ActionStore.set_enabled`` 之类会直接改它再发信号，这样组件拿到的
    永远是同一份最新状态，不需要各自复制。``checkable=False`` 时 ``checked`` 不参与。

    ``shortcut`` 只负责把键显示出来。真正响应按键的是 ``ShortcutBook``：
    同一个动作可能同时出现在菜单、轮盘和命令面板里，各自注册一遍会互相覆盖。
    """

    __slots__ = (
        "callback",
        "checkable",
        "checked",
        "danger",
        "enabled",
        "icon",
        "key",
        "shortcut",
        "text",
        "tooltip",
        "visible",
    )

    def __init__(
        self,
        key: str,
        text: str = "",
        *,
        icon: str = "",
        tooltip: str = "",
        shortcut: str = "",
        enabled: bool = True,
        visible: bool = True,
        checkable: bool = False,
        checked: bool = False,
        danger: bool = False,
        callback: Callable[[], Any] | None = None,
    ) -> None:
        key = str(key).strip()
        if not key:
            raise ValueError("动作的 key 不能为空")
        self.key = key
        self.text = text
        self.icon = icon
        self.tooltip = tooltip
        self.shortcut = shortcut
        self.enabled = bool(enabled)
        self.visible = bool(visible)
        self.checkable = bool(checkable)
        self.checked = bool(checked) and self.checkable
        self.danger = bool(danger)
        self.callback = callback

    @property
    def action_id(self) -> str:
        """``key`` 的别名。命令面板把它叫 ``command_id``，这里给一个同义读法。"""

        return self.key

    def label(self) -> str:
        """界面上显示的文字。没有 ``text`` 时退回 ``tooltip``，再退回 ``key``。"""

        return self.text or self.tooltip or self.key

    def is_triggerable(self) -> bool:
        """现在点它会不会有反应。禁用、隐藏、没有回调都算不能触发。"""

        return self.enabled and self.visible and self.callback is not None

    def __repr__(self) -> str:
        return f"ActionSpec(key={self.key!r}, text={self.text!r}, enabled={self.enabled!r})"


class ActionStore(QObject):
    """一组动作。禁用改一处，接在它上面的组件全部跟着变。

    ``changed`` 只在值真的变化时发。连续设置同一个值不会让组件白重画。
    同一个 ``key`` 再次 ``add`` 会换掉原来那份并保持原位置，不追加到末尾。
    """

    changed = Signal(str)
    triggered = Signal(str)
    reset = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._items: dict[str, ActionSpec] = {}

    # ---- 增删 ----

    def add(self, action: ActionSpec) -> ActionSpec:
        """追加，或用同 key 的新动作替换旧的那份。"""

        if not isinstance(action, ActionSpec):
            raise TypeError("ActionStore 只接受 ActionSpec")
        self._items[action.key] = action
        self.changed.emit(action.key)
        return action

    def insert(self, index: int, action: ActionSpec) -> ActionSpec:
        """插到指定位置。``index`` 超出范围时追加到末尾。"""

        if not isinstance(action, ActionSpec):
            raise TypeError("ActionStore 只接受 ActionSpec")
        items = list(self._items.values())
        items = [item for item in items if item.key != action.key]
        position = max(0, min(int(index), len(items)))
        items.insert(position, action)
        self._replace_all(items)
        self.changed.emit(action.key)
        return action

    def extend(self, actions: Iterable[ActionSpec]) -> None:
        """批量追加。只发一次 ``reset``，不逐项发 ``changed``。"""

        for action in actions:
            if not isinstance(action, ActionSpec):
                raise TypeError("ActionStore 只接受 ActionSpec")
            self._items[action.key] = action
        self.reset.emit()

    def remove(self, key: str) -> bool:
        """删掉一项。原来没有这一项时返回 ``False``。"""

        removed = self._items.pop(str(key), None)
        if removed is None:
            return False
        self.reset.emit()
        return True

    def clear(self) -> None:
        """清空。已经空着时不发信号。"""

        if not self._items:
            return
        self._items.clear()
        self.reset.emit()

    # ---- 读取 ----

    def get(self, key: str) -> ActionSpec | None:
        """按 key 取，没有时返回 ``None``。"""

        return self._items.get(str(key))

    def require(self, key: str) -> ActionSpec:
        """按 key 取，没有时抛 ``KeyError``。"""

        action = self._items.get(str(key))
        if action is None:
            raise KeyError(f"没有这个动作：{key}")
        return action

    def all(self) -> list[ActionSpec]:
        """按添加顺序返回全部动作，包含隐藏的。"""

        return list(self._items.values())

    def visible(self) -> list[ActionSpec]:
        """只返回 ``visible=True`` 的动作。"""

        return [item for item in self._items.values() if item.visible]

    def keys(self) -> list[str]:
        return list(self._items)

    def __len__(self) -> int:
        return len(self._items)

    def __contains__(self, key: object) -> bool:
        return str(key) in self._items

    # ---- 改单项 ----

    def set_enabled(self, key: str, value: bool) -> None:
        """启用或禁用。禁用的项组件必须画成禁用并且不可触发。"""

        self._set(key, "enabled", bool(value))

    def set_visible(self, key: str, value: bool) -> None:
        self._set(key, "visible", bool(value))

    def set_text(self, key: str, text: str) -> None:
        self._set(key, "text", str(text))

    def set_icon(self, key: str, name: str) -> None:
        self._set(key, "icon", str(name))

    def set_tooltip(self, key: str, text: str) -> None:
        self._set(key, "tooltip", str(text))

    def set_checked(self, key: str, value: bool) -> None:
        """改勾选。不是可勾选动作时抛 ``ValueError``，不静默忽略。"""

        action = self.require(key)
        if not action.checkable:
            raise ValueError(f"动作 {key} 不是可勾选动作")
        self._set(key, "checked", bool(value))

    def toggle(self, key: str) -> bool:
        """翻转勾选并返回新值。不是可勾选动作时抛 ``ValueError``。"""

        action = self.require(key)
        if not action.checkable:
            raise ValueError(f"动作 {key} 不是可勾选动作")
        action.checked = not action.checked
        self.changed.emit(action.key)
        return action.checked

    # ---- 触发 ----

    def trigger(self, key: str) -> bool:
        """走一遍可见与启用检查后调用回调。真的调用了才返回 ``True``。

        回调抛异常时照常上抛，由 ``psi6.runtime.errors`` 的钩子处理；这里不吞。
        """

        action = self._items.get(str(key))
        if action is None or not action.is_triggerable():
            return False
        if action.checkable:
            action.checked = not action.checked
            self.changed.emit(action.key)
        callback = action.callback
        if callback is not None:
            callback()
        self.triggered.emit(action.key)
        return True

    # ---- 转成既有组件的输入 ----

    def menu_actions(self) -> list[Any]:
        """转成 ``MenuAction`` 列表，供 ``build_menu`` 使用。

        隐藏项直接跳过；禁用项保留，菜单里显示成灰色而不是消失。
        """

        from psi6.ui.context_menu import MenuAction

        result: list[MenuAction] = []
        for action in self._items.values():
            if not action.visible:
                continue
            result.append(
                MenuAction(
                    label=action.label(),
                    callback=action.callback,
                    icon=action.icon,
                    shortcut=action.shortcut,
                    enabled=action.enabled,
                    dangerous=action.danger,
                    checked=bool(action.checked) if action.checkable else None,
                )
            )
        return result

    def commands(self) -> list[Any]:
        """转成 ``Command`` 列表，供 ``CommandPalette.set_commands`` 使用。

        禁用项保留在结果里：命令面板要能显示「这条现在不能用」。
        """

        from psi6.ui.command_palette import Command

        return [
            Command(
                command_id=action.key,
                title=action.label(),
                hint=action.tooltip,
                icon=action.icon or "search",
                shortcut=action.shortcut,
            )
            for action in self._items.values()
            if action.visible
        ]

    # ---- 内部 ----

    def _set(self, key: str, field: str, value: Any) -> None:
        action = self.require(key)
        if getattr(action, field) == value:
            return
        setattr(action, field, value)
        self.changed.emit(action.key)

    def _replace_all(self, items: Iterable[ActionSpec]) -> None:
        self._items = {item.key: item for item in items}
