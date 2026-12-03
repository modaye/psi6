"""轮盘绘制：只读 token，不写 QSS。

分成「底盘 / 项 / 中心 / 标签」四段画，每段都能单独测（用离屏 QPixmap 取像素）。
颜色只在 ``paint`` 时从 token 读，控件换主题时由 ``changeEvent`` 触发重画。
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen

from psi6.icons.render import device_ratio, pixmap_for
from psi6.theme.paint import create_painter
from psi6.theme.runtime import metrics_scale, token_color, token_int
from psi6.ui.radial.layout import RadialLayout, RadialSlot

__all__ = ["RadialPainter", "SlotVisual"]


@dataclass(frozen=True)
class SlotVisual:
    """一个槽位此刻要画成什么样。由控件算好交给绘制。"""

    slot: RadialSlot
    label: str
    icon: str
    selected: bool = False
    pressed: bool = False
    enabled: bool = True
    checked: bool = False
    danger: bool = False


class RadialPainter:
    """把 ``RadialLayout`` 与每个槽位的状态画出来。

    ``pie`` 形态铺满扇区，``ring`` / ``compact`` 只画项本身、项之间留空。
    不给整块圆盘加底：那样看起来像网页弹层，不像桌面工具。
    """

    def __init__(
        self,
        *,
        variant: str,
        center_text: str = "",
        center_icon: str = "",
        center_is_back: bool = False,
    ) -> None:
        self.variant = variant
        self.center_text = center_text
        self.center_icon = center_icon
        self.center_is_back = center_is_back

    # ---- 主入口 ----

    def paint(
        self,
        painter: QPainter,
        *,
        layout: RadialLayout,
        visuals: tuple[SlotVisual, ...],
        hovered: str | None,
        widget_ratio: float,
    ) -> None:
        """整块轮盘。``widget_ratio`` 是控件的 DPR，图标按它栅格化。"""

        self._paint_items(
            painter, layout=layout, visuals=visuals, hovered=hovered, ratio=widget_ratio
        )
        self._paint_center(painter, layout)
        self._paint_labels(painter, layout=layout, visuals=visuals, hovered=hovered)

    # ---- 项 ----

    def _paint_items(
        self,
        painter: QPainter,
        *,
        layout: RadialLayout,
        visuals: tuple[SlotVisual, ...],
        hovered: str | None,
        ratio: float,
    ) -> None:
        for visual in visuals:
            fill, border, glyph, faded = self._slot_colors(visual, hovered)
            painter.setOpacity(faded)
            if self.variant == "pie":
                painter.setPen(QPen(border, 1))
                painter.setBrush(fill)
                painter.drawPath(visual.slot.path)
            else:
                box = self._item_box(visual.slot, layout.item_size)
                painter.setPen(QPen(border, 1))
                painter.setBrush(fill)
                radius = (
                    layout.item_size / 2
                    if self.variant == "compact"
                    else min(10.0, layout.item_size / 2)
                )
                painter.drawRoundedRect(box, radius, radius)
            painter.setOpacity(1.0)
            self._draw_glyph(painter, visual, layout=layout, color=glyph, ratio=ratio)

    def _item_box(self, slot: RadialSlot, item_size: int) -> QRectF:
        half = item_size / 2
        return QRectF(slot.center.x() - half, slot.center.y() - half, item_size, item_size)

    def _draw_glyph(
        self,
        painter: QPainter,
        visual: SlotVisual,
        *,
        layout: RadialLayout,
        color: str,
        ratio: float,
    ) -> None:
        if not visual.icon:
            return
        icon_side = max(12, round(token_int("icon_size", 16) * metrics_scale()))
        # 有标签时图标上移，给文字留位置
        has_label = self.variant != "compact" and bool(visual.label)
        offset = -round(layout.item_size * 0.1) if has_label else 0
        pixmap = pixmap_for(
            visual.icon,
            color=color,
            size=icon_side,
            ratio=max(1.0, ratio),
        )
        logical = pixmap.width() / (pixmap.devicePixelRatio() or 1.0)
        painter.drawPixmap(
            QPointF(
                visual.slot.center.x() - logical / 2,
                visual.slot.center.y() - logical / 2 + offset,
            ),
            pixmap,
        )
        if visual.checked:
            self._draw_check(painter, visual.slot, layout, color)

    def _draw_check(
        self, painter: QPainter, slot: RadialSlot, layout: RadialLayout, color: str
    ) -> None:
        """勾选标记画在项的右下角，不挤占标签位置。"""

        side = max(8, round(layout.item_size * 0.28))
        box = QRectF(
            slot.center.x() + layout.item_size / 2 - side,
            slot.center.y() + layout.item_size / 2 - side,
            side,
            side,
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(token_color("primary")))
        painter.drawEllipse(box)
        pixmap = pixmap_for(
            "check",
            color=token_color("on_primary"),
            size=max(6, side - 4),
            ratio=max(1.0, device_ratio()),
        )
        logical = pixmap.width() / (pixmap.devicePixelRatio() or 1.0)
        painter.drawPixmap(
            QPointF(box.center().x() - logical / 2, box.center().y() - logical / 2),
            pixmap,
        )

    def _slot_colors(
        self, visual: SlotVisual, hovered: str | None
    ) -> tuple[QColor, QColor, str, float]:
        """返回填充、边、图标色与不透明度。"""

        if not visual.enabled:
            return (
                QColor(token_color("bg")),
                QColor(token_color("border_subtle")),
                token_color("disabled"),
                1.0,
            )
        active = visual.selected or visual.slot.key == hovered
        if active:
            accent = token_color("danger") if visual.danger else token_color("primary")
            return (
                QColor(token_color("selected")),
                QColor(accent),
                accent,
                1.0,
            )
        fill = QColor(token_color("elevated") or token_color("surface"))
        if visual.pressed:
            fill = QColor(token_color("pressed") or token_color("hover"))
        resting_border = QColor(token_color("control_border") or token_color("border"))
        glyph = token_color("danger") if visual.danger else token_color("text")
        return fill, resting_border, glyph, 0.88

    # ---- 中心 ----

    def _paint_center(self, painter: QPainter, layout: RadialLayout) -> None:
        """中心不画底和边，只放文字或返回箭头。"""

        diameter = layout.center_size
        box = QRectF(
            layout.center.x() - diameter / 2,
            layout.center.y() - diameter / 2,
            diameter,
            diameter,
        )
        color = QColor(token_color("text") if self.center_is_back else token_color("muted"))
        if self.center_is_back:
            pixmap = pixmap_for(
                "arrow-left",
                color=color.name(),
                size=max(14, round(diameter * 0.34)),
                ratio=max(1.0, device_ratio()),
            )
            logical = pixmap.width() / (pixmap.devicePixelRatio() or 1.0)
            painter.drawPixmap(
                QPointF(box.center().x() - logical / 2, box.center().y() - logical / 2),
                pixmap,
            )
            return
        if self.center_icon and not self.center_text:
            pixmap = pixmap_for(
                self.center_icon,
                color=color.name(),
                size=max(14, round(diameter * 0.3)),
                ratio=max(1.0, device_ratio()),
            )
            logical = pixmap.width() / (pixmap.devicePixelRatio() or 1.0)
            painter.drawPixmap(
                QPointF(box.center().x() - logical / 2, box.center().y() - logical / 2),
                pixmap,
            )
            return
        if not self.center_text:
            return
        font = self._font(scale=0.95, weight=400)
        painter.setFont(font)
        painter.setPen(QPen(color))
        painter.drawText(
            box.adjusted(diameter * 0.08, 0, -diameter * 0.08, 0),
            Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
            self.center_text,
        )

    # ---- 标签 ----

    def _paint_labels(
        self,
        painter: QPainter,
        *,
        layout: RadialLayout,
        visuals: tuple[SlotVisual, ...],
        hovered: str | None,
    ) -> None:
        if self.variant == "compact":
            return
        font = self._font(scale=0.8)
        painter.setFont(font)
        for visual in visuals:
            label = visual.label
            if not label:
                continue
            active = visual.selected or visual.slot.key == hovered
            color = QColor(
                token_color("text")
                if active and visual.enabled
                else token_color("disabled")
                if not visual.enabled
                else token_color("muted")
            )
            painter.setPen(QPen(color))
            box = QRectF(
                visual.slot.center.x() - layout.item_size * 0.62,
                visual.slot.center.y() + layout.item_size * 0.16,
                layout.item_size * 1.24,
                layout.item_size * 0.42,
            )
            metrics = painter.fontMetrics()
            elided = metrics.elidedText(label, Qt.TextElideMode.ElideRight, int(box.width()))
            painter.drawText(box, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, elided)

    def _font(self, *, scale: float, weight: int = 400) -> QFont:
        font = QFont()
        size = max(9, round(token_int("font_size_sm", 12) * metrics_scale() * scale))
        font.setPixelSize(size)
        font.setWeight(QFont.Weight.Medium if weight >= 500 else QFont.Weight.Normal)
        return font

    # ---- 供测试用 ----

    def paint_to_device(
        self, device, *, layout: RadialLayout, visuals, hovered: str | None
    ) -> None:
        """在任意 ``QPaintDevice`` 上画一遍。离屏截图与像素断言走这里。"""

        ratio = 1.0
        if hasattr(device, "devicePixelRatio"):
            ratio = max(1.0, float(device.devicePixelRatio()))
        with create_painter(device) as painter:
            self.paint(
                painter,
                layout=layout,
                visuals=visuals,
                hovered=hovered,
                widget_ratio=ratio,
            )
