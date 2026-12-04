"""日历周末字色跟随主题，不再用 Qt 写死的纯红 ``#ff0000``。"""

from __future__ import annotations

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QColor, QTextCharFormat
from PySide6.QtWidgets import QApplication, QCalendarWidget, QDateEdit
from pytestqt.qtbot import QtBot

from psi6.theme.apply import apply_theme
from psi6.theme.tokens import Tokens


def _weekend_color(calendar: QCalendarWidget) -> str:
    brush = calendar.weekdayTextFormat(Qt.DayOfWeek.Saturday).foreground()
    return brush.color().name()


def _show_calendar(qtbot: QtBot, calendar: QCalendarWidget) -> None:
    qtbot.addWidget(calendar)
    calendar.setSelectedDate(QDate(2026, 12, 15))
    calendar.show()
    qtbot.wait(0)


def test_calendar_weekends_use_the_theme_danger_color(qapp: QApplication, qtbot: QtBot) -> None:
    expected = QColor(Tokens.light().color_danger).name()
    apply_theme(qapp, Tokens.light())

    calendar = QCalendarWidget()
    _show_calendar(qtbot, calendar)

    assert expected != "#ff0000"
    assert _weekend_color(calendar) == expected
    sunday = calendar.weekdayTextFormat(Qt.DayOfWeek.Sunday).foreground().color().name()
    assert sunday == expected
    # 画面上也不该再有纯红像素。
    image = calendar.grab().toImage()
    reds = sum(
        1
        for y in range(image.height())
        for x in range(image.width())
        if image.pixelColor(x, y).name() == "#ff0000"
    )
    assert reds == 0


def test_date_edit_popup_calendar_is_styled_when_it_appears(
    qapp: QApplication, qtbot: QtBot
) -> None:
    """``QDateEdit`` 的弹窗日历是懒创建的，首次显示时才轮得到过滤器。"""

    expected = QColor(Tokens.light().color_danger).name()
    apply_theme(qapp, Tokens.light())

    editor = QDateEdit()
    qtbot.addWidget(editor)
    editor.setCalendarPopup(True)
    calendar = editor.calendarWidget()
    assert calendar is not None
    assert _weekend_color(calendar) == "#ff0000"  # 还没显示，保持 Qt 默认

    calendar.show()
    qtbot.wait(0)
    assert _weekend_color(calendar) == expected


def test_custom_weekend_format_is_not_overwritten(qapp: QApplication, qtbot: QtBot) -> None:
    apply_theme(qapp, Tokens.light())

    calendar = QCalendarWidget()
    fmt = QTextCharFormat()
    fmt.setForeground(QColor("#0f62fe"))
    calendar.setWeekdayTextFormat(Qt.DayOfWeek.Saturday, fmt)
    calendar.setWeekdayTextFormat(Qt.DayOfWeek.Sunday, fmt)
    _show_calendar(qtbot, calendar)

    assert _weekend_color(calendar) == "#0f62fe"


def test_theme_switch_recolors_an_open_calendar(qapp: QApplication, qtbot: QtBot) -> None:
    apply_theme(qapp, Tokens.light())
    calendar = QCalendarWidget()
    _show_calendar(qtbot, calendar)
    assert _weekend_color(calendar) == QColor(Tokens.light().color_danger).name()

    apply_theme(qapp, Tokens.dark())
    assert _weekend_color(calendar) == QColor(Tokens.dark().color_danger).name()
