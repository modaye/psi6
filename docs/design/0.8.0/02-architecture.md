# 02 架构与窗口模型

这一份是 0.8.0 的地基。写错这里，后面两个组件的补丁会越贴越多。

## 1 模块

```
src/psi6/ui/
├── actions.py               ActionSpec / ActionStore
├── floating/
│   ├── position.py          Anchor / anchor_for / place / clamp / nearest_edge（纯函数）
│   ├── drag.py              拖动阈值、抓鼠标、按下→拖动→释放的状态机（共用）
│   ├── overlay.py           OverlayManager（只管窗口内悬浮）
│   ├── floating_button.py   FloatingButton（子控件）
│   ├── desktop_icon.py      DesktopFloatIcon（顶层窗口）
│   └── expand.py            展开面板的方向计算（线性 / 扇形）
└── radial/
    ├── layout.py            RadialLayout：角度、槽位、命中测试（纯函数 + 少量 Qt 几何类型）
    ├── radial_menu.py       RadialMenu：窗口、生命周期、信号
    ├── radial_controller.py 鼠标与键盘 → 选择状态
    └── radial_painter.py    QPainter 绘制
```

约定：

- **公开名字必须落在 `psi6.ui.*` 下。** `tests/test_catalog.py` 断言 `component.module.startswith(("psi6.ui.", "psi6.schema"))`，所以 `ActionSpec` 放 `psi6.ui.actions` 而不是另起 `psi6.core` 包。新增包会同时打破 catalog 断言和 `psi6 check` 的「不导入私有模块」边界。
- `actions.py` 只依赖 `PySide6.QtCore`（`QObject` + 信号），不导入 `QtWidgets`。`ActionSpec` 是纯数据 + 回调，无界面进程也能用它描述任务动作。这条由测试守：`actions.py` 的 AST 里不得出现 `psi6.ui.` 之外的控件导入。
- `floating/position.py` 与 `radial/layout.py` 是纯逻辑，测试不建窗口。`layout.py` 允许用 `QPointF` / `QPainterPath`（`QtCore` / `QtGui`），不导入 `QtWidgets`。
- 绘制与命中测试共用 `RadialLayout` 的同一份结果，禁止在事件里重算角度。
- 两个子包不进 `psi6.ui.__all__` 的内部模块命名空间；包内 `__init__.py` 只做再导出，不加逻辑。

## 2 两种悬浮：三个类，不是一个类装两种寿命

0.8.0 提供三个不同寿命的浮动件。它们共享算法（拖动阈值、夹取、吸附），但没有一个类同时装两种寿命。

| | `FloatingButton` | `DesktopFloatIcon` | `FloatBall`（既有） |
| --- | --- | --- | --- |
| 定位 | 页内悬浮入口 | 桌面常驻工具图标 | 应用存在感 / 切回主窗口 |
| 实现 | 宿主窗口的**子控件** | **顶层窗口** | **顶层窗口** |
| 窗口标志 | 无 | `Frameless \| Tool \| StaysOnTop \| DoesNotAcceptFocus` | 缺 `DoesNotAcceptFocus`（要补） |
| 跟随宿主 | 自动 | 不跟随（独立于主窗口） | 不跟随 |
| 焦点 | 宿主激活时才有 | 永不激活（点击不抢前台） | 目前会抢，属缺陷 |
| 位置存 | 宿主客户区锚点 | 屏幕工作区锚点 | 无 |
| 主窗口关掉后 | 消失 | 仍在 | 仍在 |
| 0.8.0 | 完整实现 | 完整实现 | 只补焦点标志 |

`FloatingButton` 是子控件，所以它不需要 `setWindowFlags`，也不需要 `WA_TranslucentBackground` —— 圆角在父控件的绘制里完成。这样 Windows 上「点一下窗口外就消失」「最小化后还在」这些平台行为都不存在，少一类 bug。

`DesktopFloatIcon` 与 `FloatBall` 是窗口，因为它们必须在宿主 `hide()` 之后还在。这是硬需求，不是风格选择。

> 为什么不让一个类带 `desktop=True` 参数？因为那会让宿主销毁路径出现两套分支。`FloatBall._on_host_destroyed` 里那段「不能同步 `hide()`」的补丁就是这种分支的产物。两个类各管一种寿命，代码里就没有「取决于模式」的 if。

### 2.1 桌面级窗口的最小配方

实测结论（[08](08-desktop-floating.md)）：一条 `Qt.WindowType.WindowDoesNotAcceptFocus` 替代全部 Win32 手写。

```python
self.setWindowFlags(
    Qt.WindowType.FramelessWindowHint
    | Qt.WindowType.Tool                    # 不进任务栏 / Alt+Tab
    | Qt.WindowType.WindowStaysOnTopHint
    | Qt.WindowType.WindowDoesNotAcceptFocus  # 点击不抢前台，不能漏
)
self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
```

**不写** `nativeEvent`，**不写** `ctypes`。后者只在「不被自己截图拍到」这类可选增强里出现，且必须单独成模块、非 Windows 返回 `False`。

## 3 窗口内浮层：OverlayHost 与 OverlayManager

### 3.1 OverlayHost

`OverlayHost` 是一个盖住宿主客户区的**透明子控件**：`setAttribute(WA_TransparentForMouseEvents)` **不加**，它要能接自己的子控件的事件，但自身不拦截空白处的点击。

实现方式：不要用「全屏透明子控件」去当容器。Qt 里透明容器会吃掉落在空白区域的鼠标事件，或者为了不吃掉而开 `WA_TransparentForMouseEvents`，那它的子控件也一起失效。

改为：**每个浮动控件直接以宿主为父**，由 `OverlayManager` 用一个统一的事件过滤器负责边界与 `raise_()`。这就是 `BusyOverlay` 已经在用的做法（`__init__(host)` + `installEventFilter` + `_sync_geometry`），只是 `BusyOverlay` 只有一个，而这里要管多个。

```
OverlayManager(window)
  ├─ 懒创建，window.property("psi6OverlayManager") 缓存
  ├─ register(widget, anchor)   # 记住锚点
  ├─ unregister(widget)
  ├─ bounds() -> QRect          # 宿主客户区，扣掉安全边距
  ├─ restack()                  # 按注册顺序 raise_()
  └─ 事件：Resize / Show / WindowStateChange / ScreenChangeInternal / DevicePixelRatioChange
```

`bounds()` 是**唯一**的边界来源。控件、拖动、吸附、位置恢复全用它，不允许各自读 `parent().rect()`。

边界规则：

- 内容区：`QRect(0, 0, width, height)`，四边各收 `space_md`（吸附间距，见 04）。
- 状态栏存在时，底边再让开状态栏高度。`ToastHost` 已经这么做（读 `statusBar()`），沿用同一个函数而不是各写一遍。
- 宿主小于「控件尺寸 + 两倍间距」时，边界退化为宿主中心的一个点，控件居中，不抛错。

### 3.2 z-order

同一宿主可能有多个浮动控件加一个 `ToastHost`。固定层级（从低到高）：

1. 页面内容
2. `FloatingButton`（按注册顺序）
3. 展开面板（是悬浮按钮的子控件，天然在上面）
4. `BusyOverlay`
5. `ToastHost`

`ToastHost` 已经在 `_place()` 里 `raise_()` 自己。`OverlayManager.restack()` 只抬浮动控件，不碰 `BusyOverlay` 和 `ToastHost`，否则会把忙碌层压下去。

轮盘不进这套层级：它是独立弹出窗口，永远在所有窗口内容之上。

### 3.3 为什么不用 `QGraphicsProxyWidget`

`QGraphicsScene` 能统管 z-order 与变换，但会把这两个控件拖进另一套坐标系和样式系统，并且与 `psi6` 现有的「自绘子控件 + token」路线不一致。只有一种情况值得重新评估：将来要同时显示几十个浮动件并做统一缩放。0.8.0 不评估。

## 4 弹出层：轮盘的窗口模型

`RadialMenu` 继承 `QDialog`，标志与 `CommandPalette` 一致：

```python
super().__init__(parent)                     # parent 必须是宿主，用来继承主题与正确销毁
self.setWindowFlags(Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
```

理由逐条：

| 标志 / 属性 | 为什么 | 不加会怎样 |
| --- | --- | --- |
| `Qt.Popup` | 点击外部自动关闭；在 Windows 上不会进任务栏，不抢应用焦点 | 换成普通窗口后，点外面不关，用户得自己找 Esc |
| `FramelessWindowHint` | 轮盘没有标题栏和边框 | 出现系统边框，圆环画在方形框里 |
| `WA_TranslucentBackground` | 圆形之外必须透明 | 圆外是灰底方块 |
| `parent` | 父窗口销毁时一起销毁；主题切换时能收到 `PaletteChange` | 主窗口关掉后留一个孤儿轮盘 |
| **不**加 `Qt.Tool` | `Tool` 在部分平台随应用失活而隐藏，且影响层叠顺序 | 切到别的应用再回来，轮盘可能已经消失但状态没清理 |
| **不**加 `WA_ShowWithoutActivating` | 轮盘要接键盘（方向键、Enter、Esc） | 键盘路径失效 |

`Qt.Popup` 的自动关闭不可靠覆盖所有情况（例如鼠标移出很远），所以在 `controller` 里额外处理「鼠标离开环体超过阈值」→ 关闭（可配置，默认关闭）。

### 4.1 焦点

- 打开前记住 `QApplication.focusWidget()`。
- 打开时 `self.activateWindow()` + `setFocus()`，让键盘路径可用。
- 关闭时把焦点还回记住的控件；控件已销毁就跳过（`Drawer._restore_focus` 已有正确写法，直接沿用同样的防护）。

### 4.2 与 `ToastHost` 的关系

轮盘弹出时不弹 Toast（执行结果照常交给调用方）。如果动作回调里弹了 Toast，Toast 在宿主窗口里，会被轮盘盖住 —— 这是可接受的：用户关掉轮盘就看见了。

## 5 生命周期表

| 事件 | `FloatingButton` | `RadialMenu` | `FloatBall`（不改） |
| --- | --- | --- | --- |
| 宿主 `resize` | 按锚点重算位置，必要时夹取 | 若正在显示，按新位置平移中心 | 无 |
| 宿主 `move` | 无（子控件自动跟随） | 无（窗口已按全局坐标定位） | 无 |
| 宿主 `hide` / 最小化 | 随宿主一起不可见 | 立即关闭 | 仍在屏幕上 |
| 宿主 `show` / 还原 | 按锚点重新放置 | 无（已关闭） | 无 |
| 宿主关闭（`closeEvent`） | 随宿主销毁 | 立即关闭 | 依 `resident` 决定转隐藏或退出 |
| 宿主 `destroyed` | 断开信号，不再 `hide()`（同步 hide 会碰已释放的原生句柄） | 断开信号 | 已有 `_on_host_destroyed` |
| 换屏 / DPI 变化 | 重新读 `bounds()`，按锚点重算 | 关闭（坐标已失效） | 已有 `apply_metrics` |
| 主题切换 | `changeEvent` → `update()` | 重新算半径与字号后 `update()` | 已有 |
| 减少动效开关 | 直接置终值 | 无过渡 | 无 |

规则：**宿主销毁时不要同步 `hide()`**。`FloatBall._on_host_destroyed` 的注释写清了原因（析构期间访问已释放句柄），`FloatingButton` 用 `QTimer.singleShot(0, ...)` 或干脆什么都不做（随父销毁）。

## 6 位置与 DPI

只在 `position.py` 里换算。控件持有 `Anchor`，不持有像素：

```python
@dataclass(frozen=True)
class Anchor:
    edge: str        # "top" | "bottom" | "left" | "right"
    offset: float    # 0..1，沿边方向的归一化位置
```

- 逻辑坐标：`boundingRect`、`geometry`、`QMouseEvent.position()` 全部是逻辑像素，不乘 DPR。
- 位图：`pixmap_for(name, color=..., size=icon_px, ratio=device_ratio(self))`。`float_ball.py` 里已经这么写，照抄。
- 高 DPI 下控件尺寸用 `metrics_scale()` 缩放，不用 DPR。
- 跨屏拖动时 DPR 可能变化：拖动过程中只读 `event.globalPosition()`（已是逻辑坐标），松开时再按新屏的边界夹取。

## 7 共用拖动状态机

`ui/floating/drag.py` 提供一个小工具类，`FloatBall` 与 `FloatingButton` 都用它：

```
Idle ──press──> Pressing ──超过阈值──> Dragging ──release──> Snap ──动画结束──> Idle
                    └────────release（未超阈值）────────> Click
```

- 阈值：`QApplication.startDragDistance()`。读不到应用时用 10。
- `Pressing` 期间 `grabMouse()`：拖出控件范围仍然收得到 `mouseMove`（`FloatBall` 已这么做）。
- `Dragging` 期间：`FloatingButton` 收起展开面板；`RadialMenu` 不参与（它不用拖动）。
- 松开后：`nearest_edge` → 吸附动画 → 写回锚点（只在真的移动过时写）。

`FloatBall` 接入时保持行为完全一致：它的点击分支是「切换主窗口」，`FloatingButton` 是「发 `clicked`」，回调由调用方决定。

## 8 状态持久化

`FloatingButton` 的可选持久化：

```python
button.state()                       # {"edge": "right", "offset": 0.82, "expanded": False}
button.set_state(payload)            # 非法字段跳过，不抛错
button.save_state(store, app_name)   # ConfigStore.save_data(app, "floats.json", ...)
button.restore_state(store, app_name)
```

文件名 `floats.json`，与 `window.json`（几何）、`layout.json`（分栏）、`tabs.json`（标签）并列。多实例时按 `name` 分键：`{"assistant": {...}, "capture": {...}}`，所以 `FloatingButton(..., name="assistant")` 的 `name` 是持久化的主键，也是 `Toast` / 无障碍名的来源之一。

只在拖动结束、展开/收起时写盘，不在 `mouseMove` 里写。IO 不放在界面线程的绘制路径上。
