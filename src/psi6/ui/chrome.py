"""页面标题、统计卡片、分隔线。"""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from psi6.theme.paint import mix_color
from psi6.theme.runtime import token_color
from psi6.ui.brand import BrandMark
from psi6.ui.icon import Icon
from psi6.ui.sparkline import Sparkline
from psi6.ui.style import set_style

# 页头里的品牌标志按 18px 逻辑像素高缩放，和项目名那一行同高。
_LOGO_HEIGHT = 18


def _shadow_color() -> QColor:
    """投影色：比当前画布暗一档，而不是写死的深色。

    写死 ``#1B1916`` 在浅色画布上是柔和的一层，在深色画布上却比背景还黑，
    ``Card(elevated=True)`` 会变成一圈硬边。按画布推导就不会有这个落差。
    """

    canvas = token_color("bg") or "#f6f4f1"
    shadow = mix_color(canvas, "#000000", 0.55)
    shadow.setAlpha(40)
    return shadow


class PageHeader(QWidget):
    """内容区顶部：项目名、标题、说明、右侧操作。

    ``eyebrow`` 是项目名，``logo`` 是官方品牌标志（文件路径、``QIcon`` 或
    ``QPixmap``），两者排在同一行，标志在左。品牌图按原样等比显示，不跟
    token 换色；深色主题请传白色版标志。``icon`` 是主题描边图标，适合内部
    文档页；``logo`` 与 ``icon`` 同时给时只用 ``logo``。
    """

    def __init__(
        self,
        title: str,
        *,
        hint: str = "",
        icon: str = "",
        eyebrow: str = "",
        logo: str | QIcon | QPixmap = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("psi6PageHeader")
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        if icon and not logo:
            row.addWidget(Icon(icon, size=20), alignment=Qt.AlignmentFlag.AlignTop)
        text = QVBoxLayout()
        text.setContentsMargins(0, 0, 0, 0)
        text.setSpacing(2)
        self._eyebrow = QLabel(eyebrow)
        self._eyebrow.setObjectName("psi6Eyebrow")
        self._logo: BrandMark | None = None
        if logo:
            brand_line = QHBoxLayout()
            brand_line.setContentsMargins(0, 0, 0, 0)
            brand_line.setSpacing(8)
            self._logo = BrandMark(logo, height=_LOGO_HEIGHT)
            brand_line.addWidget(self._logo, alignment=Qt.AlignmentFlag.AlignVCenter)
            brand_line.addWidget(self._eyebrow, alignment=Qt.AlignmentFlag.AlignVCenter)
            brand_line.addStretch(1)
            text.addLayout(brand_line)
        else:
            text.addWidget(self._eyebrow)
        if not eyebrow:
            self._eyebrow.hide()
        self._title = QLabel(title)
        self._title.setObjectName("psi6PageTitle")
        text.addWidget(self._title)
        self._hint = QLabel(hint)
        self._hint.setObjectName("psi6PageHint")
        text.addWidget(self._hint)
        if not hint:
            self._hint.hide()
        row.addLayout(text, stretch=1)
        self._trailing = QHBoxLayout()
        self._trailing.setContentsMargins(0, 0, 0, 0)
        row.addLayout(self._trailing)

    def add_trailing(self, widget: QWidget) -> None:
        self._trailing.addWidget(widget)


class StatCard(QWidget):
    """Dashboard / 监控上的关键数字。

    ``fill``、``icon_color``、``value_size``、``value_weight`` 只作用于这一张卡片。
    颜色可以是 ``#RRGGBB``，也可以是 ``primary`` 这类 token 名。
    """

    def __init__(
        self,
        label: str,
        value: str,
        *,
        hint: str = "",
        icon: str = "activity",
        sparkline: Sequence[float] = (),
        wide: bool = False,
        unit: str = "",
        hint_tone: str = "",
        fill: str = "",
        icon_color: str = "",
        value_size: int | None = None,
        value_weight: int | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("psi6StatCard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.setMinimumWidth(168)
        if not wide:
            self.setMaximumWidth(280)
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(6)
        top = QHBoxLayout()
        caption = QLabel(label)
        caption.setObjectName("psi6Hint")
        top.addWidget(caption)
        top.addStretch()
        chip = QWidget()
        chip.setObjectName("psi6MetricIcon")
        chip.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        chip.setFixedSize(28, 28)
        chip_layout = QHBoxLayout(chip)
        chip_layout.setContentsMargins(0, 0, 0, 0)
        glyph = Icon(icon, size=14, tone="success")
        if icon_color:
            glyph.set_color(icon_color)
        chip_layout.addWidget(glyph, alignment=Qt.AlignmentFlag.AlignCenter)
        if fill:
            set_style(chip, fill=fill, radius=7)
        top.addWidget(chip)
        root.addLayout(top)
        self._value = QLabel(value)
        self._value.setObjectName("psi6StatValue")
        if value_size is not None or value_weight is not None:
            set_style(self._value, size=value_size, weight=value_weight, color="text")
        value_row = QHBoxLayout()
        value_row.setContentsMargins(0, 0, 0, 0)
        value_row.setSpacing(6)
        value_row.addWidget(self._value, alignment=Qt.AlignmentFlag.AlignBaseline)
        self._unit = QLabel(unit)
        self._unit.setObjectName("psi6Hint")
        value_row.addWidget(self._unit, alignment=Qt.AlignmentFlag.AlignBaseline)
        value_row.addStretch(1)
        if not unit:
            self._unit.hide()
        root.addLayout(value_row)
        self._spark = Sparkline(sparkline)
        root.addWidget(self._spark)
        if not tuple(sparkline):
            self._spark.hide()
        self._hint = QLabel(hint)
        self._hint.setObjectName("psi6Hint")
        if hint_tone:
            self._hint.setProperty("tone", hint_tone)
        root.addWidget(self._hint)
        if not hint:
            self._hint.hide()

    def set_value(self, value: str, *, hint: str | None = None) -> None:
        self._value.setText(value)
        if hint is not None:
            self._hint.setText(hint)
            if hint:
                self._hint.show()
            else:
                self._hint.hide()

    def set_sparkline(self, values: Sequence[float]) -> None:
        self._spark.set_values(values)
        if len(tuple(values)) >= 2:
            self._spark.show()
        else:
            self._spark.hide()


class Card(QWidget):
    """分组卡片。弱边、主题圆角，默认没有投影。

    视觉以样例工作台的卡片为准：表面 ``color_surface``，边用更弱的
    ``color_border_subtle``，圆角仍是 ``radius``，不再单开一档。
    ``elevated=True`` 时加一层很轻的投影，这是页内唯一允许的阴影。
    文件索引、设置和任务页仍然不用卡片铺满。平面分区继续用 ``Panel``。
    """

    def __init__(self, parent: QWidget | None = None, *, elevated: bool = False) -> None:
        super().__init__(parent)
        self.setObjectName("psi6Card")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setProperty("elevated", "true" if elevated else "false")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(16, 16, 16, 16)
        self.body.setSpacing(12)
        self._shadow: QGraphicsDropShadowEffect | None = None
        if elevated:
            self._raise_card()

    def elevated(self) -> bool:
        """是否浮起。"""

        return self.property("elevated") == "true"

    def _raise_card(self) -> None:
        effect = QGraphicsDropShadowEffect(self)
        effect.setBlurRadius(16)
        effect.setOffset(0, 2)
        effect.setColor(_shadow_color())
        self._shadow = effect
        self.setGraphicsEffect(effect)

    def changeEvent(self, event: QEvent) -> None:
        """换主题时重算投影色。

        写死的深色在浅色画布上是柔和的一层，在深色画布上却比背景更黑，
        会变成一圈硬边。所以颜色按「比画布暗一点」推导，而不是固定值。
        """

        super().changeEvent(event)
        if self._shadow is not None and event.type() in {
            QEvent.Type.PaletteChange,
            QEvent.Type.StyleChange,
        }:
            self._shadow.setColor(_shadow_color())


class Panel(QWidget):
    """一块平面表面。设置分组和侧栏说明用它。需要弱边或浮起时用 ``Card``。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("psi6Panel")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(16, 14, 16, 14)
        self.body.setSpacing(8)


class HLine(QFrame):
    """细分隔线。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("psi6Rule")
        self.setFrameShape(QFrame.Shape.HLine)
        self.setFrameShadow(QFrame.Shadow.Plain)
        self.setFixedHeight(1)
