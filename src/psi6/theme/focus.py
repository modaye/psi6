"""焦点环与键盘焦点门控。"""

from __future__ import annotations

import re

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QFocusEvent
from PySide6.QtWidgets import QApplication, QWidget

from psi6.theme.tokens import Tokens

# 焦点环由 App(focus_ring=...) 决定是否绘制。App 默认关闭。
# 存成 QApplication 的 property，让逐控件重刷按钮的所有路径（restyle /
# PaletteChange 事件过滤器）都读到同一份开关。
_FOCUS_RING_KEY = "psi6FocusRingEnabled"
_FUSION_KEY = "psi6FusionStyle"
# 键盘焦点标记。QSS 把 ``:focus`` 收成 ``:focus[psi6KbdFocus="1"]``，
# 鼠标点击不会带上这个值，环就不会铺开。画廊预览用的是属性 ``psi6State``，不走这里。
_KBD_FOCUS_PROP = "psi6KbdFocus"
_KBD_FOCUS_ON = "1"
_KBD_FOCUS_OFF = "0"
# Tab / Backtab / Shortcut / Other 算键盘。鼠标、窗口激活、弹层不算。
# Other 覆盖程序里的 setFocus()，和浏览器的 focus-visible 一样保留环。
_KEYBOARD_FOCUS_REASONS = frozenset(
    {
        Qt.FocusReason.TabFocusReason,
        Qt.FocusReason.BacktabFocusReason,
        Qt.FocusReason.ShortcutFocusReason,
        Qt.FocusReason.OtherFocusReason,
    }
)
# 只改伪类 ``:focus``。后面已是属性、标识符或 ``:focus-within`` 这类延伸时不动。
_FOCUS_PSEUDO = re.compile(r":focus(?![\w\[-])")

_FOCUS_SELECTORS: dict[str, str] = {
    "inputs": (
        "QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus,\n"
        "QPlainTextEdit:focus, QTextEdit:focus, QDateEdit:focus, QTimeEdit:focus,\n"
        'QDateTimeEdit:focus, QLineEdit[psi6State="focus"]'
    ),
    "buttons": 'QPushButton:focus, QPushButton[psi6State="focus"]',
    "dropzone": "QWidget#psi6DropZone:focus",
    "tabs": "QTabBar::tab:focus",
    "icon_button": "QToolButton#psi6IconButton:focus",
}


def _focus_rules(
    t: Tokens,
    *,
    focus_ring: bool,
    ring: int,
    focus_pad: int,
    focus_min_h: int,
) -> dict[str, str]:
    """生成全局 QSS 里的焦点规则片段。

    开启时用 ``border`` 画品牌色焦点环，并按差值收紧 padding / min-height，
    保证聚焦时外框尺寸不变、内容不位移。关闭时只留 ``outline: none`` 抑制 Qt
    原生焦点框：不画环，也不改边框 / 间距 / 高度，聚焦不产生任何视觉变化。
    选择器原样保留（含 ``psi6State`` 状态预览），所以开关只影响声明内容。
    """

    if focus_ring:
        declarations: dict[str, str] = {
            "inputs": (
                f"border: {ring}px solid {t.color_focus};\n"
                f"padding: 0 {focus_pad}px;\n"
                f"min-height: {focus_min_h}px;\n"
                "outline: none;"
            ),
            "buttons": (
                f"border: {ring}px solid {t.color_focus};\n"
                f"padding: 0 {focus_pad}px;\n"
                f"min-height: {focus_min_h}px;\n"
                "outline: none;"
            ),
            "dropzone": f"border: 2px solid {t.color_focus};",
            "tabs": (
                f"border: {ring}px solid {t.color_focus};\n"
                f"padding: {t.space_sm}px {focus_pad}px;\n"
                f"min-height: {focus_min_h}px;\n"
                "outline: none;"
            ),
            "icon_button": f"border: {ring}px solid {t.color_focus};\noutline: none;",
        }
    else:
        declarations = {key: "outline: none;" for key in _FOCUS_SELECTORS}
    rules: dict[str, str] = {}
    for key, selector in _FOCUS_SELECTORS.items():
        body = "\n".join(f"    {line}" for line in declarations[key].splitlines())
        rules[key] = f"{selector} {{\n{body}\n}}"
    return rules


def _gate_focus_keyboard(sheet: str) -> str:
    """把样式表里的 ``:focus`` 收成键盘焦点。

    ``psi6State="focus"`` 是属性选择器，文本里没有 ``:focus`` 伪类，预览环保持原样。
    已经门控过的选择器不再套第二层。
    """

    return _FOCUS_PSEUDO.sub(f':focus[{_KBD_FOCUS_PROP}="{_KBD_FOCUS_ON}"]', sheet)


def keyboard_focus_ring(widget: QWidget) -> bool:
    """自绘控件是否该画焦点环。

    应用打开了焦点环，控件正拥有焦点，并且这次焦点来自键盘
    （``psi6KbdFocus`` 为 ``"1"``）。鼠标点上的焦点不画。
    """

    app = QApplication.instance()
    if app is None or app.property(_FOCUS_RING_KEY) is not True:
        return False
    return bool(widget.hasFocus() and widget.property(_KBD_FOCUS_PROP) == _KBD_FOCUS_ON)


class _KeyboardFocusFilter(QObject):
    """按 ``QFocusEvent.reason()`` 给控件打 ``psi6KbdFocus``。

    键盘来源（Tab、Backtab、Shortcut、Other）写 ``"1"``，鼠标、窗口激活和弹层写
    ``"0"``。失焦清零。样式表只在 ``"1"`` 上画环，所以鼠标点选不再出环。
    过滤器挂在 ``QApplication`` 上，能看见所有控件的焦点事件。
    """

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        try:
            if not isinstance(watched, QWidget):
                return False
            kind = event.type()
            if kind == QEvent.Type.FocusIn and isinstance(event, QFocusEvent):
                _mark_keyboard_focus(watched, event.reason() in _KEYBOARD_FOCUS_REASONS)
            elif kind == QEvent.Type.FocusOut:
                _mark_keyboard_focus(watched, False)
        except RuntimeError:
            # 控件已销毁时不要打断 Qt 的事件派发。
            return False
        return False


def _mark_keyboard_focus(widget: QWidget, keyboard: bool) -> None:
    """写入标记并重新打磨，让 QSS 立刻改用新的属性选择器。"""

    value = _KBD_FOCUS_ON if keyboard else _KBD_FOCUS_OFF
    if widget.property(_KBD_FOCUS_PROP) == value:
        return
    widget.setProperty(_KBD_FOCUS_PROP, value)
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


_kbd_filter: _KeyboardFocusFilter | None = None


def _sync_keyboard_focus_filter(app: QApplication, *, enabled: bool) -> None:
    """``focus_ring`` 打开时安装过滤器，关掉时卸下。重复调用不叠两层。"""

    global _kbd_filter
    if enabled:
        if _kbd_filter is None:
            _kbd_filter = _KeyboardFocusFilter(app)
        app.removeEventFilter(_kbd_filter)
        app.installEventFilter(_kbd_filter)
        return
    if _kbd_filter is not None:
        app.removeEventFilter(_kbd_filter)
