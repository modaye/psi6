# 10 图表 Chart

> 状态：**已确认**（2026-12-20）。本稿是 `Chart` 的施工规范；冲突时以
> [07-decisions.md](07-decisions.md) 为准。

## 1 定位

结果页里的**小型统计图**：带类目轴标签的柱状图与折线图。纯 `QPainter` 自绘，
不引第三方图表库，不做轴引擎、缩放、动画——遵守 ADR 0002「不引入自定义渲染系统」，
绘制复杂度对齐 `Sparkline`，只多出轴标签与悬停读数。

- 与 `Sparkline` 的分工：`Sparkline` 是卡片内的迷你趋势（无轴、固定 28px 高）；
  `Chart` 是正文里的正式图表（类目标签、网格线、悬停数值、多系列）。
  两者都进 catalog 并互相点名，不合并。

## 2 API 契约

```python
from psi6.ui.chart import Chart, ChartSeries

chart = Chart(kind="bar")            # "bar" | "line"
chart.set_categories(["一", "二", "三", "四"])
chart.set_series([
    ChartSeries(name="通过", values=[12, 18, 9, 21], tone="success"),
    ChartSeries(name="失败", values=[1, 0, 3, 0], tone="danger"),
])
chart.series_toggled.connect(...)    # 图例点击显隐系列
```

- `ChartSeries(name, values, tone="primary")`：`tone` 只收语义名
  `primary` / `success` / `warning` / `info` / `danger`，映射到同名 token，
  **不在控件里混色**；超过 5 个系列抛 `ValueError`（提示改用 `DataTable`）。
- `set_categories`：类目文字，数量须等于系列长度。
- 悬停：最近类目 + 最近系列显示 `QToolTip`（「失败 · 三 = 3」）。
- 图例：顶部一行，`font_size_sm` + `color_muted`，点击切换该系列显隐。

## 3 视觉规格（全部用既有 token，不新增字段）

| 部位 | 规格 |
| --- | --- |
| 柱 / 折线 | 系列色 = `tone` 对应 token；柱宽按类目均分，柱间留 30% 间隙；折线 1.6px（同 `Sparkline`） |
| 网格线 | 最多 3 条水平线，`color_border_subtle` 1px；不画竖向网格 |
| 基线 | 底部 1px `color_control_border` |
| 类目标签 | 底缘居中，`color_muted` + `font_size_sm`，超出宽度省略号 |
| 数值标签 | 不默认画；只有悬停时 `QToolTip` 给出 |
| 图例 | 系列名前 8px 色块（系列色），文字 `color_muted` |
| 空态 | 内绘「暂无数据」居中，`color_muted`；不建 `EmptyState` 控件（图表区自绘更轻） |
| 尺寸 | 默认高 180px（`minimumHeight=120`），宽 `Expanding` |

换肤：`changeEvent` 跟 `PaletteChange` / `StyleChange` 整体重画（同 `Sparkline`），
颜色只在绘制时取 token。

## 4 状态矩阵

| 状态 | 表现 |
| --- | --- |
| 空 | 内绘空态文字，不画轴 |
| 单系列 | 无图例（一个系列不需要图例） |
| 多系列 | 图例 + 系列色区分，≤5 |
| 悬停 | 该类目整列提亮（`color_hover` 弱底）+ `QToolTip` 数值 |
| 系列隐藏 | 图例项划线 / 降为 `color_disabled`，其余系列重算比例 |
| 负值 | 基线下方画负柱，轴自动含 0 |

浅色 / 深色 × `modern` / `compact` 四组合都要过。

## 5 不做（本切片）

饼图 / 环形图、面积填充、双 Y 轴、缩放与平移、动画、导出图片、Y 轴刻度文字。
有真实应用需求时按 0.8.x 切片单独写需求。

## 6 验收

1. `python -m psi6 kit` 在合适页（或新「图表」页）展示柱状 / 折线 / 多系列 / 空态，
   浅 / 深 × `modern` / `compact` 真实窗口截图过审。
2. `catalog` 新增 `Chart` / `ChartSeries` 条目，写明与 `Sparkline` 的分工，
   `tests/test_catalog.py` 断言交叉引用。
3. token 换肤重画、悬停命中、系列上限抛错、空态各有测试。
