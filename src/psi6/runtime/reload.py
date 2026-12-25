"""开发态热重载：监视项目 ``.py``，按文件种类重载模块或重建窗口。

``python -m psi6 dev [目录]`` 的实现放在这里。CLI 接线由入口模块调用
:func:`main`。本模块不进入 ``psi6.api.STABLE``。

约定沿用桌面模板：

- ``theme.py`` 提供 ``Theme`` 子类
- ``window.py`` 提供 ``build(app) -> DesktopWindow``
- ``job.py`` 是后台任务；改它会重建窗口，因为页面在导入时绑了 ``run_job``

只改 ``theme.py`` 时 ``importlib.reload`` 后 ``app.set_theme(...)``，窗口留下。
改 ``window.py`` / ``job.py`` 或其它业务 ``.py`` 时：保留同一个 ``App`` 和
``TaskRunner``，不取消进行中的 ``TaskHandle``；旧窗口先 ``hide()``；重载
``window`` 模块后 ``window = build(app)``，再显示新窗口。新窗口自己根据
``is_busy()`` / ``active_handles()`` 恢复进行中状态。重载失败时保留旧窗口，
把错误写到状态栏和 stderr，进程不退出。

可见控件销毁前先 ``hide()``，与 ``DesktopWindow.set_body`` 相同。
监视用 ``QTimer`` 轮询修改时间，去抖约 200ms，不引入 watchdog。

live 检查口由 ``psi6.runtime.inspect`` 实现。``dev`` 在窗口起来之后调用
``start_inspect_server(app, host="127.0.0.1", port=17321)``，退出时调用
``stop_inspect_server()``。检查口默认关闭，只允许 ``127.0.0.1``。本模块
不实现 ``snapshot_ui`` / ``snapshot_json`` / ``capture_screenshot``。
"""

from __future__ import annotations

import importlib
import sys
import traceback
from collections.abc import Callable, Iterable
from pathlib import Path
from types import ModuleType

from PySide6.QtCore import QObject, QTimer
from PySide6.QtWidgets import QMainWindow, QWidget

from psi6.runtime.app import App
from psi6.runtime.qt_alive import qt_alive
from psi6.theme.theme import Theme

POLL_INTERVAL_MS = 100
DEBOUNCE_MS = 200
INSPECT_HOST = "127.0.0.1"
INSPECT_PORT = 17321

_SKIP_DIR_NAMES = {
    ".git",
    ".hg",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    ".venv",
    "__pycache__",
    "artifacts",
    "node_modules",
    "venv",
}
_THEME_FILE = "theme.py"
_WINDOW_FILE = "window.py"
_JOB_FILE = "job.py"
_APP_FILE = "app.py"

_current_session: DevSession | None = None
_inspect_opened = False


def current_session() -> DevSession | None:
    """当前 ``dev`` 会话。没有在跑时返回 ``None``。"""

    return _current_session


def _clear_current_session(session: DevSession) -> None:
    """会话结束时撤掉登记。"""

    global _current_session
    if _current_session is session:
        _current_session = None


def open_dev_inspect(app: App) -> None:
    """窗口就绪后打开本机检查口。

    调用 ``psi6.runtime.inspect.start_inspect_server(app, host="127.0.0.1",
    port=17321)``。``inspect.py`` 尚未落地时直接返回，不在这里重写检查模块。
    只绑定 ``127.0.0.1``。
    """

    global _inspect_opened
    try:
        inspect_runtime = importlib.import_module("psi6.runtime.inspect")
    except ImportError:
        return
    inspect_runtime.start_inspect_server(app, host=INSPECT_HOST, port=INSPECT_PORT)
    _inspect_opened = True


def close_dev_inspect() -> None:
    """退出 ``dev`` 时关掉检查口。没有打开过则直接返回。"""

    global _inspect_opened
    if not _inspect_opened:
        return
    _inspect_opened = False
    try:
        inspect_runtime = importlib.import_module("psi6.runtime.inspect")
    except ImportError:
        return
    inspect_runtime.stop_inspect_server()


def main(argv: list[str] | None = None) -> int:
    """``python -m psi6 dev [目录]``。目录默认是当前工作目录。

    成功进入事件循环后，退出码来自 ``App.run``。项目缺文件、主题或
    ``build`` 无法加载时返回 2，不打开窗口。
    """

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] in {"-h", "--help"}:
        sys.stdout.write(
            "psi6 dev — 监视项目并热重载窗口\n\n"
            "  python -m psi6 dev [目录]\n"
        )
        return 0
    unknown = [arg for arg in args if arg.startswith("-")]
    if unknown:
        sys.stderr.write(f"psi6: 未知参数：{', '.join(unknown)}\n")
        return 2
    positional = [arg for arg in args if not arg.startswith("-")]
    if len(positional) > 1:
        sys.stderr.write("psi6: dev 只接受一个目录\n")
        return 2
    root = Path(positional[0] if positional else ".").expanduser().resolve()
    session = DevSession(root)
    try:
        window = session.prepare()
    except Exception as exc:
        sys.stderr.write(f"psi6: 无法启动 dev：{exc}\n")
        traceback.print_exc()
        session.stop()
        _clear_current_session(session)
        return 2
    session.start_watch()
    # ``App.run`` 里先 ``show()`` 再进事件循环；下一拍窗口已经起来。
    QTimer.singleShot(0, lambda: open_dev_inspect(session.app))
    try:
        return session.app.run(window)
    finally:
        close_dev_inspect()
        session.stop()
        _clear_current_session(session)


class FileWatcher(QObject):
    """用 ``QTimer`` 轮询 ``.py`` 修改时间，变化后去抖再通知会话。"""

    def __init__(
        self,
        root: Path,
        on_due: Callable[[], object],
        *,
        poll_ms: int = POLL_INTERVAL_MS,
        debounce_ms: int = DEBOUNCE_MS,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._root = root
        self._on_due = on_due
        self._snapshot = scan_mtimes(root)
        self._observed = dict(self._snapshot)
        self._poll = QTimer(self)
        self._poll.setInterval(max(1, int(poll_ms)))
        self._poll.timeout.connect(self._poll_once)
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(max(1, int(debounce_ms)))
        self._debounce.timeout.connect(self._emit_due)

    def start(self) -> None:
        """开始轮询。启动时拍下当前修改时间，避免立刻重载。"""

        self._snapshot = scan_mtimes(self._root)
        self._observed = dict(self._snapshot)
        self._poll.start()

    def stop(self) -> None:
        """停止轮询和去抖计时。"""

        self._poll.stop()
        self._debounce.stop()

    def snapshot(self) -> dict[Path, int]:
        """最近一次确认过的修改时间。"""

        return dict(self._snapshot)

    def changed_paths(self) -> list[Path]:
        """相对快照有变化的 ``.py`` 路径，含新增和删除。"""

        current = scan_mtimes(self._root)
        changed = [
            path
            for path, stamp in current.items()
            if self._snapshot.get(path) != stamp
        ]
        changed.extend(path for path in self._snapshot if path not in current)
        return sorted(changed)

    def mark_clean(self) -> None:
        """把当前磁盘状态记成新快照。重载成功或失败后都要调用，避免连打。"""

        self._snapshot = scan_mtimes(self._root)
        self._observed = dict(self._snapshot)

    def _poll_once(self) -> None:
        current = scan_mtimes(self._root)
        if current == self._observed:
            return
        self._observed = current
        if current != self._snapshot:
            self._debounce.start()

    def _emit_due(self) -> None:
        self._on_due()


class DevSession:
    """一次 ``dev`` 进程里的项目、应用和当前窗口。

    inspect 通过 :attr:`app`、:attr:`window`、:attr:`root` 读取现场。
    测试可以 ``prepare`` 后直接 ``reload_now``，不必进入 ``App.run``。
    """

    def __init__(
        self,
        root: Path | str,
        *,
        config_root: Path | None = None,
        poll_ms: int = POLL_INTERVAL_MS,
        debounce_ms: int = DEBOUNCE_MS,
    ) -> None:
        self.root = Path(root).expanduser().resolve()
        self._config_root = config_root
        self._poll_ms = poll_ms
        self._debounce_ms = debounce_ms
        self._app: App | None = None
        self._window: QWidget | None = None
        self._watcher: FileWatcher | None = None
        self._path_inserted = False
        self._loaded_modules: list[str] = []
        self._bound = False

    @property
    def app(self) -> App:
        """本会话的 ``App``。``prepare`` 之前访问会抛错。"""

        if self._app is None:
            raise RuntimeError("DevSession.prepare() 尚未调用")
        return self._app

    @property
    def window(self) -> QWidget | None:
        """当前主窗口。重载失败时仍是旧窗口。"""

        return self._window

    def prepare(self) -> QWidget:
        """加载项目模块，创建 ``App`` 和首个窗口。不显示窗口，不进事件循环。"""

        global _current_session
        self._validate_root()
        self._ensure_sys_path()
        self._import_project_modules()
        theme_cls = find_theme_class(_require_module("theme"))
        app_name = str(getattr(theme_cls, "name", "") or self.root.name or "desk")
        self._app = App(
            app_name,
            theme=theme_cls,
            density="auto",
            config_root=self._config_root,
        )
        window = self._build_window()
        self._window = window
        _current_session = self
        return window

    def bind_for_test(self) -> None:
        """测试里模拟 ``App.run`` 对主窗口的绑定，但不进入事件循环。"""

        window = self.window
        if window is None:
            raise RuntimeError("没有可绑定的窗口")
        self.app.adopt_window(window)
        self._bound = True

    def start_watch(self) -> None:
        """开始监视项目 ``.py``。"""

        if self._watcher is not None:
            return
        parent = self.app.qt_app
        self._watcher = FileWatcher(
            self.root,
            self.reload_now,
            poll_ms=self._poll_ms,
            debounce_ms=self._debounce_ms,
            parent=parent,
        )
        self._watcher.start()

    def stop(self) -> None:
        """停止监视。当前会话登记由 ``main`` 或测试夹具清理。"""

        if self._watcher is not None:
            self._watcher.stop()
            self._watcher = None

    def release(self) -> None:
        """停止监视并撤掉当前会话登记。"""

        self.stop()
        _clear_current_session(self)

    def reload_now(self) -> bool:
        """立刻按当前磁盘变化重载。成功返回 ``True``，失败保留旧窗口并返回 ``False``。"""

        watcher = self._watcher
        changed = watcher.changed_paths() if watcher is not None else self._changed_from_disk()
        if not changed:
            return True
        try:
            ok = self._apply_changes(changed)
        except Exception as exc:
            self._report_failure(exc)
            ok = False
        if watcher is not None:
            watcher.mark_clean()
        else:
            self._disk_snapshot = scan_mtimes(self.root)
        return ok

    def _changed_from_disk(self) -> list[Path]:
        previous = getattr(self, "_disk_snapshot", None)
        current = scan_mtimes(self.root)
        if previous is None:
            self._disk_snapshot = current
            return []
        changed = [path for path, stamp in current.items() if previous.get(path) != stamp]
        changed.extend(path for path in previous if path not in current)
        return sorted(changed)

    def _validate_root(self) -> None:
        if not self.root.is_dir():
            raise FileNotFoundError(f"项目目录不存在：{self.root}")
        missing = [
            name
            for name in (_THEME_FILE, _WINDOW_FILE)
            if not (self.root / name).is_file()
        ]
        if missing:
            joined = "、".join(missing)
            raise FileNotFoundError(f"{self.root} 缺少 {joined}。dev 沿用模板的 theme.py 与 window.py")

    def _ensure_sys_path(self) -> None:
        root_str = str(self.root)
        if root_str not in sys.path:
            sys.path.insert(0, root_str)
            self._path_inserted = True

    def _import_project_modules(self) -> None:
        names = ["theme"]
        if (self.root / _JOB_FILE).is_file():
            names.append("job")
        names.append("window")
        for name in names:
            _import_or_reload(name)
            if name not in self._loaded_modules:
                self._loaded_modules.append(name)
        self._disk_snapshot = scan_mtimes(self.root)

    def _apply_changes(self, changed: Iterable[Path]) -> bool:
        relative = [_relative_name(self.root, path) for path in changed]
        names = {name for name in relative if name}
        theme_only = names == {_THEME_FILE}
        app_only = names == {_APP_FILE}
        if app_only:
            return True
        self._reload_modules(theme_only=theme_only, changed=names)
        if _THEME_FILE in names or theme_only:
            self._apply_theme()
        if theme_only:
            return True
        self._rebuild_window()
        return True

    def _reload_modules(self, *, theme_only: bool, changed: set[str]) -> None:
        order = _reload_order(self.root, changed, theme_only=theme_only)
        for name in order:
            _import_or_reload(name)
            if name not in self._loaded_modules:
                self._loaded_modules.append(name)

    def _apply_theme(self) -> None:
        theme_cls = find_theme_class(_require_module("theme"))
        self.app.set_theme(theme_cls)

    def _build_window(self) -> QWidget:
        window_mod = _require_module("window")
        build = getattr(window_mod, "build", None)
        if not callable(build):
            raise RuntimeError("window.py 必须提供 build(app)")
        window = build(self.app)
        if not isinstance(window, QWidget):
            raise TypeError("window.build(app) 必须返回窗口控件")
        return window

    def _rebuild_window(self) -> None:
        """按模板约定重建窗口。

        保留同一个 ``App`` 和 ``TaskRunner``，不取消进行中的 ``TaskHandle``。
        旧窗口先 ``hide()``；``window`` 模块已在此之前重载，这里调用
        ``window = build(app)``，再显示新窗口。新窗口自己用 ``is_busy()`` /
        ``active_handles()`` 恢复进行中状态。``build`` 失败时重新显示旧窗口，
        成功后再拆掉旧窗口，避免失败时没有可回退的界面。
        """

        old = self._window
        qt_app = self.app.qt_app
        previous_quit = qt_app.quitOnLastWindowClosed()
        qt_app.setQuitOnLastWindowClosed(False)
        geometry = old.geometry() if old is not None and qt_alive(old) else None
        maximized = bool(old is not None and qt_alive(old) and old.isMaximized())
        try:
            if old is not None and qt_alive(old):
                old.hide()
            try:
                window = self._build_window()
            except Exception:
                if old is not None and qt_alive(old):
                    old.show()
                raise
            if geometry is not None:
                window.setGeometry(geometry)
            self.app.adopt_window(window)
            self._window = window
            self._bound = True
            if maximized:
                window.showMaximized()
            else:
                window.show()
            if old is not None and old is not window and qt_alive(old):
                retire_widget(old)
        finally:
            qt_app.setQuitOnLastWindowClosed(previous_quit)

    def _report_failure(self, exc: BaseException) -> None:
        message = f"热重载失败：{exc}"
        detail = "".join(traceback.format_exception(exc))
        sys.stderr.write(detail if detail.endswith("\n") else detail + "\n")
        window = self._window
        if window is None or not qt_alive(window):
            return
        if isinstance(window, QMainWindow):
            window.statusBar().showMessage(message)
        self.app.notifier.info(message)


def scan_mtimes(root: Path) -> dict[Path, int]:
    """收集项目里 ``.py`` 的 ``mtime_ns``。跳过缓存和虚拟环境目录。"""

    found: dict[Path, int] = {}
    if not root.is_dir():
        return found
    for path in root.rglob("*.py"):
        if _skipped(path, root):
            continue
        try:
            found[path] = path.stat().st_mtime_ns
        except OSError:
            continue
    return found


def find_theme_class(module: ModuleType) -> type[Theme]:
    """取出模块里定义的 ``Theme`` 子类。多个时用第一个。"""

    found: list[type[Theme]] = []
    for value in vars(module).values():
        if (
            isinstance(value, type)
            and issubclass(value, Theme)
            and value is not Theme
            and value.__module__ == module.__name__
        ):
            found.append(value)
    if not found:
        raise RuntimeError(f"{module.__name__}.py 里没有 Theme 子类")
    return found[0]


def retire_widget(widget: QWidget) -> None:
    """可见控件先 ``hide()``，再排队销毁。对应 ``DesktopWindow.set_body``。"""

    if not qt_alive(widget):
        return
    widget.hide()
    for child in widget.findChildren(QWidget):
        if qt_alive(child):
            child.hide()
    widget.deleteLater()


def _skipped(path: Path, root: Path) -> bool:
    try:
        relative = path.relative_to(root)
    except ValueError:
        return True
    return any(part in _SKIP_DIR_NAMES for part in relative.parts)


def _relative_name(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.name


def _module_name(root: Path, path: Path) -> str | None:
    try:
        relative = path.relative_to(root)
    except ValueError:
        return None
    if relative.name == "__init__.py":
        parts = relative.parent.parts
    else:
        parts = relative.with_suffix("").parts
    if not parts or any(not part.isidentifier() for part in parts):
        return None
    return ".".join(parts)


def _reload_order(root: Path, changed: set[str], *, theme_only: bool) -> list[str]:
    """主题先重载；``window`` 最后，以便它重新绑上新的 ``job``。

    只重载这次改到的模块。``job.py`` 变了必须再重载 ``window``，因为页面在
    导入时绑了 ``run_job``。进行中的任务继续跑旧的工作函数，这里不取消它们。
    """

    if theme_only:
        return ["theme"]
    names: set[str] = set()
    job_changed = _JOB_FILE in changed
    window_changed = _WINDOW_FILE in changed
    other_changed = False
    for relative in changed:
        if relative in {_THEME_FILE, _APP_FILE}:
            if relative == _THEME_FILE:
                names.add("theme")
            continue
        path = root / relative
        module = _module_name(root, path)
        if module is None or module == "app":
            continue
        names.add(module)
        if relative not in {_JOB_FILE, _WINDOW_FILE}:
            other_changed = True
    if (window_changed or other_changed or job_changed) and (root / _WINDOW_FILE).is_file():
        names.add("window")
    if _THEME_FILE in changed:
        names.add("theme")
    unique = sorted(names, key=_reload_sort_key)
    if "window" in unique:
        unique = [name for name in unique if name != "window"] + ["window"]
    return unique


def _reload_sort_key(name: str) -> tuple[int, str]:
    if name == "theme":
        return (0, name)
    if name == "job":
        return (1, name)
    if name == "window":
        return (3, name)
    return (2, name)


def _import_or_reload(name: str) -> ModuleType:
    """项目模块名来自磁盘文件，不能写成框架内部的字面量导入。"""

    existing = sys.modules.get(name)
    if existing is None:
        return importlib.import_module(name)
    _invalidate_bytecode(existing)
    return importlib.reload(existing)


def _invalidate_bytecode(module: ModuleType) -> None:
    """丢掉模块的 ``.pyc``。同一秒内保存时，时间戳缓存仍会当成未改。"""

    importlib.invalidate_caches()
    cached = getattr(module, "__cached__", None)
    if not cached:
        return
    path = Path(cached)
    try:
        path.unlink(missing_ok=True)
    except OSError:
        return


def _require_module(name: str) -> ModuleType:
    module = sys.modules.get(name)
    if module is None:
        raise RuntimeError(f"尚未导入 {name}")
    return module
