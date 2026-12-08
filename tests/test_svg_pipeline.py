"""SVG 管线：固定色、任意 viewBox、无宽高属性都按逻辑尺寸出图。"""

from __future__ import annotations

from PySide6.QtGui import QColor

from psi6.icons.registry import register_icon
from psi6.icons.render import pixmap_for
from psi6.theme.chrome import cache_dir, qss_icon_ref


def _cached_file(ref: str):
    return cache_dir() / ref.split(":", 1)[1]


def test_fixed_color_with_32_viewbox_is_resized() -> None:
    register_icon(
        "brand32",
        '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32">'
        '<rect width="32" height="32" fill="#fd5108"/></svg>',
    )
    ref = qss_icon_ref("brand32", color="#000000", size=18)
    markup = _cached_file(ref).read_text(encoding="utf-8")
    assert 'width="18" height="18"' in markup
    assert 'viewBox="0 0 32 32"' in markup
    assert "#fd5108" in markup


def test_viewbox_only_svg_gets_logical_size() -> None:
    register_icon(
        "viewbox32",
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
        '<circle cx="16" cy="16" r="14" fill="#0f62fe"/></svg>',
    )
    ref = qss_icon_ref("viewbox32", color="#000000", size=20)
    markup = _cached_file(ref).read_text(encoding="utf-8")
    assert 'width="20" height="20"' in markup
    assert 'viewBox="0 0 32 32"' in markup
    assert "#0f62fe" in markup
    assert "currentColor" not in markup


def test_current_color_still_follows_the_token() -> None:
    register_icon(
        "line32",
        '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32" '
        'fill="none" stroke="currentColor" stroke-width="2"><path d="M6 16h20"/></svg>',
    )
    ref = qss_icon_ref("line32", color="#123456", size=16)
    markup = _cached_file(ref).read_text(encoding="utf-8")
    assert 'stroke="#123456"' in markup
    assert 'stroke-width="2"' in markup
    assert 'width="16" height="16"' in markup


def test_pixmap_keeps_aspect_for_wide_svg() -> None:
    register_icon(
        "wide",
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 20">'
        '<rect width="40" height="20" fill="#000000"/></svg>',
    )
    pix = pixmap_for("wide", color="#000000", size=20, ratio=1.0)
    assert (pix.width(), pix.height()) == (20, 20)
    image = pix.toImage()
    assert image.pixelColor(10, 2).alpha() == 0
    assert image.pixelColor(10, 5) == QColor("#000000")
    assert image.pixelColor(10, 14) == QColor("#000000")
    assert image.pixelColor(10, 16).alpha() == 0


def test_square_icon_keeps_full_box() -> None:
    register_icon(
        "square24",
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        '<rect width="24" height="24" fill="#000000"/></svg>',
    )
    pix = pixmap_for("square24", color="#000000", size=16, ratio=1.0)
    assert (pix.width(), pix.height()) == (16, 16)
    assert pix.toImage().pixelColor(8, 8) == QColor("#000000")
