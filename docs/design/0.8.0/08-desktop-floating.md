# 08 桌面级悬浮图标：实测与做法

这一份回答一个问题：**pinpix / 贴图 / 截图 / 录屏 这类工具桌面上的那个悬浮图标，怎么做？**

结论先说：**是顶层窗口，用纯 Qt 实现，不碰 Win32。**

前一份草案（2026-11-25 上午）写的是「必须手写 `WS_EX_NOACTIVATE` + `WM_MOUSEACTIVATE`，要 ctypes」。当天下午重测后推翻了：Qt 6.11 的 `Qt.WindowType.WindowDoesNotAcceptFocus` 一条标志就够了，它内部设的正是那两条 Win32 的东西。本节保留推翻过程，因为「为什么不该自己写 ctypes」本身是结论。

## 1 它是什么

| 层 | 事实 |
| --- | --- |
| Python | `QWidget` 子类，自己 `paintEvent` 画圆、图标、角标 |
| Qt | 顶层窗口（`setParent(None)`），`FramelessWindowHint \| Tool \| StaysOnTopHint \| WindowDoesNotAcceptFocus` |
| 进程 | 常驻，主窗口关掉后仍在（`setQuitOnLastWindowClosed(False)`） |

`QWidget` 一旦没有 parent 并 `show()`，Qt 就为它建 `HWND`，它就是一个真正的顶层窗口，不是「假装浮在外面的子控件」。所以「是不是 QWidget」和「是不是顶层窗口」不矛盾。

## 2 实测：一条 Qt 标志替代全部 Win32 手写

四组对照，同一份自绘圆窗，同一段真实鼠标点击（`SetCursorPos` + `mouse_event`），比对 `GetForegroundWindow()` 在点前点后的变化。

### 2.1 焦点行为

| 构造 | 收到点击 | 抢走前台 |
| --- | --- | --- |
| A. `Frameless \| Tool \| StaysOnTop` | 是 | **是** |
| B. A + `WindowDoesNotAcceptFocus` | 是 | **否** |
| C. B + `WA_ShowWithoutActivating` | 是 | **否** |

**B 就够了。** `WA_ShowWithoutActivating` 只影响「首次显示时是否激活」，对「点击时是否激活」没有作用 —— 加不加都是否。保留它没有坏处（防止 `show()` 瞬间抢一下焦点），但不是必需的。

对照前一份草案：手写 `WS_EX_NOACTIVATE` **单独无效**（当时实测仍抢前台），必须再拦 `WM_MOUSEACTIVATE`。而 Qt 的这一个标志两条都替你做了。

### 2.2 它实际设了什么

只读 `GetWindowLongPtrW(hwnd, GWL_EXSTYLE)`，用于理解，代码里不需要这段：

```
Frameless | Tool | StaysOnTop | WindowDoesNotAcceptFocus
  → 0x08080088  [TOPMOST, TOOLWINDOW, LAYERED, NOACTIVATE]
```

`NOACTIVATE` 是 Qt 自己点上的。`LAYERED` 来自 `WA_TranslucentBackground`（逐像素 alpha 的必然结果）。四个位一个不缺，一行 ctypes 都不需要。

### 2.3 拖动仍然精确

这是方案能否成立的分水岭 —— 「不激活」会不会导致收不到鼠标移动？

真实拖动（一次按下、四次纯移动、一次松开）：

```
presses=1 moves=4 releases=1
期望位移=(70, 60) 实际位移=(70, 60) 一致=True
foreground unchanged: True
```

**逐像素精确。** `grabMouse()` 在非激活窗口上照常工作。

> 踩过的坑：第一版探针在每个移动点都重复发了 `LEFTDOWN`，位移只有 `40,35` 而不是 `70,60`。重复按下会重置拖动起点。测拖动只能发一次按下。

### 2.4 焦点确实进不去

```
widget hasFocus: False
key events received: 0
```

这正是要的：用户正在别的程序里打字，点图标不该抢走输入位置。

### 2.5 右键菜单正常

`QMenu` 在不可激活的父窗口上照常弹出、列出动作、关闭。菜单**自己会激活**（`foreground changed: True`）—— 这是正确的，菜单需要键盘导航。所以「悬浮窗不抢焦点」和「它的菜单可以接键盘」不冲突。

### 2.6 悬停与 Tooltip 正常

```
enterEvent fired: True
underMouse: True
toolTip text set: True
```

`WA_Hover` 与 `setToolTip` 在不可激活窗口上照常工作，自定义悬停效果可以做。

### 2.7 主窗口关掉后它还在

```
主窗口 isVisible: False
悬浮窗 关闭主窗口后仍在: True
```

配合 `setQuitOnLastWindowClosed(False)`，进程继续存活。这就是 `App.run(..., float_ball=True)` 已经在做的事。

## 3 完整配方（纯 Qt）

```python
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QApplication, QWidget


class DesktopFloatIcon(QWidget):
    """桌面常驻悬浮图标：置顶、不进任务栏、点击不抢焦点、可拖动。"""

    def __init__(self, *, size: int = 48) -> None:
        super().__init__(None)                      # 无 parent → 顶层窗口
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint       # 无边框无标题栏
            | Qt.WindowType.Tool                    # 不进任务栏、不进 Alt+Tab
            | Qt.WindowType.WindowStaysOnTopHint    # 置顶
            | Qt.WindowType.WindowDoesNotAcceptFocus  # 点击不抢前台（关键）
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)   # 悬停效果需要
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedSize(size, size)
        self._press_global = None
        self._origin = None
        self._dragged = False
        self._hover = False

    # ---- 绘制 ----
    def paintEvent(self, event) -> None:
        del event
        side = self.width()
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#955836" if not self._hover else "#a86440"))
            painter.drawEllipse(self.rect().adjusted(2, 2, -2, -2))

    def enterEvent(self, event) -> None:
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = False
        self.update()
        super().leaveEvent(event)

    # ---- 拖动：阈值判定，避免点击被误判 ----
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_global = event.globalPosition().toPoint()
            self._origin = self.pos()
            self._dragged = False
            self.grabMouse()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._press_global is not None and self._origin is not None:
            app = QApplication.instance()
            threshold = app.startDragDistance() if isinstance(app, QApplication) else 10
            delta = event.globalPosition().toPoint() - self._press_global
            if delta.manhattanLength() >= threshold:
                self._dragged = True
            if self._dragged:
                self.move(self._origin + delta)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if QWidget.mouseGrabber() is self:
            self.releaseMouse()
        dragged = self._dragged
        self._press_global = None
        self._origin = None
        self._dragged = False
        if not dragged and event.button() == Qt.MouseButton.LeftButton:
            self.clicked()          # 没拖动才算点击
        super().mouseReleaseEvent(event)

    def clicked(self) -> None:
        """子类覆盖，或接信号。"""
```

要点按重要性排序：

1. **`WindowDoesNotAcceptFocus` 不能漏。** 漏了就是「点一下图标，用户在别的程序里的光标丢了」。
2. 拖动阈值用 `QApplication.startDragDistance()`，不要自己写死像素值。`psi6.ui.float_ball` 已经这么做。
3. `grabMouse()` 在按下时调用，松开时释放。不抓鼠标的话，拖出控件范围就丢事件。
4. 未超过阈值才算点击，这一条决定它是「好用」还是「老是点不动」。

## 4 什么时候还是需要 Win32

只有**一件事** Qt 没给：

| 需求 | API | 是否必需 |
| --- | --- | --- |
| 不被自己的截图拍到 | `SetWindowDisplayAffinity(hwnd, 0x11)` | 截图/录屏工具的强需求，其他工具不需要 |

实测可用，但要 `ctypes.windll`。按「减少 Win32 依赖」的要求：

- **基础组件零 ctypes。** `WindowDoesNotAcceptFocus` 覆盖全部焦点需求；点击穿透用 Qt 的 `WindowTransparentForInput`。
- **截图排除做成可选开关**，放在独立小模块里，非 Windows 直接返回 `False`，调用方忽略返回值。这样核心代码一行 Win32 都没有。

`src/psi6/ui/window_shape.py` 已经是这个写法（`apply_native_round` 在非 Windows 返回 `False`），照它的结构来。

## 4.1 点击穿透的取舍（实测）

`Qt.WindowType.WindowTransparentForInput` 对应 `WS_EX_TRANSPARENT`。它让窗口**完全不可命中**：

```
transparent  0x080800A8 [TRANSPARENT, LAYERED, NOACTIVATE]
hover on transparent: enters=0  underMouse=False
after click on transparent: presses=0
```

所以：

- 点击会穿透到下面的窗口 —— 正是要的。
- **`enterEvent` 不触发，Tooltip 不显示，自定义悬停高亮也不会出现。** 窗口对它自己来说「不存在」。

结论：**点击穿透与悬停提示不能共存。** 文档必须写清，别让 `click_through=True` 的人以为还能 hover。要「看得见但不接点击」的图标，实际做法是**保留可命中**（不加这个标志），在 `mousePressEvent` 里直接 `event.ignore()` 或转发给下面的窗口 —— 但那需要跨窗口转发，代价比"不能 hover"大得多。0.8.0 选择前者。

这条也说明 `click_through` 是个**边缘选项**，不是主路径。主路径永远是「可点、可拖、不抢焦点」。

## 5 与 `FloatBall` 的关系

`FloatBall` 的结构已经对了大半：`show()` 里的 `setWindowFlags` 就是本节的第 2–3 行，拖动、夹取、右键菜单、宿主销毁处理都有。**缺的只有 `WindowDoesNotAcceptFocus` 一个标志。**

| 项 | `FloatBall` 现状 | 需要 |
| --- | --- | --- |
| `Tool \| Frameless \| StaysOnTop` | 有 | — |
| `WA_TranslucentBackground` | 有 | — |
| `WA_ShowWithoutActivating` | 有 | — |
| **`WindowDoesNotAcceptFocus`** | **无** | **补上，一行** |
| 拖动阈值 / grabMouse / 夹取 | 有 | — |
| 位置持久化 | 无（只在屏幕内夹取） | 0.8.0 补 |
| 角标 / Loading | 只有一个状态点 | 0.8.0 补 |
| 展开面板 | 无（右键菜单代替） | 0.8.0 补 |

所以结论很轻：**`FloatBall` 的焦点缺陷修复只需在 `setWindowFlags` 里加一个标志**，不用碰 ctypes，也不用写 `nativeEvent`。

## 6 对 0.8.0 计划的影响

两次实测把结论改成了下面这样：

1. **`FloatBall` 的焦点修复从「加 ctypes + `nativeEvent` 拦截」变成「加一个 Qt 标志」**，一行，无平台分支。
2. **`DesktopFloatIcon` 作为独立类进 0.8.0**：顶层窗口形态，`FloatBall` 不动、语义不变，两者并存。公开类是新名字，不修改既有 API。
3. 仍然**不做**：全局热键、跨应用窗口跟随、多组悬浮工具管理器。

## 7 未验证

诚实列出，这些都没跑过，不要当成已经能用：

- **150% / 200% 缩放下的坐标**：本机 100%（`devicePixelRatio: 1.0`）。`SetCursorPos` 吃物理像素、`geometry()` 是逻辑像素，高缩放下模拟点击要乘 DPR。真实用户拖动不受影响（事件自带正确坐标），但自动化测试会错。
- **多显示器热插拔**：图标在屏 A，拔掉屏 A 后 Windows 会把它挪到主屏。挪到哪、要不要自己干预，未验。
- **`WDA_EXCLUDEFROMCAPTURE` 在 Windows 10 上的退化**：Win10 1803 之前不支持，会返回失败。要回落 `WDA_MONITOR=1`（黑块）或不排除。
- **全屏独占程序**（游戏、PPT 放映）下是否可见：Windows 有全屏优化，未验。
- **macOS / Linux**：`WindowDoesNotAcceptFocus` 在 X11 上的表现（可能变成 `_NET_WM_STATE` 里的 `above` + 不取焦点），完全没验。本节全部结论仅限 Windows 11。
- **`Qt.Tool` 在失活时隐藏**：本机未复现（有 `WA_ShowWithoutActivating`），但 Qt 文档提到某些平台会。macOS 要另验。

## 8 为什么最初会写成 ctypes

记一下，避免以后有人再走一遍：`WindowDoesNotAcceptFocus` 的名字听起来只影响**键盘焦点**（`focusPolicy` 那一层），直觉上不会影响「点击时窗口激活」。而 Win32 文档里 `WS_EX_NOACTIVATE` 明确写着「不激活」，看起来才是对的那条。

实测反过来了：Qt 这个标志在 Windows 上就是往 `WS_EX` 里点 `NOACTIVATE`，并且处理了 `WM_MOUSEACTIVATE`。而**单独设 `WS_EX_NOACTIVATE` 反而无效**（因为系统的默认窗口过程仍会激活）。结论是「用 Qt 的高层标志，别自己写底层的位」。
