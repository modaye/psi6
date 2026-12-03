# 07 决策与对初稿的修改

`01`–`06` 是结论。这一份记为什么，以及和最初那份提案的差异，避免实现时又把已经否掉的做法捡回来。

## 1 决策

### F1 组件放在 `psi6.ui`，不新开 `psi6.core`

提案里写了 `psi6/core/actions.py`。不行：`tests/test_catalog.py` 断言每个公开控件的 `module` 以 `psi6.ui.` 或 `psi6.schema.` 开头，`python -m psi6 check` 也只认 `psi6.ui.` 这一层为公开面。新开 `psi6.core` 会同时打破这两处，还得给 catalog 加白名单。

结论：`ActionSpec` / `ActionStore` 放 `psi6.ui.actions`。它们是「控件的动作描述」，不是独立内核。真正需要脱离 Qt 的部分（任务模型）已经有 `psi6.runtime.tasks`，不重复造。

### F2 模块数是 9 个，不是 14 个

提案的结构里 `overlay_host.py` / `overlay_manager.py` / `screen_tracker.py` / `geometry_utils.py` 是四个文件，`radial_*.py` 是五个。合过之后是：

- `overlay.py` 承担 host 与 manager 两件事。`OverlayHost` 在 [02 §3.1](02-architecture.md) 里已经被否掉（透明容器会吃掉鼠标事件），所以不存在两个类，一个 `OverlayManager` 足够。
- `ScreenTracker` 合并进 `OverlayManager`：它只做「监听 `ScreenChangeInternal` / `QScreen.added|removed`，然后重算边界」，不到 60 行，单独成文件只会让人到处找。
- `geometry_utils` 合并进 `position.py`。
- `radial_item.py` 合并进 `layout.py`：项的角度、中心、命中路径和布局是同一份计算，拆开就会有人只改一半。

`OverlayManager` 仍然只管几何与层级，不管业务命令 —— 这一条与提案一致。

### F3 动作层用 `ActionSpec` + `ActionStore`，不叫 `Action`

提案里叫 `Action`。这个名字会和 `PySide6.QtGui.QAction`、`MenuAction`、`Command` 三个既有名字打架，Agent 也容易写成 `QAction`。

`ActionSpec` 说明它是「描述」，`ActionStore` 说明它带集合与信号。两者都不替代 `QAction`：菜单渲染仍然走 `build_menu`，命令面板仍然走 `Command`，store 只是它们的共同来源。

### F4 `elevation` 不作为公开参数

提案的统一视觉参数里有 `elevation="floating"`。0.7.0 的 D3 明确「不新增公开 token 字段」，而 `elevation` 会立刻要求一个阴影 token 组（模糊 / 偏移 / 透明度 × 档位）。0.8.0 的阴影规则是固定的两条：`Card(elevated=True)` 那一层，和轮盘稍重的那一层。

结论：不暴露 `elevation`。要改阴影，改主题级的绘制常量，不是每个控件一个参数。

### F5 `variant` / `size` 取值不用 `"solid"` 之外的形容词

提案里 `FloatingButton(variant="solid", size="md")` 可以直接用。但按钮的 `variant` 加 `"surface"` 一档就够，不要再加 `"glass"` / `"gradient"`。`size` 只有 `sm` / `md` / `lg`，与 `control_height_sm` / `control_height` 的既有档位对齐。

### F6 默认容量不是「8 项」

提案建议默认 8 项以内。按现行 token 算是：`ring` 几何上能放 12、`pie` 上限 8、`compact` 上限 6。所以「8」只在 `pie` 形态是硬上限，「12」是 `ring` 的上限。

结论：容量由几何与形态共同决定，`menu.capacity()` 是唯一答案。`docs` 里写「默认建议 4–8 项」是**使用建议**，不是实现约束；实现约束是容量抛错。两者不混写。

### F7 桌面级悬浮：顶层窗口 + 纯 Qt

提案把「桌面级悬浮」列成 0.8.x 的扩展。`FloatBall` 确认已经是 `FramelessWindowHint | Tool | StaysOnTopHint` 的顶层窗口。

两次实测的结论变化值得记录：第一次以为必须手写 `WS_EX_NOACTIVATE` + 拦截 `WM_MOUSEACTIVATE`，`FloatBall` 缺这两条所以点它会抢前台。第二次发现 `Qt.WindowType.WindowDoesNotAcceptFocus` 一条标志就够，Qt 内部正是指上 `WS_EX_NOACTIVATE` 并处理 `WM_MOUSEACTIVATE`。**零 ctypes**。详见 [08](08-desktop-floating.md)。

结论：

1. **`FloatingButton` 仍是子控件**（F8 不变），窗口内悬浮的模型不改。
2. **桌面级悬浮作为独立类 `DesktopFloatIcon` 进 0.8.0**：顶层窗口形态，`FloatBall` 不动、语义不变，两者并存。理由见 [01 §6](01-positioning.md)。
3. `FloatBall` 顺带补一个标志（`WindowDoesNotAcceptFocus`），修掉它点一下抢前台的老毛病。一行改动。

待确认：把桌面级悬浮纳入 0.8.0 会扩大范围（多一个公开类 + 位置持久化 + 角标 + 展开面板）。若不同意，退回「只修 `FloatBall`，桌面级排到 0.8.x」。

### F8 `FloatingButton` 只做子控件

见 [02 §2](02-architecture.md)。一个类同时装「子控件」和「顶层窗口」两种寿命，宿主销毁路径上必然出现 `_host_open` 这类分支。`FloatBall` 里已经有那段代码，注释也写了为什么不能同步 `hide()`。不要把这个复杂度复制进新类。

### F9 按住—移动—释放整个移出 0.8.0

提案把它列为「实验性功能，不影响普通点击模式」。它需要：鼠标按下时抓取、跨控件持续跟踪、松开时的位置判定、以及与 `Qt.Popup` 自动关闭的协调。这四条都会直接改状态机的核心，做不到「互不影响」。

结论：放到阶段六，单独写需求。

### F10 `dismiss_on_outside_click` 是保留参数，但默认行为由 `Qt.Popup` 给出

`Qt.Popup` 本身就负责「点外部关闭」。参数存在的意义是**允许关掉**（某些画布场景里希望轮盘在点画布时保持）。默认 `True`，实现上是「为 `False` 时额外装一个事件过滤器挡掉自动关闭」。

### F11 右下角归属：Toast 让位（已决）

2026-11-25 定稿。见 [04 §6](04-visual-spec.md)：`FloatingButton` 占右下角，`ToastHost` 抬底边。会影响 `ToastHost` 的既像素，必须写进 CHANGELOG 并补两个测试。

### F12 `name` 是持久化主键，缺省从图标派生

2026-11-25 定稿。`FloatingButton(host, name="assistant")` 的 `name` 同时是 `floats.json` 的键与无障碍名来源。一个窗口多个悬浮件时，没有 `name` 就无法稳定恢复。

不传或传空时从 `icon` 派生并加去重序号（`spark`、`spark-2`），序号按同一宿主已注册的件算。文档仍然要求显式传，因为图标名会变。细节见 [05 §2.1](05-api-contract.md)。

## 2 与提案的逐条对照

| 提案里的说法 | 本规范的处理 | 原因 |
| --- | --- | --- |
| 「不要把两个组件当成两个控件，要建一套浮动交互基础设施」 | 采纳，但基础设施只有两层：动作 + 位置/边界 | 再往上就是「浮动框架」，会把页面布局也拖进来 |
| `psi6/core/actions.py` | 改为 `psi6/ui/actions.py` | F1 |
| 四个 overlay 模块 | 合并为 `overlay.py` + `position.py` | F2 |
| `RadialMenu` 拆五个文件 | 四个：`layout` / `radial_menu` / `radial_controller` / `radial_painter` | F2 |
| `Action` 类 | `ActionSpec` + `ActionStore` | F3 |
| 统一 `variant` / `size` / `elevation` / `animation` | 去掉 `elevation`；`animation` 用 `animation: bool = True` | F4 |
| 默认 8 项以内 | 容量由几何算，`pie` 上限 8 | F6 |
| 三种轮盘形态 `Ring` / `Pie` / `Compact` | 采纳，`compact` 同时是尺寸档 | — |
| 三种悬浮模式 Icon / Expandable / Dock | 采纳前两种。`Dock`（贴边收缩成工具条）需要停靠与溢出，放到 `FloatingToolbar`，本版不做 | 范围 |
| 「FloatingButton 负责入口，RadialMenu 负责选择，两者不互相依赖」 | 采纳，写进 catalog 与测试 | — |
| 「不要做成全局单例」 | 采纳：`host` 必填，`OverlayManager` 按窗口懒创建 | — |
| 「RadialMenu 可独立使用」 | 采纳：只需要 `parent`，不需要宿主上有 `FloatingButton` | — |
| 「不要过早承诺桌面级悬浮」 | 更进一步：桌面级已经有了（`FloatBall`），本版不复刻 | F7 |
| 按住—移动—释放作为实验功能 | 移出 0.8.0 | F9 |
| 测试矩阵（布局 / 边界 / 子菜单 / 键盘 / 拖动 / 吸附 / 多显示器 / 生命周期 / DPI / 性能） | 全部保留，补了「回调抛异常仍关闭」「焦点归还」「主题切换时已打开」「既有 `FloatBall` 测试不改」 | 见 06 |
| Catalog 要写用途、事件、状态、组合、限制、示例 | 0.8.0 只做「用途 / 何时用 / 不要用于」的互指 + 一条组合限制说明；结构化的事件与状态字段留给 0.9.0 | 0.7.0 已经把 catalog 扩展推给 0.9.0，这里不插队 |
| 先出规范再编码 | 采纳：本文档集就是这一步 | — |

## 3 已决项

2026-11-25 三项全部拍板，可以进入阶段二：

1. **D1 版本主题**：0.8.0 = Floating Interaction。ADR 0002 已改写，原清单顺延到 0.8.x，「统一命令模型」由 `ActionSpec` / `ActionStore` 结清。
2. **D3 右下角**：归 `FloatingButton`，`ToastHost` 抬底边让位。实现细节见 [04 §6](04-visual-spec.md)。
3. **D5 `name` 默认值**：从 `icon` 派生并去重（`spark`、`spark-2`），文档仍要求显式传。见 [05 §2.1](05-api-contract.md)。

## 4 仍然开放

- **D4 `FloatBall` 是否长期合并**：已决不在 0.8.0 做（[01 §6](01-positioning.md)），但 0.8.x 之后是否合并仍开放，需要单独迁移方案。
- **阶段六的四项**：按住—移动—释放、桌面级 `FloatingButton`、`FloatingToolbar`、多组悬浮工具与跨应用显示。各自单独立需求，不在这份文档里承诺。
