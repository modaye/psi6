"""主题注册按钮种类：注册后与内置种类一样套用、换刷、门控焦点。"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QPushButton

from psi6.theme.apply import (
    KNOWN_KINDS,
    apply_psi6_button_style,
    install_button_style_sync,
    psi6_button_stylesheet,
    register_button_kind,
    restyle_themed_buttons,
    themed_button_kinds,
    unregister_button_kind,
)
from psi6.theme.tokens import Tokens

BRAND_KIND = "psi6BrandAccent"
_TOKENS_KEY = "psi6ResolvedTokens"
_RING_KEY = "psi6FocusRingEnabled"


def _brand_sheet(tokens: Tokens, focus_ring: bool) -> str:
    ring = (
        f"    border: {max(1, tokens.focus_ring_width)}px solid {tokens.color_focus};\n"
        if focus_ring
        else "    outline: none;\n"
    )
    return (
        "QPushButton {\n"
        f"    background: {tokens.color_primary};\n"
        f"    color: {tokens.color_on_primary};\n"
        "}\n"
        "QPushButton:focus {\n"
        f"{ring}"
        "}\n"
    )


def _prepare(qapp, tokens: Tokens) -> None:
    qapp.setProperty(_TOKENS_KEY, tokens)
    qapp.setProperty(_RING_KEY, True)


@pytest.fixture
def brand_kind():
    register_button_kind(BRAND_KIND, _brand_sheet)
    try:
        yield BRAND_KIND
    finally:
        unregister_button_kind(BRAND_KIND)


def test_registered_kind_joins_themed_kinds(brand_kind: str) -> None:
    assert brand_kind in themed_button_kinds()
    assert themed_button_kinds() >= KNOWN_KINDS
    sheet = psi6_button_stylesheet(brand_kind, Tokens.light())
    assert Tokens.light().color_primary in sheet
    assert psi6_button_stylesheet("psi6Primary", Tokens.light())


def test_registered_kind_is_styled_per_widget(qtbot, qapp, brand_kind: str) -> None:
    _prepare(qapp, Tokens.light())
    button = QPushButton("品牌")
    button.setObjectName(brand_kind)
    qtbot.addWidget(button)
    apply_psi6_button_style(button)
    assert button.styleSheet() == psi6_button_stylesheet(brand_kind, Tokens.light())


def test_unknown_kind_is_left_alone(qtbot) -> None:
    button = QPushButton("x")
    button.setObjectName("psi6NotRegistered")
    qtbot.addWidget(button)
    apply_psi6_button_style(button)
    assert button.styleSheet() == ""


def test_palette_change_restyles_registered_kind(qtbot, qapp, brand_kind: str) -> None:
    install_button_style_sync(qapp)
    _prepare(qapp, Tokens.light())
    button = QPushButton("品牌")
    button.setObjectName(brand_kind)
    qtbot.addWidget(button)
    apply_psi6_button_style(button)
    assert Tokens.light().color_primary in button.styleSheet()

    _prepare(qapp, Tokens.dark())
    qapp.sendEvent(button, QEvent(QEvent.Type.PaletteChange))
    assert Tokens.dark().color_primary in button.styleSheet()


def test_restyle_rewrites_registered_kinds(qtbot, qapp, brand_kind: str) -> None:
    _prepare(qapp, Tokens.light())
    button = QPushButton("品牌")
    button.setObjectName(brand_kind)
    qtbot.addWidget(button)
    apply_psi6_button_style(button)
    _prepare(qapp, Tokens.dark())
    restyle_themed_buttons(qapp)
    assert Tokens.dark().color_primary in button.styleSheet()


def test_re_registering_replaces_the_factory(brand_kind: str) -> None:
    first = psi6_button_stylesheet(brand_kind, Tokens.light())
    register_button_kind(
        brand_kind, lambda tokens, focus_ring: "QPushButton { background: #010203; }"
    )
    second = psi6_button_stylesheet(brand_kind, Tokens.light())
    assert second != first
    assert "#010203" in second


def test_unregister_stops_styling(qtbot, brand_kind: str) -> None:
    unregister_button_kind(brand_kind)
    assert brand_kind not in themed_button_kinds()
    assert psi6_button_stylesheet(brand_kind) == ""
    button = QPushButton("品牌")
    button.setObjectName(brand_kind)
    qtbot.addWidget(button)
    apply_psi6_button_style(button)
    assert button.styleSheet() == ""


def test_focus_ring_is_keyboard_gated(brand_kind: str) -> None:
    tokens = Tokens.light()
    gated = psi6_button_stylesheet(brand_kind, tokens, focus_ring=True)
    assert 'QPushButton:focus[psi6KbdFocus="1"]' in gated
    quiet = psi6_button_stylesheet(brand_kind, tokens, focus_ring=False)
    assert "psi6KbdFocus" not in quiet
    assert "outline: none;" in quiet


def test_generic_outline_and_text_follow_tokens() -> None:
    """通用 Outline / Text 两档全由 token 驱动，不写品牌色。"""

    light = Tokens.light().resolve_states()
    outline = psi6_button_stylesheet("psi6Outline", light)
    assert "background: transparent" in outline
    assert light.color_control_border in outline
    assert light.color_hover in outline
    text = psi6_button_stylesheet("psi6Text", light)
    assert light.color_text in text
    assert light.color_primary in text  # 悬停转主色
    assert light.color_primary_pressed in text


def test_builtin_kinds_cannot_be_replaced() -> None:
    with pytest.raises(ValueError):
        register_button_kind("psi6Primary", _brand_sheet)
    with pytest.raises(ValueError):
        register_button_kind("  ", _brand_sheet)
    with pytest.raises(TypeError):
        register_button_kind("psi6BrandOther", "not callable")  # type: ignore[arg-type]
