"""日历的周末字色：Qt 默认写死 ``#ff0000``，换成主题的语义色。

``QCalendarWidget`` 的周末颜色来自 ``weekdayTextFormat``，样式表管不到。
``QDateEdit`` 的弹窗日历是 Qt 懒创建的，只能等它首次显示时再套；
换主题时再扫一遍已经存在的日历。应用自己设过周末格式的不覆盖。
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QColor, QTextCharFormat
from PySide6.QtWidgets import QApplication, QCalendarWidget

from psi6.theme.tokens import Tokens

# Qt 给周六、周日的默认字色；和它一致说明应用还没管过这个日历。
_QT_DEFAULT = QColor("#ff0000").name()
_WEEKEND = (Qt.DayOfWeek.Saturday, Qt.DayOfWeek.Sunday)
_APPLIED_PROPERTY = "psi6WeekendColor"
_FILTER_PROPERTY = "psi6CalendarFilter"

_weekend_color = ""


def style_calendar_weekends(calendar: QCalendarWidget, color: str) -> None:
    """把周六、周日的字色换成 ``color``；应用自定义过的保持原样。"""

    target = QColor(color).name()
    brush = calendar.weekdayTextFormat(_WEEKEND[0]).foreground()
    current = "" if brush.style() == Qt.BrushStyle.NoBrush else brush.color().name()
    applied = calendar.property(_APPLIED_PROPERTY) or ""
    if current not in ("", _QT_DEFAULT, applied):
        return
    if current == target and applied == target:
        return
    fmt = QTextCharFormat()
    fmt.setForeground(QColor(target))
    for day in _WEEKEND:
        calendar.setWeekdayTextFormat(day, fmt)
    calendar.setProperty(_APPLIED_PROPERTY, target)


class _CalendarFilter(QObject):
    """弹窗日历经 Show / Polish 时才出现，用应用级过滤器补样式。"""

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        # 热路径：绝大多数事件落在非日历上，先做最便宜的 isinstance，
        # 再去取 event.type()（每次都会新建一个 Python 枚举，别提前付这笔钱）。
        if (
            _weekend_color
            and isinstance(obj, QCalendarWidget)
            and event.type() in (QEvent.Type.Polish, QEvent.Type.Show, QEvent.Type.ShowToParent)
        ):
            style_calendar_weekends(obj, _weekend_color)
        return False


def apply_calendar_theme(app: QApplication, tokens: Tokens) -> None:
    """接上周末字色：刷新已存在的日历，并让之后出现的日历也跟上。"""

    global _weekend_color
    _weekend_color = tokens.color_danger
    filt = app.property(_FILTER_PROPERTY)
    if filt is None:
        filt = _CalendarFilter(app)
        app.installEventFilter(filt)
        app.setProperty(_FILTER_PROPERTY, filt)
    for widget in app.allWidgets():
        if isinstance(widget, QCalendarWidget):
            style_calendar_weekends(widget, _weekend_color)
