# 试点组件

只记录 Modern Desktop Workbench 这一阶段要用的控件。默认色板是石墨铜。

| 控件 | 导入 | 何时用 | 不要用它代替 |
| --- | --- | --- | --- |
| `Workspace` | `psi6.ui.workspace` | 一页里的工具栏、面包屑和左中右栏。`set_stretch` 决定还没拖过时的宽度；`set_pane_visible` 显隐栏，拖过的宽度按**栏名**记住，`state()` / `set_state()` 导出与恢复，`save_state()` / `restore_state()` 走 `ConfigStore`。留白跟随当前主题间距 | 侧栏换页（换页用 `AppShell`）、浮动或自由停靠窗口 |
| `TabView` | `psi6.ui.tab_view` | 文档工作区：按 `key` 复用控件，`add_tab` / `close_tab` 增删，可关闭、可拖动重排，全部关掉显示空态。`state()` 默认只记 `keys` 和 `current`，用过图标或修改状态时才多记 `items`。`save_state()` / `restore_state()` 持久化到 `ConfigStore`。自带文档右键菜单，`context_menu()` 可换成自己的 | 侧栏换页（`AppShell`）、页内切换（`UnderlineTabs`）或有限选项（`SegmentedControl`） |
| `ToolBar` | `psi6.ui.workspace` | 主要动作在左，次要动作在右 | 把开始、取消和进度排成任务条 |
| `Breadcrumb` | `psi6.ui.workspace` | 只显示当前位置 | 页面切换 |
| `DataTable` | `psi6.ui.data_table` | 结果预览。`sort_by` 或点击表头排序，`set_filter` 按显示文本筛选；排序和筛选保留选中行、当前行和滚动位置。双击发 `record_activated`（记录副本），需要行号时接 `row_activated`。行只存一份，筛选/排序只重排原始行索引，视图通过 `fetchMore` 分批取行，几万行不卡首屏。`set_reorderable(True)` 后可拖动一行改变原始顺序；有排序或筛选时拖动无效。`set_history` 后这次移动可以撤销 | 现在不要拿它当树表、分页网格或单元格编辑。那些如果要做，另起控件 |
| `ColumnPicker` | `psi6.ui.column_picker` | 列管理面板：勾选显隐、上下移动调序，`required` 的列不可隐藏。发 `columns_changed(keys)`，直接接 `DataTable.set_visible_columns`。`state()` / `set_state()` / `save_state()` / `restore_state()` 持久化到 `ConfigStore`。数据刷新（`set_rows`）后显隐与顺序仍在 | 塞进 `DataTable` 里做列菜单。列头右键用 `column_toggle_menu(...)`，完整面板才用 `ColumnPicker` |
| `pydantic_form` | `psi6.ui.form` | 由模型生成字段。`group` 分组，`search` 让选项可输入筛选 | 手写每个输入框。嵌套模型不会生成半截表单 |

校验错误显示在字段下面。控件里能选的值仍以模型校验为准。Qt 已经能表达的行为不再包一层；表格继续是结果表，不做成可编辑单元格。分组用 `Card`（弱边，需要时 `elevated=True`）。平面分区用 `Panel`。文件索引和设置页仍然不是卡片墙。

页内文字页签用 `UnderlineTabs`：底部主色条滑到当前项。文档工作区用 `TabView`：选中标签与内容区同一表面，底边主色铺满该标签，关闭按钮按悬停显隐。有限互斥选项用 `SegmentedControl`。

临时详情用 `Drawer(title, host)`，它盖住宿主并从右侧滑入。`body()` 是内容布局。点遮罩或按 Esc 关闭。不要把它放进页面布局。

结果有多页时用 `Pagination(total)`。页码从 1 开始，`set_current` 跳转，`page_changed` 读当前页。不超过 7 页全部列出；更多页保留首页、末页和当前页两侧，中间是省略号。第一页和最后一页会停用对应的箭头。不要只画前几页。

按钮正在提交时用 `set_loading(button, True)`。左侧转圈，文字还在，颜色不变，点击被挡住。`is_loading(button)` 读取这个状态。

还不知道总量时用 `Spinner` 或 `BusyBar`。已经知道完成了多少，用 `QProgressBar` 或 `StatusProgress`。盖住一块区域用 `BusyOverlay`。

列表或卡片还在加载时用 `Skeleton(width, height)`。底色是悬停色，半宽的白色高光从左扫到右，裁在圆角里。圆角默认 `radius`；正方形把头像画成圆时传入边长的一半。扫光只在可见时循环，一圈是 `motion_ms` 的五倍。减少动效或离开页面时只留底色。没有数据、需要说明下一步时用 `EmptyState`，不要拿骨架代替。

窗口藏起后的入口不放进这张表：系统托盘用 `app.run(window, tray=True)`，没有托盘时用 `app.run(window, float_ball=True)`。悬浮球是置顶圆标，单击显示或隐藏主窗口，拖动换位置，不放进页面布局。

## 浮动组件

三个悬浮件分工不同，选错会让窗口模型和生命周期打架：

| 控件 | 形态 | 主窗口关掉后 | 位置参照 |
| --- | --- | --- | --- |
| `FloatBall` | 顶层窗口 | 仍在 | 屏幕 |
| `DesktopFloatIcon` | 顶层窗口 | 仍在 | 屏幕 |
| `FloatingButton` | 宿主子控件 | 消失 | 宿主客户区 |
| `RadialMenu` | 弹出窗口 | — | 光标所在屏 |

- `FloatBall` 只回答「主窗口在哪，怎么叫回来」。`DesktopFloatIcon` 承载业务入口（截图、贴图、录屏、助手）。两者可以并存。
- `FloatingButton` 是窗口内部件，随宿主移动与销毁。需要「最小化后还在」时不要给它加置顶标志，改用 `DesktopFloatIcon`。

动作只维护一份：`ActionStore` 同时喂给悬浮件、右键菜单（`menu_actions()`）和命令面板（`commands()`）。禁用改一处，三处同步变灰且都不可触发。`ActionSpec.shortcut` 仍只作显示，真实按键归 `ShortcutBook`。

```python
from psi6.ui import ActionSpec, ActionStore, DesktopFloatIcon

store = ActionStore(window)
store.add(ActionSpec("shot", "截图", icon="monitor", callback=capture))
store.add(ActionSpec("pin", "贴图", icon="copy", callback=pin))

icon = DesktopFloatIcon(name="capture", icon="camera", tooltip="截图")
icon.set_actions(store)
icon.set_state({"edge": "right", "offset": 0.75})
icon.show()
```

`DesktopFloatIcon` 的「点击不抢前台」只靠 `Qt.WindowType.WindowDoesNotAcceptFocus` 一条标志。**不要**手写 `nativeEvent` 拦 `WM_MOUSEACTIVATE`，也**不要**用 `ctypes` 设 `WS_EX_NOACTIVATE` —— 实测手设那个位反而无效，Qt 这条标志内部两条都做了。

两个悬浮件都是**绝对定位**的（按锚点算位置），不要塞进 `QVBoxLayout` / `QHBoxLayout`：布局会把它们挪到布局器算的位置，和锚点互相覆盖。要放进页面时，给它们一个固定尺寸的空容器当宿主。

位置不存绝对像素，只存 `{"edge": "right", "offset": 0.75}`。窗口变窄、换屏、DPI 变化后按新边界重算，所以不会跑到看不见的地方。`save_state` / `restore_state` 走 `ConfigStore`（窗口内是 `floats.json`，桌面级是 `desktop_floats.json`），只在拖动结束与开合时写盘。

`click_through=True` 让桌面图标点击穿透到下面的程序，但悬停、Tooltip 与高亮**一并失效**（窗口对它自己来说不存在）。它与 `draggable` 互斥，同时为真抛 `ValueError`。这是边缘选项，主路径永远是「可点、可拖、不抢焦点」。

## RadialMenu

光标处的环形命令选择器。三种形态：`ring`（圆角方块环绕）、`pie`（整条扇区）、`compact`（更小的环，只有图标）。

```python
from psi6.ui import ActionSpec, RadialMenu

menu = RadialMenu(window, title="操作", variant="ring")
menu.add_action(ActionSpec("copy", "复制", icon="copy", callback=copy_item))
menu.add_action(ActionSpec("del", "删除", icon="trash", danger=True, callback=delete_item))
menu.add_menu("更多", actions=[
    ActionSpec("export", "导出", icon="download", callback=export_item),
])
menu.popup_at(cursor_pos)   # 也可 popup_at_cursor()
```

容量由半径和周长算出，再被形态上限压住：`ring` 12、`pie` 8、`compact` 6。超出时 `add_action` 抛错并提示改用 `add_menu`。用 `menu.capacity()` 读当前值，不要写死。

- 绘制与命中测试共用同一份 `RadialLayout`，所以不会出现「看着在左边、点下去却是右边」。
- 中心是死区，不选中任何项——鼠标微动不会误触发。
- 屏幕边缘打开时整体平移，**不缩半径、不旋转**：同一个 8 项菜单在中心和角落必须一样大。
- 键盘：方向键选角度最近的项、`1`–`9` 直接执行、Tab 循环、Enter 执行、Esc 关闭。
- 子菜单在同一窗口内下钻，只支持一层；中心显示返回箭头，点它或按 Esc 返回上一层（不是整个关掉）。
- 回调抛异常时轮盘仍然关闭。关闭后焦点还回打开前的控件。

窗口标志固定为 `Qt.Popup | FramelessWindowHint`。**不要**加 `Qt.Tool`（部分平台会随应用失活而隐藏），也**不要**加 `WA_ShowWithoutActivating`（轮盘要接方向键）。

按住式用法（效率最高，不必移动光标去点）：把 `HeldRadial` 接到触发控件的三个鼠标事件上。它会在按住 `HOLD_MS` 后打开轮盘，甩向方向松手即执行；拖回中心松手取消。

```python
from psi6.ui import HeldRadial, RadialMenu

menu = RadialMenu(window, title="操作")
menu.add_action(ActionSpec("copy", "复制", icon="copy", callback=copy_item))
held = HeldRadial(menu, hold_ms=180)      # 默认右键

def mousePressEvent(self, event):
    held.press(event.globalPosition().toPoint(), event.button())

def mouseMoveEvent(self, event):
    if held.move(event.globalPosition().toPoint()):
        return                            # 轮盘已消费这次移动
    # 自己的拖动逻辑

def mouseReleaseEvent(self, event):
    held.release(event.globalPosition().toPoint())
```

按住期间位移超过拖动阈值就**不会**打开轮盘——它不和拖动抢。

## FloatingToolbar

贴边工具条：收起时只剩一个把手，展开时沿边排开一组入口。

```python
from psi6.ui import FloatingToolbar

bar = FloatingToolbar(window, name="tools", text="工具", edge="right")
bar.set_actions(store)
bar.show()
bar.expand()
```

展开方向由吸附边决定：贴顶往下、贴底往上、贴右往左、贴左往右——永远朝屏幕内侧。宿主放不下整条时自动收起，不会让各项叠在一起。与 `FloatingButton` 共用 `floats.json`，按 `name` 分键。

不做自由停靠、分组折叠与溢出菜单。需要那些就自己组合，不要往这个类里加开关。

`TabView` 与 `Workspace` 的状态只记 **key / 栏名、顺序、显隐和宽度**，不记控件本身，所以文件里少写或多写几个 key 都不会丢掉已打开的文档；关闭标签只是把控件交还调用方（`setParent(None)`，不销毁）。布局写进应用数据目录的 `tabs.json` / `layout.json`，与窗口几何的 `window.json` 分开。两者都只做分栏与标签，不引入 `QDockWidget` 浮动窗口。

右键菜单：`DataTable` / `TreeView` / `TabView` 都提供 `context_menu(builder)`，用 `MenuAction` 描述项（图标、快捷键提示、危险项、勾选 / 单选、分隔线），`builder` 收到 `MenuTarget`（`kind` / `key` / `data` / `hit`）。右键落在未选中的行上会先选中它，菜单里的「选中项」才和行为一致。行数据是命中时的**快照**，别存下来当状态。要自己控制弹出时机（托盘、标题栏）时用 `build_menu(actions, host=...)`。菜单上的 `shortcut` 只显示文字。真正按键用 `ShortcutBook`，同一个窗口、同一个序列只登记一次；命令面板调用 `install(window)`（可传入同一本 `ShortcutBook`）。撤销用 `EditHistory`，`install` 接 Ctrl+Z / Ctrl+Y / Ctrl+Shift+Z。

页签的关闭按钮用主题图形（`x` 字形，按当前 token 着色），不是 Qt 原生的方块：QSS 一旦写 `background` / `border` / `image` 就会接管 `QTabBar::close-button` 并吃掉 Qt 自带的叉号，所以图形由 `chrome.qss_icon_ref()` 统一生成。

## 动效

自绘控件要动画时用 `psi6.ui.motion`，不要各自建 `QPropertyAnimation`：

| 函数 | 用途 |
| --- | --- |
| `animate(obj, prop, start, end, speed=...)` | 给 Qt 属性做动画。`speed` 取 `fast` / `normal`，毫秒来自当前主题 |
| `animate_value(owner, start, end, on_value=...)` | 逐帧回调一个浮点值，用于不是 Qt 属性的量 |
| `stop(obj, prop=None)` / `stop_all()` | 停掉指定或全部动画 |
| `motion_enabled()` | 当前主题是否允许动画 |
| `easing(name)` | `standard` / `exit` / `emphasized` / `in_out` / `linear` |

统一入口做四件事：`reduced_motion` 打开时直接置终值不建动画；同一对象同一属性的旧动画先停，快速进出悬停不抖；运行中的动画登记在模块级列表，`finished` 后出队，不会因为 Python 回收而崩；时长只从 token 取，控件里不写毫秒。

`App.set_reduced_motion(True)` 是运行时的总开关：它把 `Tokens.reduced_motion` 置 1 后重套主题，两档时长归零，`motion` 随之走减少动效路径。功能不变，只是没有过渡。工作台的主题页有对应开关。

QSS 的 `:hover` 不能做过渡，所以悬停只改填充、不做淡入。这不是遗漏，见 [01 §组件动画清单](../design/0.7.0/01-visual-language.md)。

列管理按 ADR 0003 的约定**单独成控件**，不塞进 `DataTable`：`DataTable` 只提供 `columns()` / `visible_columns()` / `set_visible_columns(keys)` / `column_menu(builder)` 四个读写口，显隐走视图层 `setColumnHidden`、不动 `_columns`，所以 `cell_text(row, column)` 的列号语义不变；调序才改 `_columns` 顺序。`ColumnPicker` 负责面板与状态，`column_toggle_menu(columns, visible, on_toggle=...)` 生成「勾选每一列」的菜单项，适合挂列头右键。

## 机器可读索引

`python -m psi6 catalog` 列出全部公开控件，`--json` 输出名称、导入位置、构造参数、适用场景和替代关系，`python -m psi6 catalog DataTable` 查看单个控件。索引以 `psi6.ui.__all__` 为准，构造参数取自真实签名；新增公开名字却漏写说明时测试会失败。

`python -m psi6 check <目录>` 用 AST 检查业务代码是否绕开框架：直接创建 `QApplication`、手写 `QThread`、直接调用 `QFileDialog`、内联 QSS、`processEvents`，以及从 `psi6` 私有模块导入。`as` 别名按原名字判断；路径不存在或不是 `.py` 文件时报 `PSI007`。模板的 `python app.py --check` 已内置这组检查。

`python -m psi6 theme <名称> --check` 检查主题对比度，`--json` 输出全部 token 与诊断；自定义主题用 `模块:类名`。状态色 token 留空会自动推导，不必自己混色。控件描边是 `color_control_border`，留空时等于 `color_border`。

