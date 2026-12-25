"""任务页。开始和取消在工具栏，进度在状态栏。

``build(app)`` 可被热重载再次调用。进行中的任务挂在 ``App.runner`` 上，
不随窗口实例一起丢掉。重建时用 ``active_handles()`` 接回当前句柄，
恢复开始、取消和进度，不假设任务是在这一次 ``build`` 里启动的。
"""

from __future__ import annotations

from job import run_job
from PySide6.QtCore import QTimer

from psi6 import App, DesktopWindow, TaskHandle, TaskStatus
from psi6.ui.buttons import ghost_button, primary_button
from psi6.ui.log_panel import LogPanel
from psi6.ui.status_progress import StatusProgress
from psi6.ui.workspace import Workspace

_SLOT = "desk"
_PROGRESS_POLL_MS = 50
_ACTIVE = {TaskStatus.QUEUED, TaskStatus.RUNNING}


def _current_handle(app: App) -> TaskHandle | None:
    """取出仍在跑的任务。优先本页互斥槽，否则用 ``active_handles()`` 里最后一项。"""

    handles = app.runner.active_handles()
    if not handles:
        return None
    for handle in reversed(handles):
        if handle.exclusive == _SLOT:
            return handle
    return handles[-1]


def _still_active(handle: TaskHandle) -> bool:
    """句柄是否还在排队或运行。结束态由 ``finished`` 收尾。"""

    return handle.status in _ACTIVE


def build(app: App) -> DesktopWindow:
    """系统标题栏。取消只作用于当前任务，不关闭窗口。

    若 ``app.runner.is_busy()``，按当前 ``TaskHandle`` 恢复进行中界面：
    开始禁用、取消可用、进度条显示 ``handle.progress``。之后的进度和结束
    也从句柄与 ``runner.finished`` 读取，因为上一扇窗口上的提交回调已经失效。
    """

    window = DesktopWindow(title="Desk")
    window.resize(720, 480)
    progress = StatusProgress(window.statusBar())
    log = LogPanel()
    start = primary_button("开始")
    cancel = ghost_button("取消")
    cancel.setEnabled(False)
    current: list[TaskHandle] = []
    rebound: list[TaskHandle] = []
    poll = QTimer(window)
    poll.setInterval(_PROGRESS_POLL_MS)

    def set_idle(message: str) -> None:
        poll.stop()
        progress.finish(message)
        start.setEnabled(True)
        cancel.setEnabled(False)
        current.clear()
        rebound.clear()

    def show_handle_progress(handle: TaskHandle) -> None:
        """把句柄上的最新进度画到本窗口。还没有进度时显示不定进度。"""

        snapshot = handle.progress
        if snapshot is None:
            progress.set_progress(0, 0, "进行中")
            return
        progress.set_progress(*snapshot)

    def set_busy(handle: TaskHandle) -> None:
        current[:] = [handle]
        start.setEnabled(False)
        cancel.setEnabled(not handle.cancel_requested)
        show_handle_progress(handle)

    def settle(handle: TaskHandle) -> None:
        """任务结束后恢复按钮。成功、失败、取消都走这里。"""

        if handle.status is TaskStatus.CANCELLED:
            set_idle("已取消")
            return
        if handle.status is TaskStatus.FAILED:
            message = handle.error_message or "失败"
            app.notifier.error(message)
            set_idle(message)
            return
        result = handle.result
        set_idle(str(result) if result is not None else "完成")

    def start_job() -> None:
        start.setEnabled(False)
        cancel.setEnabled(True)

        def failed(message: str) -> None:
            app.notifier.error(message)
            set_idle(message)

        current[:] = [
            app.runner.submit(
                run_job,
                on_progress=progress.set_progress,
                on_log=log.append,
                on_succeeded=lambda value: set_idle(str(value)),
                on_failed=failed,
                on_cancelled=lambda: set_idle("已取消"),
                exclusive=_SLOT,
            )
        ]

    def request_cancel() -> None:
        handle = current[-1] if current else _current_handle(app)
        if handle is not None:
            handle.cancel()
            cancel.setEnabled(False)

    def on_runner_finished(handle: TaskHandle) -> None:
        """重建后接上的任务没有本窗口的提交回调，结束时靠运行器信号收尾。"""

        if rebound and rebound[-1] is handle:
            settle(handle)

    def refresh_rebound_progress() -> None:
        if not rebound:
            poll.stop()
            return
        handle = rebound[-1]
        if not _still_active(handle):
            settle(handle)
            return
        show_handle_progress(handle)
        cancel.setEnabled(not handle.cancel_requested)

    def restore_running_task() -> None:
        """``build`` 时若已有任务在跑，接回句柄并显示进行中状态。"""

        if not app.runner.is_busy():
            window.statusBar().showMessage("就绪")
            return
        handle = _current_handle(app)
        if handle is None or not _still_active(handle):
            window.statusBar().showMessage("就绪")
            return
        rebound[:] = [handle]
        set_busy(handle)
        poll.start()

    def release_watchers(*_args: object) -> None:
        poll.stop()
        try:
            app.runner.finished.disconnect(on_runner_finished)
        except (RuntimeError, TypeError):
            return

    poll.timeout.connect(refresh_rebound_progress)
    start.clicked.connect(start_job)
    cancel.clicked.connect(request_cancel)
    app.runner.finished.connect(on_runner_finished)
    window.destroyed.connect(release_watchers)

    work = Workspace()
    work.set_crumbs(["任务"])
    work.toolbar.add_primary(start)
    work.toolbar.add_secondary(cancel)
    work.set_pane("center", log)
    window.set_body(work)
    restore_running_task()
    return window
