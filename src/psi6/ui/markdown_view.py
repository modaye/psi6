"""Markdown 只读视图：Qt 自带解析，代码与行内代码按 token 着色。

Qt 的 Markdown 导入器不读 ``document.setDefaultStyleSheet``，正文色和链接色
来自 palette（``Text`` / ``Link``），随主题自动变；代码块与行内代码由导入器
留下的格式痕迹（``fontFamilies == ["monospace"]``、``fontFixedPitch``）在
渲染后补上等宽字体和 ``color_sunken`` 底色。
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QTextBlockFormat, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QApplication, QFrame, QTextBrowser, QWidget

from psi6.theme.runtime import property_name, token_color, token_int
from psi6.theme.tokens import DEFAULT_TOKENS

_MONO_GENERIC = "monospace"


def open_url(url: QUrl) -> None:
    """外部链接交给系统处理；测试替换这个函数即可拦住网络。"""

    QDesktopServices.openUrl(url)


def _token_text(name: str, fallback: str) -> str:
    app = QApplication.instance()
    value = app.property(property_name(name)) if app is not None else None
    return value if isinstance(value, str) and value else fallback


def _mono_families() -> list[str]:
    raw = _token_text("font_mono", DEFAULT_TOKENS.font_mono)
    families = [part.strip().strip("\"'") for part in raw.split(",")]
    return [family for family in families if family and family != _MONO_GENERIC] or [_MONO_GENERIC]


class MarkdownView(QTextBrowser):
    """只读 Markdown 视图。

    解析范围就是 Qt 的 CommonMark 子集（GitHub 方言）：标题、段落、列表、
    引用、代码、链接和图片；表格、任务列表与脚注不在支持范围内。
    ``set_base_url`` 解决相对图片和相对链接。
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        # 构造函数里设 objectName / frame 会立刻触发 changeEvent，
        # 这几个字段必须先就位。
        self._source = ""
        self._base_url = QUrl()
        self._ready = False
        self.setObjectName("psi6Markdown")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setOpenLinks(False)
        self.anchorClicked.connect(self._on_anchor_clicked)
        self.document().setDocumentMargin(12)
        self.clear()
        self._ready = True

    def set_markdown(self, text: str) -> None:
        """换一份 Markdown；空串等价于清空。"""

        self._source = text
        self._render()

    def markdown(self) -> str:
        """当前 Markdown 源文本。"""

        return self._source

    def set_base_url(self, url: QUrl | str) -> None:
        """相对图片、相对链接的解析基准。"""

        self._base_url = QUrl(url)
        self._render()

    def clear(self) -> None:
        self._source = ""
        self._render()

    def changeEvent(self, event: QEvent) -> None:
        """换主题时用新 token 重新着色（代码底色是渲染时写进格式的）。"""

        super().changeEvent(event)
        if getattr(self, "_ready", False) and event.type() == QEvent.Type.PaletteChange:
            self._render()

    def _render(self) -> None:
        document = self.document()
        bar = self.verticalScrollBar()
        offset = bar.value()
        document.setBaseUrl(self._base_url)
        document.setMarkdown(self._source)
        _style_code(document)
        bar.setValue(offset)

    def _on_anchor_clicked(self, url: QUrl) -> None:
        if url.isRelative() and url.fragment():
            self.scrollToAnchor(url.fragment())
            return
        base = self.document().baseUrl()
        open_url(base.resolved(url) if base.isValid() else url)


def _style_code(document) -> None:
    """给代码块和行内代码换上主题等宽字体与下沉底色。"""

    background = QColor(token_color("color_sunken"))
    mono = _mono_families()
    padding = max(6, token_int("space_sm"))
    cursor = QTextCursor(document)
    for number in range(document.blockCount()):
        block = document.findBlockByNumber(number)
        families = list(block.charFormat().fontFamilies() or ())
        if families == [_MONO_GENERIC]:
            block_format = QTextBlockFormat(block.blockFormat())
            block_format.setBackground(background)
            block_format.setLeftMargin(padding)
            block_format.setRightMargin(padding)
            cursor.setPosition(block.position())
            cursor.setBlockFormat(block_format)
            char_format = QTextCharFormat(block.charFormat())
            char_format.setFontFamilies(mono)
            cursor.setBlockCharFormat(char_format)
        iterator = block.begin()
        while not iterator.atEnd():
            fragment = iterator.fragment()
            if fragment.isValid() and fragment.charFormat().fontFixedPitch():
                span = QTextCursor(document)
                span.setPosition(fragment.position())
                span.setPosition(
                    fragment.position() + fragment.length(), QTextCursor.MoveMode.KeepAnchor
                )
                char_format = QTextCharFormat(fragment.charFormat())
                char_format.setFontFamilies(mono)
                char_format.setBackground(background)
                span.setCharFormat(char_format)
            iterator += 1
