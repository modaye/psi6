"""导航竖条宽度独立于焦点环，留空时与焦点环同宽。"""

from __future__ import annotations

from psi6.theme.apply import psi6_button_stylesheet
from psi6.theme.tokens import Tokens


def _nav(tokens: Tokens, *, focus_ring: bool = False) -> str:
    return psi6_button_stylesheet("psi6NavItem", tokens, focus_ring=focus_ring)


def test_accent_follows_focus_ring_when_unset() -> None:
    css = _nav(Tokens.light())
    assert "border-left: 2px solid transparent;" in css
    assert "padding: 0 8px 0 6px;" in css


def test_accent_width_does_not_follow_focus_ring() -> None:
    tokens = Tokens.light().overlay({"focus_ring_width": 2, "nav_accent_width": 3})
    css = _nav(tokens)
    assert "border-left: 3px solid transparent;" in css
    assert "padding: 0 8px 0 5px;" in css


def test_accent_falls_back_to_overridden_focus_ring() -> None:
    tokens = Tokens.light().overlay({"focus_ring_width": 4})
    css = _nav(tokens)
    assert "border-left: 4px solid transparent;" in css


def test_focused_bar_keeps_accent_width() -> None:
    tokens = Tokens.light().overlay({"nav_accent_width": 3})
    css = _nav(tokens, focus_ring=True)
    assert "border-left-width: 3px;" in css
    assert "padding: 0 6px 0 5px;" in css


def test_resolved_tokens_fill_accent() -> None:
    assert Tokens.light().resolve_states().nav_accent_width == 2
    assert Tokens.light().overlay({"focus_ring_width": 3}).resolve_states().nav_accent_width == 3
    assert Tokens.light().overlay({"nav_accent_width": 3}).resolve_states().nav_accent_width == 3
