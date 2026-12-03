# 0002：版本路线与验收门禁

## 定位

psi6 是面向 AI Agent 的 Python 桌面应用 SDK：统一的应用运行时、设计系统、后台任务，加上**可机器验证的开发规范**。最后一条把它和「带主题的 PySide6 封装」区分开。

## 原则

- 不做 PySide6 的第二套封装。Qt 已经提供的窗口、控件、模型视图和事件系统，不另起同义包装类。
- Agent-first 不是附带一份 Skill。组件要能被发现，规范要能被机械检查，示例要能被执行，错误要能被暴露。
- 每项能力由真实应用验证。发布门禁包含真实应用，不只看仓库内示例。
- 不引入大型服务框架、远程任务调度、DAG 引擎、自定义渲染系统。真实应用提出共同需求时再评估。

## 路线

### 0.4.1：设计系统收尾

调色板重调，新增 `Mono` / `Obsidian` / `Pine` / `ModernDark` / `CompactDark` 内置主题。勾选框与单选框指示器补全，QSS 图标改逻辑尺寸 SVG。150% 缩放用 `QT_SCALE_FACTOR` 离屏复现法验收。0.4.x 到此为止，不再加码。

### 0.5.x：Agent 闭环与真实验证

主题不是运行时整合——`App` 生命周期、配置、单实例、托盘、退出收尾已经完成。本段做五件事：

- **组件索引**：`psi6.ui` 控件的机器可读清单（名称、构造参数、适用场景），Agent 不读源码就能选对控件。
- **规范检查器**：AST 级检查 SKILL.md 的禁令（业务代码 `QFileDialog`、手写 `QThread`、散落 QSS），并入模板 `--check`。模板从「能跑」升级为「写得对」。
- **小块补全**：操作日志用 `LogJournal` 落盘（`submit(..., journal=)`，后台线程写 JSON 行）；旧配置用 `ConfigMigrations` 按版本迁移后再校验。
- **主题运行时收尾**：`base = "auto"` 跟随系统、`remember_theme` 记住选择、字体 token 进 `QApplication.setFont`、自绘控件跟随主题重画。
- **主题设计契约**：状态色 token（悬停/按下/选中）统一推导并接入 QSS，对比度诊断覆盖语义文字配对，`python -m psi6 theme` 提供可机器读取的检查结果。只补契约，不扩色板，也不做整套新皮肤。

门禁：一个真实应用用已发布的 psi6 构建并发布；CI 在 Windows / Ubuntu / macOS 三平台真实跑绿。

### 0.6.x：Modern Desktop Workbench

运行时保持为基础设施。这一段做一套旗舰视觉语言、工作区壳、可排序的结果表和带分组的表单，并用文件批处理、数据检查、高密度工作台三个原型审定。色板在真实窗口通过之前不冻结。详见 [0003-workbench.md](0003-workbench.md)。

任务观测、结果管理和发布前检查仍按真实应用的反馈补。任务依赖和持久化队列只有需求明确时才加入。打包仍交给 `pyside6-deploy`。

### 0.7.0：Visual Foundation

不推倒 0.6.0 的运行时和控件。这一版只把已有控件做成同一套可验收的桌面视觉语言：审定并冻结旗舰色板、补齐 token 语义、焦点环按 D5 默认关闭、状态矩阵、设计工作台和真实窗口截图。不在这一版按组件清单新增控件。需求与阶段门禁见 [0.7.0 Visual Foundation](../plans/0.7.0-visual-foundation.md)。

0.8.0 做浮动交互，0.9.0 才做 Agent 的视觉检查与设计指导。两者都不是 0.7.0 的施工范围。

### 0.8.0：Floating Interaction

不补「控件清单齐不齐」，先补一类不属于页面布局的组件：光标处的命令轮盘（`RadialMenu`）、窗口内的常驻悬浮入口（`FloatingButton`）、桌面常驻悬浮图标（`DesktopFloatIcon`），以及它们共用的动作层（`ActionSpec` / `ActionStore`）和位置/边界基础（`OverlayManager` + 纯函数 `position`）。

定位是「同一套浮动组件既能被 Agent 正确挑中，也能在真实鼠标与真实多显示器上不出错」。桌面级悬浮用**纯 Qt 实现**：一条 `Qt.WindowType.WindowDoesNotAcceptFocus` 就做到「点击不抢焦点」，不需要手写 Win32；`FloatBall` 保持独立语义（应用存在感），本版只补它漏掉的那条标志。

轮盘的绘制与命中测试共用同一份 `RadialLayout`，容量由半径与周长算出并被形态上限压住，屏幕边缘打开时只平移不缩放。按住式（`HeldRadial`）让它变成「按住—甩方向—松手」的效率工具，贴边工具条（`FloatingToolbar`）覆盖「多个入口常驻」。

`RadialMenu` 与 `FloatingButton` / `DesktopFloatIcon` 之间不互相依赖；`ActionStore` 同时喂给轮盘、悬浮组件、右键菜单和命令面板，禁用改一处生效多处。三个浮动件的分工写进 catalog 并由测试断言。

原 0.8.0 清单（`TreeTable`、`PropertyInspector`、可编辑网格、冻结列、范围复制）顺延到 0.8.x 切片，顺序按真实应用需求排。其中「菜单与快捷键的统一命令模型」由本版的 `ActionSpec` / `ActionStore` 承接并结清。

按住—移动—释放（`HeldRadial`）与贴边工具条（`FloatingToolbar`）已在 0.8.0 落地。自由停靠、分组折叠、溢出菜单、多组工具管理器、全局热键与跨应用窗口跟随仍不进 0.8.0，每一条都要单独写需求。需求与阶段门禁见 [0.8.0 Floating Interaction](../plans/0.8.0-floating-interaction.md)。

### 1.0：稳定平台

核心 API 冻结，迁移策略明确，跨平台边界写清，持续支持多个不同类型的真实桌面应用。

## 门禁说明

版本号是阶段划分，不是时间表。任何一段的验收条件没达到，就继续做，不提前宣布完成。跨平台验证和真实应用验证不是可选项：CI 不绿不发次版本，真实应用没跑过不进 1.0。
