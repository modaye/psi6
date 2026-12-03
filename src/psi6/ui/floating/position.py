"""浮动件的锚点位置：纯函数，不建窗口，不需要 theme。

位置不存绝对像素。屏幕换、窗口缩放、DPI 变，绝对坐标立刻作废。这里只存
「贴哪条边 + 沿边走了多远」，读回时按当时的边界现算，所以窗口变窄、屏幕变小
都不会把控件丢到看不见的地方。

换算只有一条公式，``place`` 与 ``anchor_for`` 互为逆运算：

    沿边位置 = 起点 + round(可用长度 * offset)

``offset`` 因此就是「控件左上角走了可用范围的多大比例」。按比例记而不是按中心记，
是因为 ``place`` 与 ``anchor_for`` 用同一个式子往返，两次拖动不会累积误差。
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from PySide6.QtCore import QPoint, QRect, QSize

__all__ = [
    "Anchor",
    "EDGES",
    "Placement",
    "anchor_for",
    "clamp_rect",
    "nearest_edge",
    "place",
]

EDGES: tuple[str, ...] = ("top", "bottom", "left", "right")
"""贴边的四条边。顺序固定，并列时的取舍也按它排。"""


def _check_edge(edge: str) -> str:
    value = str(edge).strip().lower()
    if value not in EDGES:
        raise ValueError(f"edge 只能是 {', '.join(EDGES)}，收到 {edge!r}")
    return value


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


@dataclass(frozen=True)
class Anchor:
    """持久化形式：贴哪条边，沿边方向的归一化位置。

    ``offset`` 是控件左上角在可用范围内的比例：``0`` 贴该边起点，``1`` 贴终点。
    左右边的起点是上端，上下边的起点是左端。
    """

    edge: str = "right"
    offset: float = 1.0

    def __post_init__(self) -> None:
        object.__setattr__(self, "edge", _check_edge(self.edge))
        object.__setattr__(self, "offset", _clamp01(self.offset))

    def to_dict(self) -> dict[str, float | str]:
        return {"edge": self.edge, "offset": round(self.offset, 4)}

    @classmethod
    def from_dict(cls, payload: object) -> Anchor:
        """从任意读到的数据还原。类型不对时回落到默认，不抛错。

        位置文件可能被手改、被旧版本写过、或在换屏后失去意义。这里选择
        「尽力还原而不是拒绝启动」，与 ``Workspace.set_state`` 的做法一致。
        """

        if not isinstance(payload, dict):
            return cls()
        edge = payload.get("edge")
        offset = payload.get("offset")
        resolved_edge = edge if isinstance(edge, str) and edge.lower() in EDGES else "right"
        try:
            resolved_offset = float(offset)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            resolved_offset = 1.0
        if not math.isfinite(resolved_offset):
            resolved_offset = 1.0
        return cls(edge=resolved_edge, offset=resolved_offset)


@dataclass(frozen=True)
class Placement:
    """一次换算的输入：锚点、控件尺寸、可用边界。"""

    anchor: Anchor
    size: QSize
    bounds: QRect

    def is_placeable(self) -> bool:
        """边界装得下控件时贴边才有意义。装不下时居中，见 ``place``。"""

        return (
            self.bounds.width() >= self.size.width() and self.bounds.height() >= self.size.height()
        )

    def point(self) -> QPoint:
        return place(self)


def place(placement: Placement) -> QPoint:
    """按锚点算出控件左上角。边界装不下控件时返回居中位置。"""

    bounds = placement.bounds
    size = placement.size
    if bounds.width() <= 0 or bounds.height() <= 0:
        return QPoint(bounds.left(), bounds.top())
    if not placement.is_placeable():
        return QPoint(
            bounds.left() + (bounds.width() - size.width()) // 2,
            bounds.top() + (bounds.height() - size.height()) // 2,
        )

    edge = placement.anchor.edge
    offset = placement.anchor.offset
    if edge == "right":
        x = bounds.left() + bounds.width() - size.width()
    elif edge == "left":
        x = bounds.left()
    else:
        x = bounds.left() + round((bounds.width() - size.width()) * offset)
    if edge == "bottom":
        y = bounds.top() + bounds.height() - size.height()
    elif edge == "top":
        y = bounds.top()
    else:
        y = bounds.top() + round((bounds.height() - size.height()) * offset)
    return QPoint(x, y)


def anchor_for(rect: QRect, bounds: QRect) -> Anchor:
    """由当前矩形反推锚点，是 ``place`` 的逆运算。

    用于拖动结束时把像素位置写回持久化形式。``rect`` 应先经过 ``clamp_rect``，
    否则最近边可能算出负数比例。
    """

    if bounds.width() <= 0 or bounds.height() <= 0:
        return Anchor()
    edge = nearest_edge(rect, bounds)
    if edge in {"left", "right"}:
        span = bounds.height() - rect.height()
        travelled = rect.top() - bounds.top()
    else:
        span = bounds.width() - rect.width()
        travelled = rect.left() - bounds.left()
    offset = 0.5 if span <= 0 else travelled / span
    return Anchor(edge=edge, offset=offset)


def clamp_rect(rect: QRect, bounds: QRect) -> QRect:
    """把矩形夹回边界内。比边界还大时先缩到边界大小，再贴左上。"""

    if bounds.width() <= 0 or bounds.height() <= 0:
        return QRect(rect)
    result = QRect(rect)
    if result.width() > bounds.width():
        result.setWidth(bounds.width())
    if result.height() > bounds.height():
        result.setHeight(bounds.height())
    max_left = bounds.left() + bounds.width() - result.width()
    max_top = bounds.top() + bounds.height() - result.height()
    left = min(max(result.left(), bounds.left()), max_left)
    top = min(max(result.top(), bounds.top()), max_top)
    result.moveTo(QPoint(left, top))
    return result


def nearest_edge(rect: QRect, bounds: QRect) -> str:
    """离哪条边最近。距离按控件外沿到边界算，贴住时为 0。"""

    distances = {
        "left": abs(rect.left() - bounds.left()),
        "right": abs(bounds.left() + bounds.width() - 1 - rect.left() - rect.width() + 1),
        "top": abs(rect.top() - bounds.top()),
        "bottom": abs(bounds.top() + bounds.height() - 1 - rect.top() - rect.height() + 1),
    }
    return min(EDGES, key=lambda name: (distances[name], EDGES.index(name)))
