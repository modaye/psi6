"""轮盘几何：角度、容量、命中。绘制与命中共用同一份结果，所以这里错了两处一起错。"""

from __future__ import annotations

import math

import pytest
from PySide6.QtCore import QPointF

from psi6.ui.radial.layout import (
    VARIANT_CAP,
    RadialLayout,
    capacity_for,
    resolve_variant,
)

_CENTER = QPointF(200.0, 200.0)
_KEYS = tuple(f"k{index}" for index in range(12))


def _layout(count: int, variant: str = "ring", **kwargs) -> RadialLayout:
    return RadialLayout.of(
        variant=variant,
        keys=_KEYS[:count],
        center=_CENTER,
        **kwargs,
    )


def test_unknown_variant_raises() -> None:
    with pytest.raises(ValueError, match="variant"):
        resolve_variant("spiral")


@pytest.mark.parametrize("count", [1, 2, 3, 4, 6, 8, 12])
def test_slot_count_matches_keys(count: int) -> None:
    assert len(_layout(count)) == count


@pytest.mark.parametrize("count", [1, 2, 3, 4, 5, 6, 8, 12])
def test_even_count_puts_12_o_clock_on_a_boundary(count: int) -> None:
    """偶数项时 12 点方向不能有项，否则上下不对称。"""

    layout = _layout(count)
    angles = [slot.angle for slot in layout.slots()]
    step = 360.0 / count
    if count % 2 == 0:
        assert all(abs(angle % step) > 1e-9 for angle in angles)
    else:
        assert any(abs(angle) < 1e-9 for angle in angles)


def test_slots_are_evenly_spaced() -> None:
    layout = _layout(8)
    angles = [slot.angle for slot in layout.slots()]
    gaps = [
        (angles[(index + 1) % len(angles)] - angles[index]) % 360.0 for index in range(len(angles))
    ]
    assert all(abs(gap - 45.0) < 1e-9 for gap in gaps)


def test_slot_centers_sit_on_the_radius() -> None:
    layout = _layout(8, radius=100, item_size=40)
    for slot in layout.slots():
        distance = math.hypot(slot.center.x() - _CENTER.x(), slot.center.y() - _CENTER.y())
        assert abs(distance - 100.0) < 1e-6


def test_first_slot_is_at_the_top() -> None:
    """奇数项时第一项在正上方；偶数项时第一项在右上。"""

    odd = _layout(5)
    assert abs(odd.slots()[0].angle) < 1e-9
    assert abs(odd.slots()[0].center.x() - _CENTER.x()) < 1e-6

    even = _layout(6)
    assert even.slots()[0].center.x() > _CENTER.x()


def test_capacity_shrinks_when_radius_shrinks() -> None:
    wide = capacity_for("ring", radius=112, item_size=48, gap=8)
    narrow = capacity_for("ring", radius=40, item_size=48, gap=8)
    assert wide == 12
    assert narrow < wide


def test_capacity_respects_variant_cap() -> None:
    """几何上能放更多时，形态上限先命中。"""

    huge = capacity_for("pie", radius=400, item_size=40, gap=8)
    assert huge == VARIANT_CAP["pie"]
    small = capacity_for("compact", radius=400, item_size=40, gap=8)
    assert small == VARIANT_CAP["compact"]


def test_capacity_is_never_below_one() -> None:
    assert capacity_for("ring", radius=1, item_size=200, gap=40) == 1


def test_compact_variant_is_smaller() -> None:
    ring = _layout(4, "ring")
    compact = _layout(4, "compact")
    assert compact.radius < ring.radius
    assert compact.item_size < ring.item_size


def test_hit_test_finds_the_slot_under_the_point() -> None:
    layout = _layout(8)
    for slot in layout.slots():
        assert layout.slot_at(slot.center) is not None
        assert layout.slot_at(slot.center).key == slot.key


def test_dead_zone_selects_nothing() -> None:
    """中心一小块必须无选中，否则鼠标微动就会触发某项。"""

    layout = _layout(8)
    assert layout.in_dead_zone(_CENTER)
    assert layout.slot_at(_CENTER) is None
    assert layout.slot_at(QPointF(_CENTER.x() + 4, _CENTER.y() + 4)) is None


def test_far_outside_selects_nothing() -> None:
    layout = _layout(8)
    assert layout.slot_at(QPointF(_CENTER.x(), _CENTER.y() - 1000)) is None
    assert layout.slot_at(QPointF(0.0, 0.0)) is None


def test_pie_slots_cover_the_ring_band() -> None:
    """``pie`` 的扇区从中心环起，中心仍然是死区。"""

    layout = _layout(6, "pie", radius=100, item_size=40, center_size=60)
    first = layout.slots()[0]
    # 该槽位角度上的中段点必须落在这个槽位里
    radians = math.radians(first.angle - 90.0)
    point = QPointF(
        _CENTER.x() + 100 * math.cos(radians),
        _CENTER.y() + 100 * math.sin(radians),
    )
    assert first.contains(point)
    assert layout.slot_at(_CENTER) is None


@pytest.mark.parametrize(
    ("direction", "target"),
    [("up", 0.0), ("right", 90.0), ("down", 180.0), ("left", 270.0)],
)
def test_direction_picks_the_nearest_slot(direction: str, target: float) -> None:
    """方向键选的是「与这个方向夹角最小」的槽位。"""

    layout = _layout(8)
    slot = layout.slot_for_direction(direction)
    assert slot is not None
    chosen = abs((slot.angle - target + 180.0) % 360.0 - 180.0)
    worst = max(abs((other.angle - target + 180.0) % 360.0 - 180.0) for other in layout.slots())
    assert chosen <= worst
    # 8 项时最大偏差是半个步长（22.5°）
    assert chosen <= 22.5 + 1e-6


def test_direction_is_stable_across_repeats() -> None:
    """反复按同一个方向键不能来回跳。"""

    layout = _layout(8)
    picks = {layout.slot_for_direction("up").key for _ in range(5)}
    assert len(picks) == 1


def test_unknown_direction_returns_none() -> None:
    assert _layout(4).slot_for_direction("sideways") is None


def test_empty_layout_has_no_slots() -> None:
    layout = RadialLayout.of(variant="ring", keys=(), center=_CENTER)
    assert len(layout) == 0
    assert layout.slot_at(_CENTER) is None
    assert layout.slot_for_direction("up") is None


def test_bounds_cover_the_whole_ring() -> None:
    layout = _layout(12, radius=112, item_size=48)
    box = layout.bounds()
    for slot in layout.slots():
        assert box.contains(slot.center)


def test_window_size_matches_bounds() -> None:
    layout = _layout(8, radius=100, item_size=40)
    size = layout.window_size()
    assert size.width() >= layout.bounds().width()
    assert size.height() >= layout.bounds().height()


def test_slot_index_lookup() -> None:
    layout = _layout(6)
    assert layout.slot_index("k3") == 3
    assert layout.slot_index("missing") == -1
