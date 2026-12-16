"""品牌标志的载入与缩放：按原样显示，不跟 token 换色。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QRectF, QSize, Qt
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QLabel, QWidget

IMAGE_SUFFIXES = {".svg", ".png", ".jpg", ".jpeg", ".bmp", ".webp", ".ico"}


def is_image_source(source: str | QIcon | QPixmap) -> bool:
    """``source`` 是位图、图标对象或图片路径，而不是注册的图标名。"""

    if isinstance(source, (QIcon, QPixmap)):
        return True
    return isinstance(source, str) and Path(source).suffix.lower() in IMAGE_SUFFIXES


def _fit_box(source: QPixmap, extent: int, ratio: float) -> QPixmap:
    box = QSize(round(extent * ratio), round(extent * ratio))
    scaled = source.scaled(
        box, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
    )
    scaled.setDevicePixelRatio(ratio)
    return scaled


def _fit_height(source: QPixmap, height: int, ratio: float) -> QPixmap:
    pixels = round(height * ratio)
    scaled = source.scaledToHeight(pixels, Qt.TransformationMode.SmoothTransformation)
    scaled.setDevicePixelRatio(ratio)
    return scaled


def _svg_box(path: Path) -> QSize:
    renderer = QSvgRenderer(str(path))
    if not renderer.isValid():
        return QSize()
    box = renderer.defaultSize()
    if box.isEmpty():
        box = renderer.viewBoxF().size().toSize()
    return box


def _svg_render(path: Path, pixels: QSize, ratio: float) -> QPixmap:
    renderer = QSvgRenderer(str(path))
    image = QImage(pixels, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter, QRectF(0, 0, pixels.width(), pixels.height()))
    painter.end()
    pix = QPixmap.fromImage(image)
    pix.setDevicePixelRatio(ratio)
    return pix


def _load(source: str | QIcon | QPixmap) -> QPixmap | None:
    """把图片对象或路径读成 1x 的位图；SVG 返回 None，交给矢量渲染。"""

    if isinstance(source, QIcon):
        return source.pixmap(source.actualSize(QSize(1024, 1024)))
    if isinstance(source, QPixmap):
        return source
    path = Path(str(source)).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"品牌图标文件不存在：{path}")
    return None if path.suffix.lower() == ".svg" else QPixmap(str(path))


def _source_path(source: str | QIcon | QPixmap) -> Path:
    """字符串源必须是存在的文件；路径缺失直接报错，和 ``set_brand`` 一致。"""

    path = Path(str(source)).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"品牌图标文件不存在：{path}")
    return path


def _svg_source(source: str | QIcon | QPixmap) -> Path | None:
    if not isinstance(source, str):
        return None
    path = _source_path(source)
    return path if path.suffix.lower() == ".svg" else None


def brand_pixmap(source: str | QIcon | QPixmap, extent: int, ratio: float) -> QPixmap:
    """把品牌图缩进 ``extent`` 逻辑像素的方框，保持比例。

    侧栏 ``AppShell.set_brand`` 的方形槽位用它；宽标志会缩成小高度。
    """

    ratio = max(1.0, float(ratio))
    path = _svg_source(source)
    if path is None:
        pix = _load(source)
        return QPixmap() if pix is None or pix.isNull() else _fit_box(pix, extent, ratio)
    box = _svg_box(path)
    if box.isEmpty():
        box = QSize(extent, extent)
    scale = extent / max(1, max(box.width(), box.height()))
    logical = QSize(max(1, round(box.width() * scale)), max(1, round(box.height() * scale)))
    pixels = QSize(max(1, round(logical.width() * ratio)), max(1, round(logical.height() * ratio)))
    return _svg_render(path, pixels, ratio)


def brand_pixmap_height(source: str | QIcon | QPixmap, height: int, ratio: float) -> QPixmap:
    """把品牌图缩到 ``height`` 逻辑像素高，宽度随比例。

    页面标题的 ``PageHeader(logo=...)`` 用它：宽标志保持可读，不挤进方框。
    """

    ratio = max(1.0, float(ratio))
    height = max(1, height)
    path = _svg_source(source)
    if path is None:
        pix = _load(source)
        return QPixmap() if pix is None or pix.isNull() else _fit_height(pix, height, ratio)
    box = _svg_box(path)
    if box.isEmpty():
        box = QSize(height, height)
    scale = height / max(1, box.height())
    width = max(1, round(box.width() * scale))
    pixels = QSize(max(1, round(width * ratio)), max(1, round(height * ratio)))
    return _svg_render(path, pixels, ratio)


class BrandMark(QLabel):
    """品牌图标签：按高度等比显示，DPI 变化时重画，不跟主题换色。

    宽度随图片比例走，所以横版标志不会被压进方块。深色主题请换白色版标志，
    这里不做反色——品牌图只按文件原样显示。
    """

    _EVENTS = frozenset({QEvent.Type.ScreenChangeInternal, QEvent.Type.DevicePixelRatioChange})

    def __init__(
        self,
        source: str | QIcon | QPixmap,
        *,
        height: int = 18,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("psi6BrandLogo")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._source = source
        self._height = max(8, int(height))
        self._sync()

    def _sync(self) -> None:
        pix = brand_pixmap_height(self._source, self._height, self.devicePixelRatioF())
        if pix.isNull():
            self.clear()
            return
        ratio = max(1.0, pix.devicePixelRatioF())
        self.setPixmap(pix)
        self.setFixedSize(max(1, round(pix.width() / ratio)), max(1, round(pix.height() / ratio)))

    def changeEvent(self, event: QEvent) -> None:
        """换屏幕或缩放比例变了，按新比例重画一遍。"""

        super().changeEvent(event)
        if event.type() in self._EVENTS:
            self._sync()
