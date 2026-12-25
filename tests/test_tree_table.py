"""TreeTable 表头排序：兄弟重排、层级不变、视图状态保留。"""

from __future__ import annotations

import time

from PySide6.QtCore import QModelIndex, QPoint, Qt
from pytestqt.qtbot import QtBot

from psi6.ui.catalog import _USAGE
from psi6.ui.tree_table import TreeTable
from psi6.ui.tree_view import _ROOT_KEY, TreeColumn, TreeNode


def _root() -> QModelIndex:
    return QModelIndex()


def _sample_tree() -> list[TreeNode]:
    return [
        TreeNode(
            id="src",
            data={"name": "src", "size": 812},
            children=[
                TreeNode(id="b", data={"name": "beta.py", "size": 210}),
                TreeNode(id="a", data={"name": "alpha.py", "size": 34}),
                TreeNode(id="c", data={"name": "gamma.py", "size": None}),
            ],
        ),
        TreeNode(id="docs", data={"name": "docs", "size": 54}),
        TreeNode(id="readme", data={"name": "README.md", "size": 12}),
    ]


def _visible_ids(table: TreeTable, parent: QModelIndex | None = None) -> list[str]:
    model = table._model
    base = _root() if parent is None else parent
    return [
        model.index(row, 0, base).internalPointer().id
        for row in range(model.rowCount(base))
    ]


def test_sort_reorders_siblings_but_keeps_hierarchy(qtbot: QtBot) -> None:
    table = TreeTable([TreeColumn("name", "名称", stretch=True), TreeColumn("size", "大小")])
    qtbot.addWidget(table)
    nodes = _sample_tree()
    table.set_nodes(nodes)
    table.sort_by("size")
    # 根层按 size 升序；空值（gamma.py）排在兄弟的最后。
    assert _visible_ids(table) == ["readme", "docs", "src"]
    src_index = table._find_index("src")
    assert _visible_ids(table, src_index) == ["a", "b", "c"]
    # 原始 children 顺序不被改写：模型源头仍是 set_nodes 给的顺序。
    assert [node.id for node in table._model._source[_ROOT_KEY]] == ["src", "docs", "readme"]
    src_node = next(node for node in nodes if node.id == "src")
    assert [child.id for child in src_node.children] == ["b", "a", "c"]


def test_sort_descending(qtbot: QtBot) -> None:
    table = TreeTable([TreeColumn("name"), TreeColumn("size")])
    qtbot.addWidget(table)
    table.set_nodes(_sample_tree())
    table.sort_by("size", descending=True)
    assert _visible_ids(table) == ["src", "docs", "readme"]
    assert _visible_ids(table, table._find_index("src"))[:2] == ["b", "a"]


def test_sort_keeps_selection_expansion_and_scroll(qtbot: QtBot) -> None:
    table = TreeTable([TreeColumn("name"), TreeColumn("size")])
    qtbot.addWidget(table)
    table.set_nodes(_sample_tree())
    table.expand_to("a")
    table.select_node("a")
    table.sort_by("size")
    assert table._tree.isExpanded(table._find_index("src"))
    assert [node.id for node in table.selected_nodes()] == ["a"]
    table.sort_by("size", descending=True)
    assert [node.id for node in table.selected_nodes()] == ["a"]


def test_header_click_cycles_asc_desc_none(qtbot: QtBot) -> None:
    table = TreeTable([TreeColumn("name"), TreeColumn("size")])
    qtbot.addWidget(table)
    table.set_nodes(_sample_tree())
    header = table._tree.header()
    size_column = 1
    header.sectionClicked.emit(size_column)
    assert table.sort_state() == ("size", False)
    header.sectionClicked.emit(size_column)
    assert table.sort_state() == ("size", True)
    header.sectionClicked.emit(size_column)
    assert table.sort_state() == (None, False)
    # 还原为 set_nodes 给出的原始顺序。
    assert _visible_ids(table) == ["src", "docs", "readme"]


def test_sort_unknown_column_is_noop(qtbot: QtBot) -> None:
    table = TreeTable([TreeColumn("name")])
    qtbot.addWidget(table)
    table.set_nodes(_sample_tree())
    table.sort_by("missing")
    assert table.sort_state() == (None, False)
    assert _visible_ids(table) == ["src", "docs", "readme"]


def test_filter_and_sort_compose(qtbot: QtBot) -> None:
    table = TreeTable([TreeColumn("name"), TreeColumn("size")])
    qtbot.addWidget(table)
    table.set_nodes(_sample_tree())
    table.sort_by("size")
    table.set_filter("py")
    # 命中链（src + 三个 .py）保留，且仍按 size 排。
    assert _visible_ids(table) == ["src"]
    assert _visible_ids(table, table._find_index("src")) == ["a", "b", "c"]


def test_lazy_children_arrive_sorted(qtbot: QtBot) -> None:
    def loader(parent: TreeNode | None) -> list[TreeNode]:
        if parent is None:
            return [TreeNode(id="root", data={"name": "root", "size": 1}, has_children=True)]
        return [
            TreeNode(id="y", data={"name": "y", "size": 2}),
            TreeNode(id="x", data={"name": "x", "size": 1}),
        ]

    table = TreeTable(
        [TreeColumn("name"), TreeColumn("size")],
        child_loader=loader,
    )
    qtbot.addWidget(table)
    table.sort_by("size")
    root_index = table._find_index("root")
    table._tree.expand(root_index)
    assert _visible_ids(table, root_index) == ["x", "y"]


def test_clear_resets_sort(qtbot: QtBot) -> None:
    table = TreeTable([TreeColumn("name"), TreeColumn("size")])
    qtbot.addWidget(table)
    table.set_nodes(_sample_tree())
    table.sort_by("size")
    table.clear()
    assert table.sort_state() == (None, False)
    table.set_nodes(_sample_tree())
    assert _visible_ids(table) == ["src", "docs", "readme"]


def test_catalog_cross_references_siblings() -> None:
    usage = _USAGE["TreeTable"]
    joined = " ".join(usage)
    assert "TreeView" in joined
    assert "DataTable" in joined
    assert "TreeTable" in " ".join(_USAGE["TreeView"])
    assert "Chart" in " ".join(_USAGE["Sparkline"])


def test_context_menu_target_uses_tree(qtbot: QtBot) -> None:
    table = TreeTable([TreeColumn("name")])
    qtbot.addWidget(table)
    table.set_nodes(_sample_tree())
    table.show()
    qtbot.waitExposed(table)
    target = table._context_menu_target(QPoint(4, 10))
    assert target is not None and target.key == "src"
    assert Qt.ItemFlag.ItemIsSelectable in table._model.flags(table._find_index("src"))


def _wide_tree(roots: int, children: int) -> list[TreeNode]:
    return [
        TreeNode(
            id=f"r{root}",
            data={"name": f"root-{root}", "size": root},
            children=[
                TreeNode(
                    id=f"r{root}-c{child}",
                    data={"name": f"child-{root}-{child}", "size": child},
                )
                for child in range(children)
            ],
        )
        for root in range(roots)
    ]


def test_find_index_tracks_row_after_sort(qtbot: QtBot) -> None:
    table = TreeTable([TreeColumn("name"), TreeColumn("size")])
    qtbot.addWidget(table)
    table.set_nodes(_sample_tree())
    table.sort_by("size")
    readme = table._find_index("readme")
    src = table._find_index("src")
    alpha = table._find_index("a")
    assert readme.isValid() and readme.row() == 0
    assert src.isValid() and src.row() == 2
    assert alpha.isValid() and alpha.row() == 0
    assert alpha.parent().internalPointer().id == "src"
    table.set_filter("docs")
    assert not table._find_index("src").isValid()
    assert table._find_index("docs").isValid()
    assert not table._find_index("missing").isValid()


def test_find_index_many_lookups_stay_responsive(qtbot: QtBot) -> None:
    """上万节点时按 id 查找必须走索引，不能每次从根递归扫整棵树。"""

    table = TreeTable([TreeColumn("name"), TreeColumn("size")])
    qtbot.addWidget(table)
    table.set_nodes(_wide_tree(200, 50))
    # 取每组最后一个孩子：旧实现每次都要从根扫到树尾，足以暴露平方级查找。
    ids = [f"r{root}-c49" for root in range(200)]
    started = time.perf_counter()
    for node_id in ids:
        index = table._find_index(node_id)
        assert index.isValid()
        assert index.internalPointer().id == node_id
    elapsed = time.perf_counter() - started
    assert elapsed < 0.25


def test_sort_restores_many_expanded_nodes_quickly(qtbot: QtBot) -> None:
    """排序后要恢复大量展开节点；定位这些节点不能再平方级搜索。"""

    table = TreeTable([TreeColumn("name"), TreeColumn("size")])
    qtbot.addWidget(table)
    table.set_nodes(_wide_tree(200, 50))
    table._expanded = {f"r{root}" for root in range(200)} | {
        f"r{root}-c49" for root in range(200)
    }
    started = time.perf_counter()
    table.sort_by("size")
    elapsed = time.perf_counter() - started
    # 查找本身已是索引；剩下的时间主要是把展开状态写回 QTreeView。
    assert elapsed < 0.6
    child = table._find_index("r0-c49")
    assert child.isValid()
    assert child.parent().internalPointer().id == "r0"
    assert table._tree.isExpanded(table._find_index("r0"))
