"""按角色与状态拆分的前景色 token。"""

from __future__ import annotations

from psi6.theme import Tokens
from psi6.theme.apply import build_stylesheet, psi6_button_stylesheet
from psi6.theme.colors import mix_hex
from psi6.theme.diagnose import contrast_notes

_ON_FIELDS = (
    "color_on_primary_hover",
    "color_on_primary_pressed",
    "color_on_danger",
    "color_on_danger_hover",
    "color_on_danger_pressed",
    "color_on_success",
    "color_on_warning",
    "color_on_info",
)


def test_on_colors_fall_back_to_on_primary() -> None:
    tokens = Tokens.light().resolve_states()
    for field in _ON_FIELDS:
        assert getattr(tokens, field) == tokens.color_on_primary, field


def test_danger_role_resolves_before_state_fallback() -> None:
    tokens = (
        Tokens.light()
        .overlay({"color_on_primary": "#1b1b1b", "color_on_danger": "#f2f2f2"})
        .resolve_states()
    )
    assert tokens.color_on_danger == "#f2f2f2"
    assert tokens.color_on_danger_hover == "#f2f2f2"
    assert tokens.color_on_danger_pressed == "#f2f2f2"
    assert tokens.color_on_primary_hover == "#1b1b1b"


def test_primary_button_uses_state_foregrounds() -> None:
    tokens = (
        Tokens.light()
        .overlay(
            {
                "color_primary": "#101010",
                "color_primary_hover": "#202020",
                "color_primary_pressed": "#303030",
                "color_on_primary": "#a0a0a0",
                "color_on_primary_hover": "#b0b0b0",
                "color_on_primary_pressed": "#c0c0c0",
            }
        )
        .resolve_states()
    )
    sheet = psi6_button_stylesheet("psi6Primary", tokens, focus_ring=False)
    assert "background: #101010;\n    color: #a0a0a0;" in sheet
    assert "QPushButton:hover { background: #202020; color: #b0b0b0; }" in sheet
    assert "QPushButton:pressed { background: #303030; color: #c0c0c0; }" in sheet


def test_danger_button_uses_role_foregrounds() -> None:
    tokens = (
        Tokens.light()
        .overlay(
            {
                "color_danger": "#401010",
                "color_danger_hover": "#501010",
                "color_danger_pressed": "#601010",
                "color_on_danger": "#d0d0d0",
                "color_on_danger_hover": "#e0e0e0",
                "color_on_danger_pressed": "#f0f0f0",
            }
        )
        .resolve_states()
    )
    sheet = psi6_button_stylesheet("psi6Danger", tokens, focus_ring=False)
    assert "background: #401010;\n    color: #d0d0d0;" in sheet
    assert "QPushButton:hover { background: #501010; color: #e0e0e0; }" in sheet
    assert "QPushButton:pressed { background: #601010; color: #f0f0f0; }" in sheet


def _rule(css: str, selector: str) -> str:
    start = css.index(selector)
    return css[start : css.index("}", start)]


def test_badge_uses_tinted_role_colors_and_tag_uses_selection() -> None:
    tokens = (
        Tokens.light()
        .overlay(
            {
                "color_warning": "#111111",
                "color_danger": "#333333",
                "color_info": "#555555",
                "color_on_info": "#666666",
            }
        )
        .resolve_states()
    )
    css = build_stylesheet(tokens, focus_ring=False)
    # 徽标：同族色混 88% 表面色做浅底，混 30% 正文色做字色，不再整块填满。
    warning = _rule(css, 'QLabel#psi6Badge[tone="warning"]')
    assert "background: #e2e2e2;" in warning
    assert "color: #181716;" in warning
    assert "background: #111111;" not in warning
    error = _rule(css, 'QLabel#psi6Badge[tone="error"]')
    assert "background: #e6e6e6;" in error
    assert "color: #302f2d;" in error
    info = _rule(css, 'QLabel#psi6Badge[tone="info"]')
    assert "background: #eaeaea;" in info
    assert "color: #484745;" in info
    # 标签选中跟随主题的选择语义：浅主色底 + 主色混 30% 正文的字色，不再写死 info 实底。
    tag = psi6_button_stylesheet("psi6Tag", tokens, focus_ring=False)
    checked = _rule(tag, "QPushButton:checked")
    assert f"background: {tokens.color_selected};" in checked
    assert f"color: {mix_hex(tokens.color_primary, tokens.color_text, 0.30)};" in checked


def test_contrast_notes_checks_each_role_foreground() -> None:
    tokens = Tokens.light().overlay({"color_warning": "#f0e68c", "color_on_warning": "#ffffff"})
    notes = contrast_notes(tokens)
    assert any("警告色文字" in note for note in notes)
