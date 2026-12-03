# 05 API 契约

公开名字进 `psi6.ui.__all__` 与 `catalog`。构造参数全部带默认值；`psi6.api.STABLE` 不变。

## 1 ActionSpec 与 ActionStore

```python
from psi6.ui import ActionSpec, ActionStore
```

### 1.1 ActionSpec

可变状态对象，不是 `frozen`。同一个实例可以被多个组件引用。

```python
@dataclass
class ActionSpec:
    key: str
    text: str = ""
    icon: str = ""
    tooltip: str = ""
    shortcut: str = ""        # 只做提示，真实按键归 ShortcutBook
    enabled: bool = True
    visible: bool = True
    checkable: bool = False
    checked: bool = False
    danger: bool = False
    callback: Callable[[], Any] | None = None
```

规则：

- `key` 为空抛 `ValueError`。同一个 store 里 key 重复，后加的替换先前的（与 `ShortcutBook.bind` 的「同 id 替换」一致），不抛错。
- `checkable=False` 时 `checked` 被忽略；`toggleable` 的语义由 `checkable` 表达，不另开字段。
- `callback` 返回值被忽略（允许写成列表推导式，和 `MenuAction.callback` 一致）。
- `enabled=False` 时组件必须**画成禁用且不可触发**，不是只在视觉上变灰。

### 1.2 ActionStore

`ActionStore(parent=None)`，`QObject`。

| 方法 | 说明 |
| --- | --- |
| `add(action) -> ActionSpec` | 追加；`key` 重复时替换并保留原顺序 |
| `insert(index, action)` | 指定位置插入 |
| `remove(key)` / `clear()` | 移除 |
| `get(key)` / `all()` | 读取 |
| `set_enabled(key, value)` | 改启用；发 `changed(key)` |
| `set_checked(key, value)` | 改勾选；`checkable` 为假时抛 `ValueError` |
| `set_visible(key, value)` | 改可见 |
| `set_text(key, text)` / `set_icon(key, name)` | 改文案或图标 |
| `trigger(key)` | 走一遍 `enabled` / `visible` 检查后调用回调 |
| `menu_actions()` | 转成 `list[MenuAction]`，用于 `build_menu` |
| `commands()` | 转成 `list[Command]`，用于 `CommandPalette.set_commands` |

信号：

- `changed(str)` — 某一项的任何字段变了（组件据此重绘）。
- `triggered(str)` — 某一项被触发（回调已调用）。
- `reset()` — 集合整体变化（`clear` / 批量替换）。

不要给每个字段各开一个信号。组件只需要「这一项得重画」。

### 1.3 转换规则

`menu_actions()`：

| `ActionSpec` | `MenuAction` |
| --- | --- |
| `text` | `label` |
| `icon` | `icon` |
| `shortcut` | `shortcut`（只显示） |
| `enabled` | `enabled` |
| `danger` | `dangerous` |
| `checkable` | `checked=bool(checked)`，否则 `None` |
| `callback` | `callback` |

`commands()`：`key` → `command_id`，`text` → `title`，`tooltip` → `hint`，`icon` → `icon`，`shortcut` → `shortcut`。`enabled=False` 的项**包含**在结果里（命令面板能显示禁用说明），筛选由面板负责。

## 2 FloatingButton

```python
from psi6.ui import FloatingButton

button = FloatingButton(
    host,                      # 宿主窗口或页面；必填，第一个位置参数
    name="assistant",          # 持久化主键，也是无障碍名来源
    icon="spark",
    text="",                   # 无障碍名优先用它，其次 tooltip
    tooltip="AI 助手",
    variant="solid",           # solid | surface
    size="md",                 # sm | md | lg
    edge="right",              # top | bottom | left | right
    offset=1.0,                # 0..1，沿边归一化
    draggable=True,
    snap_to_edge=True,
    expandable=False,
    expand="",                 # "" 自动 | up | down | left | right | fan
)
```

方法：

| 方法 | 说明 |
| --- | --- |
| `set_icon(name)` / `set_text(text)` | 改图标或无障碍名 |
| `set_tooltip(text)` | 改提示 |
| `set_variant(variant)` / `set_size(size)` | 视觉档位 |
| `set_badge(text)` | 空串清掉；`"dot"` 画圆点；其余当计数 |
| `set_loading(bool)` | 换圆弧并挡住点击 |
| `set_enabled(bool)` | 禁用；与 `QWidget.setEnabled` 语义一致，但不清空 badge |
| `set_draggable(bool)` / `set_snap_to_edge(bool)` | 行为开关 |
| `set_actions(actions)` | 展开模式的动作，接受 `ActionStore` 或 `Sequence[ActionSpec]` |
| `add_action(action)` / `remove_action(key)` | 单项增删 |
| `set_expand(direction)` | 展开方向，`""` 表示自动 |
| `expand_panel()` / `collapse_panel()` / `is_expanded()` | 显式开合 |
| `anchor()` / `set_anchor(anchor)` | 读写位置锚点 |
| `state()` / `set_state(dict)` | 序列化（`edge` / `offset` / `expanded`） |
| `save_state(store, app_name)` / `restore_state(store, app_name)` | 走 `ConfigStore`，文件 `floats.json` |

信号：`clicked()`、`activated(str)`（展开面板里点了某一项，给出 key）、`moved(object)`（`Anchor`）、`expansion_changed(bool)`。

规则：

- `expandable=False` 时点一下发 `clicked()`。
- `expandable=True` 时点一下只开合面板，**不发** `clicked()`；面板里点了某项才发 `activated(key)`。这样「点一下」只有一个含义，调用方不用在回调里判断 `is_expanded()`。若确实需要「任何一次点击」的信号，用 `expansion_changed` 或自己接 `mouseReleaseEvent` 之外的方式，不给一个信号装两种语义。
- `host` 为 `None` 抛 `ValueError`（它是子控件，必须有宿主）。
- `size` / `variant` / `edge` / `expand` 不认识时抛 `ValueError`，不静默回落到默认。

### 2.1 `name` 的默认值（已决 D5）

2026-11-25 定稿：`name=""` 时从 `icon` 派生并加去重序号 —— 第一个是 `"spark"`，第二个同名图标是 `"spark-2"`，依此类推。序号按**同一宿主**已注册的浮动件算，所以两个窗口互不影响。

派生只用于「能存能读」，不改变其它语义：

- 文档仍然要求显式传 `name`，因为图标名会变，换了图标就换了存储键。
- 已注册的键不重复派生：`name` 显式传空但图标与已有件相同时拿序号，不会覆盖别人的位置。
- `restore_state` 读不到 `name` 对应的键时静默跳过，不做「按顺序猜」。
- `name` 也进无障碍名：`setAccessibleName` 取 `text` → `tooltip` → `name` 依次回落。

## 3 DesktopFloatIcon

桌面级悬浮图标。**顶层窗口**，纯 Qt 实现，点击不抢焦点。pinpix 式工具入口用它。

```python
from psi6.ui import DesktopFloatIcon

icon = DesktopFloatIcon(
    name="capture",            # 持久化主键
    icon="camera",
    text="截图",
    tooltip="截图并贴到桌面",
    size=48,                   # 逻辑像素；40 / 48 / 56
    variant="solid",           # solid | surface
    edge="right",              # 屏幕工作区四条边
    offset=0.75,               # 0..1，沿边归一化
    draggable=True,
    snap_to_edge=True,
    expandable=False,
    click_through=False,       # True 时加 WS_EX_TRANSPARENT，只提示不接点击
)
```

与 `FloatingButton` 的关键差别：

| | `FloatingButton` | `DesktopFloatIcon` |
| --- | --- | --- |
| 第一个位置参数 | `host`（必填） | 无（不需要宿主） |
| 位置参照 | 宿主客户区 | 屏幕工作区 |
| 主窗口关掉后 | 消失 | 仍在 |
| 点击抢焦点 | 是（子控件） | 否 |
| 位置持久化文件 | `floats.json`（按宿主） | `desktop_floats.json`（按屏幕） |

方法：

| 方法 | 说明 |
| --- | --- |
| `set_icon(name)` / `set_text(text)` / `set_tooltip(text)` | 改外观与提示 |
| `set_variant(variant)` / `set_size(size)` | 视觉档位 |
| `set_badge(text)` | `""` 清掉；`"dot"` 画点；其余当计数 |
| `set_loading(bool)` | 换圆弧，挡点击 |
| `set_enabled(bool)` | 禁用，不清 badge |
| `set_draggable(bool)` / `set_snap_to_edge(bool)` | 行为开关 |
| `set_click_through(bool)` | 点击穿透（`WindowTransparentForInput`）。与 `draggable` **互斥**，同时为真抛 `ValueError`。**注意：开启后悬停与 Tooltip 一起失效**，见 [08 §4.1](08-desktop-floating.md) |
| `set_actions(actions)` / `add_action(action)` | 展开面板的动作 |
| `expand_panel()` / `collapse_panel()` / `is_expanded()` | 显式开合 |
| `anchor()` / `set_anchor(anchor)` | 位置锚点（屏幕坐标系） |
| `state()` / `set_state(dict)` | 序列化 |
| `save_state(store, app_name)` / `restore_state(store, app_name)` | `ConfigStore`，文件 `desktop_floats.json` |
| `place_default()` | 放到主屏工作区右下角 |

信号：`clicked()`、`activated(str)`、`moved(object)`、`expansion_changed(bool)`。

规则：

- 没有 `host` 参数，因为它不属于任何窗口。
- 窗口标志固定为 `Frameless | Tool | StaysOnTop | WindowDoesNotAcceptFocus`，**不暴露覆盖入口**。要别的窗口模型就自己写 `QWidget`，不要在这里加参数。
- `clicked` 与拖动互斥的判定与 `FloatingButton` 一致（`startDragDistance()`）。
- 进程退出：它自己不会让进程活下来。要「主窗口关掉后仍在」，用 `App.run(..., float_ball=True)` 或自己在退出前 `setQuitOnLastWindowClosed(False)`。这一条要在文档里写清，否则用户会以为创建了图标就能常驻。
- 位置按**屏幕**记（`screen().name()` + 锚点），换屏或拔屏后按新工作区重算。
- `expandable=True` 时点一下只开合，不发 `clicked()`。

### 3.1 不暴露 Win32

`DesktopFloatIcon` 的实现里**不出现 `ctypes`**。`WindowDoesNotAcceptFocus` 覆盖全部焦点需求，实测见 [08](08-desktop-floating.md)。

唯一的可选增强「不被自己截图拍到」放在 `psi6/ui/capture_exclude.py`，独立函数 `exclude_from_capture(widget) -> bool`，非 Windows 返回 `False`。`DesktopFloatIcon(..., exclude_from_capture=True)` 只调它，不关心实现。

## 4 RadialMenu

```python
from psi6.ui import RadialMenu

menu = RadialMenu(
    parent=window,             # 必须有：继承主题、随宿主销毁
    title="",
    variant="ring",            # ring | pie | compact
    radius=0,                  # 0 表示按密度算（112 / 93）
    item_size=0,               # 0 表示按密度算（48 / 40）
    center_size=0,             # 同上（64 / 53）
    animation=True,
    dismiss_on_outside_click=True,
    close_on_leave=False,      # 鼠标离开环体超过阈值时关闭
)
```

方法：

| 方法 | 说明 |
| --- | --- |
| `add_action(action)` | 接受 `ActionSpec` 或 `key, text=, icon=, callback=` 形式 |
| `set_actions(actions)` | 批量替换，`ActionStore` 或序列 |
| `add_menu(text, icon="", actions=())` | 加一个子菜单项，返回子 `RadialMenu` 的构造上下文（见下） |
| `remove_action(key)` / `clear()` | 增删 |
| `popup_at(global_pos)` | 在全局坐标打开；自动做屏幕边界修正 |
| `popup_at_cursor()` | 在当前光标处打开 |
| `close()` | 关闭（幂等） |
| `is_open()` | 是否处于 `Open` / `Executing` |
| `selected_key()` | 当前悬停项的 key，没有时 `None` |
| `capacity()` | 当前几何下的最大项数 |

信号：`about_to_show()`、`about_to_hide()`、`hovered(str)`、`triggered(str)`、`submenu_entered(str)`、`submenu_left(str)`。

子菜单 API 用「同一对象内下钻」，不用嵌套实例：

```python
menu.add_menu("更多", icon="menu", actions=[
    ActionSpec(key="a1", text="导出", icon="download", callback=...),
    ActionSpec(key="a2", text="打印", icon="printer", callback=...),
])
```

- `add_menu` 返回 `ActionSpec`（这个子菜单项本身），便于之后 `set_enabled` / `set_icon`。
- 嵌套第二层抛 `ValueError("轮盘只支持一层子菜单")`。
- 子菜单里的项 key 在整个菜单内唯一；重复抛 `ValueError`。这一条与 `ActionStore` 的「替换」不同：轮盘里重复 key 会让 `triggered` 无法区分来源。

规则：

- 项数超过 `capacity()` 时 `add_action` 抛 `ValueError`，错误信息给出当前容量与建议（「用 add_menu 分组」）。
- `popup_at` 在窗口显示之前调用时，先算几何再 `show()`，不出现「先闪一下再挪位」。
- `parent=None` 抛 `ValueError`。

## 5 与既有 API 的关系

| 既有 | 本版是否变 |
| --- | --- |
| `FloatBall(window, tooltip=, icon=, resident=)` | 签名不变。行为有一处修正：补 `WindowDoesNotAcceptFocus`，点圆标不再抢前台（[08 §5](08-desktop-floating.md)） |
| `MenuAction` / `build_menu` / `attach_context_menu` | 不变 |
| `Command` / `CommandPalette.set_commands` | 不变 |
| `ShortcutBook.bind` | 不变；`ActionSpec.shortcut` 不自动登记 |
| `ToastHost.push` | 签名不变；`_place()` 的避让规则按 D3 改 |
| `BusyOverlay` | 不变 |

`FloatBall` 的行为修正是**兼容性内的修正**：它只影响「点击时是否抢前台」这一件对用户有利的事，签名、信号、菜单项、`resident` 语义都不动。CHANGELOG 记为修复，不记 breaking。

`FloatingButton` 与 `RadialMenu` **不进**根包 `psi6`，只在 `psi6.ui`。`test_contracts.py` 里那条 `assert not hasattr(psi6, "DataTable")` 的同类断言应当继续成立。

## 6 catalog 条目

`_USAGE` 需要五条，写法与既有条目一致（一句话职责 / 何时用 / 不要用于），并且互相点名：

| 名字 | 一句话 | 不要用于 |
| --- | --- | --- |
| `ActionSpec` | 「一个动作的文字、图标、快捷键、启用与回调。」 | 「替代 `QAction` 做菜单渲染（用 `MenuAction`）」 |
| `ActionStore` | 「跨组件共享的一组动作，禁用改一处三处生效。」 | 「一个组件私有的临时按钮列表」 |
| `DesktopFloatIcon` | 「桌面常驻的悬浮图标，点击不抢焦点，主窗口关掉后仍在。」 | 「把主窗口叫回来（用 `FloatBall`）或随窗口移动的页内入口（用 `FloatingButton`）」 |
| `FloatingButton` | 「宿主窗口内常驻的悬浮入口，可拖动与吸附。」 | 「主窗口最小化后还要显示（用 `DesktopFloatIcon`）或页内普通操作（用按钮）」 |
| `RadialMenu` | 「光标附近的环形命令选择器。」 | 「行 / 节点上的对象操作（用 `build_menu`）或超过环容量的长菜单」 |

`test_catalog.py` 的现有断言会自动覆盖：少写说明会失败，指向已删除名字也会失败。另外新增三条断言，这是 FI-01 的可执行形式：

- `FloatingButton.avoid` 含 `DesktopFloatIcon`
- `DesktopFloatIcon.avoid` 含 `FloatBall` 与 `FloatingButton`
- `RadialMenu.avoid` 含 `build_menu`

## 7 错误清单

| 场景 | 异常 | 消息要点 |
| --- | --- | --- |
| `ActionSpec(key="")` | `ValueError` | key 不能为空 |
| `set_checked` 在非 checkable 项上 | `ValueError` | 该项不是可勾选动作 |
| 轮盘项超容量 | `ValueError` | 当前容量 N，改用 `add_menu` |
| 轮盘嵌套第二层子菜单 | `ValueError` | 只支持一层 |
| 轮盘 key 重复 | `ValueError` | key 已存在 |
| `FloatingButton(host=None)` | `ValueError` | 必须有宿主 |
| `DesktopFloatIcon(click_through=True, draggable=True)` | `ValueError` | 点击穿透与拖动不能同时为真 |
| `RadialMenu(parent=None)` | `ValueError` | 必须有 parent |
| `variant` / `size` / `edge` / `expand` 不认识 | `ValueError` | 列出可选值 |
| 动作回调抛异常 | 不吞 | 交给 `psi6.runtime.errors` 的钩子；轮盘仍关闭 |

「动作回调抛异常仍关闭」这条必须有测试：在回调里 `raise RuntimeError`，断言 `menu.is_open()` 为假。做法是 `try/finally` 关闭，不用 `except` 吞掉。
