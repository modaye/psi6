"""轮盘几何：角度、槽位中心、命中路径。纯逻辑，测试不建窗口。

绘制与命中测试**必须**共用同一份结果。角度一旦同时出现在画笔和事件代码里，
就会出现「看着在左边，点下去却是右边」这种最难查的错。

槽位从 12 点方向（-90°）开始顺时针排。偶数项时 12 点方向落在两个槽位的边界上，
奇数项时 12 点方向正好是一个槽位的中心。
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, QSize
from PySide6.QtGui import QPainterPath

__all__ = [
    "VARIANTS",
    "RadialLayout",
    "RadialSlot",
    "VARIANT_CAP",
    "capacity_for",
]

VARIANTS: tuple[str, ...] = ("ring", "pie", "compact")
"""三种形态。``ring`` 命中圆角方块，``pie`` 命中整条扇区，``compact`` 是更小的 ``ring``。"""

VARIANT_CAP: dict[str, int] = {"ring": 12, "pie": 8, "compact": 6}
"""每种形态能容纳的项数上限。超过这个数方向感就没了。"""

# 各形态的尺寸（modern 密度）。紧凑密度由 ``metrics_scale()`` 乘出来。
_BASE_RADIUS = {"ring": 112, "pie": 112, "compact": 72}
_BASE_ITEM = {"ring": 48, "pie": 48, "compact": 36}
_BASE_CENTER = {"ring": 64, "pie": 64, "compact": 44}

_DEFAULT_CAP = 12


def resolve_variant(variant: str) -> str:
    name = str(variant).strip().lower()
    if name not in VARIANTS:
        raise ValueError(f"variant 只能是 {', '.join(VARIANTS)}，收到 {variant!r}")
    return name


def base_radius(variant: str) -> int:
    return _BASE_RADIUS[resolve_variant(variant)]


def base_item(variant: str) -> int:
    return _BASE_ITEM[resolve_variant(variant)]


def base_center(variant: str) -> int:
    return _BASE_CENTER[resolve_variant(variant)]


def capacity_for(variant: str, *, radius: int, item_size: int, gap: int) -> int:
    """这个半径下能放几项。

    由周长决定而不是拍一个数：``pitch = item + gap``，一圈的可用长度是 ``2πr``。
    再被形态上限压住——扇区超过 8 条就看不清方向，小圆超过 6 项就挤。
    """

    name = resolve_variant(variant)
    pitch = max(1, int(item_size) + max(0, int(gap)))
    geometric = math.floor(2 * math.pi * max(0, int(radius)) / pitch)
    return max(1, min(VARIANT_CAP[name], geometric, _DEFAULT_CAP))


@dataclass(frozen=True)
class RadialSlot:
    """一个槽位的全部几何。绘制与命中共用。"""

    index: int
    key: str
    angle: float
    """从 12 点方向顺时针的角度（度），0 在正上方。"""

    center: QPointF
    """项中心（窗口坐标）。"""

    path: QPainterPath
    """命中与绘制用的路径。``ring`` 是圆角方块，``pie`` 是扇区。"""

    def contains(self, point: QPointF) -> bool:
        return self.path.contains(point)


class RadialLayout:
    """一次布局计算的结果。

    ``build`` 时把角度、中心、路径一次算完并存下来。之后 ``slot_at`` 只做
    ``QPainterPath.contains``，不再算三角。
    """

    def __init__(
        self,
        *,
        variant: str,
        radius: int,
        item_size: int,
        center_size: int,
        keys: tuple[str, ...],
        center: QPointF,
    ) -> None:
        self.variant = resolve_variant(variant)
        self.radius = max(1, int(radius))
        self.item_size = max(1, int(item_size))
        self.center_size = max(1, int(center_size))
        self.keys = tuple(keys)
        self.center = QPointF(center)
        self._slots = self._build_slots()

    # ---- 构造 ----

    @classmethod
    def of(
        cls,
        *,
        variant: str,
        keys: tuple[str, ...],
        center: QPointF,
        radius: int | None = None,
        item_size: int | None = None,
        center_size: int | None = None,
        gap: int = 8,
    ) -> RadialLayout:
        """按形态与密度算尺寸。``radius`` 等显式给出时覆盖默认值。"""

        name = resolve_variant(variant)
        return cls(
            variant=name,
            radius=base_radius(name) if radius is None else radius,
            item_size=base_item(name) if item_size is None else item_size,
            center_size=base_center(name) if center_size is None else center_size,
            keys=keys,
            center=center,
        )

    def _build_slots(self) -> tuple[RadialSlot, ...]:
        count = len(self.keys)
        if count == 0:
            return ()
        step = 360.0 / count
        # 偶数项让 12 点方向成为边界，奇数项让它成为一个项的中心。
        offset = step / 2 if count % 2 == 0 else 0.0
        slots: list[RadialSlot] = []
        for index, key in enumerate(self.keys):
            angle = index * step + offset
            point = self._point_at(angle)
            slots.append(
                RadialSlot(
                    index=index,
                    key=key,
                    angle=angle,
                    center=point,
                    path=self._path_for(angle, step),
                )
            )
        return tuple(slots)

    def _point_at(self, angle: float) -> QPointF:
        """角度 0 在正上方，顺时针为正。"""

        radians = math.radians(angle - 90.0)
        return QPointF(
            self.center.x() + self.radius * math.cos(radians),
            self.center.y() + self.radius * math.sin(radians),
        )

    def _path_for(self, angle: float, step: float) -> QPainterPath:
        if self.variant == "pie":
            return self._sector_path(angle, step)
        half = self.item_size / 2
        point = self._point_at(angle)
        box = QRectF(point.x() - half, point.y() - half, self.item_size, self.item_size)
        path = QPainterPath()
        radius = self.item_size / 2 if self.variant == "compact" else min(10.0, half)
        path.addRoundedRect(box, radius, radius)
        return path

    def _sector_path(self, angle: float, step: float) -> QPainterPath:
        """从中心环到外沿的扇区。中心环是死区，扇区不从圆心起。"""

        inner = self.center_size / 2
        outer = self.radius + self.item_size / 2
        start = angle - step / 2
        path = QPainterPath()
        path.moveTo(self._polar(start, inner))
        path.arcTo(self._ring_box(outer), 90.0 - start, -step)
        path.lineTo(self._polar(start + step, inner))
        path.arcTo(self._ring_box(inner), 90.0 - (start + step), step)
        path.closeSubpath()
        return path

    def _polar(self, angle: float, distance: float) -> QPointF:
        radians = math.radians(angle - 90.0)
        return QPointF(
            self.center.x() + distance * math.cos(radians),
            self.center.y() + distance * math.sin(radians),
        )

    def _ring_box(self, distance: float) -> QRectF:
        return QRectF(
            self.center.x() - distance,
            self.center.y() - distance,
            distance * 2,
            distance * 2,
        )

    # ---- 读取 ----

    def slots(self) -> tuple[RadialSlot, ...]:
        return self._slots

    def __len__(self) -> int:
        return len(self._slots)

    def bounds(self, *, gap: int = 0) -> QRectF:
        """整块轮盘占的矩形。用来做屏幕边界修正与窗口大小。"""

        reach = self.radius + self.item_size / 2 + gap
        return QRectF(
            self.center.x() - reach,
            self.center.y() - reach,
            reach * 2,
            reach * 2,
        )

    def window_size(self, *, gap: int = 0) -> QSize:
        box = self.bounds(gap=gap)
        return QSize(math.ceil(box.width()), math.ceil(box.height()))

    def slot_at(self, point: QPointF) -> RadialSlot | None:
        """命中哪个槽位。死区与环外空白都返回 ``None``。

        先判死区再看路径：``pie`` 的扇区从中心环开始，路径本身已经不覆盖死区，
        但显式判一次让三种形态行为一致，也给「中心显示标题」一个可靠依据。
        """

        if self.in_dead_zone(point):
            return None
        for slot in self._slots:
            if slot.contains(point):
                return slot
        return None

    def in_dead_zone(self, point: QPointF) -> bool:
        dx = point.x() - self.center.x()
        dy = point.y() - self.center.y()
        return math.hypot(dx, dy) <= self.center_size / 2

    def slot_for_direction(
        self, direction: str, *, current: str | None = None
    ) -> RadialSlot | None:
        """方向键选中「角度最接近该方向」的槽位。

        夹角相同时取顺时针方向，这样反复按同一个键不会来回跳。
        """

        if not self._slots:
            return None
        target = {"up": 0.0, "right": 90.0, "down": 180.0, "left": 270.0}.get(
            str(direction).strip().lower()
        )
        if target is None:
            return None
        best: RadialSlot | None = None
        best_delta = 361.0
        for slot in self._slots:
            delta = abs((slot.angle - target + 180.0) % 360.0 - 180.0)
            if delta < best_delta - 1e-9:
                best, best_delta = slot, delta
        return best

    def slot_index(self, key: str) -> int:
        for slot in self._slots:
            if slot.key == key:
                return slot.index
        return -1
