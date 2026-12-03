# 04 视觉规范

继续用 0.7.0 的语言：石墨铜、暖白表面、克制阴影、没有玻璃拟态。这里只写**这两个组件与既有控件不同**的地方。

## 1 与 0.7.0 的关系

- 不新增配色角色，不新增 token 字段。
- 表面与边沿用现有角色：浮层用 `color_elevated`，边用 `color_control_border`（空则 `color_border`），文字 `color_text` / `color_muted`，主色 `color_primary`，危险 `color_danger`，禁用 `color_disabled`。
- 圆角：轮盘的项用「圆形或整条扇区」，不用 `radius`；悬浮按钮是正圆，半径 = 边长 / 2。展开面板的项仍是正圆。
- 阴影：两者都允许一层轻投影，参数与 `Card(elevated=True)` 一致（模糊 16、向下 2、透明度 40 左右的深色）。**不允许**再加第二层、不允许发光。

## 2 两个组件的差异

不要把它们做成同一个样子。它们承担的注意力不同。

| 维度 | `RadialMenu` | `FloatingButton` | `DesktopFloatIcon` |
| --- | --- | --- | --- |
| 出现 | 短暂，用户召唤 | 长期，静止 | 长期，静止 |
| 背景 | 暖白半透明浮层 | 实色 | 实色，默认 `surface` |
| 形状 | 圆形项 / 扇区 | 正圆 | 正圆 |
| 阴影 | 明显一层 | 轻一层（16/2/40） | 重一层（20/3/55） |
| 图标 | `icon_size`（16） | 20～24，按尺寸档 | 20～24，按尺寸档 |
| 主要交互 | 悬停选中 | 悬停、按下、拖动 | 悬停、按下、拖动 |
| 强调 | 选中项主色描边与底 | `solid` 用主色底 | 默认 `surface`，避免抢前台应用注意力 |

不要给轮盘加粗分隔线、不要给悬浮按钮加渐变。区分靠间距、底色和选中态。

## 3 RadialMenu

### 3.1 项

| 状态 | 底 | 边 | 图标 | 文字 |
| --- | --- | --- | --- | --- |
| 默认 | `color_elevated` | `color_control_border` 1px | `color_text` | `color_muted` |
| 悬停 / 选中 | `color_selected` | `color_primary` 1px | `color_primary` | `color_text` |
| 按下 | `color_pressed` | `color_primary` 1px | `color_primary` | `color_text` |
| 禁用 | `color_bg` | `color_border_subtle` | `color_disabled` | `color_disabled` |
| 危险（选中时） | `color_selected` | `color_danger` 1px | `color_danger` | `color_danger` |
| 勾选（`checked`） | 同默认 | 同默认 | `color_primary` | 在文字右侧画一个 `check` |

- 选中态**不缩放**图标，不改项尺寸。`ring` 形态允许未选中项不透明度 0.85，选中项 1.0 —— 这是唯一允许的整体弱化。
- 标签放图标下方，`font_size_sm`，最多两行，超出用省略号。`variant="compact"` 不画标签。
- 危险项不画红底，只画红图标 + 红文字；避免误点。

### 3.2 中心

- 半径 `center_size / 2`（modern 32）。
- 默认显示 `title`（`font_size_sm`，`color_muted`），没有标题时显示 `grid` 图标或留空。
- 悬停某项时，中心换成该项的 `tooltip` 短句（最多一行，超出省略）。
- 子菜单里中心显示「返回」图标 + `←`，可点。
- 中心**没有**底和边（透明），只在按住—移动—释放这类模式里画一圈 `color_border_subtle` 提示可取消。

### 3.3 背景

- `ring` / `compact`：不画整块底盘，项之间的空隙就是背景。这样更像桌面工具，不像网页弹层。
- `pie`：扇区之间留 1px 的 `color_bg` 缝隙，不画扇形描边。
- 整个窗口的圆形范围外完全透明（`WA_TranslucentBackground`）。不要为了"好看"在圆外画一圈半透明模糊 —— 这是 0.8.0 明确不做的玻璃拟态。

## 4 FloatingButton

### 4.1 变体

| variant | 底 | 图标 | 用途 |
| --- | --- | --- | --- |
| `solid`（默认） | `color_primary` | `color_on_primary` | 主入口（AI 助手、开始） |
| `surface` | `color_elevated` | `color_text` | 次要入口（工具、状态） |

- 悬停：`solid` 用 `color_primary_hover`，`surface` 用 `color_hover`。不改尺寸，不加位移。
- 按下：`color_primary_pressed` / `color_pressed`。
- 拖动中：与悬停同色，**不加**额外的投影，不放大。
- 禁用：`color_bg` 底 + `color_border_subtle` 边 + `color_disabled` 图标，整体不透明度 0.6。
- 一个窗口里**最多一个** `solid`。多个并列时，其余必须是 `surface`。这是规范，不是实现能拦的事，写进 `catalog` 的「不要用于」。

### 4.1b DesktopFloatIcon 的额外规则

桌面图标没有窗口表面作背景，它直接压在别人的程序上，所以克制更严：

- **只用 `solid` 或 `surface`，不加第三种。** 桌面图标已经足够显眼，不需要再区分。
- **默认是 `surface`**，不是 `solid`。理由：页内 `FloatingButton` 用 `solid` 表达「本窗口的主入口」；桌面图标不属于任何窗口，用实心主色会抢走前台应用的注意力。用户显式要「这就是我的工具」时才用 `solid`。
- **禁用态不用半透明。** 半透明会让底下的程序透上来，看起来像 bug。改用实色：`color_bg` 底 + `color_border_subtle` 边 + `color_disabled` 图标，完全不透明。
- **阴影更重一层**：桌面图标漂浮在任意内容上，需要比页内更明显的边界。模糊 20、向下 3、透明度 55（页内是 16 / 2 / 40）。
- 不画投影给 `click_through=True` 的图标。它只是提示，不该看起来可点。

### 4.2 Badge

- 圆点：直径 `space_sm`（8），`color_danger`，压在右上角，中心距控件边缘 `space_sm / 2`。
- 计数：胶囊，高 `font_size_sm + 4`，左右内边距 `space_sm / 2 + 2`，最小宽度等于高度（个位数是正圆）。底色 `color_danger`，字 `color_on_primary`，`font_size_sm`。
- 超过 99 显示 `99+`。
- Badge 不改控件尺寸（见 [03 §4.3](03-geometry-and-state.md)）。

### 4.3 Loading

- 与 `set_loading(button, ...)` 一致：用旋转圆弧替换图标，底和边保持不变，点击被挡住。
- 圆弧颜色跟随该变体的图标色。`reduced_motion` 时静止。
- 不改尺寸、不换变体、不弹 Toast。

### 4.4 展开面板

- 每项是直径等于按钮的圆，间距 `space_sm`，`surface` 变体（跟随按钮的 `variant`）。
- 项的标签：默认只在悬停时用 Tooltip 显示，不画常驻文字，避免一排圆点带一堆字。
- 打开时从按钮方向依次错开 30ms 出现（`reduced_motion` 时同时出现）。
- 面板本身**没有**底板，只有逐个圆。

## 5 尺寸表

「形态」指 `variant`，「密度」指主题的 `style`。两者不是一回事：`compact` 形态在两种密度下都存在。

| 项 | modern 密度 | compact 密度 |
| --- | --- | --- |
| 轮盘项 | 48 | 40 |
| 轮盘半径 | 112 | 93 |
| 轮盘中心 | 64 | 53 |
| `compact` 形态的项 / 半径 / 中心 | 36 / 72 / 44 | 30 / 60 / 37 |
| 悬浮按钮 `sm` / `md` / `lg` | 40 / 48 / 56 | 33 / 40 / 47 |
| 图标（轮盘 / 悬浮） | 16 / 20 | 14 / 17 |
| 吸附间距 | `space_md`（12） | `space_md`（8） |
| 展开项间距 | `space_sm`（8） | `space_sm`（4） |

compact 密度列是按 `metrics_scale()` 的比值（约 0.83）乘出来的期望值，用来做断言；代码里只有 modern 一组常量，其余都由 `metrics_scale()` 算。不要在代码里写第二组常量。

`metrics_scale()` 的比值是 `control_height` 的比：30 / 36 ≈ 0.833。上表的 93 / 53 / 40 / 33 都是 `round(值 × 0.833)`，测试用同一个函数算期望，不手抄数字。

## 6 已决 D3：右下角归 `FloatingButton`，Toast 让位

2026-11-25 定稿。`FloatingButton` 的默认锚点是右下角；`ToastHost` 检测到同宿主有浮动件时，把底边抬到浮动件上方。

实现要点（写进 `toast.py` 时照这个来）：

- `ToastHost._place()` 现在是 `y = host.height() - needed - margin - status_h`。改成再减 `reserve_bottom`。
- `reserve_bottom` 由 `OverlayManager.reserved_bottom(host)` 给出：所有已注册且可见的浮动件的「底部上沿到宿主底边」的最大值，再补 `space_sm` 间隔。没有 `OverlayManager` 时为 0。
- 不要在 `toast.py` 里直接 `import` `FloatingButton`：`toast` 是被 `app_shell` 等模块广泛导入的基础件，反向依赖会拉出循环。`OverlayManager` 只读宿主属性 `psi6OverlayManager`（[02 §8](02-architecture.md) 已定的缓存键），`toast` 用 `getattr` 取，取不到就当 0。
- 只在 `ToastHost.push` 与宿主 `Resize` 时重算；浮动件移动结束时由 `OverlayManager` 主动调一次 `host.toast_host.relayout()`（没有该属性就跳过）。

这条会改 `ToastHost` 的既像素，属像素级行为差异，必须写进 CHANGELOG，并在 `tests/test_toast.py` 增加两个用例：有浮动件时底边抬高、无浮动件时与原位置一致。

## 7 焦点

- 轮盘自身不画焦点环（它是弹出层，整个窗口就是焦点范围）；当前项的高亮承担"焦点在哪"的表达。
- 悬浮按钮默认 `NoFocus`。需要键盘路径时由调用方用 `ShortcutBook` 或命令面板，不给它加焦点环 —— 一个 48px 的圆上套 2px 环会很难看，也不符合 0.7.0 对自绘控件焦点的处理。
- `focus_ring=True` 对这个组件不生效，写进文档。

## 8 动效

| 动作 | 时长 | 曲线 |
| --- | --- | --- |
| 轮盘打开 | `motion_ms`（220） | `emphasized`，从 0.85 缩放到 1.0 |
| 轮盘关闭 | `motion_fast_ms`（160） | `exit`，缩到 0.9 并淡出 |
| 子菜单下钻 | `fast` | `in_out` |
| 吸附 | `fast` | `enter` |
| 展开 / 收起 | `fast` | `enter` |

上限 180ms 的打开动画在这个主题里就是 `motion_ms`。不要为了"更跟手"在代码里写 120 —— 时长只从 token 取，感觉慢就改 token。

`reduced_motion`：全部直接到位，`about_to_show` / `hide` 照发。

## 9 与 0.7.0 的检查清单

- 没有新增十六进制字面量。颜色只在绘制时从 `token_color()` 读。
- 没有在 `apply.py` 里新增 QSS 规则（这些控件全自绘）。
- 没有新增圆角字面量：正圆用 `side / 2`，扇区用路径。
- 对比度：`color_on_primary` 在 `color_primary` 上、`color_text` 在 `color_elevated` 上都已经在 0.7.0 验过。Badge 计数用的「`color_on_primary` 压在 `color_danger` 上」也已经存在：`psi6/theme/diagnose.py` 里那条 `("危险按钮文字", "color_on_primary", "color_danger", 4.5)` 就是它。**不新增配对**，Badge 直接复用这条诊断。

## 10 与 `FloatBall` 的视觉一致

`FloatBall` 的圆标是「表面色 + 边 + 居中图标」，`FloatingButton` 的 `surface` 变体是同一套。差别只在尺寸与投影。

- 两个都出现在同一窗口、同一屏时，不要一个 `solid` 一个 `surface` 混着放，让用户分不清谁是应用级、谁是页内级。
- `FloatBall` 的短状态点（右下角 `color_primary` 圆点）与 `FloatingButton` 的 `color_danger` 红色 Badge 是两套语义：前者是「有状态」，后者是「有未读」。不要为了统一而把 `FloatBall` 的点改成红色。
