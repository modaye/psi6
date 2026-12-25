"""小型统计图：柱状与折线，token 驱动自绘。

与 ``Sparkline`` 的分工：``Sparkline`` 是卡片内的迷你趋势（无轴、固定 28px 高）；
``Chart`` 是正文里的正式图表——类目标签、网格线、悬停读数、多系列与图例。
纯 ``QPainter`` 自绘，不引第三方图表库，也不做轴引擎、缩放或动画。

系列色只收语义名（``primary`` / ``success`` / ``warning`` / ``info`` / ``danger``），
映射到同名 token，控件里不混色；换肤由 ``PaletteChange`` / ``StyleChange``
触发整体重画，颜色只在绘制时取。

典型用法：

    chart = Chart(kind="bar")
    chart.set_categories(["一", "二", "三"])
    chart.set_series([
        ChartSeries("通过", (12, 18, 9), tone="success"),
        ChartSeries("失败", (1, 0, 3), tone="danger"),
    ])
    chart.series_toggled.connect(lambda name, visible: ...)
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QFont, QFontMetrics, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from psi6.theme.paint import as_color, create_painter
from psi6.theme.runtime import token_color, token_int
from psi6.theme.tokens import DEFAULT_TOKENS

_THEME_EVENTS = {QEvent.Type.PaletteChange, QEvent.Type.StyleChange}
_KINDS = ("bar", "line")
_TONES = ("primary", "success", "warning", "info", "danger")
_MAX_SERIES = 5
_LINE_WIDTH = 1.6
_SWATCH = 8
_SWATCH_GAP = 6
_LEGEND_GAP = 12
_BAR_GROUP_SHARE = 0.7  # 柱组占类目带宽的比例，其余是组间间隙
_GRID_LINES = 3
_EMPTY_TEXT = "暂无数据"


@dataclass(frozen=True)
class ChartSeries:
    """一个数据系列。``tone`` 只收语义名，映射到同名 token。"""

    name: str
    values: tuple[float, ...] = ()
    tone: str = "primary"


@dataclass(frozen=True)
class _ChartLayout:
    """一次绘制 / 命中测试共用的几何。绘制与事件不会各算一套。"""

    plot: QRectF
    band: float  # 一个类目占的宽度
    visible: tuple[ChartSeries, ...]
    lo: float
    span: float

    def y_of(self, value: float) -> float:
        return self.plot.top() + self.plot.height() * (self.lo + self.span - value) / self.span

    @property
    def zero_y(self) -> float:
        """数值 0 所在的 y。含负值时 0 不在底边；全隐藏时落在底边。"""

        return self.y_of(0.0)

    def band_left(self, category: int) -> float:
        return self.plot.left() + category * self.band

    def center_x(self, category: int) -> float:
        return self.band_left(category) + self.band / 2


class Chart(QWidget):
    """柱状 / 折线统计图。迷你趋势用 ``Sparkline``，不要拿它画 28px 的小图。"""

    series_toggled = Signal(str, bool)

    def __init__(self, kind: str = "bar", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        if kind not in _KINDS:
            raise ValueError(f"kind 只支持 {'/'.join(_KINDS)}，收到 {kind!r}")
        self.setObjectName("psi6Chart")
        self._kind = kind
        self._categories: list[str] = []
        self._series: list[ChartSeries] = []
        self._hidden: set[str] = set()
        self._hover: tuple[int, int] | None = None  # (类目下标, 系列下标)
        self._legend_rects: list[tuple[str, QRectF]] = []
        self.setMouseTracking(True)
        self.setMinimumHeight(120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAccessibleName("统计图")

    # -- 数据 --------------------------------------------------------------
    def set_categories(self, labels: Sequence[str]) -> None:
        """类目标签，数量必须与每个系列的取值个数一致。"""

        self._categories = [str(label) for label in labels]
        self._validate_lengths()
        self._hover = None
        self.update()

    def set_series(self, series: Sequence[ChartSeries]) -> None:
        """替换全部系列。超过 5 个抛错——更多维度请用 ``DataTable``。"""

        if len(series) > _MAX_SERIES:
            raise ValueError(f"最多 {_MAX_SERIES} 个系列；更多维度的数据请用 DataTable。")
        for item in series:
            if item.tone not in _TONES:
                raise ValueError(f"tone 只支持 {'/'.join(_TONES)}，收到 {item.tone!r}")
        self._series = list(series)
        names = {item.name for item in series}
        self._hidden &= names  # 已被替换掉的系列不再保持隐藏
        self._validate_lengths()
        self._hover = None
        self.update()

    def kind(self) -> str:
        return self._kind

    def _validate_lengths(self) -> None:
        if not self._categories or not self._series:
            return
        want = len(self._categories)
        for item in self._series:
            if len(item.values) != want:
                raise ValueError(
                    f"系列「{item.name}」有 {len(item.values)} 个值，与 {want} 个类目不符。"
                )

    # -- 事件 --------------------------------------------------------------
    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() in _THEME_EVENTS:
            self.update()

    def mouseMoveEvent(self, event) -> None:
        position = event.position()
        for _name, rect in self._legend_rects:
            if rect.contains(position):
                self._set_hover(None)
                return
        layout = self._layout()
        if layout is None or not layout.plot.contains(position):
            self._set_hover(None)
            return
        category = self._category_at(layout, position.x())
        series = self._series_at(layout, category, position)
        if series is None:
            self._set_hover(None)
            return
        self._set_hover((category, series))
        item = layout.visible[series]
        value = item.values[category]
        text = f"{item.name} · {self._categories[category]} = {value:g}"
        QToolTip.showText(event.globalPosition().toPoint(), text, self)

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        self._set_hover(None)
        QToolTip.hideText()

    def mouseReleaseEvent(self, event) -> None:
        for name, rect in self._legend_rects:
            if rect.contains(event.position()):
                visible = name not in self._hidden
                if visible:
                    self._hidden.add(name)
                else:
                    self._hidden.discard(name)
                self._hover = None
                self.series_toggled.emit(name, not visible)
                self.update()
                return
        super().mouseReleaseEvent(event)

    def _set_hover(self, hover: tuple[int, int] | None) -> None:
        if self._hover != hover:
            self._hover = hover
            self.update()

    # -- 绘制 --------------------------------------------------------------
    def paintEvent(self, event) -> None:
        del event
        with create_painter(self, clear_pen=False) as painter:
            if not self._series or not self._categories:
                self._legend_rects = []
                self._paint_empty(painter)
                return
            self._legend_rects = self._paint_legend(painter)
            layout = self._layout()
            if layout is not None:
                self._paint_axes(painter, layout)
                self._paint_series(painter, layout)

    def _paint_empty(self, painter) -> None:
        painter.setPen(as_color(token_color("muted")))
        painter.setFont(self._small_font())
        painter.drawText(QRectF(self.rect()), Qt.AlignmentFlag.AlignCenter, _EMPTY_TEXT)

    def _paint_legend(self, painter) -> list[tuple[str, QRectF]]:
        """顶部图例。单系列不画（一个系列不需要图例）。"""

        if len(self._series) < 2:
            return []
        font = self._small_font()
        painter.setFont(font)
        metrics = QFontMetrics(font)
        height = metrics.height()
        x = 0.0
        y = 0.0
        rects: list[tuple[str, QRectF]] = []
        for item in self._series:
            color = as_color(token_color(item.tone))
            hidden = item.name in self._hidden
            swatch_y = y + (height - _SWATCH) / 2
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color if not hidden else as_color(token_color("disabled")))
            painter.drawRoundedRect(QRectF(x, swatch_y, _SWATCH, _SWATCH), 2, 2)
            text_x = x + _SWATCH + _SWATCH_GAP
            text_color = "disabled" if hidden else "muted"
            painter.setPen(as_color(token_color(text_color)))
            text = painter.fontMetrics().elidedText(
                item.name, Qt.TextElideMode.ElideRight, 160
            )
            painter.drawText(QPointF(text_x, y + height), text)
            width = _SWATCH + _SWATCH_GAP + metrics.horizontalAdvance(text)
            rects.append((item.name, QRectF(x, y, width, height)))
            if hidden:
                # 划线表示已隐藏；与禁用色一起构成「点击可恢复」的暗示。
                painter.drawLine(
                    QPointF(text_x, y + height / 2),
                    QPointF(text_x + metrics.horizontalAdvance(text), y + height / 2),
                )
            x += width + _LEGEND_GAP
        return rects

    def _paint_axes(self, painter, layout: _ChartLayout) -> None:
        plot = layout.plot
        # 网格线：3 条水平线，不画竖向网格。
        grid = as_color(token_color("border_subtle"))
        pen = QPen(grid, 1)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for nth in range(1, _GRID_LINES + 1):
            y = plot.top() + plot.height() * nth / (_GRID_LINES + 1)
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
        # 基线在数值 0 处（含负值时 0 不在底边）。
        painter.setPen(QPen(as_color(token_color("control_border")), 1))
        painter.drawLine(QPointF(plot.left(), layout.zero_y), QPointF(plot.right(), layout.zero_y))
        # 悬停的类目整列提亮。
        if self._hover is not None:
            band = QRectF(
                layout.band_left(self._hover[0]),
                plot.top(),
                layout.band,
                plot.height(),
            )
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(as_color(token_color("hover")))
            painter.drawRect(band)
        # 类目标签。
        painter.setPen(as_color(token_color("muted")))
        painter.setFont(self._small_font())
        metrics = QFontMetrics(self._small_font())
        label_top = plot.bottom() + 4
        for index, label in enumerate(self._categories):
            text = metrics.elidedText(
                label, Qt.TextElideMode.ElideRight, max(int(layout.band) - 4, 8)
            )
            painter.drawText(
                QRectF(layout.band_left(index), label_top, layout.band, metrics.height()),
                Qt.AlignmentFlag.AlignHCenter,
                text,
            )

    def _paint_series(self, painter, layout: _ChartLayout) -> None:
        visible = layout.visible
        if not visible:
            return
        if self._kind == "bar":
            group = layout.band * _BAR_GROUP_SHARE
            bar_width = group / len(visible)
            for category in range(len(self._categories)):
                for nth, item in enumerate(visible):
                    value = item.values[category]
                    x = layout.band_left(category) + (layout.band - group) / 2 + nth * bar_width
                    top = min(layout.y_of(value), layout.zero_y)
                    bottom = max(layout.y_of(value), layout.zero_y)
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(as_color(token_color(item.tone)))
                    painter.drawRect(QRectF(x, top, bar_width, max(bottom - top, 1.0)))
            return
        for item in visible:
            path = QPainterPath()
            for category in range(len(self._categories)):
                point = QPointF(
                    layout.center_x(category), layout.y_of(item.values[category])
                )
                if category == 0:
                    path.moveTo(point)
                else:
                    path.lineTo(point)
            painter.setPen(QPen(as_color(token_color(item.tone)), _LINE_WIDTH))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(path)

    # -- 几何与命中 ----------------------------------------------------------
    def _layout(self) -> _ChartLayout | None:
        """绘制与命中测试共用的几何。空数据返回 None。"""

        visible = tuple(item for item in self._series if item.name not in self._hidden)
        if not self._categories or self.width() <= 0 or self.height() <= 0:
            return None
        margin = token_int("space_md", DEFAULT_TOKENS.space_md)
        top = self._legend_height() if len(self._series) > 1 else 0
        label_height = QFontMetrics(self._small_font()).height() + 4
        plot = QRectF(
            margin,
            top,
            max(self.width() - 2 * margin, 1),
            max(self.height() - top - label_height, 1),
        )
        values = [value for item in visible for value in item.values] or [0]
        hi = max(0.0, max(values))
        lo = min(0.0, min(values))
        span = hi - lo or 1.0
        band = plot.width() / len(self._categories)
        return _ChartLayout(
            plot=plot,
            band=band,
            visible=visible,
            lo=lo,
            span=span,
        )

    def _category_at(self, layout: _ChartLayout, x: float) -> int:
        offset = x - layout.plot.left()
        category = int(offset / layout.band) if layout.band > 0 else 0
        return max(0, min(category, len(self._categories) - 1))

    def _series_at(
        self, layout: _ChartLayout, category: int, position: QPointF
    ) -> int | None:
        """命中的系列：柱状看子带，折线找最近点。"""

        if not layout.visible:
            return None
        if self._kind == "bar":
            group = layout.band * _BAR_GROUP_SHARE
            bar_width = group / len(layout.visible)
            offset = position.x() - (layout.band_left(category) + (layout.band - group) / 2)
            nth = int(offset / bar_width) if bar_width > 0 else 0
            return max(0, min(nth, len(layout.visible) - 1))
        best = 0
        best_distance = -1.0
        for nth, item in enumerate(layout.visible):
            dx = position.x() - layout.center_x(category)
            dy = position.y() - layout.y_of(item.values[category])
            distance = dx * dx + dy * dy
            if best_distance < 0 or distance < best_distance:
                best_distance = distance
                best = nth
        return best

    # -- 小件 --------------------------------------------------------------
    def _small_font(self) -> QFont:
        font = self.font()
        font.setPixelSize(max(9, token_int("font_size_sm", DEFAULT_TOKENS.font_size_sm)))
        return font

    def _legend_height(self) -> float:
        return QFontMetrics(self._small_font()).height() + 8

    def sizeHint(self) -> QSize:
        return QSize(260, 180)
