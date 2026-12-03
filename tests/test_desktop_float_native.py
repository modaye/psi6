"""原生行为：点击桌面图标时前台窗口必须不变。

这一组只在 Windows 上有意义，其它平台整文件 skip。它验的是 **Qt 已经替我们做好**
的那件事：``WindowDoesNotAcceptFocus`` 对应 ``WS_EX_NOACTIVATE`` 并处理
``WM_MOUSEACTIVATE``。

如果这条测试失败，说明 Qt 的窗口标志没有落到原生层——那才是需要自己写
``nativeEvent`` 的时候。平时不要手写。
"""

from __future__ import annotations

import ctypes
import os
import sys
from ctypes import wintypes

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QWidget
from pytestqt.qtbot import QtBot

from psi6.ui.floating.desktop_icon import DesktopFloatIcon

pytestmark = pytest.mark.skipif(
    sys.platform != "win32",
    reason="仅在 Windows 上验证原生窗口行为",
)


def _require_real_windows() -> None:
    """真实输入测试的准入检查。

    两个条件都满足才跑：

    1. 真实 Windows 平台（offscreen 没有原生窗口，扩展样式恒为 0）。
    2. 显式设置 ``PSI6_REAL_INPUT=1``。

    第二条是为了让默认套件不移动用户鼠标：这些用例会真的调用
    ``SetCursorPos`` 与 ``mouse_event``。和别的窗口一起跑时，点击可能落到
    别人身上，结果不稳定。要在本机验收时这样跑：

        $env:QT_QPA_PLATFORM='windows'; $env:PSI6_REAL_INPUT='1'
        pytest tests/test_desktop_float_native.py
    """

    if QGuiApplication.platformName() == "offscreen":
        pytest.skip("offscreen 平台没有原生窗口，原生样式位无从验证")
    if os.environ.get("PSI6_REAL_INPUT") != "1":
        pytest.skip("真实鼠标输入测试需显式开启：PSI6_REAL_INPUT=1")


GWL_EXSTYLE = -20
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080

_MOUSE_LEFTDOWN = 0x0002
_MOUSE_LEFTUP = 0x0004


class _CursorPos(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def _user32():
    return ctypes.windll.user32


def _ex_style(widget: QWidget) -> int:
    handle = ctypes.c_void_p(int(widget.winId()))
    return int(_user32().GetWindowLongPtrW(handle, GWL_EXSTYLE))


def _foreground() -> int:
    return int(_user32().GetForegroundWindow())


def _cursor() -> _CursorPos:
    point = _CursorPos()
    _user32().GetCursorPos(ctypes.byref(point))
    return point


def _click_global(x: int, y: int) -> None:
    user32 = _user32()
    user32.SetCursorPos(int(x), int(y))
    user32.mouse_event(_MOUSE_LEFTDOWN, 0, 0, 0, 0)
    user32.mouse_event(_MOUSE_LEFTUP, 0, 0, 0, 0)


def test_ex_style_has_noactivate(qtbot: QtBot) -> None:
    """``WindowDoesNotAcceptFocus`` 必须真的落成 ``WS_EX_NOACTIVATE``。

    这一条是「我们不需要手写 ctypes」的证据：Qt 已经设上了。
    """

    _require_real_windows()
    icon = DesktopFloatIcon(icon="camera")
    qtbot.addWidget(icon)
    icon.show()
    qtbot.waitExposed(icon)
    bits = _ex_style(icon)
    assert bits & WS_EX_NOACTIVATE, f"没有 NOACTIVATE：0x{bits:08X}"
    assert bits & WS_EX_TOPMOST, f"没有 TOPMOST：0x{bits:08X}"
    assert bits & WS_EX_TOOLWINDOW, f"没有 TOOLWINDOW：0x{bits:08X}"


def _hit_at(x: int, y: int) -> int:
    point = wintypes.POINT(int(x), int(y))
    user32 = _user32()
    user32.WindowFromPoint.restype = ctypes.c_void_p
    user32.WindowFromPoint.argtypes = [wintypes.POINT]
    return int(user32.WindowFromPoint(point) or 0)


def test_click_does_not_steal_foreground(qtbot: QtBot) -> None:
    """核心验收：点图标时前台窗口不变，同时图标确实收到了点击。

    真实鼠标事件会移动光标，测完还原，避免打乱正在使用电脑的人。
    """

    _require_real_windows()
    icon = DesktopFloatIcon(icon="camera")
    qtbot.addWidget(icon)
    # 放在屏幕左三分之一处：默认右下角已被同一次运行里前面的用例占住。
    screen_rect = icon.bounds()
    icon.move(
        screen_rect.left() + screen_rect.width() // 3,
        screen_rect.top() + screen_rect.height() // 3,
    )
    icon.show()
    icon.raise_()
    # ``waitExposed`` 会等一个 expose 事件；这里只需要窗口已经在系统里注册好。
    qtbot.wait(120)
    icon.raise_()
    qtbot.wait(60)
    # 不能替换实例上的 ``mousePressEvent``：Qt 的虚函数派发只查类型方法表。
    clicks: list[str] = []
    icon.clicked.connect(lambda: clicks.append("click"))

    center = icon.mapToGlobal(QPoint(icon.width() // 2, icon.height() // 2))
    if _hit_at(center.x(), center.y()) != int(icon.winId()):
        pytest.skip("图标被其它置顶窗口盖住，这个位置的点击不属于它")

    saved = _cursor()
    try:
        before = _foreground()
        _click_global(center.x(), center.y())
        qtbot.wait(250)
        after = _foreground()
    finally:
        _user32().SetCursorPos(saved.x, saved.y)

    assert after == before, "点击抢走了前台，用户正在输入的程序会被打断"
    assert clicks, "点击没有送达窗口，说明窗口不可命中"


def test_float_ball_also_keeps_foreground(qtbot: QtBot) -> None:
    """``FloatBall`` 的同类缺陷，2026-11-25 补上了同一个标志。"""

    _require_real_windows()
    from psi6.ui.desktop_window import DesktopWindow
    from psi6.ui.float_ball import FloatBall

    window = DesktopWindow(title="悬浮球")
    qtbot.addWidget(window)
    window.show()
    ball = FloatBall(window, tooltip="psi6", icon="grid")
    qtbot.addWidget(ball)
    ball.show()
    qtbot.waitExposed(ball)
    bits = _ex_style(ball)
    assert bits & WS_EX_NOACTIVATE, f"FloatBall 没有 NOACTIVATE：0x{bits:08X}"


def test_click_through_window_is_not_hit_testable(qtbot: QtBot) -> None:
    """穿透窗口完全不可命中：这是它连 Tooltip 也没有的原因。"""

    _require_real_windows()
    icon = DesktopFloatIcon(icon="camera", click_through=True, draggable=False)
    qtbot.addWidget(icon)
    icon.place_default()
    icon.show()
    qtbot.waitExposed(icon)
    center = icon.mapToGlobal(QPoint(icon.width() // 2, icon.height() // 2))
    assert _hit_at(center.x(), center.y()) != int(icon.winId())
