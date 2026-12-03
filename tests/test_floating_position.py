"""位置与拖动的测试先行：这两个是纯逻辑，出错会让所有浮动件一起错。"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QRect, QSize

from psi6.ui.floating.position import (
    EDGES,
    Anchor,
    Placement,
    anchor_for,
    clamp_rect,
    nearest_edge,
    place,
)

_BOUNDS = QRect(0, 0, 800, 600)
_SIZE = QSize(48, 48)


def test_anchor_rejects_unknown_edge() -> None:
    with pytest.raises(ValueError, match="edge"):
        Anchor(edge="middle")


def test_anchor_clamps_offset_out_of_range() -> None:
    assert Anchor(offset=-3.0).offset == 0.0
    assert Anchor(offset=9.0).offset == 1.0


@pytest.mark.parametrize(
    ("edge", "offset", "expected"),
    [
        ("left", 0.0, QPoint(0, 0)),
        ("left", 1.0, QPoint(0, 600 - 48)),
        ("right", 0.0, QPoint(800 - 48, 0)),
        ("right", 1.0, QPoint(800 - 48, 600 - 48)),
        ("top", 0.0, QPoint(0, 0)),
        ("top", 1.0, QPoint(800 - 48, 0)),
        ("bottom", 0.0, QPoint(0, 600 - 48)),
        ("bottom", 1.0, QPoint(800 - 48, 600 - 48)),
        ("right", 0.5, QPoint(800 - 48, round((600 - 48) * 0.5))),
    ],
)
def test_place_follows_anchor(edge: str, offset: float, expected: QPoint) -> None:
    point = place(Placement(anchor=Anchor(edge, offset), size=_SIZE, bounds=_BOUNDS))
    assert point == expected


def test_place_centers_when_bounds_too_small() -> None:
    tiny = QRect(0, 0, 30, 20)
    point = place(Placement(anchor=Anchor("right", 1.0), size=_SIZE, bounds=tiny))
    assert point == QPoint((30 - 48) // 2, (20 - 48) // 2)


@pytest.mark.parametrize("edge", EDGES)
@pytest.mark.parametrize("offset", [0.0, 0.25, 0.5, 0.75, 1.0])
def test_anchor_for_round_trips_with_place(edge: str, offset: float) -> None:
    """拖动结束后写回的锚点，再算一次必须回到同一个位置。"""

    anchor = Anchor(edge, offset)
    rect = QRect(place(Placement(anchor=anchor, size=_SIZE, bounds=_BOUNDS)), _SIZE)
    recovered = anchor_for(rect, _BOUNDS)
    assert place(Placement(anchor=recovered, size=_SIZE, bounds=_BOUNDS)) == rect.topLeft()


def test_anchor_for_keeps_pinned_edge_when_window_shrinks() -> None:
    """窗口变窄后，原来贴右边的仍然贴右边，不会漂到中间。"""

    wide = QRect(0, 0, 900, 600)
    rect = QRect(place(Placement(anchor=Anchor("right", 0.3), size=_SIZE, bounds=wide)), _SIZE)
    anchor = anchor_for(rect, wide)
    narrow = QRect(0, 0, 420, 600)
    moved = place(Placement(anchor=anchor, size=_SIZE, bounds=narrow))
    assert moved.x() == 420 - 48


def test_clamp_rect_pulls_back_inside() -> None:
    rect = QRect(900, -40, 48, 48)
    clamped = clamp_rect(rect, _BOUNDS)
    assert _BOUNDS.contains(clamped)


def test_clamp_rect_centers_when_too_large() -> None:
    clamped = clamp_rect(QRect(10, 10, 900, 700), _BOUNDS)
    assert clamped.size() == _BOUNDS.size()


@pytest.mark.parametrize(
    ("rect", "expected"),
    [
        (QRect(0, 100, 48, 48), "left"),
        (QRect(752, 100, 48, 48), "right"),
        (QRect(100, 0, 48, 48), "top"),
        (QRect(100, 552, 48, 48), "bottom"),
    ],
)
def test_nearest_edge(rect: QRect, expected: str) -> None:
    assert nearest_edge(rect, _BOUNDS) == expected


def test_nearest_edge_prefers_pinned_side_when_centered() -> None:
    """居中且四边等距时按 EDGES 顺序取，不随机。"""

    assert nearest_edge(QRect(376, 276, 48, 48), _BOUNDS) == "top"


def test_anchor_from_dict_tolerates_garbage() -> None:
    assert Anchor.from_dict(None) == Anchor()
    assert Anchor.from_dict({"edge": "diagonal", "offset": "x"}) == Anchor()
    assert Anchor.from_dict({"edge": "left", "offset": 0.4}) == Anchor("left", 0.4)
    assert Anchor.from_dict({"offset": float("nan")}).offset == 1.0


def test_anchor_dict_round_trip() -> None:
    anchor = Anchor("bottom", 0.375)
    assert Anchor.from_dict(anchor.to_dict()) == anchor
