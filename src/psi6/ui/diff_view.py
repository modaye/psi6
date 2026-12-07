"""统一 diff 视图：只负责着色展示，不做 git 解析。

每行的标记：``+`` 新增、``-`` 删除、空格或空串上下文、``@`` 块头。
块头文本若是 ``@@ -a,b +c,d @@``，两侧行号据此接上；行号栏左旧右新。

成对的删增行交给 ``difflib`` 找真正改动的字符段，行内再加一层高亮。
正文一次写进 ``QPlainTextEdit``，底色与字色用 ExtraSelections 画，
上千行不会逐行建控件。
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from difflib import SequenceMatcher

from PySide6.QtCore import QEvent, QRect, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QTextCharFormat, QTextCursor, QTextFormat
from PySide6.QtWidgets import QPlainTextEdit, QTextEdit, QWidget

from psi6.theme.colors import mix_hex
from psi6.theme.runtime import token_color

_HUNK = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")
# 超长行的字符级比较是 O(n²)，超过这个长度只整行着色，不找行内差异。
_MAX_INTRALINE = 2000


class _Gutter(QWidget):
    """两列行号的装订线；绘制交给视图，读同一份行号缓存。"""

    def __init__(self, view: DiffView) -> None:
        super().__init__(view)
        self._view = view

    def sizeHint(self) -> QSize:
        return QSize(self._view.gutter_width(), 0)

    def paintEvent(self, event: QPaintEvent) -> None:
        self._view.paint_gutter(self, event)


class DiffView(QPlainTextEdit):
    """统一 diff 的只读视图。``set_lines`` 接受 ``(标记, 文本)`` 序列。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        # 构造期间设 objectName / 只读就会触发 changeEvent，字段先就位。
        self._rows: list[tuple[str, str]] = []
        self._old_numbers: list[int | None] = []
        self._new_numbers: list[int | None] = []
        self._spans: list[list[tuple[int, int]]] = []
        self._ready = False
        self.setObjectName("psi6DiffView")
        self.setReadOnly(True)
        self.setFrameShape(QPlainTextEdit.Shape.NoFrame)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self._gutter = _Gutter(self)
        self._gutter.setObjectName("psi6DiffGutter")
        self.setViewportMargins(self.gutter_width(), 0, 0, 0)
        self.blockCountChanged.connect(lambda _count: self._sync_gutter_width())
        self.updateRequest.connect(self._on_update_request)
        self._sync_gutter_width()
        self._ready = True

    # -- 数据 -------------------------------------------------------------

    def set_lines(self, lines: Sequence[tuple[str, str]]) -> None:
        """换一份补丁行；空序列等价于清空。"""

        self._rows = [(marker, text) for marker, text in lines]
        self._reindex()
        self._pair_spans()
        self.setPlainText("\n".join(text for _, text in self._rows))
        self._sync_gutter_width()
        self._restyle()

    def clear(self) -> None:
        self._rows = []
        self._reindex()
        self._pair_spans()
        self.setPlainText("")
        self._sync_gutter_width()
        self._restyle()

    def rows(self) -> list[tuple[str, str]]:
        """当前补丁行，和 ``set_lines`` 的入参同构。"""

        return list(self._rows)

    def old_numbers(self) -> list[int | None]:
        """每行的旧文件行号；块头、新增行为 ``None``。"""

        return list(self._old_numbers)

    def new_numbers(self) -> list[int | None]:
        """每行的新文件行号；块头、删除行为 ``None``。"""

        return list(self._new_numbers)

    # -- 行号与行内差异 ---------------------------------------------------

    def _reindex(self) -> None:
        old = new = 1
        self._old_numbers = []
        self._new_numbers = []
        for marker, text in self._rows:
            if marker.startswith("@"):
                match = _HUNK.match(text.strip())
                if match:
                    old, new = int(match.group(1)), int(match.group(2))
                self._old_numbers.append(None)
                self._new_numbers.append(None)
                continue
            if marker == "+":
                self._old_numbers.append(None)
                self._new_numbers.append(new)
                new += 1
            elif marker == "-":
                self._old_numbers.append(old)
                self._new_numbers.append(None)
                old += 1
            else:
                self._old_numbers.append(old)
                self._new_numbers.append(new)
                old += 1
                new += 1

    def _pair_spans(self) -> None:
        """成对的删增行之间标出真正改动的字符段；位置按行内偏移记录。"""

        spans: list[list[tuple[int, int]]] = [[] for _ in self._rows]
        index = 0
        while index < len(self._rows):
            if self._rows[index][0] != "-":
                index += 1
                continue
            start = index
            while index < len(self._rows) and self._rows[index][0] == "-":
                index += 1
            removed = list(range(start, index))
            added: list[int] = []
            while index < len(self._rows) and self._rows[index][0] == "+":
                added.append(index)
                index += 1
            for left, right in zip(removed, added, strict=False):
                self._mark_pair(spans, left, right)
        self._spans = spans

    def _mark_pair(self, spans: list[list[tuple[int, int]]], left: int, right: int) -> None:
        before = self._rows[left][1]
        after = self._rows[right][1]
        if len(before) > _MAX_INTRALINE or len(after) > _MAX_INTRALINE:
            return
        matcher = SequenceMatcher(None, before, after, autojunk=False)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                continue
            if i2 > i1:
                spans[left].append((i1, i2 - i1))
            if j2 > j1:
                spans[right].append((j1, j2 - j1))

    # -- 着色 -------------------------------------------------------------

    def _tints(self) -> dict[str, QColor]:
        surface = token_color("color_surface")
        return {
            "add": QColor(mix_hex(token_color("color_success"), surface, 0.90)),
            "del": QColor(mix_hex(token_color("color_danger"), surface, 0.90)),
            "span_add": QColor(mix_hex(token_color("color_success"), surface, 0.68)),
            "span_del": QColor(mix_hex(token_color("color_danger"), surface, 0.68)),
            "head": QColor(token_color("color_sunken")),
            "muted": QColor(token_color("color_muted")),
            "add_ink": QColor(token_color("color_success")),
            "del_ink": QColor(token_color("color_danger")),
        }

    def _restyle(self) -> None:
        if not getattr(self, "_ready", False):
            return
        tints = self._tints()
        selections: list[QTextEdit.ExtraSelection] = []
        for index, (marker, _) in enumerate(self._rows):
            block = self.document().findBlockByNumber(index)
            if not block.isValid():
                continue
            if marker.startswith("@"):
                selections.append(self._line(block, tints["head"], tints["muted"]))
                continue
            if marker == "+":
                selections.append(self._line(block, tints["add"], tints["add_ink"]))
                span_color = tints["span_add"]
            elif marker == "-":
                selections.append(self._line(block, tints["del"], tints["del_ink"]))
                span_color = tints["span_del"]
            else:
                span_color = None
            if span_color is None:
                continue
            for start, length in self._spans[index]:
                cursor = QTextCursor(block)
                cursor.setPosition(block.position() + start)
                cursor.setPosition(
                    block.position() + start + length, QTextCursor.MoveMode.KeepAnchor
                )
                char_format = QTextCharFormat()
                char_format.setBackground(span_color)
                selection = QTextEdit.ExtraSelection()
                selection.cursor = cursor
                selection.format = char_format
                selections.append(selection)
        self.setExtraSelections(selections)

    @staticmethod
    def _line(block, background: QColor, foreground: QColor) -> QTextEdit.ExtraSelection:
        """整行底色：``FullWidthSelection`` 让空白处也铺满。"""

        char_format = QTextCharFormat()
        char_format.setBackground(background)
        char_format.setForeground(foreground)
        char_format.setProperty(QTextFormat.Property.FullWidthSelection, True)
        selection = QTextEdit.ExtraSelection()
        selection.cursor = QTextCursor(block)
        selection.format = char_format
        return selection

    # -- 装订线 -----------------------------------------------------------

    def gutter_width(self) -> int:
        numbers = [n for n in (*self._old_numbers, *self._new_numbers) if n is not None]
        digits = max(2, len(str(max(numbers, default=0))))
        return self.fontMetrics().horizontalAdvance("9") * digits * 2 + 16

    def paint_gutter(self, gutter: QWidget, event: QPaintEvent) -> None:
        tints = self._tints()
        painter = QPainter(gutter)
        painter.fillRect(event.rect(), QColor(token_color("color_surface")))
        painter.setFont(self.font())
        metrics = self.fontMetrics()
        digit_width = metrics.horizontalAdvance("9")
        numbers = [n for n in (*self._old_numbers, *self._new_numbers) if n is not None]
        digits = max(2, len(str(max(numbers, default=0))))
        column = digits * digit_width
        new_x = gutter.width() - 8 - column
        old_x = new_x - 8 - column
        offset = self.contentOffset()
        block = self.firstVisibleBlock()
        top = self.blockBoundingGeometry(block).translated(offset).top()
        while block.isValid():
            height = self.blockBoundingRect(block).height()
            if top > event.rect().bottom():
                break
            index = block.blockNumber()
            if block.isVisible() and top + height >= event.rect().top():
                marker = self._rows[index][0] if index < len(self._rows) else " "
                band = None
                if marker.startswith("@"):
                    band = tints["head"]
                elif marker == "+":
                    band = tints["add"]
                elif marker == "-":
                    band = tints["del"]
                if band is not None:
                    painter.fillRect(0, int(top), gutter.width(), int(height), band)
                if index < len(self._old_numbers) and self._old_numbers[index] is not None:
                    painter.setPen(tints["muted"])
                    painter.drawText(
                        int(old_x),
                        int(top),
                        int(column),
                        int(height),
                        int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                        str(self._old_numbers[index]),
                    )
                if index < len(self._new_numbers) and self._new_numbers[index] is not None:
                    painter.setPen(tints["muted"])
                    painter.drawText(
                        int(new_x),
                        int(top),
                        int(column),
                        int(height),
                        int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                        str(self._new_numbers[index]),
                    )
            top += height
            block = block.next()

    # -- 几何与主题 -------------------------------------------------------

    def _sync_gutter_width(self) -> None:
        if getattr(self, "_gutter", None) is None:
            return
        margin = self.gutter_width()
        if self.viewportMargins().left() != margin:
            self.setViewportMargins(margin, 0, 0, 0)
        self._gutter.setVisible(bool(self._rows))
        self._place_gutter()

    def _place_gutter(self) -> None:
        rect = self.contentsRect()
        self._gutter.setGeometry(QRect(rect.left(), rect.top(), self.gutter_width(), rect.height()))

    def _on_update_request(self, rect: QRect, dy: int) -> None:
        if dy:
            self._gutter.scroll(0, dy)
        else:
            self._gutter.update(0, rect.y(), self._gutter.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self._sync_gutter_width()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        # 构造期 QPlainTextEdit 自己也会触发 resize，装订线还没建。
        if getattr(self, "_gutter", None) is not None:
            self._place_gutter()

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if getattr(self, "_ready", False) and event.type() in {
            QEvent.Type.PaletteChange,
            QEvent.Type.StyleChange,
        }:
            self._restyle()
            self._sync_gutter_width()
            self._gutter.update()
