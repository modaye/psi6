# 09 树表 TreeTable

> 状态：**已确认**（2026-12-20）。本稿是 `TreeTable` 的施工规范；冲突时以
> [07-decisions.md](07-decisions.md) 为准。

## 1 定位

层级数据的**结果浏览**：第一列是树（展开箭头 + 缩进），其余列是数据列。把
`DataTable` 已有的浏览能力（点表头排序、筛选、busy、空态、右键菜单）搬到层级行上。

- 与 `TreeView` 的分工：`TreeView` 是「一列树 + 若干列」的轻量浏览；`TreeTable`
  是**带表头排序与筛选**的层级结果表。两者共用 `TreeNode` / `TreeColumn`，
  不另造第二套节点模型。
- 与 `DataTable` 的分工：`DataTable` 是平铺行；`TreeTable` 是层级行。平铺数据
  不要塞进 `TreeTable`（没有层级时用 `DataTable`）。

## 2 API 契约

```python
from psi6.ui.tree_table import TreeTable, TreeColumn, TreeNode

table = TreeTable([TreeColumn("name", "名称", stretch=True),
                   TreeColumn("size", "大小")])
table.set_nodes([root])            # 与 TreeView.set_nodes 同语义
table.sort_by("size", descending=True)   # 兄弟节点内递归排序，层级不变
table.set_filter("py")             # 命中节点的祖先链保留
table.set_busy(True)               # BusyOverlay
table.node_activated.connect(...)  # 双击，携带 TreeNode 副本
nodes = table.selected_nodes       # 当前选中节点列表
```

- `sort_by(key, descending=False)`：只重排**同一父节点下**的兄弟，父子的包含
  关系不变；表头点击同 `DataTable`（再点切换方向，第三次还原）。
- `set_filter`：命中节点及其祖先链显示，其余隐藏；清空筛选还原展开状态。
- 懒加载：`TreeView` 的 `child_loader` 语义原样继承，展开时才取子节点。
- 选中持久化按 `TreeNode.id`，与 `TreeView` 一致。

## 3 视觉规格（全部用既有 token，不新增字段）

| 部位 | 规格 |
| --- | --- |
| 表头 | 与 `DataTable` 同一套：`color_muted` 文字、`color_border_subtle` 底部分隔线 |
| 行高 / 悬停 / 选中 | `row_height` / `color_hover` / `color_selected`，与 `DataTable` 一致 |
| 树缩进 | 每层一级 `space_md`；展开箭头用主题 `caret` 图标，`icon_size` 尺寸 |
| 列分隔 | 竖向网格线 `color_border_subtle`，与 `DataTable` 表格线同档 |
| 空态 / 筛选空态 | `EmptyState`；筛选无结果文案区分（「没有匹配 “xx” 的节点」） |
| 加载 | `BusyOverlay`（`set_busy`），与 `DataTable` / `TreeView` 同源 |

## 4 状态矩阵

| 状态 | 表现 |
| --- | --- |
| 默认 | 全部收起，只显示根层 |
| 悬停 | 行底 `color_hover` |
| 选中 | 行底 `color_selected`，多选支持 Ctrl / Shift |
| 排序中 | 表头箭头指示方向（同 `DataTable`） |
| 筛选后 | 命中链自动展开，未命中隐藏 |
| 懒加载中 | 展开箭头转成加载指示，取回后填充 |
| busy | `BusyOverlay` 盖表区，表头仍可见 |
| 空 / 筛选空 | `EmptyState` 两种文案 |

浅色 / 深色 × `modern` / `compact` 四组合都要过。

## 5 不做（本切片）

单元格编辑（可编辑网格另行切片）、冻结列、范围复制、拖拽换序、分页。
每一条进 0.8.x 后续切片时单独写需求，不在本稿夹带。

## 6 验收

1. `python -m psi6 kit` 增加「树表」页，浅 / 深 × `modern` / `compact` 真实窗口截图
   过审（不凭样式表字符串宣布完成）。
2. `catalog` 新增 `TreeTable` 条目，写明与 `TreeView` / `DataTable` 的分工，
   `tests/test_catalog.py` 断言交叉引用。
3. 排序保持层级、筛选保留祖先链、懒加载、busy、空态各有测试
   （参照 `tests/test_tree_view.py` 的写法）。
