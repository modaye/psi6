"""Chart 柱状 / 折线：数据校验、绘制、图例与悬停。"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QRectF, Qt
from pytestqt.qtbot import QtBot

from psi6.ui.catalog import _USAGE
from psi6.ui.chart import Chart, ChartSeries


def _filled(kind: str = "bar") -> Chart:
    chart = Chart(kind=kind)
    chart.set_categories(("一", "二", "三"))
    chart.set_series(
        [
            ChartSeries("通过", (12, 18, 9), tone="success"),
            ChartSeries("失败", (1, 0, 3), tone="danger"),
        ]
    )
    return chart


def test_kind_must_be_bar_or_line() -> None:
    with pytest.raises(ValueError, match="bar"):
        Chart(kind="pie")


def test_series_limit_is_five() -> None:
    chart = Chart()
    with pytest.raises(ValueError, match="DataTable"):
        chart.set_series([ChartSeries(f"s{nth}", (1, 2)) for nth in range(6)])


def test_tone_must_be_semantic_name() -> None:
    chart = Chart()
    with pytest.raises(ValueError, match="tone"):
        chart.set_series([ChartSeries("s", (1,), tone="#ff0000")])


def test_values_must_match_categories() -> None:
    chart = Chart()
    chart.set_categories(("一", "二", "三"))
    with pytest.raises(ValueError, match="类目"):
        chart.set_series([ChartSeries("s", (1, 2))])


def test_paint_runs_for_filled_empty_and_hidden(qtbot: QtBot) -> None:
    chart = _filled()
    qtbot.addWidget(chart)
    chart.resize(420, 200)
    chart.show()
    qtbot.waitExposed(chart)
    assert chart.grab() is not None  # 双系列 + 图例
    chart._hidden.add("通过")
    assert chart.grab() is not None  # 隐藏一个系列后重算比例
    chart._hidden.add("失败")
    assert chart.grab() is not None  # 全隐藏：只剩轴与标签
    empty = Chart()
    qtbot.addWidget(empty)
    empty.resize(420, 200)
    assert empty.grab() is not None  # 空态


def test_line_chart_paints(qtbot: QtBot) -> None:
    chart = _filled(kind="line")
    qtbot.addWidget(chart)
    chart.resize(420, 200)
    chart.show()
    qtbot.waitExposed(chart)
    assert chart.grab() is not None


def test_hover_band_and_hit_testing(qtbot: QtBot) -> None:
    chart = _filled()
    qtbot.addWidget(chart)
    chart.resize(420, 200)
    chart.show()
    qtbot.waitExposed(chart)
    chart.grab()  # 让 _legend_rects 就位
    layout = chart._layout()
    assert layout is not None
    assert isinstance(layout.plot, QRectF)
    # 类目命中：band 内任意 x 归到对应类目。
    assert chart._category_at(layout, layout.plot.left() + 1) == 0
    assert chart._category_at(layout, layout.plot.right() - 1) == 2
    # 悬停高亮不炸，退出清理。
    chart._set_hover((1, 0))
    assert chart._hover == (1, 0)
    assert chart.grab() is not None
    chart._set_hover(None)
    assert chart._hover is None


def test_legend_click_toggles_series(qtbot: QtBot) -> None:
    chart = _filled()
    qtbot.addWidget(chart)
    chart.resize(420, 200)
    chart.show()
    qtbot.waitExposed(chart)
    chart.grab()
    assert chart._legend_rects, "双系列应有图例"
    name, rect = chart._legend_rects[0]
    toggled: list[tuple[str, bool]] = []
    chart.series_toggled.connect(lambda n, v: toggled.append((n, v)))
    qtbot.mouseClick(
        chart, Qt.MouseButton.LeftButton, pos=QPoint(int(rect.center().x()), int(rect.center().y()))
    )
    assert toggled == [(name, False)]
    assert name in chart._hidden
    qtbot.mouseClick(
        chart, Qt.MouseButton.LeftButton, pos=QPoint(int(rect.center().x()), int(rect.center().y()))
    )
    assert toggled == [(name, False), (name, True)]
    assert name not in chart._hidden


def test_single_series_has_no_legend(qtbot: QtBot) -> None:
    chart = Chart(kind="line")
    qtbot.addWidget(chart)
    chart.resize(420, 200)
    chart.set_categories(("一", "二"))
    chart.set_series([ChartSeries("耗时", (1.0, 2.0))])
    chart.show()
    qtbot.waitExposed(chart)
    chart.grab()
    assert chart._legend_rects == []


def test_layout_scales_to_visible_series(qtbot: QtBot) -> None:
    chart = Chart()
    qtbot.addWidget(chart)
    chart.resize(420, 200)
    chart.set_categories(("一", "二"))
    chart.set_series(
        [
            ChartSeries("高", (100, 80)),
            ChartSeries("低", (1, 2)),
        ]
    )
    chart._hidden.add("高")
    layout = chart._layout()
    assert layout is not None
    # 只剩「低」时比例按可见系列算：0 在底边，跨度就是 0..2。
    assert layout.lo == 0
    assert layout.span == 2
    assert layout.zero_y == layout.plot.bottom()
    top_of_two = layout.y_of(2)
    assert top_of_two == pytest.approx(layout.plot.top())


def test_catalog_cross_references_sparkline() -> None:
    joined = " ".join(_USAGE["Chart"])
    assert "Sparkline" in joined
    assert "DataTable" in joined
    assert "Chart" in " ".join(_USAGE["Sparkline"])
