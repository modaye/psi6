"""每窗口一个浮动层管理器：算边界、排层级、跟着宿主变。

为什么不是一个「盖住宿主的透明容器」：透明容器在 Qt 里要么吃掉空白处的鼠标事件，
要么开 ``WA_TransparentForMouseEvents`` 后连它的子控件一起失效。所以每个浮动件
直接以宿主为父，由这里统一裁决边界与 ``raise_()`` —— 也就是 ``BusyOverlay`` 已经在
用的模式，只是它只有一个，这里要管多个。

它只管几何与层级，**不管业务命令**。命令由 ``ActionStore`` 负责，见
``psi6.ui.actions``。
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QRect
from PySide6.QtWidgets import QWidget

from psi6.theme.runtime import token_int

__all__ = ["OverlayManager"]

_PROPERTY = "psi6OverlayManager"


def _status_height(host: QWidget) -> int:
    """状态栏占的高度。宿主销毁期间不再去碰它。"""

    status_bar = getattr(host, "statusBar", None)
    if not callable(status_bar):
        return 0
    try:
        bar = status_bar()
    except RuntimeError:
        return 0
    if bar is None:
        return 0
    try:
        return bar.height() if bar.isVisible() else 0
    except RuntimeError:
        return 0


class OverlayManager(QObject):
    """挂在**宿主窗口**上的浮动层协调者。用 ``for_host`` 取，不要自己 new。

    它给两个问题提供唯一答案：

    - 边界在哪：``bounds()`` 已经扣掉吸附间距和状态栏。控件不要各自读 ``parent().rect()``，
      否则每个组件的边距会差一两个像素。
    - 谁在上面：``restack()`` 只抬浮动件，**不碰** ``BusyOverlay`` 和 ``ToastHost``，
      否则会把忙碌层和通知压到下面。
    """

    # 类级默认值：``QObject.__init__`` 期间 Qt 就可能回调 ``eventFilter``，
    # 那时实例属性还没赋值。
    _host: QWidget | None = None

    def __init__(self, host: QWidget) -> None:
        super().__init__(host)
        self._host = host
        self._members: list[QWidget] = []
        host.installEventFilter(self)

    @classmethod
    def for_host(cls, host: QWidget) -> OverlayManager:
        """取宿主的管理器，没有就建一个。存在宿主属性上，随宿主一起销毁。"""

        existing = host.property(_PROPERTY)
        if isinstance(existing, OverlayManager):
            return existing
        manager = cls(host)
        host.setProperty(_PROPERTY, manager)
        return manager

    @classmethod
    def peek(cls, host: QWidget) -> OverlayManager | None:
        """只读查询，不创建。``ToastHost`` 用它避免反向依赖悬浮组件。"""

        existing = host.property(_PROPERTY)
        return existing if isinstance(existing, OverlayManager) else None

    # ---- 成员 ----

    def register(self, widget: QWidget) -> None:
        """登记一个浮动件。重复登记不报错，也不重复抬高。"""

        if widget in self._members:
            return
        self._members.append(widget)
        widget.destroyed.connect(lambda *_args, item=widget: self._forget(item))
        self.restack()

    def unregister(self, widget: QWidget) -> None:
        self._forget(widget)

    def members(self) -> list[QWidget]:
        """按登记顺序返回，仍然存活的那些。"""

        return [item for item in self._members if _alive(item)]

    # ---- 几何 ----

    def margin(self) -> int:
        """吸附间距。与 ``space_md`` 同步，换密度时跟着变。"""

        return max(0, token_int("space_md", 12))

    def bounds(self) -> QRect:
        """可放置区域：宿主客户区扣掉吸附间距与状态栏。

        宿主比「两倍间距」还小时退化成零尺寸矩形，调用方按「装不下」处理（居中）。
        """

        host = self._host
        if host is None:
            return QRect()
        try:
            width = host.width()
            height = host.height()
        except RuntimeError:
            return QRect()
        gap = self.margin()
        usable_h = max(0, height - _status_height(host) - 2 * gap)
        usable_w = max(0, width - 2 * gap)
        return QRect(gap, gap, usable_w, usable_h)

    def reserved_bottom(self) -> int:
        """底部被浮动件占掉的高度（相对宿主底边）。

        ``ToastHost`` 据此把通知抬到悬浮按钮上方。没有浮动件时为 0。
        """

        host = self._host
        if host is None:
            return 0
        try:
            host_bottom = host.height()
        except RuntimeError:
            return 0
        reserved = 0
        for widget in self.members():
            if not widget.isVisible():
                continue
            try:
                gap = host_bottom - widget.geometry().top()
            except RuntimeError:
                continue
            if gap > 0:
                reserved = max(reserved, gap)
        if reserved <= 0:
            return 0
        return reserved + self.margin()

    # ---- 层级 ----

    def restack(self) -> None:
        """按登记顺序抬高浮动件。不动忙碌层与通知层。"""

        for widget in self.members():
            widget.raise_()

    # ---- 事件 ----

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # type: ignore[override]
        host = self._host
        if host is None or watched is not host:
            return False
        if event.type() in {
            QEvent.Type.Resize,
            QEvent.Type.Show,
            QEvent.Type.WindowStateChange,
            QEvent.Type.ScreenChangeInternal,
            QEvent.Type.DevicePixelRatioChange,
        }:
            self._notify_layout()
        return False

    def _notify_layout(self) -> None:
        """通知每个浮动件按新边界重算。控件自己决定要不要动。"""

        for widget in self.members():
            handler = getattr(widget, "_overlay_relayout", None)
            if callable(handler):
                handler()

    def _forget(self, widget: QWidget) -> None:
        if widget in self._members:
            self._members.remove(widget)


def _alive(widget: QWidget) -> bool:
    """``RuntimeError`` 是 Qt 对象已经析构的信号，不是程序错误。"""

    try:
        widget.objectName()
    except RuntimeError:
        return False
    return True
