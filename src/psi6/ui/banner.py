"""页内横幅：任务结果、空目录、可恢复错误。可带 1～2 个动作。"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from psi6.icons.glyphs import TONE_ICONS
from psi6.ui._tone import set_tone
from psi6.ui.buttons import ghost_button
from psi6.ui.icon import Icon, IconButton
from psi6.ui.tone import Tone

BannerAction = tuple[str, Callable[[], None]]


class Banner(QWidget):
    """贴在表单和结果之间的短通知。关闭后隐藏，不进日志。"""

    dismissed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("psi6Banner")
        # Plain QWidget subclass: QSS background/border only paint with this flag set.
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self._row = QHBoxLayout(self)
        self._row.setContentsMargins(10, 6, 10, 6)
        self._row.setSpacing(8)
        self._icon = Icon("info", tone="info")
        self._row.addWidget(self._icon)
        self._label = QLabel()
        self._label.setWordWrap(True)
        self._row.addWidget(self._label, stretch=1)
        self._actions: list[QWidget] = []
        close = IconButton("x", label="关闭横幅")
        close.clicked.connect(self.clear)
        # 动作最多两个：格位构造时建好常驻布局，换通知只改文本和槽。
        self._action_slots: list[QPushButton] = []
        self._action_hooks: list[Callable[[], None] | None] = [None, None]
        for _ in range(2):
            button = ghost_button("")
            button.hide()
            self._row.addWidget(button)
            self._action_slots.append(button)
        self._row.addWidget(close)
        self.hide()

    def set_notice(
        self,
        text: str,
        *,
        tone: Tone | str = "info",
        actions: Sequence[BannerAction] | None = None,
    ) -> None:
        """显示一条人话。``actions`` 最多两个按钮，例如「查看文件」「排除」。

        横幅应已经放进布局。还没有父控件时只记下内容，保持构造时的隐藏，
        避免 ``show()`` 先开出一个独立窗口。
        """

        message = text.strip()
        if not message:
            self.clear()
            return
        self._label.setText(message)
        set_tone(self, tone)
        icon_name = TONE_ICONS.get(str(tone), "info")
        self._icon.set_name(icon_name)
        self._icon.set_tone(tone if tone != "neutral" else "info")
        self._rebuild_actions(actions or ())
        # 构造时已经 hide()。这里只在已经进布局之后再显示，避免无父对象时弹出窗口。
        if self.parentWidget() is not None:
            self.show()

    def clear(self) -> None:
        """隐藏横幅。"""

        self._label.clear()
        self._rebuild_actions(())
        self.hide()
        self.dismissed.emit()

    def _rebuild_actions(self, actions: Sequence[BannerAction]) -> None:
        wanted = [(str(label).strip(), slot) for label, slot in list(actions)[:2]]
        wanted = [(text, slot) for text, slot in wanted if text]
        for index, button in enumerate(self._action_slots):
            old = self._action_hooks[index]
            if old is not None:
                button.clicked.disconnect(old)
                self._action_hooks[index] = None
            if index >= len(wanted):
                button.hide()
                continue
            text, slot = wanted[index]
            button.setText(text)
            button.setAccessibleName(text)
            button.clicked.connect(slot)
            self._action_hooks[index] = slot
            button.show()
        self._actions = list(self._action_slots[: len(wanted)])
