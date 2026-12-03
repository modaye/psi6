# 0.8.0 验收记录

## 2026-11-25 · 阶段二至阶段四（基础、FloatingButton、DesktopFloatIcon）

机器：Windows 11，2560×1440，100% 缩放，单显示器。PySide6 6.11.2，Python 3.13.9。

### 范围

- FI-02 动作层
- FI-03 浮动层基础
- FI-04 FloatingButton
- FI-06 DesktopFloatIcon
- `FloatBall` 焦点缺陷修复
- `ToastHost` 让位

未开始：FI-05 RadialMenu、FI-07 剩余项。

### 通过项

| 项 | 结果 |
| --- | --- |
| `test_actions.py` | 20 例通过 |
| `test_floating_position.py` | 42 例通过（含 `place` / `anchor_for` 往返） |
| `test_overlay_manager.py` | 11 例通过 |
| `test_floating_button.py` | 25 例通过（含「点 3px 仍算点击」） |
| `test_desktop_float_icon.py` | 24 例通过 |
| `test_desktop_float_native.py` | 4 例通过（需 `PSI6_REAL_INPUT=1`） |
| `test_toast.py` | 11 例通过（含两条让位用例） |
| 全量 `pytest` | 663 passed, 4 skipped |
| `ruff check` / `format --check` | 全绿 |
| `mypy` | 125 文件无问题 |
| `psi6 check src tests` | 24 条（基线 25，`float_ball.py` 消掉一条，无新增） |
| `psi6 theme light/dark --check` | 无对比度问题 |

### 关键行为实测（真实 Windows 平台）

`WindowDoesNotAcceptFocus` 确实落成 `WS_EX_NOACTIVATE`，并且点图标时
`GetForegroundWindow()` 不变、`clicked` 照常发出。这是 `DesktopFloatIcon`
存在的理由，已写入 `test_desktop_float_native.py`。

`WindowTransparentForInput` 让窗口完全不可命中：`WindowFromPoint` 命中别的窗口，
`enterEvent` 不触发，Tooltip 不显示。已写入文档作为已知取舍。

### 截图

浅色与深色各 7 张，位于本目录：

- `light-float-surface.png` / `dark-float-surface.png`
- `light-float-solid.png` / `dark-float-solid.png`
- `light-float-badge.png` / `dark-float-badge.png`
- `light-float-loading.png` / `dark-float-loading.png`
- `light-float-disabled.png` / `dark-float-disabled.png`
- `light-desktop-surface.png` / `dark-desktop-surface.png`
- `light-desktop-solid.png` / `dark-desktop-solid.png`

工作台整页：`kit-floating.png`、`kit-floating-expanded.png`。

### 过程中发现并修掉的问题

| 问题 | 处理 |
| --- | --- |
| 角标画在圆外被窗口边界裁掉一半 | 改为画在圆内右上角，留 3px 内缩 |
| 展开面板项全部叠在同一点 | 面板项不再夹到宿主边界；夹取会把多个项压到一个位置 |
| 按住按钮就折叠面板，导致第二次点击关不掉 | 按下只记状态，真的开始拖动才折叠 |
| `QWidget.actions()` 与 `ActionStore` 取动作的方法重名 | 改名为 `action_list()` |
| `motion.animate` 不接受 `QPoint`，位置动画类型不合法 | 新增 `slide_to`，走 `animate_value` 逐帧插值 |
| `toast` 用 `getattr` 取不到 Qt 动态属性 | 改 `host.property("psi6OverlayManager")` |
| kit 建页时就创建三个桌面图标，留下孤儿顶层窗口 | 改成点「显示」时才创建，并提供「收回」 |
| 真实鼠标用例混进默认套件，移动用户光标 | 加 `PSI6_REAL_INPUT=1` 显式开关 |

### 未验证

- 150% / 200% 缩放：本机 100%。`SetCursorPos` 吃物理像素、`geometry()` 是逻辑像素，
  高缩放下模拟点击需乘 DPR。真实用户拖动不受影响。
- 多显示器热插拔。
- macOS / Linux 上 `WindowDoesNotAcceptFocus` 的表现。
- 全屏独占程序下置顶图标是否可见。
- `WDA_EXCLUDEFROMCAPTURE`（截图排除）未实现，只在文档里留了可选位置。
