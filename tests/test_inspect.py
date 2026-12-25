"""运行中界面检查：只读快照、截图和本机 live 口。"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import pytest
from PySide6.QtWidgets import QHBoxLayout, QWidget
from pytestqt.qtbot import QtBot

from psi6.api import STABLE
from psi6.runtime.app import App
from psi6.runtime.inspect import (
    DEFAULT_INSPECT_HOST,
    DEFAULT_INSPECT_PORT,
    capture_screenshot,
    fetch_live_screenshot,
    fetch_live_snapshot,
    inspect_server_endpoint,
    inspect_server_running,
    main,
    snapshot_json,
    snapshot_ui,
    start_inspect_server,
    stop_inspect_server,
)
from psi6.ui.buttons import ghost_button, primary_button
from psi6.ui.desktop_window import DesktopWindow

_TEMPLATE = Path(__file__).resolve().parents[1] / "skills" / "psi6-desktop" / "template"
_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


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


def test_inspect_stays_out_of_stable_api() -> None:
    exported = {attr for _module, attr in STABLE}
    assert "snapshot_ui" not in exported
    assert "inspect" not in exported
    assert "dev" not in exported


def test_inspect_cli_help(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--help"]) == 0
    output = capsys.readouterr().out
    assert "inspect [目录] --json" in output
    assert "--live --json" in output
    assert "--shot" in output


def test_inspect_cli_requires_json_or_shot(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 2
    assert "--json" in capsys.readouterr().err


def _cli_env() -> dict[str, str]:
    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "offscreen"
    env["PYTHONUNBUFFERED"] = "1"
    return env


def _walk_texts(payload: dict) -> set[str]:
    texts: set[str] = set()
    for window in payload.get("windows", []):
        for node in _walk(window["tree"]):
            text = node.get("text")
            if isinstance(text, str) and text:
                texts.add(text)
    return texts


def test_inspect_cli_json_reads_template_window() -> None:
    completed = subprocess.run(
        [sys.executable, "-m", "psi6", "inspect", str(_TEMPLATE), "--json"],
        check=False,
        capture_output=True,
        text=True,
        env=_cli_env(),
        timeout=30,
    )
    assert completed.returncode == 0, completed.stderr
    payload = json.loads(completed.stdout)
    texts = _walk_texts(payload)
    assert "开始" in texts
    assert "取消" in texts
    assert payload["tokens"]["color_primary"] == "#4d7c5a"
    desk = next(item for item in payload["windows"] if item["title"] == "Desk")
    assert desk["geometry"]["width"] > 0
    assert desk["geometry"]["height"] > 0
    _assert_no_qt_pointers(payload)


def test_inspect_cli_shot_writes_png(tmp_path: Path) -> None:
    shot = tmp_path / "inspect.png"
    completed = subprocess.run(
        [sys.executable, "-m", "psi6", "inspect", str(_TEMPLATE), "--shot", str(shot)],
        check=False,
        capture_output=True,
        text=True,
        env=_cli_env(),
        timeout=30,
    )
    assert completed.returncode == 0, completed.stderr
    assert shot.is_file()
    data = shot.read_bytes()
    assert data.startswith(_PNG_MAGIC)
    assert len(data) > 100


def test_module_help_lists_dev_and_inspect() -> None:
    completed = subprocess.run(
        [sys.executable, "-m", "psi6", "--help"],
        check=False,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert completed.returncode == 0, completed.stderr
    assert "python -m psi6 dev" in completed.stdout
    assert "python -m psi6 inspect" in completed.stdout


def _wait_for_inspect_health(timeout_s: float = 8.0) -> None:
    deadline = time.time() + timeout_s
    last_error = "检查口尚未就绪"
    while time.time() < deadline:
        try:
            with urlopen(
                f"http://{DEFAULT_INSPECT_HOST}:{DEFAULT_INSPECT_PORT}/health",
                timeout=0.3,
            ) as response:
                if response.status == 200:
                    return
        except (URLError, TimeoutError, OSError) as exc:
            last_error = str(exc)
        time.sleep(0.1)
    raise AssertionError(f"dev 检查口没有打开：{last_error}")


def test_inspect_cli_live_json_and_shot(tmp_path: Path) -> None:
    env = _cli_env()
    proc = subprocess.Popen(
        [sys.executable, "-m", "psi6", "dev", str(_TEMPLATE)],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        _wait_for_inspect_health()
        live = subprocess.run(
            [sys.executable, "-m", "psi6", "inspect", "--live", "--json"],
            check=False,
            capture_output=True,
            text=True,
            env=env,
            timeout=15,
        )
        assert live.returncode == 0, live.stderr
        payload = json.loads(live.stdout)
        texts = _walk_texts(payload)
        assert "开始" in texts
        assert "取消" in texts
        assert payload["tokens"]["color_primary"] == "#4d7c5a"
        desk = next(item for item in payload["windows"] if item["title"] == "Desk")
        assert desk["geometry"]["width"] > 0
        assert desk["geometry"]["height"] > 0

        shot = tmp_path / "live-inspect.png"
        pictured = subprocess.run(
            [
                sys.executable,
                "-m",
                "psi6",
                "inspect",
                "--live",
                "--shot",
                str(shot),
            ],
            check=False,
            capture_output=True,
            text=True,
            env=env,
            timeout=15,
        )
        assert pictured.returncode == 0, pictured.stderr
        assert shot.read_bytes().startswith(_PNG_MAGIC)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
