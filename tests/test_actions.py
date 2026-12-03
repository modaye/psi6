"""动作层：跨组件共享同一份状态，禁用与勾选必须一处生效。"""

from __future__ import annotations

import pytest

from psi6.ui.actions import ActionSpec, ActionStore


def _action(key: str = "save", **kwargs) -> ActionSpec:
    return ActionSpec(key, kwargs.pop("text", key), **kwargs)


def test_key_cannot_be_empty() -> None:
    with pytest.raises(ValueError, match="key"):
        ActionSpec("   ")


def test_label_falls_back_to_tooltip_then_key() -> None:
    assert ActionSpec("a", "保存").label() == "保存"
    assert ActionSpec("a", "", tooltip="存一下").label() == "存一下"
    assert ActionSpec("a").label() == "a"


def test_checked_is_ignored_when_not_checkable() -> None:
    assert ActionSpec("a", checked=True).checked is False
    assert ActionSpec("a", checkable=True, checked=True).checked is True


def test_trigger_skips_disabled_and_hidden() -> None:
    calls: list[str] = []
    store = ActionStore()
    store.add(ActionSpec("save", callback=lambda: calls.append("save")))
    store.set_enabled("save", False)
    assert store.trigger("save") is False
    store.set_enabled("save", True)
    store.set_visible("save", False)
    assert store.trigger("save") is False
    store.set_visible("save", True)
    assert store.trigger("save") is True
    assert calls == ["save"]


def test_trigger_requires_a_callback() -> None:
    store = ActionStore()
    store.add(ActionSpec("noop"))
    assert store.trigger("noop") is False
    assert store.trigger("missing") is False


def test_trigger_emits_once_and_toggles_checkable() -> None:
    store = ActionStore()
    store.add(ActionSpec("bold", checkable=True, callback=lambda: None))
    triggered: list[str] = []
    store.triggered.connect(triggered.append)
    assert store.trigger("bold") is True
    assert store.get("bold").checked is True
    assert triggered == ["bold"]


def test_trigger_propagates_exceptions() -> None:
    """回调抛异常不能被吞：调用方要靠它知道失败了。"""

    def boom() -> None:
        raise RuntimeError("失败")

    store = ActionStore()
    store.add(ActionSpec("boom", callback=boom))
    with pytest.raises(RuntimeError, match="失败"):
        store.trigger("boom")


def test_changed_only_fires_on_real_change() -> None:
    store = ActionStore()
    store.add(ActionSpec("save", "保存"))
    seen: list[str] = []
    store.changed.connect(seen.append)
    store.set_enabled("save", True)  # 已经是 True
    store.set_enabled("save", False)  # 真变化
    store.set_text("save", "保存")  # 文字没变
    store.set_text("save", "另存为")  # 真变化
    assert seen == ["save", "save"]


def test_same_key_replaces_without_duplicating() -> None:
    store = ActionStore()
    store.add(ActionSpec("a", "一"))
    store.add(ActionSpec("b", "二"))
    store.add(ActionSpec("a", "新的"))
    assert store.keys() == ["a", "b"]
    assert store.get("a").text == "新的"


def test_insert_keeps_requested_order() -> None:
    store = ActionStore()
    store.add(ActionSpec("a"))
    store.add(ActionSpec("c"))
    store.insert(1, ActionSpec("b"))
    assert store.keys() == ["a", "b", "c"]


def test_set_checked_rejects_non_checkable() -> None:
    store = ActionStore()
    store.add(ActionSpec("plain"))
    with pytest.raises(ValueError, match="可勾选"):
        store.set_checked("plain", True)
    with pytest.raises(ValueError, match="可勾选"):
        store.toggle("plain")


def test_toggle_returns_new_value() -> None:
    store = ActionStore()
    store.add(ActionSpec("bold", checkable=True))
    assert store.toggle("bold") is True
    assert store.toggle("bold") is False


def test_remove_and_clear() -> None:
    store = ActionStore()
    store.add(ActionSpec("a"))
    store.add(ActionSpec("b"))
    assert store.remove("a") is True
    assert store.remove("a") is False
    store.clear()
    assert len(store) == 0


def test_visible_filters_hidden_items() -> None:
    store = ActionStore()
    store.add(ActionSpec("a"))
    store.add(ActionSpec("b", visible=False))
    assert [item.key for item in store.visible()] == ["a"]
    assert len(store.all()) == 2


def test_menu_actions_skip_hidden_but_keep_disabled() -> None:
    from psi6.ui.context_menu import MenuAction

    store = ActionStore()
    store.add(ActionSpec("a", "甲", icon="copy", shortcut="Ctrl+C", danger=True))
    store.add(ActionSpec("b", "乙", visible=False))
    store.set_enabled("a", False)
    actions = store.menu_actions()
    assert len(actions) == 1
    assert isinstance(actions[0], MenuAction)
    assert actions[0].label == "甲"
    assert actions[0].enabled is False
    assert actions[0].dangerous is True
    assert actions[0].shortcut == "Ctrl+C"


def test_menu_actions_carry_checked_state() -> None:
    store = ActionStore()
    store.add(ActionSpec("bold", checkable=True, checked=True))
    store.add(ActionSpec("plain"))
    first, second = store.menu_actions()
    assert first.checked is True
    assert second.checked is None


def test_commands_keep_disabled_entries() -> None:
    """命令面板要能显示「这条现在不能用」，所以禁用项保留。"""

    from psi6.ui.command_palette import Command

    store = ActionStore()
    store.add(ActionSpec("save", "保存", icon="download", shortcut="Ctrl+S"))
    store.set_enabled("save", False)
    commands = store.commands()
    assert len(commands) == 1
    assert isinstance(commands[0], Command)
    assert commands[0].command_id == "save"
    assert commands[0].title == "保存"


def test_extend_emits_single_reset() -> None:
    store = ActionStore()
    seen: list[int] = []
    store.reset.connect(lambda: seen.append(1))
    store.extend([ActionSpec("a"), ActionSpec("b")])
    assert seen == [1]
    assert store.keys() == ["a", "b"]


def test_rejects_non_action() -> None:
    store = ActionStore()
    with pytest.raises(TypeError):
        store.add("not an action")  # type: ignore[arg-type]


def test_require_raises_for_unknown_key() -> None:
    store = ActionStore()
    with pytest.raises(KeyError, match="没有这个动作"):
        store.require("ghost")
    assert "ghost" not in store
