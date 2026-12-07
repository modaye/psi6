"""radius=0 时所有推导圆角都是直角；默认主题数值不变。"""

from __future__ import annotations

from psi6.theme import Tokens
from psi6.theme.apply import build_stylesheet, psi6_button_stylesheet


def _rule(css: str, selector: str) -> str:
    start = css.index(selector)
    return css[start : css.index("}", start)]


def _radius(css: str, selector: str) -> str:
    rule = _rule(css, selector)
    for line in rule.splitlines():
        text = line.strip()
        if text.startswith("border-radius:"):
            return text
    raise AssertionError(f"{selector} 没有 border-radius")


def _sharp() -> Tokens:
    return Tokens.light().overlay({"radius": 0}).resolve_states()


def test_sharp_indicators_menus_and_marks() -> None:
    css = build_stylesheet(_sharp(), focus_ring=False)
    assert _radius(css, "QCheckBox::indicator {") == "border-radius: 0px;"
    assert _radius(css, "QMenu::item {") == "border-radius: 0px;"
    assert _radius(css, "QWidget#psi6BrandMark {") == "border-radius: 0px;"


def test_sharp_progress_chunk_and_dropzone() -> None:
    css = build_stylesheet(_sharp(), focus_ring=False)
    assert _radius(css, "QProgressBar::chunk {") == "border-radius: 0px;"
    assert _radius(css, "QWidget#psi6DropZone {") == "border-radius: 0px;"
    assert _radius(css, "QWidget#psi6DropZoneIcon {") == "border-radius: 0px;"


def test_sharp_segment_button() -> None:
    sheet = psi6_button_stylesheet("psi6Segment", _sharp(), focus_ring=False)
    assert _radius(sheet, "QPushButton {") == "border-radius: 0px;"


def test_default_radius_values_are_unchanged() -> None:
    tokens = Tokens.light().resolve_states()
    css = build_stylesheet(tokens, focus_ring=False)
    assert _radius(css, "QCheckBox::indicator {") == "border-radius: 4px;"
    assert _radius(css, "QMenu::item {") == "border-radius: 4px;"
    assert _radius(css, "QWidget#psi6BrandMark {") == "border-radius: 8px;"
    assert _radius(css, "QProgressBar::chunk {") == "border-radius: 5px;"
    assert _radius(css, "QWidget#psi6DropZone {") == "border-radius: 10px;"
    assert _radius(css, "QWidget#psi6DropZoneIcon {") == "border-radius: 8px;"
    sheet = psi6_button_stylesheet("psi6Segment", tokens, focus_ring=False)
    assert _radius(sheet, "QPushButton {") == "border-radius: 5px;"
