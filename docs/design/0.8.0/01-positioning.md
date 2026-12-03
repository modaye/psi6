# 01 定位

0.8.0 最容易出的错不是画不好，是**选错件**。下面五个东西都「浮在内容上」，职责不重叠。

## 1 五个对象

| 对象 | 出现时机 | 活多久 | 归属 | 典型用途 |
| --- | --- | --- | --- | --- |
| `FloatBall` | 应用启动后常驻 | 进程级 | 桌面（顶层窗口） | 主窗口藏起来以后还能把它叫回来 |
| `DesktopFloatIcon` | 应用启动后常驻 | 进程级 | 桌面（顶层窗口） | pinpix 式工具入口：截图、贴图、录屏、AI 助手 |
| `FloatingButton` | 页面建立后常驻 | 宿主窗口级 | 宿主窗口内部（子控件） | 页内快捷入口，随窗口移动 |
| `RadialMenu` | 用户主动触发 | 毫秒到几秒 | 弹出层，不占布局 | 光标附近的快速命令 |
| 右键菜单 `build_menu` | 右键 | 秒级 | 弹出层 | 与「这个对象」绑定的操作 |

## 2 四句话

写进 `catalog` 的「不要用于」栏，并由测试断言文字里点名对方：

1. **`FloatBall` 是应用存在感，`DesktopFloatIcon` 是工具入口。** 前者只回答「主窗口在哪，怎么叫回来」；后者承载「截一张图」「贴上去」「叫出助手」这类业务动作。两者可以同时存在，不要互相替代。
2. **`DesktopFloatIcon` 是桌面级，`FloatingButton` 是窗口级。** 前者独立于主窗口、最小化后仍在、点击不抢焦点；后者是宿主的子控件，随宿主移动和销毁。需要「主窗口关掉后还在」时用前者，不要给后者加置顶标志。
    20|3. **`RadialMenu` 是命令选择器，`build_menu` 是对象操作菜单。** 轮盘服务「离鼠标最近的一小组动作」，要求少（4～8 项）、方向稳定、可肌肉记忆；右键菜单服务「这个行 / 这个节点 / 这个页签上能做什么」，可以长、可以分组、可以互斥。
4. **`FloatingButton` 不是「页内普通按钮」。** 页内操作放 `primary_button` / `IconButton` / `ToolBar`。悬浮件会遮挡内容，只有「需要随时可达、且不该占布局」时才用。

## 3 决策树

```
需要在主窗口关掉 / 最小化后仍然可见吗？
├─ 是
│  ├─ 它要「把主窗口叫回来」吗？
│  │  ├─ 是 → FloatBall（App.run(float_ball=True) 已经接好）
│  │  └─ 否 → DesktopFloatIcon（截图、贴图、录屏、助手这类工具入口）
│  └─ 都要 → 两个都建：FloatBall 管窗口，DesktopFloatIcon 管工具
└─ 否
   ├─ 需要常驻在画面上、能拖动、会遮挡内容吗？
   │  ├─ 是 → FloatingButton（宿主的子控件，随窗口走）
   │  └─ 否 → 用页面里的普通按钮（primary_button / IconButton / ToolBar）
   └─ 是「用户在某个位置想快速下一个命令」吗？
      ├─ 光标位置、4～8 项、要肌肉记忆 → RadialMenu
      └─ 绑在具体对象、项数多、要分组 → build_menu / attach_context_menu
```

## 4 与既有实现的关系

- **`FloatBall` 只补一个窗口标志**：`Qt.WindowType.WindowDoesNotAcceptFocus`，修掉「点一下抢前台」。其余不动，`tests/test_float_ball.py` 既有 6 例一个字都不改仍要通过。实测依据见 [08](08-desktop-floating.md)。
- **`DesktopFloatIcon` 是新类，与 `FloatBall` 并存**。它复用拖动阈值、`grabMouse`、屏幕夹取三段算法（抽到 `floating/drag.py`），但不共享生命周期判断。
- **`FloatBall` 的 `set_status` / `add_action` 语义**（右键菜单里追加一项）与 `DesktopFloatIcon` 的 Badge / 展开面板是两种东西：前者是「应用层的少数几个开关」，后者是「一组带状态的动作」。不要为了统一而把两者合并成一个类。

## 5 已决 D1：0.8.0 = Floating Interaction

2026-11-25 定稿。0.8.0 接管版本主题，改为 Floating Interaction；ADR 0002 已同步改写。

- ADR 0002 原清单（`TreeTable`、`PropertyInspector`、可编辑网格、冻结列、范围复制）顺延到 0.8.x 切片。
- 其中「菜单与快捷键的统一命令模型」由本版的 `ActionSpec` / `ActionStore` **承接并结清**，不再单列。
- 0.8.0 的验收看 FI-01～FI-09，不看「控件清单齐不齐」。

理由：浮动组件是一套会互相咬合的基础设施（窗口模型、拖动、位置、边界），单独成一版才能验收干净；塞进大杂烩版本时，验收会被「控件齐不齐」带偏。

## 6 已决 D2：`FloatBall` 不并入新类

2026-11-25 定稿。`FloatBall` 保持独立，`DesktopFloatIcon` 是另一个类，两者只共用拖动与夹取算法。

理由：`FloatBall` 的语义是「应用存在感 + 切回主窗口」，`DesktopFloatIcon` 是「工具入口」。让一个类同时装两种语义和两种寿命，宿主销毁路径上会出现两套分支，正是 `FloatBall._on_host_destroyed` 里那段「不能同步 `hide()`」补丁的来源。合并若要做，单独立迁移。
