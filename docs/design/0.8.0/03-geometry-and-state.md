# 03 几何与状态

这一份是可以直接照着写测试的规格：所有数字都是**逻辑像素**，来自 token 或 `metrics_scale()`。

## 1 尺寸来源

不新增 token 字段。三个非 token 尺寸按 `metrics_scale()` 缩放（modern 密度为 1.0，compact 密度约为 0.83）：

| 名称 | modern 密度 | compact 密度 | 说明 |
| --- | --- | --- | --- |
| 轮盘半径 `radius` | 112 | 93 | 扇区中心所在圆的半径 |
| 轮盘中心直径 | 64 | 53 | 也是死区直径 |
| 轮盘项尺寸 | 48 | 40 | 命中区是边长 48 的圆角方 |
| 悬浮按钮 `md` | 48 | 40 | `sm` = 40 / 33，`lg` = 56 / 47 |

间距、图标、圆角分别取 `space_sm` / `icon_size` / `radius`，按现行主题走。禁止在这些数字上再乘一遍 DPR。

## 2 轮盘几何

### 2.1 槽位与容量

每个槽位占一个**等角**：`step = 360 / n`。项中心落在半径 `radius` 上，角度从 12 点方向（`-90°`）开始顺时针。

- `n` 为偶数：12 点方向是槽位边界，项对称分布在两侧。
- `n` 为奇数：12 点方向正好是一个项的中心。

容量由周长算出，不写死：

```
pitch    = item_size + space_sm
geometric = floor(2 * pi * radius / pitch)
capacity  = min(variant_cap, geometric)
```

`variant_cap`：`ring` 12、`pie` 8（扇区超过 8 条就看不清方向）、`compact` 6。

代入现行 token：

| 场景 | radius | item | space_sm | pitch | `geometric` | `variant_cap` | 实际容量 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| modern + `ring` | 112 | 48 | 8 | 56 | 12 | 12 | 12 |
| modern + `pie` | 112 | 48 | 8 | 56 | 12 | 8 | 8 |
| compact 密度 + `ring` | 93 | 40 | 4 | 44 | 13 | 12 | 12 |
| modern + `compact` | 72 | 36 | 8 | 44 | 10 | 6 | 6 |

容量是**算出来的上限，不是承诺**：主题把 `radius` 调小、或把 `space_sm` 调大，容量会降。所以「12 项一定放得下」只在默认主题成立，测试要用 `menu.capacity()` 断言而不是写死 12。超出容量 `add_action` 抛 `ValueError`，提示改用 `add_menu` 做子菜单。

### 2.2 三种形态

| variant | 命中方式 | 绘制 | 适用 |
| --- | --- | --- | --- |
| `ring`（默认） | 命中项是**圆角方块**，不连成环带 | 项之间留缝，靠间距分隔 | 通用 |
| `pie` | 命中项是**整条扇区**，从中心环到外沿 | 扇区填充铺满 | 方向明确、项少（4～6） |
| `compact` | 同 `ring`，尺寸更小 | 只有图标，无标签 | 高频 2～6 项 |

三种形态共享同一份 `RadialLayout`：`slots()` 返回 `[(index, center: QPointF, angle, path: QPainterPath)]`，绘制与命中都用它。

### 2.3 死区

中心圆半径 `center_size / 2`（modern 32）。命中测试顺序：

1. 落在中心圆内 → 无选中（`hovered` 为 `None`），中心显示标题或「松开取消」。
2. 落在某个槽位的命中路径内 → 选中该槽位。
3. 都不落 → 无选中。

`ring` 形态另外要求**径向容差**：距中心 `radius ± (item_size/2 + space_sm/2)` 之外不算命中，避免鼠标在远处仍然选中某一项。`pie` 形态没有径向容差，整条扇区都算。

### 2.4 边界修正

打开位置 `center` 通常就是鼠标位置。算完之后：

```
box    = 以 center 为中心、半径 (radius + item/2 + space_md) 的正方形
bounds = cursor_screen.availableGeometry()     # 注意：屏幕，不是宿主窗口
if box 超出 bounds 的任一边：
    center 沿该边平移，直到 box 完全落在 bounds 内
```

- **只平移，不缩放、不旋转**。角度和半径在任何位置都一致，肌肉记忆才成立。
- 平移上限：`center` 不得离开 `bounds` 内缩 `center_size/2` 的区域。
- 屏幕小于 `box` 时（极小分辨率）：半径退化为 `min(radius, bounds.width/2 - item/2)`，容量随之重算，若容量小于项数则抛 `ValueError` 而不是画重叠。
- 用的必须是**光标所在屏**的 `availableGeometry()`，不是主屏、也不是宿主所在屏。

验收要点：在四角、双屏交界处各开一次，环不外溢到别的屏。

### 2.5 子菜单

- 子菜单在**同一个窗口内下钻**：`RadialLayout` 换成子集的 slots，窗口位置与大小不变。
- 层级上限 2（父 + 子）。`add_menu()` 嵌套超过一层抛 `ValueError`。
- 中心区域在子菜单里显示「返回」；点击中心回到上一层，没有上一层时关闭。
- 下钻/返回的切换有 120ms 以内的过渡，减少动效时直接换。
- `about_to_show` 只在第一次打开时发，下钻不发。

## 3 轮盘状态机

```
Closed ──popup_at()──> Opening ──动画结束──> Open
Open ──hover 槽位──> Open（hovered 变化，不重开）
Open ──click 槽位──> Executing ──回调返回──> Closing ──> Closed
Open ──centre 点击 / Esc / Popup 失活 / 移出阈值──> Closing ──> Closed
Executing ──回调抛异常──> Closing（异常照常上抛给异常钩子）──> Closed
```

规则：

- `Closing` 之后才发 `about_to_hide`；重复调用 `close()` 幂等。
- `Executing` 期间不再接受新的选中或第二次执行（防双击触发两条命令）。
- 关闭原因不细分信号，需要时由调用方自己在回调里判断。
- 减少动效时 `Opening` / `Closing` 瞬间完成，但状态转移仍然发生（`about_to_show` / `about_to_hide` 照发）。

## 4 悬浮按钮几何

### 4.0 两种坐标参照

`FloatingButton` 与 `DesktopFloatIcon` 用同一套锚点模型，但参照系不同：

| | 参照 | 边界来源 | 换屏后 |
| --- | --- | --- | --- |
| `FloatingButton` | 宿主客户区 | `OverlayManager.bounds()` | 随宿主 |
| `DesktopFloatIcon` | 屏幕工作区 | `QScreen.availableGeometry()` | 按新屏重算 |

`place()` 的算法完全相同，只是 `bounds` 的来源不同。这一条是抽 `position.py` 为纯函数的理由：同一个函数喂两种边界。

`DesktopFloatIcon` 的 `bounds` 用**图标当前所在屏**的 `availableGeometry()`，不是主屏。拖动跨屏时，松开瞬间按新屏重算。

### 4.1 锚点

```python
Anchor(edge="right", offset=0.82)
```

- `edge ∈ {top, bottom, left, right}`。
- `offset` 是沿边方向的归一化位置，`0` 表示该边起点（左右边是上端，上下边是左端），`1` 是终点。
- 换算成位置时，沿边方向上 `offset` 指的是**控件中心**的归一化位置，这样窗口变宽时按钮不会随边缘漂移。

```
bounds = OverlayManager.bounds()          # 已扣掉 space_md 与状态栏
place(anchor, size, bounds):
    gap = space_md
    if edge == "right":  x = bounds.right() - size.width()
    if edge == "left":   x = bounds.left()
    if edge == "top":    y = bounds.top()
    if edge == "bottom": y = bounds.bottom() - size.height()
    # 另一轴按 offset 落在「可用范围」上
    span = bounds.width() - size.width()      # 左右边时
    pos  = bounds.left() + round(span * offset)
```

注意 `gap` 已经含在 `bounds` 里（`OverlayManager` 负责内缩），`place()` 不再重复减，避免边距翻倍。

### 4.2 吸附

拖动松开时：

1. 取按钮中心到四条边的距离，选最小的一条作为 `edge`。
2. `offset` = 中心在另一轴上的归一化位置，钳到 `[0, 1]`。
3. 若当前位置与吸附后位置不同，跑一次吸附动画（`motion` + `speed="normal"`），结束时再写盘。
4. 未超过拖动阈值（点一下）不做任何吸附。

吸附加一个可关的开关 `snap_to_edge=False`：关掉时按「最近边为参考」只做夹取，不贴边。

### 4.3 尺寸不变性

Badge、Loading、禁用都**不改变**控件外沿尺寸：

- Badge 画在右上角，允许溢出控件矩形最多 `space_sm/2`，由控件自己预留 `padding` 到绘制区域，不改 `setFixedSize`。溢出部分落在宿主上，需要 `WA_TransparentForMouseEvents` 的不可见区域不吃点击——实现上用「控件矩形本身加一圈透明边」，命中仍按图标圈算。
- Loading 用小圆弧替换图标位置，尺寸不变。
- 禁用时只降不透明度到 0.5（用 `color_disabled` 画图标与底色），不改尺寸。

### 4.4 悬浮按钮状态机

```
Idle ──press──> Pressing ──超阈值──> Dragging ──release──> Snapping ──> Idle
                    └──release──> Click → Idle
Idle ──click（expandable）──> Expanded ──click 外部 / Esc / 再点自己 / 开始拖动──> Idle
```

- `Expanded` 时按钮本身仍是可点区域（再点一次收起）。
- 展开面板的方向：`expand="up" | "down" | "left" | "right" | "fan"`。默认按吸附边反推（贴右边 → `left`），不是硬编码 `up`。
- 面板项间距 `space_sm`，项尺寸与按钮一致，超出 `bounds` 时自动翻转到反方向。
- 展开/收起时长 `motion_ms / 2` 以内（走 `speed="fast"`），减少动效时直接到位。

## 5 位置恢复

`restore_state` 时的容错顺序：

1. `edge` 不认识 → 用 `"right"`。
2. `offset` 不是 `[0,1]` 内的数 → 用 `0.5`。
3. 宿主尺寸为 0（还没显示）→ 先记下，`showEvent` 后重算。
4. 屏幕被拔掉、宿主换屏 → 按新的 `bounds()` 重算，不保留绝对坐标（本来也没存）。
5. 宿主比「控件 + 两倍间距」还小 → 居中，`edge` 保持不变，不写盘。

## 6 键盘

| 控件 | 按键 | 行为 |
| --- | --- | --- |
| `RadialMenu` | `→ / ↑ / ← / ↓` | 选中角度最接近该方向的槽位 |
| | `Tab / Shift+Tab` | 按槽位顺序前后移动 |
| | `Enter / Space` | 执行当前槽位；没有选中时不响应 |
| | `Esc` | 关闭（子菜单里先返回上一层） |
| | 数字键 `1`–`9` | 直接执行第 n 项（可选，默认开） |
| `FloatingButton` | `Enter / Space` | 等效点击 |
| | `Esc` | 收起展开面板 |

方向键算法：把按键换成角度（上 = -90°，右 = 0°，下 = 90°，左 = 180°），与每个槽位角度求最小夹角差，选最小者。夹角差相同时取顺时针方向。

## 7 无障碍

- `RadialMenu.setAccessibleName("快捷轮盘")`，`setAccessibleDescription(中心标题)`。
- `FloatingButton.setAccessibleName(text 或 tooltip)`，Badge 数字拼进 description。
- 执行动作时用一次 `QAccessibleAnnouncementEvent` 播报动作名（照 `toast._announce` 的写法，缺失时静默跳过）。
- 悬停切换不播报，否则读屏会被刷屏。
