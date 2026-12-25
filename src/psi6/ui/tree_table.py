"""树表：层级结果表，带表头排序。

与 ``TreeView`` 的分工：``TreeView`` 是「一列树 + 若干列」的轻量浏览；
``TreeTable`` 在它之上加**表头排序**——点表头或 ``sort_by`` 按某一列重排
**同一父节点下的兄弟**，父子的包含关系不变。两者共用 ``TreeNode`` /
``TreeColumn``，不另造第二套节点模型；筛选、懒加载、busy、空态、右键菜单
全部继承 ``TreeView`` 的既有语义。

排序键的取值规则与 ``DataTable`` 一致（``_sort_value``）：数字、文本各自
成组，空值永远排在最后。排序只影响显示顺序，``set_nodes`` 给出的原始
``children`` 顺序不被改写。

典型用法：

    table = TreeTable([TreeColumn("name", "名称", stretch=True),
                       TreeColumn("size", "大小")])
    table.set_nodes([root])
    table.sort_by("size", descending=True)
    table.node_activated.connect(on_open)
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget

from psi6.ui.data_table import _sort_value
from psi6.ui.tree_view import TreeColumn, TreeNode, TreeView


class TreeTable(TreeView):
    """层级结果表：树 + 表头排序。平铺数据用 ``DataTable``。"""

    def __init__(
        self,
        columns: Sequence[TreeColumn | str] | None = None,
        parent: QWidget | None = None,
        *,
        empty_title: str = "暂无数据",
        empty_hint: str = "运行任务后，结果会显示在这里。",
        child_loader: Callable[[TreeNode | None], Sequence[TreeNode]] | None = None,
    ) -> None:
        super().__init__(
            columns,
            parent,
            empty_title=empty_title,
            empty_hint=empty_hint,
            child_loader=child_loader,
        )
        self._sort_key: str | None = None
        self._sort_descending = False
        self._tree.setAccessibleName("树表")
        # 排序在模型里做（_rebuild_display / fetchMore 都会经过 sorter），
        # 这样筛选、重载、懒加载取回的兄弟节点都按同一规则排。
        self._model._sorter = self._sort_siblings
        header = self._tree.header()
        header.sectionClicked.connect(self._cycle_sort)

    # -- 排序 --------------------------------------------------------------
    def sort_by(self, key: str, *, descending: bool = False) -> None:
        """按列排序：兄弟节点内递归重排，层级不变。空值排在最后。

        排序前后保留选中的节点、当前节点、展开状态和滚动位置。
        之后的 ``set_nodes`` / ``set_filter`` 沿用同一规则。
        """

        if not any(column.key == key for column in self._columns):
            return
        selected = [node.id for node in self.selected_nodes()]
        current = self._tree.currentIndex()
        current_node = current.internalPointer() if current.isValid() else None
        current_id = current_node.id if isinstance(current_node, TreeNode) else None
        scroll = self._tree.verticalScrollBar().value()
        self._sort_key = key
        self._sort_descending = descending
        self._model._rebuild_display(reset=True)
        self._restore_view(selected, current_id, scroll)
        self._apply_sort_indicator()

    def clear_sort(self) -> None:
        """取消排序，回到 ``set_nodes`` 给出的原始顺序。"""

        if self._sort_key is None:
            return
        selected = [node.id for node in self.selected_nodes()]
        scroll = self._tree.verticalScrollBar().value()
        self._sort_key = None
        self._sort_descending = False
        self._model._rebuild_display(reset=True)
        self._restore_view(selected, None, scroll)
        self._apply_sort_indicator()

    def sort_state(self) -> tuple[str | None, bool]:
        """当前排序 ``(列 key, 是否降序)``；未排序时 ``(None, False)``。"""

        return self._sort_key, self._sort_descending

    def clear(self) -> None:
        """清空所有节点，并取消排序。"""

        self._sort_key = None
        self._sort_descending = False
        super().clear()
        self._apply_sort_indicator()

    # -- 排序内部 ------------------------------------------------------------
    def _sort_siblings(self, nodes: Sequence[TreeNode]) -> list[TreeNode]:
        """排序键语义与 ``DataTable._sorted`` 一致：类型分组、空值最后。"""

        if self._sort_key is None:
            return list(nodes)
        key = self._sort_key
        values = {id(node): _sort_value(node.data.get(key)) for node in nodes}
        present = [node for node in nodes if not values[id(node)][0]]
        missing = [node for node in nodes if values[id(node)][0]]
        present.sort(key=lambda node: values[id(node)][1:], reverse=self._sort_descending)
        return present + missing

    def _cycle_sort(self, section: int) -> None:
        """表头点击循环：升 → 降 → 还原。与 ``DataTable`` 同一节奏。"""

        if section < 0 or section >= len(self._columns):
            return
        key = self._columns[section].key
        if self._sort_key != key:
            self.sort_by(key, descending=False)
            return
        if not self._sort_descending:
            self.sort_by(key, descending=True)
            return
        self.clear_sort()

    def _apply_sort_indicator(self) -> None:
        header = self._tree.header()
        if self._sort_key is None:
            header.setSortIndicatorShown(False)
            return
        index = next(
            (
                position
                for position, column in enumerate(self._columns)
                if column.key == self._sort_key
            ),
            None,
        )
        if index is None:
            header.setSortIndicatorShown(False)
            return
        header.setSortIndicatorShown(True)
        order = (
            Qt.SortOrder.DescendingOrder if self._sort_descending else Qt.SortOrder.AscendingOrder
        )
        header.setSortIndicator(index, order)

    def _restore_view(
        self,
        selected_ids: Sequence[str],
        current_id: str | None,
        scroll: int,
    ) -> None:
        """模型重排后恢复展开、选中、当前节点与滚动位置。

        展开状态由 ``TreeView`` 的 expanded / collapsed 信号维护在
        ``_expanded`` 里，模型重置不会清掉它，这里负责把它重新落到视图上。
        """

        for node_id in self._expanded:
            index = self._find_index(node_id)
            if index.isValid():
                self._tree.expand(index)
        selection = self._tree.selectionModel()
        if selection is not None:
            for node_id in selected_ids:
                index = self._find_index(node_id)
                if index.isValid():
                    selection.select(
                        index,
                        selection.SelectionFlag.Select | selection.SelectionFlag.Rows,
                    )
        if current_id is not None:
            index = self._find_index(current_id)
            if index.isValid():
                self._tree.setCurrentIndex(index)
        self._tree.verticalScrollBar().setValue(scroll)
