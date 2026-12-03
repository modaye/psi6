# 0.8.0 浮动交互规范

状态：阶段一规范稿。审定之前不动控件。

版本主题：Floating Interaction —— `RadialMenu`、`FloatingButton` 与它们共用的浮动层基础。

需求与阶段门禁在 [../../plans/0.8.0-floating-interaction.md](../../plans/0.8.0-floating-interaction.md)。

| 文档 | 内容 |
| --- | --- |
| [01-positioning.md](01-positioning.md) | 四个「浮起来的东西」各自的职责，以及选错的后果 |
| [02-architecture.md](02-architecture.md) | 模块、窗口模型、z-order、生命周期表 |
| [03-geometry-and-state.md](03-geometry-and-state.md) | 锚点位置模型、轮盘几何、两个状态机 |
| [04-visual-spec.md](04-visual-spec.md) | 尺寸、表面、状态通道、与 0.7.0 语言的关系 |
| [05-api-contract.md](05-api-contract.md) | 公开签名、信号、错误、catalog 条目 |
| [06-test-matrix.md](06-test-matrix.md) | 测试矩阵、截图清单、门禁命令 |
| [07-decisions.md](07-decisions.md) | 决策编号，以及和最初提案的逐条对照 |
| [08-desktop-floating.md](08-desktop-floating.md) | 桌面级悬浮图标：纯 Qt 方案、实测数据、完整配方 |

视觉语言继续用 [0.7.0](../0.7.0/README.md)。本版不新增配色、不新增内置主题、不新增公开 token 字段（`metrics_scale()` 已够用）。

**三个浮动件**：`FloatingButton`（窗口内子控件）、`DesktopFloatIcon`（桌面顶层窗口）、`RadialMenu`（光标处弹出层）。分工见 [01](01-positioning.md)。

冲突时以 [07-decisions.md](07-decisions.md) 为准。
