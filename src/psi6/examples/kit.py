"""组件目录：按组看外观，用状态矩阵核对悬停、按下和焦点。"""

from __future__ import annotations

import contextlib
import logging
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from psi6 import App, JobOutcome, TaskHandle
from psi6.examples.file_index import FILE_INDEX_COLUMNS
from psi6.jobs.file_index import FileIndexParams, run_file_index
from psi6.runtime.logs import LogLevel, LogRecord
from psi6.theme.apply import apply_psi6_button_style
from psi6.theme.builtin import Compact, CompactDark, ModernDark
from psi6.theme.theme import Theme
from psi6.ui.action_bar import ActionBar
from psi6.ui.actions import ActionSpec, ActionStore
from psi6.ui.app_shell import AppShell, NavDestination
from psi6.ui.banner import Banner
from psi6.ui.buttons import danger_button, ghost_button, primary_button, text_button
from psi6.ui.chart import Chart, ChartSeries
from psi6.ui.chrome import PageHeader
from psi6.ui.collapsible import Collapsible
from psi6.ui.column_picker import ColumnPicker, column_toggle_menu
from psi6.ui.data_table import DataTable, TableColumn
from psi6.ui.desktop_window import DesktopWindow
from psi6.ui.diff_view import DiffView
from psi6.ui.empty_state import EmptyState
from psi6.ui.file_input import FileInput, FolderInput
from psi6.ui.floating.desktop_icon import DesktopFloatIcon
from psi6.ui.floating.floating_button import FloatingButton
from psi6.ui.floating.floating_toolbar import FloatingToolbar
from psi6.ui.floating.held_radial import HeldRadial
from psi6.ui.form import FormError, pydantic_form
from psi6.ui.icon import IconButton
from psi6.ui.log_console import LogConsole
from psi6.ui.log_panel import LogPanel
from psi6.ui.markdown_view import MarkdownView
from psi6.ui.property_list import PropertyList
from psi6.ui.radial.radial_menu import RadialMenu
from psi6.ui.search_field import SearchField
from psi6.ui.segmented import SegmentedControl
from psi6.ui.status_badge import StatusBadge
from psi6.ui.status_progress import StatusProgress
from psi6.ui.switch import Switch
from psi6.ui.tab_view import TabView
from psi6.ui.tone import Tone
from psi6.ui.tree_table import TreeTable
from psi6.ui.tree_view import TreeColumn, TreeNode
from psi6.ui.workspace import Workspace


def _property_view(
    row: dict[str, object] | None, labels: dict[str, str]
) -> dict[str, object] | None:
    """属性栏用可读名称，不把字段键直接摊开。"""

    if row is None:
        return None
    return {labels.get(str(key), str(key)): value for key, value in row.items()}


_DESTINATIONS = (
    NavDestination("buttons", "按钮", "check"),
    NavDestination("inputs", "输入", "file"),
    NavDestination("choice", "选择", "sliders"),
    NavDestination("nav", "导航", "sidebar"),
    NavDestination("data", "数据", "table"),
    NavDestination("treetable", "树表", "layers"),
    NavDestination("charts", "图表", "activity"),
    NavDestination("shell", "壳", "sidebar"),
    NavDestination("formlab", "表单", "sliders"),
    NavDestination("inspect", "检查", "table"),
    NavDestination("dense", "密度", "list"),
    NavDestination("feedback", "反馈", "info"),
    NavDestination("window", "窗口", "monitor"),
    NavDestination("states", "状态", "circle-dot"),
    NavDestination("theme", "主题", "sun"),
    NavDestination("workbench", "多视图", "layout-dashboard"),
    NavDestination("floating", "浮动", "spark"),
    NavDestination("compose", "组合", "grid"),
    NavDestination("docs", "文档", "file"),
    NavDestination("diff", "差异", "git-branch"),
)

_STATE_ROWS = ("默认", "悬停", "按下", "焦点", "禁用", "错误", "选中")
_NA = "不适用"

_DOCS_MARKDOWN = """# 使用说明

段落里的 `空格` 是行内代码。链接 [psi6 仓库](https://example.com) 交给系统打开。

## 步骤

1. 准备一份 Markdown 文本
2. 调 `set_markdown()` 渲染
3. 相对图片和链接交给 `set_base_url()`

```python
from psi6.ui import MarkdownView

view = MarkdownView()
view.set_markdown("# 标题")
```

> 表格、任务列表和脚注不在 Qt 的 CommonMark 子集里，需要时改用富文本视图。
"""

_DIFF_LINES = (
    ("@", "@@ -1,5 +1,6 @@"),
    (" ", "def run(job):"),
    (" ", "    tables = read(job.path)"),
    ("-", "    rows = [row for row in tables]"),
    ("+", "    rows = [normalize(row) for row in tables]"),
    ("+", "    check(rows)"),
    (" ", "    return rows"),
)


class KitWindow(DesktopWindow):
    """组件目录。壳、数据和表单页同时放正常、空、错误和长文本。"""

    def __init__(self, app: App, parent: QWidget | None = None) -> None:
        super().__init__(title="psi6 组件目录", icon="grid", frameless=True, parent=parent)
        self._app = app
        self._density_note: QLabel | None = None
        self._focus_note: QLabel | None = None
        self._motion_note: QLabel | None = None
        self._motion_switch: Switch | None = None
        self._radial: RadialMenu | None = None
        self._held: HeldRadial | None = None
        self._toolbar: FloatingToolbar | None = None
        self.resize(1180, 760)
        self.shell = AppShell(_DESTINATIONS, title="psi6")
        self._banner = Banner()
        holder = QWidget()
        holder_layout = QVBoxLayout(holder)
        holder_layout.setContentsMargins(0, 0, 0, 0)
        holder_layout.setSpacing(0)
        holder_layout.addWidget(self._banner)
        holder_layout.addWidget(self.shell, stretch=1)
        self.set_body(holder)
        pages = {
            "buttons": self._page_buttons,
            "inputs": self._page_inputs,
            "choice": self._page_choice,
            "nav": self._page_nav,
            "data": self._page_data,
            "treetable": self._page_treetable,
            "charts": self._page_charts,
            "shell": self._page_shell,
            "formlab": self._page_formlab,
            "inspect": self._page_inspect,
            "dense": self._page_dense,
            "feedback": self._page_feedback,
            "window": self._page_window,
            "states": self._page_states,
            "theme": self._page_theme,
            "workbench": self._page_workbench,
            "floating": self._page_floating,
            "compose": self._page_compose,
            "docs": self._page_docs,
            "diff": self._page_diff,
        }
        for page_id, factory in pages.items():
            self.shell.add_page(page_id, factory())
        self.shell.show_page("buttons")
        app.density_changed.connect(self._on_density_changed)
        self.statusBar().showMessage("组件目录 · 浅色、深色和密度在「主题」页切换")

    def show_page(self, page_id: str) -> None:
        self.shell.show_page(page_id)

    def _wrap(self, header: PageHeader, body: QWidget) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)
        layout.addWidget(header)
        layout.addWidget(body, stretch=1)
        return page

    def _page_buttons(self) -> QWidget:
        header = PageHeader(
            "按钮",
            hint="主按钮实心，Ghost 浅底 / Outline 空心，危险按钮用危险色，Link / Text 无边框。",
            icon="check",
        )
        bar = ActionBar()
        bar.add_left(primary_button("开始"))
        bar.add_left(ghost_button("取消"))
        outline = QPushButton("描边")
        outline.setObjectName("psi6Outline")
        apply_psi6_button_style(outline)
        bar.add_left(outline)
        bar.add_left(danger_button("删除"))
        bar.add_left(text_button("详情"))
        body_text = QPushButton("正文语气")
        body_text.setObjectName("psi6Text")
        apply_psi6_button_style(body_text)
        bar.add_left(body_text)
        bar.add_right(IconButton("search", label="搜索"))
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(12)
        column.addWidget(bar)
        column.addWidget(SegmentedControl(("列表", "网格")))
        column.addStretch()
        return self._wrap(header, body)

    def _page_inputs(self) -> QWidget:
        header = PageHeader(
            "输入", hint="输入落在下沉表面。焦点用焦点环，错误旁边要有文字。", icon="file"
        )
        name = QLineEdit()
        name.setPlaceholderText("名称")
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(12)
        column.addWidget(name)
        column.addWidget(SearchField())
        column.addWidget(FileInput())
        column.addWidget(FolderInput())
        column.addStretch()
        return self._wrap(header, body)

    def _page_choice(self) -> QWidget:
        header = PageHeader(
            "选择", hint="勾选、单选、组合框和开关共用同一套选中色。", icon="sliders"
        )
        combo = QComboBox()
        combo.addItems(("浅色", "深色"))
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(12)
        column.addWidget(QCheckBox("包含子目录"))
        column.addWidget(QRadioButton("现代"))
        compact = QRadioButton("紧凑")
        compact.setChecked(True)
        column.addWidget(compact)
        column.addWidget(combo)
        column.addWidget(Switch(checked=True))
        column.addStretch()
        return self._wrap(header, body)

    def _page_nav(self) -> QWidget:
        header = PageHeader(
            "导航", hint="侧栏就是本窗口。这里看标签页、折叠区和一条导航项。", icon="sidebar"
        )
        tabs = QTabWidget()
        tabs.addTab(QLabel("概览"), "概览")
        tabs.addTab(QLabel("明细"), "明细")
        disabled = QLabel("停用")
        tabs.addTab(disabled, "停用")
        tabs.setTabEnabled(2, False)
        section = Collapsible("高级选项", expanded=True)
        section.add_widget(QLabel("折叠区只收不常用字段。"))
        sample = QPushButton("当前页")
        sample.setObjectName("psi6NavItem")
        apply_psi6_button_style(sample)
        sample.setCheckable(True)
        sample.setChecked(True)
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(12)
        column.addWidget(tabs)
        column.addWidget(section)
        column.addWidget(sample)
        column.addStretch()
        return self._wrap(header, body)

    def _page_data(self) -> QWidget:
        header = PageHeader(
            "数据",
            hint="from psi6.ui.data_table import DataTable。正常行、空表、错误状态和长文本放在同一页。",
            icon="table",
        )
        filled = DataTable(
            (
                TableColumn("name", "名称", stretch=True),
                TableColumn("state", "状态"),
            )
        )
        filled.set_rows(
            (
                {"name": "索引", "state": "就绪"},
                {"name": "导出", "state": "等待"},
                {
                    "name": "这条名称故意写得很长，用来看单元格在窄列里是否仍然可读，而不是被切成没有上下文的碎片。",
                    "state": "失败",
                },
            )
        )
        filled.select_row(0)
        empty = DataTable((TableColumn("name", "名称"),))
        badges = QWidget()
        row = QHBoxLayout(badges)
        row.setContentsMargins(0, 0, 0, 0)
        badge_rows: tuple[tuple[Tone, str], ...] = (
            ("success", "成功"),
            ("warning", "警告"),
            ("error", "失败"),
            ("info", "信息"),
        )
        for tone, text in badge_rows:
            row.addWidget(StatusBadge(text, tone=tone))
        row.addStretch()

        # 列管理：右边勾选显示哪几列，左边的表格立刻跟着变。
        managed = DataTable(
            (
                TableColumn("id", "编号"),
                TableColumn("name", "名称", stretch=True),
                TableColumn("owner", "负责人"),
                TableColumn("state", "状态"),
                TableColumn("updated", "更新时间"),
            )
        )
        managed.set_rows(
            (
                {"id": 1, "name": "生成索引", "owner": "我", "state": "就绪", "updated": "今天"},
                {"id": 2, "name": "导出结果", "owner": "同事", "state": "等待", "updated": "昨天"},
                {"id": 3, "name": "同步缓存", "owner": "我", "state": "失败", "updated": "上周"},
            )
        )
        picker = ColumnPicker()
        picker.setObjectName("psi6KitColumnPicker")
        picker.set_columns(managed.columns())
        picker.columns_changed.connect(managed.set_visible_columns)

        def _toggle_column(key: str, visible: bool) -> None:
            picker.set_visible(key, visible)

        # 列头右键也能勾选列，和右边的面板是同一份状态。
        managed.column_menu(
            lambda target: column_toggle_menu(
                managed.columns(),
                managed.visible_columns(),
                on_toggle=_toggle_column,
            )
        )

        managed_row = QWidget()
        managed_layout = QHBoxLayout(managed_row)
        managed_layout.setContentsMargins(0, 0, 0, 0)
        managed_layout.setSpacing(12)
        managed_layout.addWidget(managed, stretch=3)
        managed_layout.addWidget(picker, stretch=1)

        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(12)
        column.addWidget(filled, stretch=1)
        column.addWidget(badges)
        column.addWidget(empty, stretch=1)
        column.addWidget(managed_row, stretch=2)
        return self._wrap(header, body)

    def _page_treetable(self) -> QWidget:
        header = PageHeader(
            "树表",
            hint="from psi6.ui.tree_table import TreeTable。点表头排序：兄弟节点内重排，层级不变；再点切换方向，第三次还原。",
            icon="layers",
        )
        table = TreeTable(
            (
                TreeColumn("name", "名称", stretch=True),
                TreeColumn("kind", "类型"),
                TreeColumn("size", "大小"),
            )
        )
        table.set_nodes(
            [
                TreeNode(
                    id="src",
                    data={"name": "src", "kind": "目录", "size": 812},
                    children=[
                        TreeNode(id="a", data={"name": "alpha.py", "kind": "文件", "size": 34}),
                        TreeNode(id="b", data={"name": "beta.py", "kind": "文件", "size": 210}),
                        TreeNode(
                            id="sub",
                            data={"name": "inner", "kind": "目录", "size": 96},
                            children=[
                                TreeNode(
                                    id="c", data={"name": "gamma.py", "kind": "文件", "size": 96}
                                ),
                            ],
                        ),
                    ],
                ),
                TreeNode(id="docs", data={"name": "docs", "kind": "目录", "size": 54}),
                TreeNode(id="readme", data={"name": "README.md", "kind": "文件", "size": 12}),
            ]
        )
        search = SearchField()
        search.setPlaceholderText("筛选节点，命中链的祖先保留")
        search.textChanged.connect(table.set_filter)
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(12)
        column.addWidget(search)
        column.addWidget(table, stretch=1)
        return self._wrap(header, body)

    def _page_charts(self) -> QWidget:
        header = PageHeader(
            "图表",
            hint="from psi6.ui.chart import Chart, ChartSeries。柱状 / 折线，系列色走语义 token；点图例显隐系列。",
            icon="activity",
        )
        bars = Chart(kind="bar")
        bars.set_categories(("一", "二", "三", "四"))
        bars.set_series(
            (
                ChartSeries("通过", (12, 18, 9, 21), tone="success"),
                ChartSeries("失败", (1, 0, 3, 0), tone="danger"),
            )
        )
        lines = Chart(kind="line")
        lines.set_categories(("周一", "周二", "周三", "周四", "周五"))
        lines.set_series((ChartSeries("耗时", (8.2, 7.1, 9.4, 6.8, 7.9), tone="primary"),))
        negative = Chart(kind="bar")
        negative.set_categories(("Q1", "Q2", "Q3"))
        negative.set_series((ChartSeries("净增", (14, -6, 22), tone="info"),))
        empty_chart = Chart(kind="bar")
        body = QWidget()
        grid = QGridLayout(body)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(12)
        grid.addWidget(bars, 0, 0)
        grid.addWidget(lines, 0, 1)
        grid.addWidget(negative, 1, 0)
        grid.addWidget(empty_chart, 1, 1)
        return self._wrap(header, body)

    def _page_feedback(self) -> QWidget:
        header = PageHeader(
            "反馈",
            hint="横幅留在页内。短句走通知。进度在状态栏。下方是终端式彩色日志。",
            icon="info",
        )
        banner = Banner()
        toast = primary_button("弹出成功通知")
        toast.clicked.connect(lambda: self._app.notifier.success("已完成"))
        self._feedback_progress = StatusProgress(self.statusBar())
        show_progress = ghost_button("状态栏进度")
        show_progress.clicked.connect(lambda: self._feedback_progress.set_progress(1, 3, "读取"))
        self._busy_table = DataTable((TableColumn("name", "名称"),))
        busy = ghost_button("表格忙碌")
        busy.clicked.connect(lambda: self._busy_table.set_busy(True, "正在索引"))
        idle = ghost_button("结束忙碌")
        idle.clicked.connect(lambda: self._busy_table.set_busy(False))
        console = LogConsole(max_entries=200)
        for level, message in (
            (LogLevel.DEBUG, "扫描目录"),
            (LogLevel.INFO, "开始读取"),
            (LogLevel.SUCCESS, "写入完成"),
            (LogLevel.WARNING, "汇率缺失"),
            (LogLevel.ERROR, "月份解析失败"),
        ):
            console.append(LogRecord(level, message, extra={"logger": "psi6.kit"}))
        demo_log = logging.getLogger("psi6.kit.demo")
        demo_log.setLevel(logging.DEBUG)
        demo_log.propagate = False
        demo_handler = console.handler()
        demo_log.addHandler(demo_handler)

        def drop_demo_handler(*_args: object) -> None:
            demo_log.removeHandler(demo_handler)

        console.destroyed.connect(drop_demo_handler)
        more = ghost_button("再写一行")
        more.clicked.connect(lambda: demo_log.info("来自 logging 的一行"))
        actions = ActionBar()
        actions.add_left(toast)
        actions.add_left(show_progress)
        actions.add_left(busy)
        actions.add_left(idle)
        actions.add_left(more)
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(12)
        column.addWidget(banner)
        banner.set_notice("目录为空时把原因写在横幅里。", tone="warning")
        column.addWidget(actions)
        column.addWidget(console, stretch=1)
        column.addWidget(self._busy_table, stretch=1)
        return self._wrap(header, body)

    def _page_window(self) -> QWidget:
        header = PageHeader(
            "窗口",
            hint="本目录窗口使用自绘标题栏。业务窗口默认用系统标题栏，frameless=True 才自绘。",
            icon="monitor",
        )
        note = QLabel(
            "关闭窗口不取消任务。没有托盘时关闭仍退出。进度没有指定位置时放在状态栏右侧。"
        )
        note.setObjectName("psi6Hint")
        note.setWordWrap(True)
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(12)
        column.addWidget(note)
        column.addStretch()
        return self._wrap(header, body)

    def _page_states(self) -> QWidget:
        """同屏矩阵。悬停、按下和焦点用 psi6State 画出来，不要求移动鼠标。"""

        header = PageHeader(
            "状态",
            hint="行是状态，列是控件。不适用的格子写明。禁用按钮不能点击，错误旁边有文字。",
            icon="circle-dot",
        )
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        columns = ("主按钮", "次按钮", "输入", "侧栏")
        for column, title in enumerate(columns, start=1):
            label = QLabel(title)
            label.setObjectName("psi6SectionTitle")
            grid.addWidget(label, 0, column)
        for row, state in enumerate(_STATE_ROWS, start=1):
            name = QLabel(state)
            name.setObjectName("psi6Hint")
            grid.addWidget(name, row, 0)
            grid.addWidget(self._state_cell("primary", state), row, 1)
            grid.addWidget(self._state_cell("ghost", state), row, 2)
            grid.addWidget(self._state_cell("field", state), row, 3)
            grid.addWidget(self._state_cell("nav", state), row, 4)
        body = QWidget()
        column_layout = QVBoxLayout(body)
        column_layout.setContentsMargins(0, 0, 0, 0)
        column_layout.addLayout(grid)
        column_layout.addStretch()
        return self._wrap(header, body)

    def _state_cell(self, kind: str, state: str) -> QWidget:
        if kind == "primary":
            return self._button_state(
                primary_button, state, pressed=True, error=False, selected=False
            )
        if kind == "ghost":
            return self._button_state(
                ghost_button, state, pressed=True, error=False, selected=False
            )
        if kind == "field":
            return self._field_state(state)
        return self._nav_state(state)

    def _button_state(
        self,
        factory,
        state: str,
        *,
        pressed: bool,
        error: bool,
        selected: bool,
    ) -> QWidget:
        if state == "按下" and not pressed:
            return self._na()
        if state == "错误" and not error:
            return self._na()
        if state == "选中" and not selected:
            return self._na()
        button = factory(state)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        if state == "禁用":
            button.setEnabled(False)
            return button
        token = {"悬停": "hover", "按下": "pressed", "焦点": "focus"}.get(state)
        if token:
            self._force_visual(button, token)
        return button

    def _field_state(self, state: str) -> QWidget:
        if state in {"按下", "选中"}:
            return self._na()
        if state == "错误":
            box = QWidget()
            row = QHBoxLayout(box)
            row.setContentsMargins(0, 0, 0, 0)
            edit = QLineEdit("缺少目录")
            edit.setProperty("invalid", True)
            edit.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self._force_visual(edit, "")
            error = QLabel("请选择一个存在的目录")
            error.setObjectName("psi6Error")
            row.addWidget(edit, stretch=1)
            row.addWidget(error)
            return box
        edit = QLineEdit()
        edit.setPlaceholderText(state)
        edit.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        if state == "禁用":
            edit.setEnabled(False)
            return edit
        token = {"悬停": "hover", "焦点": "focus"}.get(state, "")
        if token:
            self._force_visual(edit, token)
        return edit

    def _nav_state(self, state: str) -> QWidget:
        if state == "错误":
            return self._na()
        button = QPushButton(state)
        button.setObjectName("psi6NavItem")
        apply_psi6_button_style(button)
        button.setCheckable(True)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        if state == "禁用":
            button.setEnabled(False)
            return button
        if state == "选中":
            button.setChecked(True)
            return button
        token = {"悬停": "hover", "按下": "pressed", "焦点": "focus"}.get(state)
        if token:
            self._force_visual(button, token)
        return button

    def _force_visual(self, widget: QWidget, state: str) -> None:
        if state:
            widget.setProperty("psi6State", state)
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    def _na(self) -> QLabel:
        label = QLabel(_NA)
        label.setObjectName("psi6Hint")
        return label

    def _page_shell(self) -> QWidget:
        """应用壳：工具栏、面包屑和可省略的分栏。"""

        header = PageHeader(
            "壳",
            hint="from psi6.ui.workspace import Workspace。多页导航仍用 AppShell，不要用它代替侧栏。",
            icon="sidebar",
        )
        work = Workspace()
        work.setObjectName("psi6PrototypeShell")
        work.set_crumbs(["工作区", "壳", "预览"])
        work.toolbar.add_primary(primary_button("开始"))
        work.toolbar.add_secondary(ghost_button("取消"))
        empty = EmptyState("空栏", "不需要这一栏时不要创建它。")
        long_copy = QLabel(
            "主区与左右栏共用画布，不另套一层卡片。这段文字故意写长，用来看分栏里的说明是否顶对齐，而不是浮在栏的正中。"
        )
        long_copy.setWordWrap(True)
        long_copy.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        error = QLabel("路径无效")
        error.setObjectName("psi6Error")
        error.setWordWrap(True)
        work.set_pane("left", empty)
        work.set_pane("center", long_copy)
        work.set_pane("right", error)
        work.set_stretch("left", 2)
        work.set_stretch("center", 3)
        work.set_stretch("right", 2)
        return self._wrap(header, work)

    def _page_formlab(self) -> QWidget:
        """分组、可搜索选项，以及提交后留在字段下的模型错误。"""

        from enum import StrEnum

        from pydantic import BaseModel, Field

        class Pace(StrEnum):
            ALPHA = "alpha"
            BETA = "beta"
            GAMMA = "gamma"

        class Sample(BaseModel):
            pace: Pace = Field(
                default=Pace.ALPHA,
                description="节奏",
                json_schema_extra={"group": "扫描", "search": True},
            )
            count: int = Field(
                default=1, gt=0, le=10, description="数量", json_schema_extra={"group": "扫描"}
            )
            label: str = Field(default="", description="标签", json_schema_extra={"group": "说明"})
            note: str = Field(
                default="这条备注故意写长，用来看分组下面的文字是否仍留在字段里，而不是被卡片裁掉。",
                description="备注",
                json_schema_extra={"group": "说明"},
            )

        header = PageHeader(
            "表单",
            hint="pydantic_form。分组用 group，可搜索选项用 search。控件接受的值仍以模型校验为准。",
            icon="sliders",
        )
        form = pydantic_form(Sample)
        form.setObjectName("psi6PrototypeForm")
        count = next(
            (
                edit
                for edit in form.findChildren(QLineEdit)
                if edit.property("psi6Field") == "count"
            ),
            None,
        )
        if count is not None:
            count.setText("0")
            with contextlib.suppress(FormError):
                form.get_model()
        error = QLabel("数量 0 的错误已经留在字段下。改回 1 到 10 再点校验会通过。")
        error.setObjectName("psi6Hint")
        error.setWordWrap(True)
        check = ghost_button("校验")

        def validate() -> None:
            try:
                form.get_model()
            except FormError as exc:
                self.statusBar().showMessage(str(exc))
                return
            self.statusBar().showMessage("表单有效")

        check.clicked.connect(validate)
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(12)
        column.addWidget(error)
        column.addWidget(form)
        column.addWidget(check)
        column.addStretch()
        return self._wrap(header, body)

    def _page_inspect(self) -> QWidget:
        """数据检查：排序、筛选、空结果和选中行属性。"""

        header = PageHeader(
            "检查",
            hint="DataTable.sort_by 与表头点击。搜索只筛选，属性栏显示选中行。数据是普通记录。",
            icon="table",
        )
        rows = [
            {
                "name": f"记录 {index:03d}",
                "value": index,
                "note": "这条说明故意写得很长，用来看单元格是否仍可读。" if index == 3 else "正常",
            }
            for index in range(200)
        ]
        table = DataTable(
            (
                TableColumn("name", "名称", stretch=True),
                TableColumn("value", "数值"),
                TableColumn("note", "说明", stretch=True),
            )
        )
        table.setObjectName("psi6PrototypeInspect")
        table.set_rows(rows)
        props = PropertyList()
        props.setObjectName("psi6PrototypeProps")
        search = SearchField(placeholder="筛选名称或说明")
        search.setObjectName("psi6PrototypeSearch")
        search.query_changed.connect(table.set_filter)
        clear = ghost_button("清除筛选")
        clear.clicked.connect(search.clear)
        labels = {"name": "名称", "value": "数值", "note": "说明"}
        table.selection_changed.connect(
            lambda: props.set_values(
                _property_view(table.selected_rows()[0] if table.selected_rows() else None, labels)
            )
        )
        table.select_row(3)
        work = Workspace()
        work.set_crumbs(["数据", "检查"])
        work.toolbar.add_primary(search)
        work.toolbar.add_secondary(clear)
        work.set_pane("center", table)
        work.set_pane("right", props)
        work.set_stretch("center", 3)
        work.set_stretch("right", 1)
        return self._wrap(header, work)

    def _page_dense(self) -> QWidget:
        """高密度三栏。记录仍是通用字典，用来看空间，不是行业界面。"""

        header = PageHeader(
            "密度",
            hint="这一页用紧凑密度审定。主题页切到紧凑后，留白和行高一起收紧。记录仍是普通字典。",
            icon="list",
        )
        records = [
            {
                "name": f"项 {index}",
                "value": index * 3,
                "state": "正常" if index % 5 else "留意",
            }
            for index in range(40)
        ]
        names = DataTable((TableColumn("name", "名称", stretch=True),))
        names.set_rows(records)
        values = DataTable(
            (
                TableColumn("name", "名称", stretch=True),
                TableColumn("value", "数值"),
                TableColumn("state", "状态"),
            )
        )
        values.setObjectName("psi6PrototypeDense")
        values.set_rows(records)
        detail = PropertyList(empty_title="未选择", empty_hint="选择中间一行查看数值。")
        labels = {"name": "名称", "value": "数值", "state": "状态"}
        names.selection_changed.connect(
            lambda: detail.set_values(
                _property_view(names.selected_rows()[0] if names.selected_rows() else None, labels)
            )
        )
        names.select_row(5)
        work = Workspace()
        work.set_crumbs(["工作台", "密度"])
        for label in ("刷新", "标记", "导出"):
            work.toolbar.add_primary(ghost_button(label))
        work.toolbar.add_secondary(ghost_button("清除"))
        work.set_pane("left", names)
        work.set_pane("center", values)
        work.set_pane("right", detail)
        work.set_stretch("left", 2)
        work.set_stretch("center", 5)
        work.set_stretch("right", 2)
        return self._wrap(header, work)

    def _page_theme(self) -> QWidget:
        header = PageHeader(
            "主题",
            hint="同一套语言的浅色、深色和两种密度。配色与尺寸分开，密度可跟随窗口自动收紧。",
            icon="sun",
        )
        presets = (
            ("现代浅色", "light"),
            ("现代深色", ModernDark),
            ("紧凑浅色", Compact),
            ("紧凑深色", CompactDark),
        )
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(12)
        actions = ActionBar()
        actions.setObjectName("psi6ThemePresets")
        for label, theme in presets:
            button = primary_button(label)
            button.clicked.connect(lambda _checked=False, chosen=theme: self._apply_theme(chosen))
            actions.add_left(button)
        column.addWidget(actions)

        density_label = QLabel("响应式密度：窗口变小或高 DPI 时自动收紧，也可以手动固定。")
        density_label.setObjectName("psi6Hint")
        density_label.setWordWrap(True)
        column.addWidget(density_label)
        density_bar = ActionBar()
        density_bar.setObjectName("psi6DensityModes")
        for label, mode in (("自动", "auto"), ("宽松", "modern"), ("紧凑", "compact")):
            button = ghost_button(label)
            button.setProperty("densityMode", mode)
            button.clicked.connect(lambda _checked=False, chosen=mode: self._apply_density(chosen))
            density_bar.add_left(button)
        column.addWidget(density_bar)
        self._density_note = QLabel(self._density_text())
        self._density_note.setObjectName("psi6Hint")
        self._density_note.setWordWrap(True)
        column.addWidget(self._density_note)

        focus_label = QLabel(
            "应用默认不画焦点环。组件目录为了展示状态矩阵，这里显式打开。"
            "聚焦时在控件外侧留出父级表面，再画焦点色。可以在这里关掉对照。"
        )
        focus_label.setObjectName("psi6Hint")
        focus_label.setWordWrap(True)
        column.addWidget(focus_label)
        focus_bar = ActionBar()
        focus_bar.setObjectName("psi6FocusRingModes")
        for label, enabled in (("关闭焦点环", False), ("开启焦点环", True)):
            button = ghost_button(label)
            button.setProperty("focusRing", enabled)
            button.clicked.connect(
                lambda _checked=False, chosen=enabled: self._apply_focus_ring(chosen)
            )
            focus_bar.add_left(button)
        column.addWidget(focus_bar)
        self._focus_note = QLabel(self._focus_text())
        self._focus_note.setObjectName("psi6Hint")
        column.addWidget(self._focus_note)

        motion_label = QLabel(
            "动效：悬停、按下和开关滑块共用同一套时长 token。关闭后所有动画直达终值，"
            "功能不变——用于无障碍、低性能设备和远程桌面。"
        )
        motion_label.setObjectName("psi6Hint")
        motion_label.setWordWrap(True)
        column.addWidget(motion_label)
        motion_bar = ActionBar()
        motion_bar.setObjectName("psi6MotionModes")
        for label, enabled in (("开启动效", True), ("减少动效", False)):
            button = ghost_button(label)
            button.setProperty("reducedMotion", not enabled)
            button.clicked.connect(
                lambda _checked=False, chosen=enabled: self._apply_motion(chosen)
            )
            motion_bar.add_left(button)
        column.addWidget(motion_bar)
        self._motion_note = QLabel(self._motion_text())
        self._motion_note.setObjectName("psi6Hint")
        self._motion_note.setWordWrap(True)
        column.addWidget(self._motion_note)

        switch_row = ActionBar()
        switch_row.setObjectName("psi6MotionProbe")
        switch_row.add_left(QLabel("试着拨动这个开关："))
        self._motion_switch = Switch(checked=True)
        switch_row.add_left(self._motion_switch)
        column.addWidget(switch_row)

        note = QLabel("macOS、Linux 和 150% 缩放尚未在本机验证。")
        note.setObjectName("psi6Hint")
        note.setWordWrap(True)
        column.addWidget(note)
        column.addStretch()
        return self._wrap(header, body)

    def _page_workbench(self) -> QWidget:
        header = PageHeader(
            "多视图与面板布局",
            hint=(
                "文档标签连着内容表面：可关闭、可拖动重排、全关掉显示空态；"
                "Workspace 的栏可显隐。标签顺序和分栏布局可以记录并恢复。"
            ),
            icon="layout-dashboard",
        )
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(12)

        work = Workspace()
        work.setObjectName("psi6KitWorkbench")
        work.set_crumbs(["组件目录", "多视图"])
        tabs = TabView(empty_title="没有打开的文档", empty_hint="点「打开文档」新建一份。")
        tabs.setObjectName("psi6KitTabs")
        work.set_pane("left", QLabel("文档列表\n\n打开后可拖动标签重排"))
        work.set_pane("center", tabs)
        work.set_pane("right", QLabel("属性\n\n右栏可以显隐"))
        work.set_stretch("left", 1)
        work.set_stretch("center", 3)
        work.set_stretch("right", 1)

        note = QLabel("记录布局后，试着关掉文档、隐藏右栏，再点恢复。")
        note.setObjectName("psi6Hint")
        note.setWordWrap(True)

        actions = ActionBar()
        actions.setObjectName("psi6WorkbenchActions")
        docs: dict[str, tuple[QLabel, str]] = {}
        sequence = [0]
        saved_tabs: dict[str, Any] | None = None
        saved_work: dict[str, Any] | None = None

        samples = {
            1: ("数据分析.xlsx", "table", "D:/work/数据分析.xlsx"),
            2: ("项目报告.docx", "file", "D:/work/项目报告.docx"),
            3: ("main.py", "terminal", "D:/work/main.py"),
        }

        def open_doc() -> None:
            sequence[0] += 1
            key = f"doc-{sequence[0]}"
            title, icon, path = samples.get(
                sequence[0],
                (f"文档 {sequence[0]}", "file", ""),
            )
            page = QLabel(f"{title} 的内容")
            page.setAlignment(Qt.AlignmentFlag.AlignCenter)
            docs[key] = (page, title)
            tabs.add_tab(key, title, page)
            tabs.set_icon(key, icon)
            tabs.set_path(key, path)
            if sequence[0] == 2:
                tabs.set_modified(key, True)
            note.setText(f"已打开 {tabs.count()} 份文档，当前：{tabs.current_key()}")

        def close_current() -> None:
            key = tabs.current_key()
            if key:
                tabs.close_tab(key)
            note.setText(f"剩余 {tabs.count()} 份文档")

        def toggle_right() -> None:
            visible = not work.is_pane_visible("right")
            work.set_pane_visible("right", visible)
            names = "、".join(work.visible_panes())
            note.setText(f"右栏：{'显示' if visible else '隐藏'}；可见栏 {names}")

        def remember() -> None:
            nonlocal saved_tabs, saved_work
            saved_tabs = tabs.state()
            saved_work = work.state()
            note.setText("已记录标签顺序、当前文档与分栏显隐/宽度")

        def restore() -> None:
            if saved_tabs is None or saved_work is None:
                note.setText("请先点「记录布局」")
                return
            # 状态只记 key，不记控件：恢复前先把被关掉的文档按 key 放回来，再对齐顺序。
            for key in saved_tabs["keys"]:
                if tabs.widget(key) is None and key in docs:
                    page, title = docs[key]
                    tabs.add_tab(key, title, page)
            tabs.set_state(saved_tabs)
            work.set_state(saved_work)
            note.setText("已恢复到记录的布局")

        for label, slot in (
            ("打开文档", open_doc),
            ("关闭当前", close_current),
            ("显隐右栏", toggle_right),
            ("记录布局", remember),
            ("恢复布局", restore),
        ):
            button = ghost_button(label)
            button.setProperty("workbenchAction", label)
            button.clicked.connect(lambda _checked=False, chosen=slot: chosen())
            actions.add_left(button)
        column.addWidget(actions)
        column.addWidget(note)
        column.addWidget(work, stretch=1)
        tabs.blank_activated.connect(open_doc)
        open_doc()
        open_doc()
        return self._wrap(header, body)

    def _page_floating(self) -> QWidget:
        """浮动组件：两个悬浮入口的形状、变体、角标与展开。

        这些控件都是**绝对定位**的（按锚点放在宿主里），所以不能塞进 layout：
        布局会和锚点互相覆盖。每个演示位是一个固定尺寸的空容器，按钮以它为宿主。
        """

        header = PageHeader(
            "浮动",
            hint="窗口内悬浮入口与桌面悬浮图标。点按钮会真的弹出 / 收起面板。",
            icon="spark",
        )
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        store = ActionStore(self)
        counter = {"n": 0}

        def make_callback(name: str):
            """闭包，避免 lambda 默认参数让类型检查器推不出类型。"""

            def run() -> None:
                self._float_bump(counter, name)

            return run

        for key, text, icon in (
            ("shot", "截图", "monitor"),
            ("pin", "贴图", "copy"),
            ("ocr", "识别", "search"),
        ):
            store.add(
                ActionSpec(key, text, icon=icon, callback=make_callback(text)),
            )

        window_row = QHBoxLayout()
        window_row.setSpacing(20)
        self._float_buttons: list[FloatingButton] = []
        self._float_icons: list[DesktopFloatIcon] = []
        for label, variant in (("surface", "surface"), ("solid", "solid")):
            button = self._float_cell(window_row, label, expandable=True)
            button.set_variant(variant)
            button.set_tooltip(f"助手（{label}）")
            button.set_actions(store)
            self._float_buttons.append(button)
        for label, configure in (
            ("角标 7", lambda item: item.set_badge("7")),
            ("99+", lambda item: item.set_badge("150")),
            ("加载", lambda item: item.set_loading(True)),
            ("禁用", lambda item: item.set_enabled_look(False)),
        ):
            button = self._float_cell(window_row, label)
            configure(button)
            self._float_buttons.append(button)
        window_row.addStretch(1)
        layout.addLayout(window_row)

        desktop_row = QHBoxLayout()
        desktop_row.setSpacing(20)
        # 桌面图标是顶层窗口，不能在建页时就创建：那会在桌面上留下三个没人管的窗口。
        # 这里只放说明，真正的实例在点了「在桌面显示图标」之后才建。
        for label in ("桌面 surface", "桌面 solid", "桌面 角标"):
            desktop_row.addWidget(self._float_label(label))
        desktop_row.addStretch(1)
        layout.addLayout(desktop_row)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        show_desktop = ghost_button("在桌面显示图标")
        hide_desktop = ghost_button("收回桌面图标")
        show_desktop.setProperty("floatAction", "show-desktop")
        hide_desktop.setProperty("floatAction", "hide-desktop")
        show_desktop.clicked.connect(self._show_float_icons)
        hide_desktop.clicked.connect(self._hide_float_icons)
        actions.addWidget(show_desktop)
        actions.addWidget(hide_desktop)
        actions.addStretch(1)
        layout.addLayout(actions)

        radial_row = QHBoxLayout()
        radial_row.setSpacing(8)
        for label, variant in (
            ("环形 8 项", "ring"),
            ("扇形 6 项", "pie"),
            ("紧凑 6 项", "compact"),
        ):
            trigger = ghost_button(label)
            trigger.setProperty("radialCase", variant)
            trigger.clicked.connect(self._radial_launcher(variant))
            radial_row.addWidget(trigger)

        held_button = ghost_button("按住右键试轮盘")
        held_button.setProperty("radialCase", "held")
        held_button.setToolTip("在这个按钮上按住右键不放，甩向一个方向再松手")
        held_button.pressed.connect(self._begin_held)
        held_button.released.connect(self._end_held)
        radial_row.addWidget(held_button)

        toolbar_button = ghost_button("显隐工具条")
        toolbar_button.setProperty("floatAction", "toolbar")
        toolbar_button.clicked.connect(self._toggle_toolbar)
        radial_row.addWidget(toolbar_button)
        radial_row.addStretch(1)
        layout.addLayout(radial_row)

        self._float_status = QLabel("点一个悬浮入口试试。桌面图标是独立窗口，不跟随本窗口。")
        self._float_status.setObjectName("psi6Hint")
        layout.addWidget(self._float_status)
        layout.addStretch(1)
        return self._wrap(header, body)

    def _float_cell(
        self, row: QHBoxLayout, label: str, *, expandable: bool = False
    ) -> FloatingButton:
        """一个固定尺寸的演示位：容器当宿主，按钮按锚点落在其中。

        这些控件是绝对定位的，不能进 layout：布局会把它们挪到布局器算的位置，
        和锚点互相覆盖。所以演示位是固定尺寸的空容器。
        """

        host = QWidget()
        # 竖向留出面板空间：贴顶的按钮朝下展开，三格还要各自一个 48px。
        host.setFixedSize(96, 240)
        host.setProperty("floatCell", label)
        button = FloatingButton(
            host,
            icon="spark",
            tooltip=label,
            expandable=expandable,
            edge="top",
            offset=0.0,
        )
        if expandable:
            # 贴顶时默认会往上展开，在这个小容器里必然越界，改成朝下。
            button.set_expand("down")
        button.show()
        row.addWidget(self._float_label(label, host))
        return button

    def _float_label(self, text: str, above: QWidget | None = None) -> QWidget:
        """一个演示位：上面是控件（若有），下面是说明文字。"""

        cell = QWidget()
        layout = QVBoxLayout(cell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        if above is not None:
            layout.addWidget(above, alignment=Qt.AlignmentFlag.AlignCenter)
        caption = QLabel(text)
        caption.setObjectName("psi6Hint")
        caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(caption)
        return cell

    def _show_float_icons(self) -> None:
        """把三个桌面图标放到主屏右下角。

        它们不在 kit 关闭时自动消失（顶层窗口的语义就是如此），所以这里显式提供收回。
        上一次已经建过就直接显示，不重复创建。
        """

        if not self._float_icons:
            cases = (
                ("桌面 surface", "surface", ""),
                ("桌面 solid", "solid", ""),
                ("桌面 角标", "surface", "3"),
            )
            for label, variant, badge in cases:
                icon = DesktopFloatIcon(icon="monitor", tooltip=label, variant=variant)
                if badge:
                    icon.set_badge(badge)
                self._float_icons.append(icon)
        offset = 0
        for icon in self._float_icons:
            icon.place_default()
            icon.move(icon.x(), max(0, icon.y() - offset))
            offset += icon.height() + 12
            icon.show()
            icon.raise_()
        self._float_status.setText("桌面图标已显示。它们不随本窗口关闭，用「收回」清掉。")

    def _hide_float_icons(self) -> None:
        for icon in self._float_icons:
            icon.close()
        self._float_status.setText("桌面图标已收回。")

    def _radial_launcher(self, variant: str):
        """闭包：按钮点下去打开指定形态。避免 lambda 默认参数让类型检查器推不出类型。"""

        def run() -> None:
            self._open_radial(variant)

        return run

    def _begin_held(self) -> None:
        """按住式入口：在按钮上按住右键，轮盘出来，甩向方向松手执行。"""

        from PySide6.QtGui import QCursor

        from psi6.ui.actions import ActionSpec
        from psi6.ui.floating.held_radial import HeldRadial
        from psi6.ui.radial.radial_menu import RadialMenu

        if self._radial is None:
            self._radial = RadialMenu(self, title="按住选择")
            for key, text, icon in (
                ("up", "向上", "download"),
                ("right", "向右", "send"),
                ("down", "向下", "refresh"),
                ("left", "向左", "arrow-left"),
            ):
                self._radial.add_action(
                    ActionSpec(
                        key,
                        text,
                        icon=icon,
                        callback=lambda: None,
                    )
                )
            self._held = HeldRadial(self._radial, hold_ms=0)
        held = self._held
        if held is not None:
            held.press(QCursor.pos(), Qt.MouseButton.RightButton)

    def _end_held(self) -> None:
        from PySide6.QtGui import QCursor

        if self._held is not None and self._held.is_active():
            self._held.release(QCursor.pos())

    def _toggle_toolbar(self) -> None:
        """贴边工具条：收起只剩把手，展开沿边排开。"""

        from psi6.ui.actions import ActionSpec
        from psi6.ui.floating.floating_toolbar import FloatingToolbar

        if self._toolbar is None:
            self._toolbar = FloatingToolbar(self, name="kit-tools", text="工具", edge="right")
            for key, text, icon in (
                ("shot", "截图", "monitor"),
                ("pin", "贴图", "copy"),
                ("ocr", "识别", "search"),
                ("send", "发送", "send"),
            ):
                self._toolbar.add_action(ActionSpec(key, text, icon=icon, callback=lambda: None))
            self._toolbar.show()
            self._toolbar.expand()
        else:
            self._toolbar.toggle()

    def _open_radial(self, variant: str) -> None:
        """在当前光标处打开轮盘，演示三种形态。"""

        from PySide6.QtGui import QCursor

        from psi6.ui.radial.radial_menu import RadialMenu

        self._radial = RadialMenu(self, title="操作", variant=variant)
        labels = (
            ("copy", "复制", "copy"),
            ("delete", "删除", "trash"),
            ("rename", "重命名", "file"),
            ("export", "导出", "download"),
            ("share", "分享", "send"),
            ("print", "打印", "file-plus"),
            ("search", "查找", "search"),
            ("settings", "设置", "settings"),
        )
        limit = {"ring": 8, "pie": 6, "compact": 6}[variant]

        def make_callback(name: str):
            def run() -> None:
                self.statusBar().showMessage(f"轮盘 · 已选 {name}")

            return run

        for key, text, icon in labels[:limit]:
            danger = key == "delete"
            self._radial.add_action(
                ActionSpec(
                    key,
                    text,
                    icon=icon,
                    danger=danger,
                    callback=make_callback(text),
                )
            )
        self._radial.triggered.connect(
            lambda key: self.statusBar().showMessage(f"轮盘 · 已执行 {key}")
        )
        self._radial.popup_at(QCursor.pos())

    def _float_bump(self, counter: dict[str, int], name: str) -> None:
        """展开面板里点了某一项后的可见反馈。"""

        counter["n"] += 1
        self.statusBar().showMessage(f"浮动 · 已触发 {name}（第 {counter['n']} 次）")

    def _page_compose(self) -> QWidget:
        """文件索引那一套放进本窗口，用来看组合后是否仍然一致。"""

        header = PageHeader(
            "组合",
            hint="表单、开始、取消、空表、忙碌、日志和状态栏进度在同一个窗口里。",
            icon="grid",
        )
        form = pydantic_form(self._app.load_config(FileIndexParams))
        start = primary_button("开始")
        cancel = ghost_button("取消")
        cancel.setEnabled(False)
        table = DataTable(FILE_INDEX_COLUMNS)
        log = LogPanel()
        progress = StatusProgress(self.statusBar())
        current: list[TaskHandle] = []

        def set_idle(message: str) -> None:
            table.set_busy(False)
            progress.finish(message)
            start.setEnabled(True)
            cancel.setEnabled(False)
            self.statusBar().showMessage(message)

        def start_job() -> None:
            try:
                params = form.get_model()
            except FormError as exc:
                self._app.notifier.error(str(exc))
                return
            self._app.save_config(params)
            start.setEnabled(False)
            cancel.setEnabled(True)
            table.set_busy(True, "正在索引")

            def ok(outcome: JobOutcome) -> None:
                table.set_rows(outcome.rows)
                set_idle(outcome.message)

            def failed(message: str) -> None:
                self._app.notifier.error(message)
                set_idle(message)

            current[:] = [
                self._app.runner.submit(
                    run_file_index,
                    params,
                    on_progress=progress.set_progress,
                    on_log=log.append,
                    on_succeeded=ok,
                    on_failed=failed,
                    on_cancelled=lambda: set_idle("已取消"),
                    exclusive="index",
                )
            ]

        start.clicked.connect(start_job)
        cancel.clicked.connect(lambda: current and current[-1].cancel())
        actions = ActionBar()
        actions.add_left(start)
        actions.add_left(cancel)
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(10)
        column.addWidget(form)
        column.addWidget(actions)
        column.addWidget(table, stretch=1)
        column.addWidget(log, stretch=1)
        return self._wrap(header, body)

    def _page_docs(self) -> QWidget:
        """MarkdownView 的长文档形态：标题、列表、代码和引用同屏。"""

        header = PageHeader(
            "文档",
            hint="MarkdownView 只读渲染：正文与链接取 palette，代码块用下沉底色和等宽字体。",
            icon="file",
        )
        view = MarkdownView()
        view.set_markdown(_DOCS_MARKDOWN)
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(12)
        column.addWidget(view, stretch=1)
        return self._wrap(header, body)

    def _page_diff(self) -> QWidget:
        """DiffView 的样张：块头、上下文、成对删增和行内改动。"""

        header = PageHeader(
            "差异",
            hint="DiffView 只读展示补丁：左旧右新行号，块头带坐标，成对删增行标出改动的字符。",
            icon="git-branch",
        )
        view = DiffView()
        view.set_lines(_DIFF_LINES)
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(12)
        column.addWidget(view, stretch=1)
        return self._wrap(header, body)

    def _apply_theme(self, theme: str | Theme | type[Theme]) -> None:
        self._app.set_theme(theme)
        self.shell.sidebar.apply_metrics()
        self.shell.sidebar.refresh_icons()
        self.update()
        name = theme if isinstance(theme, str) else theme.name
        self._banner.set_notice(f"已应用主题：{name}", tone="success")
        self.statusBar().showMessage(f"主题 {name}")

    def _density_text(self, effective: str | None = None) -> str:
        label = {
            "compact": "紧凑尺寸",
            "modern": "宽松尺寸",
            "theme": "主题自带尺寸",
        }.get(effective or "", "")
        detail = f" · 生效 {label}" if label else ""
        return (
            f"当前密度：{self._app.density_mode}{detail} · "
            f"控件高 {self._app.tokens.control_height}px"
        )

    def _focus_text(self) -> str:
        if self._app.focus_ring:
            return "焦点环：开启 · Tab 聚焦时显示品牌色环（键盘可见性）"
        return "焦点环：关闭 · 聚焦不改外观与尺寸，只抑制原生焦点框"

    def _motion_text(self) -> str:
        if self._app.reduced_motion:
            return "动效：已减少 · 所有动画直接到终值，功能不变"
        fast = self._app.tokens.motion_fast_ms
        slow = self._app.tokens.motion_ms
        return f"动效：开启 · 悬停与按下 {fast}ms，位移与显隐 {slow}ms"

    def _apply_motion(self, enabled: bool) -> None:
        self._app.set_reduced_motion(not enabled)
        if self._motion_note is not None:
            self._motion_note.setText(self._motion_text())
        self.shell.sidebar.refresh_icons()
        self.update()
        self._banner.set_notice(self._motion_text(), tone="success")
        self.statusBar().showMessage(self._motion_text())

    def _apply_focus_ring(self, enabled: bool) -> None:
        self._app.set_focus_ring(enabled)
        if self._focus_note is not None:
            self._focus_note.setText(self._focus_text())
        self.shell.sidebar.refresh_icons()
        self.update()
        self._banner.set_notice(self._focus_text(), tone="success")
        self.statusBar().showMessage(self._focus_text())

    def _apply_density(self, mode: str) -> None:
        self._app.set_density_mode(mode)
        self.shell.sidebar.refresh_icons()
        self.update()
        self._banner.set_notice(f"密度模式：{mode}", tone="success")
        if self._density_note is not None:
            self.statusBar().showMessage(self._density_note.text())

    def _on_density_changed(self, effective: str) -> None:
        """窗口尺寸触发的自动翻转也更新说明；窗口已销毁时静默跳过。"""

        with contextlib.suppress(Exception):
            if self._density_note is not None:
                self._density_note.setText(self._density_text(effective))


def main() -> None:
    """打开样例工作台。``--workbench`` 仍打开带状态矩阵的组件目录。"""

    import sys

    if "--workbench" in sys.argv:
        # 业务应用默认不画焦点环；组件目录要展示「状态矩阵」的焦点态，显式开启。
        app = App("psi6-kit", theme="light", density="auto", focus_ring=True)
        raise SystemExit(app.run(KitWindow(app), tray=True, restore_geometry=True))
    from psi6.examples.showroom import main as showroom_main

    showroom_main()
