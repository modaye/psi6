# 06 测试矩阵与验收

这一类组件的失败不在颜色上，在「点一下变成拖」、「窗口角落打开被裁」、「宿主销毁后崩」。所以测试以**几何与生命周期**为主，截图只验视觉。

## 1 单元测试

全部跑在 `QT_QPA_PLATFORM=offscreen`（`tests/conftest.py` 已经设好），不需要真实屏幕。

| 文件 | 覆盖 | 关键断言 |
| --- | --- | --- |
| `tests/test_actions.py` | `ActionSpec` / `ActionStore` | key 为空抛错；重复 key 替换不重复；`changed` / `triggered` 各发一次；`set_checked` 在非 checkable 上抛错；`trigger` 在禁用时不调回调；`menu_actions()` / `commands()` 字段映射正确 |
| `tests/test_floating_position.py` | `position.py` 纯函数 | 四边 `place()` 表驱动；`offset` 0 / 0.5 / 1 的落点；窗口变窄后 `offset=1` 仍贴边；`nearest_edge` 四角判定；`clamp` 在宿主小于控件时返回居中；非法 `Anchor` 被 `set_state` 跳过 |
| `tests/test_floating_button.py` | 组件 | 点击不误判拖动（移动 3px 仍发 `clicked`）；`startDragDistance()` 以上才拖；四边吸附后 `anchor()` 正确；`set_state` 往返；Badge / Loading 不改 `size()`；禁用不触发；宿主 `resize` 后仍在 `bounds()` 内；宿主销毁不抛；`expandable=True` 时点开/点外收起/拖动自动收起；展开方向越界时翻转 |
| `tests/test_radial_layout.py` | `layout.py` 纯函数 | 4 / 6 / 8 / 12 项的槽位角度与中心点；奇数项在 12 点方向有一项；`capacity()` 随半径与间距变化；`compact` 变体容量 6；命中测试：命中项 / 中心死区 / 环外空白；径向容差 |
| `tests/test_radial_menu.py` | 组件 | `popup_at` 后 `is_open()`；四角打开后自身矩形完全落在 `screen().availableGeometry()`；中心死区内 `selected_key()` 为 `None`；方向键选中最近扇区；Enter 触发 `triggered`；Esc 关闭且焦点回到打开前的控件；子菜单进出不关闭；回调抛异常仍关闭；超容量抛错；嵌套第二层抛错；`about_to_show` 只发一次 |
| `tests/test_overlay_manager.py` | `OverlayManager` | 每窗口单例；`bounds()` 扣掉间距与状态栏；`restack()` 只抬浮动件、不压 `BusyOverlay` / `ToastHost`；宿主 `Resize` 后重算；宿主销毁后不再响应信号 |
| `tests/test_desktop_float_icon.py` | 桌面图标 | 窗口标志含 `WindowDoesNotAcceptFocus`；无 host 参数；拖动阈值判定；位置按屏幕工作区往返；Badge / Loading 不改 `size()`；`click_through` 与 `draggable` 同时为真抛错；主窗口关闭后仍 `isVisible()`；`place_default()` 落在主屏右下角 |
| `tests/test_desktop_float_native.py` | 原生样式位（**仅 Win32**，非 Windows 整文件 skip） | `WS_EX_NOACTIVATE` 位被置上（只读断言，证明 Qt 已代劳）；`SetWindowDisplayAffinity` 失败时返回 `False` 且不抛；调用两次不重复打日志 |

## 2 必须保留的既有测试

| 文件 | 为什么 |
| --- | --- |
| `tests/test_float_ball.py`（既有 6 例） | 共用拖动逻辑后**既有用例不允许改一个字**；新增焦点用例追加在本文件末尾 |
| `tests/test_catalog.py` | 新增四条 `_USAGE` 后仍全覆盖 |
| `tests/test_contracts.py` | `psi6` 根包仍不导出这些控件 |
| `tests/test_toast.py` | D3 已定为 Toast 让位，必须新增两个用例：有浮动件时底边抬高、无浮动件时与原位置一致 |
| `tests/test_theme.py::test_no_magic_radii_or_font_offsets` | 新代码不进 `apply.py`，不受影响，但不能因为新增模块而放松 |

## 3 视觉验收

截图放 `docs/plans/audit-0.8.0/`，文件名带机器与缩放。每张都要能在 `kit` 的「浮动」页里重现。

### 3.1 必拍清单（100% 缩放）

| 编号 | 场景 | 看什么 |
| --- | --- | --- |
| R1 | 轮盘 4 项，屏幕中心 | 槽位对称、中心文字、无多余边线 |
| R2 | 轮盘 8 项 | 项间距均匀、标签不重叠 |
| R3 | 轮盘 12 项 | 最密档仍可读、不裁字 |
| R4 | 轮盘在左上角 | 中心被平移到屏幕内，环不裁 |
| R5 | 轮盘在右下角（靠任务栏） | 不压任务栏可用区外 |
| R6 | 轮盘 `pie` 变体 6 项 | 扇区分隔 1px、选中扇区高亮 |
| R7 | 轮盘 `compact` 变体 6 项 | 只有图标，图标不裁 |
| R8 | 轮盘子菜单 | 中心显示返回、项换了一批 |
| F1 | 悬浮按钮 `solid` 默认位 | 主色圆、图标居中、阴影一层 |
| F2 | 悬浮按钮拖动中 | 不变形、不放大 |
| F3 | 悬浮按钮吸附后（贴右边） | 与边距一致（`space_md`） |
| F4 | 悬浮按钮展开 4 项 | 方向正确、不越界 |
| F5 | Badge 计数 `9` / `99+` | 正圆 / 胶囊、不压图标 |
| F6 | Loading | 圆弧替换图标，尺寸不变 |
| F7 | 深色主题下 F1 + R2 | 无浅色残留、无发灰圆环 |
| D1 | 桌面图标 `surface` 默认位 | 不透明实色、阴影一层（比页内重） |
| D2 | 桌面图标悬停 | 底色变化，尺寸不变 |
| D3 | 桌面图标展开 4 项 | 方向正确、不越界 |
| D4 | 桌面图标禁用 | 实色禁用，**不半透明**（不透出底下程序） |
| D5 | 桌面图标压在记事本文字上 | 与背景有可见边界，不糊 |

### 3.2 必须但只能部分验证

| 场景 | 手段 | 记录怎么写 |
| --- | --- | --- |
| 150% 缩放 | `QT_SCALE_FACTOR=1.5` 离屏 + 真实 150% 屏幕 | 两者分开写。离屏只证明尺寸按逻辑像素算对，不改写「真实 DPI 已验证」 |
| 双显示器不同缩放 | 有硬件才拍 | 没有就写「未验证」 |
| 主窗口最大化 / 最小化 | 拍三张 | 最小化时悬浮件不可见，`FloatBall` 仍在 |
| 快速开合 50 次 | 脚本循环 + 断言 `len(QApplication.topLevelWidgets())` 不增长 | 数值写进记录 |
| **点桌面图标前台不变** | 记事本置于前台 → 点图标 → 读 `GetForegroundWindow()` | **必拍**。这是 `DesktopFloatIcon` 的核心验收，不能在离屏下验 |
| 主题切换时打开轮盘 | 打开状态下 `set_theme` | 应重绘或关闭，不允许留在旧色 |

## 4 门禁命令

发布 0.8.0 之前依次跑：

```powershell
uv run pytest
uv run ruff check src tests
uv run ruff format --check src tests
uv run mypy
uv run python -m psi6 check .
uv run python -m psi6 catalog --json
uv run python -m psi6 theme light --check
uv run python -m psi6 theme dark --check
uv run python -m psi6 kit
```

- `pytest` 全绿，新增用例不少于 55 条（本矩阵前八行合计）。
- `ruff` / `format` / `mypy` 全绿。
- `check .` 的 findings 数**不增加**。当前实测基线是 25 条（来自 `scripts/` 与既有示例，均在文档之外）；新增文件不得引入 PSI001/002/003/006。
- `theme --check` 对浅色和深色都无诊断。
- `catalog --json` 包含四个新名字，且 `catalog --json RadialMenu` 能正常输出参数。
- `kit` 的「浮动」页能打开，所有交互能点。

## 5 验收记录模板

每次审定写一条：

```
日期 / 机器 / 系统 / 缩放 / 显示器数
范围：FI-01 … FI-09 哪几条
通过：R1,R2,... / F1,...
问题：编号、现象、截图文件名、是否阻塞
未验证：项目与原因
结论：可发布 / 需返工
```

不写「看起来不错」。每条结论对应到 FI 编号。

## 6 反例清单

这些情况在验收里出现即视为不通过，不用讨论：

- 点悬浮按钮，鼠标抖 2px 就变成拖动。
- 轮盘在角落被裁掉一部分，或为了不被裁把半径缩小，导致同样 8 项在中心与角落尺寸不同。
- 关掉主窗口后还留着一个轮盘窗口。
- 两个 `FloatingButton` 在同一窗口互相盖住，且 `raise_()` 顺序每次不同。
- 换主题后圆环边缘残留旧颜色。
- 宿主销毁时抛 `RuntimeError: Internal C++ object already deleted`。
- 位置文件里留下绝对像素坐标。
- 用 `setEnabled(False)` 实现 Loading。
- 展开面板挡住按钮本身，导致无法收起。
- **桌面图标点一下把用户正在打字的程序推到后台**（`WindowDoesNotAcceptFocus` 漏了）。
- **桌面图标禁用时用半透明**，底下的程序透上来。
- 用 `ctypes` 手设 `WS_EX_NOACTIVATE` 代替 `WindowDoesNotAcceptFocus`（实测反而无效）。
