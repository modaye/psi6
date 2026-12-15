"""分页。页码从 1 开始。超过 7 页时只留首页、末页和当前页两侧，中间用省略号。"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from psi6.theme.apply import apply_psi6_button_style
from psi6.theme.runtime import token_int
from psi6.ui.buttons import ghost_button, primary_button
from psi6.ui.icon import IconButton

_ELLIPSIS = "…"


def page_window(total: int, current: int) -> list[int | str]:
    """当前页附近要画出的页码。``…`` 表示中间被收起的一段。

    不超过 7 页时全部列出。更多页时始终保留第 1 页和最后一页，
    当前页左右各留一页；和首页或末页之间空出两页以上才放省略号。
    """

    total = max(1, total)
    current = max(1, min(current, total))
    if total <= 7:
        return list(range(1, total + 1))
    pages: list[int | str] = [1]
    start = max(2, current - 1)
    end = min(total - 1, current + 1)
    if start > 2:
        pages.append(_ELLIPSIS)
    pages.extend(range(start, end + 1))
    if end < total - 1:
        pages.append(_ELLIPSIS)
    pages.append(total)
    return pages


class Pagination(QWidget):
    """上一页、页码和下一页。当前页是主按钮，其余是幽灵按钮。

    所有格位在构造时创建并常驻布局：翻页只更新文本、样式和可见性，
    不销毁重建，避免旧按钮瞬间变成无父顶级窗口的闪现。
    """

    page_changed = Signal(int)

    def __init__(self, total: int = 1, *, current: int = 1, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("psi6Pagination")
        self._total = max(1, total)
        self._current = max(1, min(current, self._total))
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(4)
        side = max(28, token_int("control_height_sm", 28))
        # 两位数要放得下。样式表的内边距比 28 宽，按「88」的建议宽度取齐。
        # 高度按主按钮测：主按钮带焦点环预留（border+margin），比幽灵按钮高。
        probe = ghost_button("88")
        probe_primary = primary_button("88")
        chip = max(side, probe.sizeHint().width())
        chip_height = max(side, probe.sizeHint().height(), probe_primary.sizeHint().height())
        probe.deleteLater()
        probe_primary.deleteLater()
        self._chip = (chip, chip_height)
        self._mark_width = side
        self._free_buttons: list[QPushButton] = []
        self._free_marks: list[QLabel] = []
        self._cells: list[QPushButton | QLabel] = []
        self._wanted: list[int | str] = []
        self._prev = IconButton("arrow-left", label="上一页", extent=chip_height)
        self._prev.clicked.connect(lambda: self.set_current(self._current - 1))
        self._layout.addWidget(self._prev)
        for _ in range(7):  # page_window 最多 7 项
            cell = self._page_button()
            self._cells.append(cell)
            self._layout.addWidget(cell)
        self._next = IconButton("arrow-right", label="下一页", extent=chip_height)
        self._next.clicked.connect(lambda: self.set_current(self._current + 1))
        self._layout.addWidget(self._next)
        self._render()

    def total(self) -> int:
        return self._total

    def current(self) -> int:
        return self._current

    def set_total(self, total: int) -> None:
        """改总页数。当前页超出时收到最后一页，并发 ``page_changed``。"""

        total = max(1, total)
        clamped = min(self._current, total)
        changed = clamped != self._current
        if total == self._total and not changed:
            return
        self._total = total
        self._current = clamped
        self._render()
        if changed:
            self.page_changed.emit(self._current)

    def set_current(self, page: int) -> None:
        """切到 ``page``。越界收到 1 或最后一页。页码没变时不发信号。"""

        page = max(1, min(page, self._total))
        if page == self._current:
            return
        self._current = page
        self._render()
        self.page_changed.emit(page)

    def _page_button(self) -> QPushButton:
        """取一个空闲页码按钮；池空时新建并接好点击信号。"""

        if self._free_buttons:
            return self._free_buttons.pop()
        button = QPushButton()
        button.setObjectName("psi6Ghost")
        button.clicked.connect(lambda _checked=False, b=button: self._go(b))
        return button

    def _page_mark(self) -> QLabel:
        """取一个空闲省略号标签；池空时新建。"""

        if self._free_marks:
            return self._free_marks.pop()
        mark = QLabel(_ELLIPSIS)
        mark.setObjectName("psi6Hint")
        mark.setFixedWidth(self._mark_width)
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        return mark

    def _swap(self, index: int, new: QPushButton | QLabel) -> None:
        """把 ``index`` 格换成 ``new``。旧格先隐藏，换出后进对应空闲池复用。"""

        old = self._cells[index]
        old.hide()
        self._layout.removeWidget(old)
        new.setParent(self)
        # prev 按钮占布局位置 0，cells 的布局位置是 index + 1。
        self._layout.insertWidget(index + 1, new)
        if isinstance(old, QLabel):
            self._free_marks.append(old)
        else:
            self._free_buttons.append(old)
        self._cells[index] = new

    def _fill(self, index: int, entry: int | str) -> None:
        cell = self._cells[index]
        if entry == _ELLIPSIS:
            if not isinstance(cell, QLabel):
                cell = self._page_mark()
                self._swap(index, cell)
            cell.show()
            return
        if isinstance(cell, QLabel):
            cell = self._page_button()
            self._swap(index, cell)
        cell.setText(str(entry))
        cell.setFixedSize(*self._chip)
        kind = "psi6Primary" if entry == self._current else "psi6Ghost"
        if cell.objectName() != kind:
            cell.setObjectName(kind)
            apply_psi6_button_style(cell)
            style = cell.style()
            style.unpolish(cell)
            style.polish(cell)
        cell.show()

    def _go(self, button: QPushButton) -> None:
        """点页码。按钮和格位可能互换过，按当前所在格反查页码。"""

        # cells 恒为 7 个格位，wanted 最多 7 项；wanted 更短时 zip 自然截断。
        for cell, entry in zip(self._cells, self._wanted, strict=False):
            if cell is button and isinstance(entry, int):
                self.set_current(entry)
                return

    def _render(self) -> None:
        self._prev.setEnabled(self._current > 1)
        self._next.setEnabled(self._current < self._total)
        wanted = page_window(self._total, self._current)
        self._wanted = wanted
        for index, entry in enumerate(wanted):
            self._fill(index, entry)
        for cell in self._cells[len(wanted) :]:
            cell.hide()
