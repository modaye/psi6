"""对话框封装可调用。"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QMessageBox, QWidget
from pytestqt.qtbot import QtBot

from psi6.ui import dialogs


def test_inform_does_not_raise(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    widget = QWidget()
    qtbot.addWidget(widget)
    monkeypatch.setattr(dialogs.QMessageBox, "information", lambda *args, **kwargs: None)
    dialogs.inform(widget, "标题", "内容")


def test_confirm_yes(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    widget = QWidget()
    qtbot.addWidget(widget)
    monkeypatch.setattr(
        dialogs.QMessageBox,
        "question",
        lambda *args, **kwargs: QMessageBox.StandardButton.Yes,
    )
    assert dialogs.confirm(widget, "确认", "继续？") is True


def test_confirm_no(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    """默认按钮是「否」：直接回车不会误删数据。"""

    widget = QWidget()
    qtbot.addWidget(widget)
    monkeypatch.setattr(
        dialogs.QMessageBox,
        "question",
        lambda *args, **kwargs: QMessageBox.StandardButton.No,
    )
    assert dialogs.confirm(widget, "确认", "继续？") is False


def test_warn_does_not_raise(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    widget = QWidget()
    qtbot.addWidget(widget)
    monkeypatch.setattr(dialogs.QMessageBox, "warning", lambda *args, **kwargs: None)
    dialogs.warn(widget, "标题", "内容")


@pytest.fixture
def created_boxes(monkeypatch: pytest.MonkeyPatch) -> list[QMessageBox]:
    """捕获 ``fail`` 创建的 ``QMessageBox``，并让 ``exec`` 立即返回。"""

    boxes: list[QMessageBox] = []
    real_init = QMessageBox.__init__

    def record_init(self: QMessageBox, *args, **kwargs) -> None:
        real_init(self, *args, **kwargs)
        boxes.append(self)

    monkeypatch.setattr(QMessageBox, "__init__", record_init)
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.StandardButton.Ok)
    return boxes


def test_fail_without_detail(qtbot: QtBot, created_boxes: list[QMessageBox]) -> None:
    """没有 ``detail`` 时不给「显示详细信息」按钮。"""

    widget = QWidget()
    qtbot.addWidget(widget)
    dialogs.fail(widget, "失败", "索引未完成")
    assert len(created_boxes) == 1
    assert created_boxes[0].detailedText() == ""


def test_fail_with_detail_keeps_the_trace(qtbot: QtBot, created_boxes: list[QMessageBox]) -> None:
    """``detail`` 进可展开区域，默认收起。"""

    widget = QWidget()
    qtbot.addWidget(widget)
    dialogs.fail(widget, "失败", "索引未完成", detail="Traceback ...")
    assert created_boxes[0].detailedText() == "Traceback ..."
