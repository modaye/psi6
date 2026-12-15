"""QSS 契约：样式表必须守住三条不变式。

A. 祖先复合选择器不带伪状态。Qt 的后代选择器不识别祖先的 ``:hover`` / ``:checked``，
   这类规则会对每个子孙恒成立——导航标签漏色、用例卡片箭头常亮都是同一个坑。
   悬停 / 选中一律改走 ``psi6*`` 动态属性，由控件自己 unpolish / polish。

B. ``focus_ring=True`` 时所有 ``:focus`` 都经 ``psi6KbdFocus`` 门控，只有键盘来源的
   焦点才画环；``focus_ring=False`` 时样式表里不出现门控属性。

C. 全局样式表的每个色值都必须是 ``Tokens`` 的 ``color_*`` 字段值，或由它们按固定
   比例混出的派生色（主题按钮的标签语气就是 ``mix_hex(语义色, color_bg, 88%/72%)``）。
   出现新的手写色值必须先进 token。

断言全部基于样式表文本，不渲染控件。
"""

from __future__ import annotations

import re
from dataclasses import fields

import pytest

from psi6.theme.apply import KNOWN_KINDS, build_stylesheet, psi6_button_stylesheet
from psi6.theme.colors import mix_hex
from psi6.theme.tokens import Tokens

_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_URL_RE = re.compile(r"url\([^)]*\)")
_RULE_RE = re.compile(r"([^{}]+)\{([^{}]*)\}")
_SPLIT_RE = re.compile(r"\s+|[>+~]")
_PSEUDO_CLASS_RE = re.compile(r"(?<!:):([A-Za-z][\w-]*)")
_COLOR_LITERAL_RE = re.compile(r"#[0-9A-Fa-f]{3,8}\b|\b(?:rgba?|hsla?)\([^)]*\)")
# 拆分复合选择器前把 ``::`` 换成哨兵，伪元素内部的字符不参与分隔与伪类识别。
_PSEUDO_ELEMENT_MASK = "\x00"


def _themes() -> list[tuple[str, Tokens]]:
    return [("light", Tokens.light().resolve_states()), ("dark", Tokens.dark().resolve_states())]


def _rules(sheet: str) -> list[tuple[str, str]]:
    """拆成 ``(选择器, 声明块)``；先去掉注释与 ``url(...)`` 的花括号干扰。"""

    cleaned = _URL_RE.sub("url()", _COMMENT_RE.sub("", sheet))
    return [(selector.strip(), body) for selector, body in _RULE_RE.findall(cleaned)]


def _selectors(sheet: str) -> list[str]:
    selectors: list[str] = []
    for selector, _ in _rules(sheet):
        if selector.lstrip().startswith("@"):
            continue
        selectors.extend(part.strip() for part in selector.split(",") if part.strip())
    return selectors


def _compounds(selector: str) -> list[str]:
    """按空白 / ``> + ~`` 拆复合选择器；``::`` 伪元素整体留在所属复合里。"""

    masked = selector.replace("::", _PSEUDO_ELEMENT_MASK)
    return [part.replace(_PSEUDO_ELEMENT_MASK, "::") for part in _SPLIT_RE.split(masked) if part]


def _pseudo_classes(compound: str) -> list[str]:
    return _PSEUDO_CLASS_RE.findall(compound.replace("::", _PSEUDO_ELEMENT_MASK))


def _focus_compounds(sheet: str) -> list[str]:
    return [
        compound
        for selector in _selectors(sheet)
        for compound in _compounds(selector)
        if "focus" in _pseudo_classes(compound)
    ]


@pytest.mark.parametrize("focus_ring", [True, False])
@pytest.mark.parametrize("theme_name", ["light", "dark"])
def test_no_pseudo_state_on_ancestor_compounds(theme_name: str, focus_ring: bool) -> None:
    """规则 A：祖先复合选择器不许带伪状态，否则规则对每个子孙恒成立。"""

    tokens = dict(_themes())[theme_name]
    for selector in _selectors(build_stylesheet(tokens, focus_ring=focus_ring)):
        for compound in _compounds(selector)[:-1]:
            assert not _pseudo_classes(compound), (
                f"{theme_name} ring={focus_ring}: {selector!r} 的祖先 {compound!r} 带伪状态"
            )


@pytest.mark.parametrize("focus_ring", [True, False])
@pytest.mark.parametrize("kind", sorted(KNOWN_KINDS))
def test_button_sheets_have_no_ancestor_pseudo_state(kind: str, focus_ring: bool) -> None:
    """规则 A 同样约束逐控件按钮表。"""

    tokens = Tokens.light().resolve_states()
    sheet = psi6_button_stylesheet(kind, tokens, focus_ring=focus_ring)
    for selector in _selectors(sheet):
        for compound in _compounds(selector)[:-1]:
            assert not _pseudo_classes(compound), (
                f"{kind} ring={focus_ring}: {selector!r} 的祖先 {compound!r} 带伪状态"
            )


@pytest.mark.parametrize("theme_name", ["light", "dark"])
def test_focus_is_gated_by_keyboard_property(theme_name: str) -> None:
    """规则 B：开环时每个 ``:focus`` 都带 ``psi6KbdFocus``，关环时不出现门控属性。"""

    tokens = dict(_themes())[theme_name]

    gated = _focus_compounds(build_stylesheet(tokens, focus_ring=True))
    assert gated, f"{theme_name}: 开启焦点环后样式表里应当有 :focus 规则"
    for compound in gated:
        assert "psi6KbdFocus" in compound, f"{theme_name}: {compound!r} 未经键盘焦点门控"

    bare = build_stylesheet(tokens, focus_ring=False)
    assert "psi6KbdFocus" not in bare, f"{theme_name}: 关闭焦点环后不应残留门控属性"


@pytest.mark.parametrize("kind", sorted(KNOWN_KINDS))
def test_button_sheets_gate_focus(kind: str) -> None:
    """规则 B 同样约束逐控件按钮表。"""

    tokens = Tokens.light().resolve_states()
    for compound in _focus_compounds(psi6_button_stylesheet(kind, tokens, focus_ring=True)):
        assert "psi6KbdFocus" in compound, f"{kind}: {compound!r} 未经键盘焦点门控"
    off = psi6_button_stylesheet(kind, tokens, focus_ring=False)
    assert "psi6KbdFocus" not in off, kind


@pytest.mark.parametrize("theme_name", ["light", "dark"])
def test_global_sheet_colors_come_from_tokens(theme_name: str) -> None:
    """规则 C：全局样式表里不出现 token 之外的色值。"""

    tokens = dict(_themes())[theme_name]
    allowed = {
        getattr(tokens, field.name).lower()
        for field in fields(tokens)
        if field.name.startswith("color_")
    }
    allowed.add("transparent")
    # 主题按钮的标签语气：语义色与 ``color_bg`` 的固定混色（88% 填充 / 72% 描边）。
    for role in (
        tokens.color_info,
        tokens.color_success,
        tokens.color_warning,
        tokens.color_danger,
    ):
        allowed.add(mix_hex(role, tokens.color_bg, 0.88))
        allowed.add(mix_hex(role, tokens.color_bg, 0.72))
    # 标签选中字色：主色混 30% 正文，与徽标 ink 同一推导（选择语义）。
    allowed.add(mix_hex(tokens.color_primary, tokens.color_text, 0.30))
    for selector, body in _rules(build_stylesheet(tokens)):
        for literal in _COLOR_LITERAL_RE.findall(body):
            assert literal.lower() in allowed, (
                f"{theme_name}: {selector!r} 里的色值 {literal!r} 不在 Tokens.color_* 中"
            )
