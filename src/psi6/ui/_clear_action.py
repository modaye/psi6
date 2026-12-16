"""输入框末尾的清除按钮：用主题图标，不画系统自带的那一枚。"""

from __future__ import annotations

from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QLineEdit

from psi6.icons.render import pixmap_for
from psi6.theme.runtime import token_int
from psi6.ui.icon import token_color


class ClearAction(QAction):
    """``QLineEdit`` 右侧的清除按钮。

    ``setClearButtonEnabled`` 会画平台自带的图标（Windows 上是实心圆叉），
    和主题线性图标不是一套。这里换成主题里的 ``x``，并跟着调色板重新着色。
    文本为空时隐藏，触发后只清文本，由调用方决定是否再发业务信号。
    """

    def __init__(self, edit: QLineEdit) -> None:
        super().__init__(edit)
        self._edit = edit
        self.setText("清除")
        self.setToolTip("清除")
        self.setIconVisibleInMenu(False)
        edit.addAction(self, QLineEdit.ActionPosition.TrailingPosition)
        edit.textChanged.connect(self._sync_visible)
        self.triggered.connect(edit.clear)
        self.sync()
        self._sync_visible(edit.text())

    def sync(self) -> None:
        """按当前主题重画图标。主题切换后由控件调用。"""

        size = max(12, token_int("icon_size", 16))
        color = token_color(self._edit, tone="neutral")
        self.setIcon(QIcon(pixmap_for("x", color=color, size=size)))

    def _sync_visible(self, text: str) -> None:
        self.setVisible(bool(text))
