"""开发态热重载：主题就地替换，页面重建时保留 App 与任务。"""

from __future__ import annotations

import contextlib
import sys
import textwrap
import threading
import time
from pathlib import Path

import pytest
from PySide6.QtWidgets import QPushButton
from pytestqt.qtbot import QtBot

from psi6.api import STABLE
from psi6.runtime.errors import uninstall_exception_hooks
from psi6.runtime.reload import (
    DEBOUNCE_MS,
    INSPECT_HOST,
    INSPECT_PORT,
    DevSession,
    close_dev_inspect,
    current_session,
    main,
    open_dev_inspect,
    scan_mtimes,
)
from psi6.runtime.tasks import TaskStatus

_PROJECT_MODULES = ("theme", "job", "window", "app")


def _write(path: Path, content: str) -> None:
    path.write_text(textwrap.dedent(content).lstrip(), encoding="utf-8")
    stamp = time.time() + 2
    path.touch()
    path.chmod(0o644)
    # 有的文件系统 mtime 精度只有秒，测试里把时间拨到未来，确保监视能看见。
    import os

    os.utime(path, (stamp, stamp))


def _write_project(root: Path, *, title: str = "Desk", primary: str = "#4d7c5a") -> None:
    _write(
        root / "theme.py",
        f'''
        from psi6 import Theme

        class Desk(Theme):
            name = "desk"
            base = "dark"
            style = "modern"
            color_primary = "{primary}"
        ''',
    )
    _write(
        root / "job.py",
        """
        import threading

        GATE = threading.Event()

        def run_job(*, on_progress, on_log, is_cancelled) -> str:
            on_progress(0, 1, "等待")
            while not GATE.wait(0.05):
                if is_cancelled():
                    raise InterruptedError
            on_progress(1, 1, "完成")
            return "完成"
        """,
    )
    _write(
        root / "window.py",
        f'''
        from psi6 import App, DesktopWindow
        from psi6.ui.buttons import primary_button

        def build(app: App) -> DesktopWindow:
            window = DesktopWindow(title="{title}")
            window.resize(480, 320)
            start = primary_button("开始")
            window.set_body(start)
            window.statusBar().showMessage("就绪")
            return window
        ''',
    )
    _write(
        root / "app.py",
        """
        from psi6 import App
        from theme import Desk
        from window import build

        def main() -> int:
            app = App("desk", theme=Desk)
            return app.run(build(app))
        """,
    )


@pytest.fixture
def project(tmp_path: Path):
    root = tmp_path / "desk"
    root.mkdir()
    _write_project(root)
    saved_path = list(sys.path)
    saved_modules = {name: sys.modules.get(name) for name in _PROJECT_MODULES}
    sys.path.insert(0, str(root))
    try:
        yield root
    finally:
        close_dev_inspect()
        session = current_session()
        if session is not None:
            with contextlib.suppress(RuntimeError):
                session.app.set_theme("light")
            session.release()
        sys.path[:] = saved_path
        for name in _PROJECT_MODULES:
            sys.modules.pop(name, None)
            previous = saved_modules[name]
            if previous is not None:
                sys.modules[name] = previous
        job = sys.modules.get("job")
        gate = getattr(job, "GATE", None) if job is not None else None
        if isinstance(gate, threading.Event):
            gate.set()


def _session(qtbot: QtBot, root: Path, tmp_path: Path) -> DevSession:
    session = DevSession(root, config_root=tmp_path / "cfg")
    window = session.prepare()
    qtbot.addWidget(window)
    session.bind_for_test()
    uninstall_exception_hooks()
    window.show()
    return session


def test_reload_stays_out_of_stable_api() -> None:
    exported = {attr for _module, attr in STABLE}
    assert "DevSession" not in exported
    assert "reload" not in exported


def test_theme_change_keeps_the_same_window(qtbot: QtBot, project: Path, tmp_path: Path) -> None:
    session = _session(qtbot, project, tmp_path)
    window = session.window
    runner = session.app.runner
    assert session.app.tokens.color_primary == "#4d7c5a"

    _write(
        project / "theme.py",
        """
        from psi6 import Theme

        class Desk(Theme):
            name = "desk"
            base = "dark"
            style = "modern"
            color_primary = "#aa5500"
        """,
    )
    assert session.reload_now() is True
    assert session.window is window
    assert session.app.runner is runner
    assert session.app.tokens.color_primary == "#aa5500"
    session.stop()


def test_window_change_rebuilds_and_keeps_runner(
    qtbot: QtBot, project: Path, tmp_path: Path
) -> None:
    session = _session(qtbot, project, tmp_path)
    old = session.window
    app = session.app
    runner = app.runner
    assert old is not None
    assert old.windowTitle() == "Desk"

    _write(
        project / "window.py",
        """
        from psi6 import App, DesktopWindow
        from psi6.ui.buttons import primary_button

        def build(app: App) -> DesktopWindow:
            window = DesktopWindow(title="Reload Desk")
            window.resize(480, 320)
            start = primary_button("开始")
            window.set_body(start)
            window.statusBar().showMessage("就绪")
            return window
        """,
    )
    assert session.reload_now() is True
    new = session.window
    assert new is not None
    assert new is not old
    assert new.windowTitle() == "Reload Desk"
    assert session.app is app
    assert session.app.runner is runner
    assert old.isVisible() is False
    qtbot.addWidget(new)
    session.stop()


def test_job_change_rebuilds_window(qtbot: QtBot, project: Path, tmp_path: Path) -> None:
    session = _session(qtbot, project, tmp_path)
    old = session.window
    _write(
        project / "job.py",
        """
        def run_job(*, on_progress, on_log, is_cancelled) -> str:
            on_progress(1, 1, "完成")
            return "完成"
        """,
    )
    _write(
        project / "window.py",
        """
        from psi6 import App, DesktopWindow
        from psi6.ui.buttons import primary_button

        def build(app: App) -> DesktopWindow:
            window = DesktopWindow(title="Job Reloaded")
            start = primary_button("开始")
            window.set_body(start)
            return window
        """,
    )
    assert session.reload_now() is True
    assert session.window is not old
    assert session.window is not None
    assert session.window.windowTitle() == "Job Reloaded"
    qtbot.addWidget(session.window)
    session.stop()


def test_inflight_task_survives_window_rebuild(qtbot: QtBot, project: Path, tmp_path: Path) -> None:
    session = _session(qtbot, project, tmp_path)
    import job

    job.GATE.clear()
    handle = session.app.runner.submit(job.run_job)
    qtbot.waitUntil(lambda: handle.status is TaskStatus.RUNNING, timeout=3000)
    runner = session.app.runner

    _write(
        project / "window.py",
        """
        from psi6 import App, DesktopWindow
        from psi6.ui.buttons import primary_button

        def build(app: App) -> DesktopWindow:
            window = DesktopWindow(title="Busy")
            start = primary_button("开始")
            window.set_body(start)
            return window
        """,
    )
    assert session.reload_now() is True
    assert session.app.runner is runner
    assert handle in session.app.runner.active_handles()
    assert handle.status is TaskStatus.RUNNING
    assert handle.cancel_requested is False
    job.GATE.set()
    qtbot.waitUntil(lambda: handle.status is TaskStatus.SUCCEEDED, timeout=3000)
    qtbot.addWidget(session.window)
    session.stop()


def test_syntax_error_keeps_old_window(qtbot: QtBot, project: Path, tmp_path: Path) -> None:
    session = _session(qtbot, project, tmp_path)
    old = session.window
    assert old is not None
    title = old.windowTitle()

    (project / "window.py").write_text("def build(app)\n", encoding="utf-8")
    import os

    stamp = time.time() + 2
    os.utime(project / "window.py", (stamp, stamp))

    assert session.reload_now() is False
    assert session.window is old
    assert old.windowTitle() == title
    assert old.isVisible() is True
    assert "热重载失败" in old.statusBar().currentMessage()
    session.stop()


def test_failed_rebuild_restores_hidden_window(qtbot: QtBot, project: Path, tmp_path: Path) -> None:
    session = _session(qtbot, project, tmp_path)
    old = session.window
    _write(
        project / "window.py",
        """
        from psi6 import App, DesktopWindow

        def build(app: App) -> DesktopWindow:
            raise RuntimeError("build exploded")
        """,
    )
    assert session.reload_now() is False
    assert session.window is old
    assert old is not None
    assert old.isVisible() is True
    session.stop()


def test_watcher_debounces_theme_edit(qtbot: QtBot, project: Path, tmp_path: Path) -> None:
    session = _session(qtbot, project, tmp_path)
    session.start_watch()
    window = session.window
    _write(
        project / "theme.py",
        """
        from psi6 import Theme

        class Desk(Theme):
            name = "desk"
            base = "dark"
            style = "modern"
            color_primary = "#2266aa"
        """,
    )
    qtbot.waitUntil(
        lambda: session.app.tokens.color_primary == "#2266aa",
        timeout=max(2000, DEBOUNCE_MS * 8),
    )
    assert session.window is window
    session.stop()


def test_dev_inspect_calls_agreed_server(qtbot: QtBot, project: Path, tmp_path: Path) -> None:
    """窗口就绪后的调用点：``start_inspect_server(app, host, port)``，退出时 stop。"""

    seen: dict[str, object] = {}
    fake = type(sys)("psi6.runtime.inspect")

    def start_inspect_server(app, host: str = "127.0.0.1", port: int = 17321) -> None:
        seen["app"] = app
        seen["host"] = host
        seen["port"] = port

    def stop_inspect_server() -> None:
        seen["stopped"] = True

    fake.start_inspect_server = start_inspect_server
    fake.stop_inspect_server = stop_inspect_server
    sys.modules["psi6.runtime.inspect"] = fake
    try:
        session = _session(qtbot, project, tmp_path)
        open_dev_inspect(session.app)
        assert seen["app"] is session.app
        assert seen["host"] == INSPECT_HOST == "127.0.0.1"
        assert seen["port"] == INSPECT_PORT == 17321
        close_dev_inspect()
        assert seen["stopped"] is True
        session.stop()
    finally:
        sys.modules.pop("psi6.runtime.inspect", None)


def test_dev_inspect_stays_closed_without_inspect_module(
    qtbot: QtBot, project: Path, tmp_path: Path
) -> None:
    sys.modules.pop("psi6.runtime.inspect", None)
    session = _session(qtbot, project, tmp_path)
    open_dev_inspect(session.app)
    close_dev_inspect()
    session.stop()


def test_main_rejects_missing_project(tmp_path: Path) -> None:
    missing = tmp_path / "no-such-desk"
    assert main([str(missing)]) == 2


def test_scan_skips_pycache(project: Path) -> None:
    cache = project / "__pycache__"
    cache.mkdir()
    (cache / "window.cpython-313.py").write_text("# cache\n", encoding="utf-8")
    found = scan_mtimes(project)
    assert project / "window.py" in found
    assert cache / "window.cpython-313.py" not in found


def test_rebuilt_window_keeps_start_button(qtbot: QtBot, project: Path, tmp_path: Path) -> None:
    session = _session(qtbot, project, tmp_path)
    labels = {button.text() for button in session.window.findChildren(QPushButton)}
    assert "开始" in labels
    session.stop()


def test_window_change_rebuilds_button_text(qtbot: QtBot, project: Path, tmp_path: Path) -> None:
    session = _session(qtbot, project, tmp_path)
    old = session.window

    _write(
        project / "window.py",
        """
        from psi6 import App, DesktopWindow
        from psi6.ui.buttons import ghost_button, primary_button

        def build(app: App) -> DesktopWindow:
            window = DesktopWindow(title="按钮已换")
            start = primary_button("执行")
            cancel = ghost_button("停止")
            window.set_body(start)
            window.statusBar().addPermanentWidget(cancel)
            return window
        """,
    )
    assert session.reload_now() is True
    new = session.window
    assert new is not None
    assert new is not old
    assert new.windowTitle() == "按钮已换"
    labels = {button.text() for button in new.findChildren(QPushButton)}
    assert "执行" in labels
    assert "停止" in labels
    qtbot.addWidget(new)
    session.stop()


def test_rebuilt_window_shows_inflight_progress(
    qtbot: QtBot, project: Path, tmp_path: Path
) -> None:
    session = _session(qtbot, project, tmp_path)
    import job

    job.GATE.clear()
    handle = session.app.runner.submit(job.run_job)
    qtbot.waitUntil(lambda: handle.status is TaskStatus.RUNNING, timeout=3000)

    _write(
        project / "window.py",
        """
        from psi6 import App, DesktopWindow
        from psi6.ui.buttons import ghost_button, primary_button
        from psi6.ui.status_progress import StatusProgress

        def build(app: App) -> DesktopWindow:
            window = DesktopWindow(title="进行中")
            progress = StatusProgress(window.statusBar())
            start = primary_button("开始")
            cancel = ghost_button("取消")
            handles = app.runner.active_handles()
            if app.runner.is_busy() and handles:
                current = handles[-1]
                start.setEnabled(False)
                cancel.setEnabled(not current.cancel_requested)
                snapshot = current.progress
                if snapshot is None:
                    progress.set_progress(0, 0, "进行中")
                else:
                    progress.set_progress(*snapshot)
            else:
                cancel.setEnabled(False)
                window.statusBar().showMessage("就绪")
            window.set_body(start)
            window.statusBar().addPermanentWidget(cancel)
            return window
        """,
    )
    assert session.reload_now() is True
    new = session.window
    assert new is not None
    labels = {button.text(): button.isEnabled() for button in new.findChildren(QPushButton)}
    assert labels["开始"] is False
    assert labels["取消"] is True
    assert "等待" in new.statusBar().currentMessage()
    assert handle in session.app.runner.active_handles()
    job.GATE.set()
    qtbot.waitUntil(lambda: handle.status is TaskStatus.SUCCEEDED, timeout=3000)
    qtbot.addWidget(new)
    session.stop()


def test_dev_cli_help(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--help"]) == 0
    assert "python -m psi6 dev" in capsys.readouterr().out
