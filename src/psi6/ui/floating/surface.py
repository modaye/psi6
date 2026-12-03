"""悬浮件的共同外观：圆形底、图标、角标、加载弧。

``FloatingButton``（窗口内子控件）与 ``DesktopFloatIcon``（顶层窗口）的窗口模型
完全不同，但**看起来必须一样**。所以绘制与状态放在这里，窗口标志留给子类。

不写 QSS：这些控件全部 ``QPainter`` 自绘，颜色只在绘制时从 token 读。
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QWidget

from psi6.icons.render import device_ratio, pixmap_for
from psi6.theme.paint import create_painter
from psi6.theme.runtime import metrics_scale, token_color, token_int
from psi6.ui import motion
from psi6.ui.icon import token_color as glyph_color

__all__ = ["FloatSurface", "SIZES", "VARIANTS", "resolve_side", "resolve_variant"]

SIZES: tuple[str, ...] = ("sm", "md", "lg")
VARIANTS: tuple[str, ...] = ("solid", "surface")

_BASE_SIDE = {"sm": 40, "md": 48, "lg": 56}
_ICON_SIDE = {"sm": 18, "md": 20, "lg": 24}

_THEME_EVENTS = frozenset(
    {
        QEvent.Type.PaletteChange,
        QEvent.Type.StyleChange,
        QEvent.Type.ScreenChangeInternal,
        QEvent.Type.DevicePixelRatioChange,
    }
)


def resolve_side(size: str) -> int:
    """尺寸档对应的边长（逻辑像素），跟随密度。"""

    name = str(size).strip().lower()
    if name not in _BASE_SIDE:
        raise ValueError(f"size 只能是 {', '.join(SIZES)}，收到 {size!r}")
    return max(24, round(_BASE_SIDE[name] * metrics_scale()))


def resolve_variant(variant: str) -> str:
    """校验变体名。不认识时抛错，不静默回落成默认外观。"""

    name = str(variant).strip().lower()
    if name not in VARIANTS:
        raise ValueError(f"variant 只能是 {', '.join(VARIANTS)}，收到 {variant!r}")
    return name


class FloatSurface(QWidget):
    """圆形悬浮件的绘制与状态。子类负责窗口标志与位置。

    ``variant="solid"`` 用主色底 + 反白图标，表达「这是主入口」；
    ``variant="surface"`` 用表面色 + 文字色图标，表达「这是工具」。一个窗口或一块
    桌面上最多一个 ``solid``。

    角标与加载都**不改变**控件尺寸：角标画在预留的一圈透明边里，加载只是把图标
    换成旋转弧。尺寸一变，吸附位置和拖动判定就全乱了。
    """

    def __init__(
        self,
        *,
        icon: str = "grid",
        size: str = "md",
        variant: str = "surface",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("psi6FloatSurface")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._icon_name = icon or "grid"
        self._size_name = _resolve_size_name(size)
        self._variant = resolve_variant(variant)
        self._badge = ""
        self._loading = False
        self._hover = False
        self._pressed = False
        self._enabled_look = True
        self._spinner: QTimer | None = None
        self._spin_angle = 0.0

    # ---- 外观属性 ----

    @property
    def icon_name(self) -> str:
        return self._icon_name

    @property
    def size_name(self) -> str:
        return self._size_name

    @property
    def badge(self) -> str:
        return self._badge

    @property
    def loading(self) -> bool:
        return self._loading

    @property
    def variant(self) -> str:
        return self._variant

    @property
    def enabled_look(self) -> bool:
        return self._enabled_look

    def set_icon(self, name: str) -> None:
        """换图标。空名字保留原图标，避免一次误传把控件画成空白。"""

        if not name:
            return
        self._icon_name = name
        self.update()

    def set_variant(self, variant: str) -> None:
        resolved = resolve_variant(variant)
        if resolved == self._variant:
            return
        self._variant = resolved
        self.update()

    def set_size_name(self, size: str) -> None:
        resolved = _resolve_size_name(size)
        if resolved == self._size_name:
            return
        self._size_name = resolved
        self.apply_metrics()

    def set_badge(self, text: str) -> None:
        """角标。``""`` 清掉，``"dot"`` 画圆点，其余当计数（超过 99 显示 ``99+``）。"""

        cleaned = str(text).strip()
        if cleaned.isdigit() and int(cleaned) > 99:
            cleaned = "99+"
        if cleaned == self._badge:
            return
        self._badge = cleaned
        self.update()

    def set_loading(self, loading: bool) -> None:
        """换成旋转弧并挡住点击。不改尺寸、不换变体。"""

        value = bool(loading)
        if value == self._loading:
            return
        self._loading = value
        if value:
            self._start_spinner()
        else:
            self._stop_spinner()
        self.update()

    def set_enabled_look(self, enabled: bool) -> None:
        """只改画法，不动 ``QWidget.setEnabled``。

        真正禁用会连带停掉悬停与鼠标事件，组件就没法在禁用时维持自己的状态机。
        需要 Qt 级禁用时由调用方另外调 ``setEnabled``。
        """

        value = bool(enabled)
        if value == self._enabled_look:
            return
        self._enabled_look = value
        self.update()

    def icon_size(self) -> int:
        """图标边长，跟随密度。"""

        return max(12, round(_ICON_SIDE[self._size_name] * metrics_scale()))

    def apply_metrics(self) -> None:
        """按当前密度重算边长。子类覆写后要调 ``super()`` 再重新放置。"""

        side = resolve_side(self._size_name)
        if self.size() != QSize(side, side):
            self.setFixedSize(side, side)
        self.update()

    # ---- 绘制 ----

    def _fill_color(self) -> QColor:
        if not self._enabled_look:
            return QColor(token_color("bg"))
        if self._pressed:
            key = "primary_pressed" if self._variant == "solid" else "pressed"
            return QColor(token_color(key) or token_color("hover"))
        if self._hover or self._loading:
            key = "primary_hover" if self._variant == "solid" else "hover"
            return QColor(token_color(key))
        key = "primary" if self._variant == "solid" else "elevated"
        return QColor(token_color(key) or token_color("surface"))

    def _border_color(self) -> QColor:
        if not self._enabled_look:
            return QColor(token_color("border_subtle"))
        return QColor(token_color("control_border") or token_color("border"))

    def _glyph_color(self) -> str:
        if not self._enabled_look:
            return token_color("disabled")
        if self._variant == "solid":
            return token_color("on_primary")
        return glyph_color(self)

    def paintEvent(self, event: QPaintEvent) -> None:  # type: ignore[override]
        del event
        side = min(self.width(), self.height())
        if side <= 0:
            return
        box = QRectF(1.0, 1.0, side - 2.0, side - 2.0)
        with create_painter(self) as painter:
            painter.setPen(QPen(self._border_color(), 1))
            painter.setBrush(self._fill_color())
            painter.drawEllipse(box)
            if self._loading:
                self._paint_spinner(painter, box)
            else:
                self._paint_icon(painter, box)
            self._paint_badge(painter, box)

    def _paint_icon(self, painter: QPainter, box: QRectF) -> None:
        glyph = self.icon_size()
        pixmap = pixmap_for(
            self._icon_name,
            color=self._glyph_color(),
            size=glyph,
            ratio=device_ratio(self),
        )
        ratio = pixmap.devicePixelRatio() or 1.0
        logical = pixmap.width() / ratio
        painter.drawPixmap(
            QPointF(box.center().x() - logical / 2, box.center().y() - logical / 2),
            pixmap,
        )

    def _paint_spinner(self, painter: QPainter, box: QRectF) -> None:
        """一段圆弧，靠 ``_spin_angle`` 旋转。减少动效时角度恒为 0。"""

        span = self.icon_size() + 6
        arc = QRectF(
            box.center().x() - span / 2,
            box.center().y() - span / 2,
            span,
            span,
        )
        pen = QPen(QColor(self._glyph_color()), 2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(arc, int(self._spin_angle * 16) % 5760, 110 * 16)

    def _paint_badge(self, painter: QPainter, box: QRectF) -> None:
        """角标画在圆**内**的右上角。

        不画到圆外：控件边长就是圆形直径，画出去会被窗口边界裁掉一半字。
        牺牲一点「FAB 贴边沿」的观感，换「数字永远完整」。
        """

        if not self._badge:
            return
        color = QColor(token_color("danger"))
        inset = 3.0
        if self._badge == "dot":
            radius = max(3.0, token_int("space_sm", 8) / 2)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawEllipse(
                QRectF(box.right() - radius * 2 - inset, box.top() + inset, radius * 2, radius * 2)
            )
            return
        font = self.font()
        font.setPixelSize(max(9, round(token_int("font_size_sm", 12) * metrics_scale())))
        painter.setFont(font)
        metrics = painter.fontMetrics()
        text_width = metrics.horizontalAdvance(self._badge)
        height = max(float(metrics.height()), token_int("space_sm", 8) + 8.0)
        width = max(height, text_width + max(6, token_int("space_sm", 8) // 2 + 2))
        pill = QRectF(box.right() - width - inset, box.top() + inset, width, height)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawRoundedRect(pill, height / 2, height / 2)
        painter.setPen(QPen(QColor(token_color("on_primary"))))
        painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, self._badge)
        painter.setBrush(Qt.BrushStyle.NoBrush)

    # ---- 加载弧的计时 ----

    def _start_spinner(self) -> None:
        if token_int("reduced_motion") > 0:
            return
        if self._spinner is None:
            self._spinner = QTimer(self)
            self._spinner.timeout.connect(self._advance_spinner)
        if not self._spinner.isActive():
            self._spinner.start(40)

    def _stop_spinner(self) -> None:
        if self._spinner is not None and self._spinner.isActive():
            self._spinner.stop()
        self._spin_angle = 0.0

    def _advance_spinner(self) -> None:
        self._spin_angle = (self._spin_angle + 24.0) % 360.0
        self.update()

    def hideEvent(self, event) -> None:  # type: ignore[override]
        """看不见时停表，别在后台空转。"""

        self._stop_spinner()
        super().hideEvent(event)

    # ---- 事件 ----

    def enterEvent(self, event) -> None:  # type: ignore[override]
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # type: ignore[override]
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() in _THEME_EVENTS:
            self.apply_metrics()

    def _set_pressed(self, pressed: bool) -> None:
        if pressed == self._pressed:
            return
        self._pressed = pressed
        self.update()

    def animate_in(self) -> None:
        """入场：淡入并由小到大。减少动效时直接到位。

        用窗口透明度而不是 ``QGraphicsOpacityEffect``：后者会让控件离屏渲染，
        与半透明窗口叠加时在 Windows 上出现黑边。
        """

        if motion.motion_enabled():
            self.setWindowOpacity(0.0)
            motion.animate(self, "windowOpacity", 0.0, 1.0, speed="fast", curve="enter")
        else:
            self.setWindowOpacity(1.0)


def _resolve_size_name(size: str) -> str:
    name = str(size).strip().lower()
    if name not in _BASE_SIDE:
        raise ValueError(f"size 只能是 {', '.join(SIZES)}，收到 {size!r}")
    return name
