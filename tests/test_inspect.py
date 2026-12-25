"""运行中界面检查：只读快照、截图和本机 live 口。"""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtWidgets import QHBoxLayout, QWidget
from pytestqt.qtbot import QtBot

from psi6.runtime.app import App
from psi6.runtime.inspect import (
    DEFAULT_INSPECT_HOST,
    capture_screenshot,
    fetch_live_screenshot,
    fetch_live_snapshot,
    inspect_server_endpoint,
    inspect_server_running,
    snapshot_json,
    snapshot_ui,
    start_inspect_server,
    stop_inspect_server,
)
from psi6.ui.buttons import ghost_button, primary_button
from psi6.ui.desktop_window import DesktopWindow


@pytest.fixture(autouse=True)
def _stop_inspect_server() -> Iterator[None]:
    """检查口默认关闭；每个测试结束后也必须关掉，避免端口串到下一条。"""

    stop_inspect_server()
    yield
    stop_inspect_server()


def _task_window(qtbot: QtBot, title: str = "检查窗") -> DesktopWindow:
    """带「开始」「取消」的任务页，供快照核对按钮文字。"""

    window = DesktopWindow(title=title)
    body = QWidget()
    row = QHBoxLayout(body)
    start = primary_button("开始")
    cancel = ghost_button("取消")
    cancel.setEnabled(False)
    row.addWidget(start)
    row.addWidget(cancel)
    window.set_body(body)
    window.resize(640, 420)
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)
    return window


def _walk(node: dict) -> list[dict]:
    found = [node]
    for child in node.get("children", []):
        found.extend(_walk(child))
    return found


def _assert_no_qt_pointers(payload: object) -> None:
    """快照只给 Agent 核对界面，不能带出 Qt 内部指针。"""

    dumped = json.dumps(payload, ensure_ascii=False)
    lowered = dumped.lower()
    for banned in ("winid", "internalid", "effectivewinid", "0x", "qwidget*", "shiboken"):
        assert banned not in lowered
    if isinstance(payload, dict):
        for key, value in payload.items():
            assert key not in {"id", "ptr", "pointer", "winId", "internalId"}
            _assert_no_qt_pointers(value)
    elif isinstance(payload, list):
        for item in payload:
            _assert_no_qt_pointers(item)


def test_snapshot_exports_theme_tokens_windows_and_tree(qtbot: QtBot, tmp_path: Path) -> None:
    app = App(
        "psi6-inspect-snapshot",
        theme="light",
        density="modern",
        focus_ring=True,
        config_root=tmp_path,
    )
    window = _task_window(qtbot)
    data = snapshot_ui(app)

    assert data["theme"] == "light"
    assert data["density"] == "modern"
    assert data["focus_ring"] is True
    assert data["tokens"]["color_primary"] == app.tokens.color_primary
    assert data["tokens"]["control_height"] == app.tokens.control_height
    assert "color_pressed" in data["tokens"]

    titles = {item["title"] for item in data["windows"]}
    assert "检查窗" in titles
    record = next(item for item in data["windows"] if item["title"] == "检查窗")
    assert record["visible"] is True
    assert record["geometry"]["width"] == window.width()
    assert record["geometry"]["height"] == window.height()

    nodes = _walk(record["tree"])
    texts = {node["text"] for node in nodes}
    assert "开始" in texts
    assert "取消" in texts
    start = next(node for node in nodes if node["text"] == "开始")
    cancel = next(node for node in nodes if node["text"] == "取消")
    assert start["class"] == "QPushButton"
    assert start["objectName"] == "psi6Primary"
    assert start["enabled"] is True
    assert start["visible"] is True
    assert start["geometry"]["width"] > 0
    assert cancel["enabled"] is False
    _assert_no_qt_pointers(data)

    encoded = snapshot_json(app)
    assert json.loads(encoded)["theme"] == "light"


def test_snapshot_screenshot_writes_png(qtbot: QtBot, tmp_path: Path) -> None:
    app = App("psi6-inspect-shot", theme="light", config_root=tmp_path)
    window = _task_window(qtbot)
    path = tmp_path / "inspect.png"
    data = snapshot_ui(app, screenshot=path)
    assert window.isVisible()
    assert path.is_file()
    assert path.stat().st_size > 0
    assert data["screenshot"] == str(path)
    written = capture_screenshot(tmp_path / "again.png")
    assert written.is_file()
    assert written.stat().st_size > 0


def test_inspect_server_is_off_until_started(qtbot: QtBot, tmp_path: Path) -> None:
    App("psi6-inspect-off", theme="light", config_root=tmp_path)
    assert inspect_server_running() is False
    assert inspect_server_endpoint() is None


def test_inspect_server_rejects_non_loopback_bind(qtbot: QtBot, tmp_path: Path) -> None:
    app = App("psi6-inspect-bind", theme="light", config_root=tmp_path)
    with pytest.raises(ValueError, match=r"127\.0\.0\.1"):
        start_inspect_server(app, host="0.0.0.0", port=0)

    assert inspect_server_running() is False


def test_live_inspect_server_serves_snapshot_and_shot(qtbot: QtBot, tmp_path: Path) -> None:
    app = App(
        "psi6-inspect-live",
        theme="light",
        density="compact",
        focus_ring=False,
        config_root=tmp_path,
    )
    window = _task_window(qtbot, title="Live窗")
    endpoint = start_inspect_server(app, host=DEFAULT_INSPECT_HOST, port=0)
    assert window.isVisible()
    assert inspect_server_running() is True
    assert endpoint.host == "127.0.0.1"
    assert endpoint.port > 0
    assert inspect_server_endpoint() == endpoint

    snapshot_box: dict[str, object] = {}
    shot_box: dict[str, object] = {}
    shot_path = tmp_path / "live.png"

    def _fetch() -> None:
        snapshot_box["data"] = fetch_live_snapshot(host=endpoint.host, port=endpoint.port)
        shot_box["path"] = fetch_live_screenshot(shot_path, host=endpoint.host, port=endpoint.port)

    worker = threading.Thread(target=_fetch)
    worker.start()
    qtbot.waitUntil(lambda: not worker.is_alive(), timeout=5000)
    worker.join()

    data = snapshot_box["data"]
    assert isinstance(data, dict)
    assert data["theme"] == "light"
    assert data["density"] == "compact"
    assert data["tokens"]["color_primary"] == app.tokens.color_primary
    texts = {node["text"] for window in data["windows"] for node in _walk(window["tree"])}
    assert "开始" in texts
    assert "取消" in texts
    _assert_no_qt_pointers(data)
    assert Path(str(shot_box["path"])).is_file()
    assert shot_path.stat().st_size > 0

    stop_inspect_server()
    assert inspect_server_running() is False
    assert inspect_server_endpoint() is None
