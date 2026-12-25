"""安装后示例只依赖公共导入，并且 --check 能退出。"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

from psi6.examples import task_job
from psi6.runtime.tasks import TaskRunner, TaskStatus


def _run_psi6(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "psi6", *args],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
    )


def test_gallery_lists_examples_as_json() -> None:
    completed = _run_psi6("--json")
    assert completed.returncode == 0
    entries = json.loads(completed.stdout)
    ids = {item["id"] for item in entries}
    assert ids >= {"quick-start", "task", "dashboard", "showroom", "workbench", "file-index"}
    assert all(item["category"] and item["description"] for item in entries)


def test_gallery_alias_lists_the_same_json() -> None:
    default = json.loads(_run_psi6("--json").stdout)
    aliased = json.loads(_run_psi6("gallery", "--json").stdout)
    assert default == aliased


def test_removed_demo_commands_are_rejected() -> None:
    for command in ("kit", "file_index"):
        completed = _run_psi6(command)
        assert completed.returncode == 2
        assert "python -m psi6" in completed.stderr


def test_examples_use_public_imports() -> None:
    root = Path(task_job.__file__).resolve().parent
    allowed = {
        "psi6",
        "psi6.ui.buttons",
        "psi6.ui.status_progress",
        "PySide6.QtCore",
        "PySide6.QtWidgets",
    }
    for name in ("minimal.py", "task_job.py", "custom_theme.py", "task_status.py"):
        tree = ast.parse((root / name).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                if node.module == "__future__":
                    continue
                assert node.module in allowed or node.module.startswith("psi6.examples")
                assert "._" not in node.module


def test_example_checks_return_zero() -> None:
    """单独进程里跑画廊 --check，避免 QApplication.quit 拆掉测试用的事件循环。"""

    completed = subprocess.run(
        [sys.executable, "-m", "psi6", "--check"],
        check=False,
        timeout=60,
    )
    assert completed.returncode == 0


def test_task_job_failure_is_on_the_handle(qtbot) -> None:
    runner = TaskRunner()
    seen: list[str] = []
    handle = runner.submit(task_job.fail_read, on_failed=seen.append)
    qtbot.waitUntil(lambda: handle.status is TaskStatus.FAILED, timeout=3000)
    assert seen == ["读失败"]
    assert handle.error_message == "读失败"
    assert handle.result is None
