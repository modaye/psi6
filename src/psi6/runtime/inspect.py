"""运行中界面的只读检查。

导出当前进程的主题、token、顶层窗口和控件树，供开发态核对实现。
检查口默认关闭，只绑定 ``127.0.0.1``，由 ``python -m psi6 dev`` 打开。

命令行：

- ``python -m psi6 inspect [目录] --json``：启动项目窗口，导出快照后退出
- ``python -m psi6 inspect --live --json``：连到正在跑的 ``dev`` 进程
- ``python -m psi6 inspect --shot PATH``：写出真实窗口 PNG

这不是业务 API，也不进入 ``psi6.api.STABLE``。
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.request import urlopen

from PySide6.QtCore import QBuffer, QByteArray, QEventLoop, QIODevice, QObject, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtNetwork import QHostAddress, QTcpServer, QTcpSocket
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QTextEdit,
    QWidget,
)

from psi6.runtime.app import App
from psi6.runtime.qt_alive import qt_alive
from psi6.theme.tokens import DEFAULT_TOKENS, Tokens

DEFAULT_INSPECT_HOST = "127.0.0.1"
DEFAULT_INSPECT_PORT = 17321
_LOOPBACK_HOST = "127.0.0.1"
_MAX_REQUEST_BYTES = 8192
_FETCH_TIMEOUT_S = 5.0
_BLACK_LUMA = 12
_BLACK_RATIO = 0.98

__all__ = [
    "DEFAULT_INSPECT_HOST",
    "DEFAULT_INSPECT_PORT",
    "InspectEndpoint",
    "capture_screenshot",
    "fetch_live_screenshot",
    "fetch_live_snapshot",
    "inspect_server_endpoint",
    "inspect_server_running",
    "main",
    "snapshot_json",
    "snapshot_ui",
    "start_inspect_server",
    "stop_inspect_server",
]


@dataclass(frozen=True)
class InspectEndpoint:
    """live 检查口的本机地址。"""

    host: str
    port: int


_SERVER: _InspectServer | None = None
_SETTLE_MS = 50


def snapshot_ui(
    app: App | None = None,
    *,
    screenshot: str | Path | None = None,
) -> dict[str, Any]:
    """读取当前进程界面的只读快照。

    包含主题名、密度、焦点环、已解析 token、顶层窗口和控件树。
    ``screenshot`` 有值时按现有 grab 路径写出 PNG，并把路径放进结果。
    """

    qt = _qt_app()
    owner = app if app is not None else (_SERVER.app if _SERVER is not None else None)
    tokens = _resolved_tokens(owner, qt)
    payload: dict[str, Any] = {
        "theme": owner.theme_name if owner is not None else "",
        "density": owner.density_mode if owner is not None else "",
        "focus_ring": bool(owner.focus_ring) if owner is not None else _focus_ring_from_qt(qt),
        "tokens": _tokens_dict(tokens),
        "windows": [_window_record(window) for window in _top_level_windows(qt)],
    }
    if screenshot is not None:
        payload["screenshot"] = str(capture_screenshot(screenshot, window=_primary_window()))
    return payload


def snapshot_json(
    app: App | None = None,
    *,
    screenshot: str | Path | None = None,
) -> str:
    """``snapshot_ui`` 的 JSON 文本，UTF-8，缩进 2。"""

    return json.dumps(snapshot_ui(app, screenshot=screenshot), ensure_ascii=False, indent=2)


def capture_screenshot(
    path: str | Path,
    window: QWidget | None = None,
) -> Path:
    """把当前窗口写成 PNG。优先抓屏幕上的真实窗口，失败再抓控件绘制结果。"""

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    widget = window if window is not None else _primary_window()
    if widget is None:
        raise RuntimeError("没有可截图的顶层窗口")
    pixmap = _grab_window(widget)
    if pixmap.isNull() or not pixmap.save(str(target), "PNG"):
        raise RuntimeError(f"截图写入失败：{target}")
    return target


def start_inspect_server(
    app: App,
    *,
    host: str = DEFAULT_INSPECT_HOST,
    port: int = DEFAULT_INSPECT_PORT,
) -> InspectEndpoint:
    """打开只读 live 检查口。默认关闭，只允许 ``127.0.0.1``。

    后续 ``dev`` 在窗口起来之后调用；普通 ``App.run`` 不要打开。
    ``port=0`` 时由系统分配端口，测试用。
    """

    global _SERVER
    bind_host = _require_loopback(host)
    if _SERVER is not None:
        raise RuntimeError("检查口已经打开")
    server = _InspectServer(app)
    endpoint = server.listen(bind_host, int(port))
    _SERVER = server
    return endpoint


def stop_inspect_server() -> None:
    """关掉 live 检查口。未打开时是空操作。"""

    global _SERVER
    server = _SERVER
    _SERVER = None
    if server is not None:
        server.close()


def inspect_server_running() -> bool:
    """检查口是否正在听。"""

    return _SERVER is not None and _SERVER.is_listening()


def inspect_server_endpoint() -> InspectEndpoint | None:
    """当前检查口地址；未打开时返回 ``None``。"""

    if _SERVER is None:
        return None
    return _SERVER.endpoint


def fetch_live_snapshot(
    *,
    host: str = DEFAULT_INSPECT_HOST,
    port: int = DEFAULT_INSPECT_PORT,
) -> dict[str, Any]:
    """从正在跑的检查口读取 JSON 快照。给后续 ``inspect --live`` 用。"""

    bind_host = _require_loopback(host)
    raw = _http_get(bind_host, int(port), "/snapshot")
    payload = json.loads(raw.decode("utf-8"))
    if not isinstance(payload, dict):
        raise RuntimeError("检查口返回的快照不是对象")
    return payload


def fetch_live_screenshot(
    path: str | Path,
    *,
    host: str = DEFAULT_INSPECT_HOST,
    port: int = DEFAULT_INSPECT_PORT,
) -> Path:
    """从正在跑的检查口拉取 PNG 并写到 ``path``。"""

    bind_host = _require_loopback(host)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(_http_get(bind_host, int(port), "/screenshot"))
    return target


def main(argv: list[str] | None = None) -> int:
    """``python -m psi6 inspect [目录] [--json] [--live] [--shot PATH]``。

    没有 ``--live`` 时按模板约定启动项目窗口，拍完快照后退出。
    ``--live`` 只连 ``127.0.0.1:17321``，不启动窗口。
    """

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] in {"-h", "--help"}:
        _print_help()
        return 0
    try:
        live, as_json, shot, root = _parse_inspect_args(args)
    except ValueError as exc:
        sys.stderr.write(f"psi6: {exc}\n")
        return 2
    try:
        if live:
            return _inspect_live(as_json=as_json, shot=shot)
        return _inspect_project(root, as_json=as_json, shot=shot)
    except Exception as exc:
        sys.stderr.write(f"psi6: inspect 失败：{exc}\n")
        return 2


def _print_help() -> None:
    sys.stdout.write(
        "psi6 inspect — 导出当前界面快照\n"
        "\n"
        "  python -m psi6 inspect [目录] --json\n"
        "  python -m psi6 inspect --live --json\n"
        "  python -m psi6 inspect --shot artifacts/inspect.png\n"
    )


def _parse_inspect_args(args: list[str]) -> tuple[bool, bool, Path | None, Path]:
    """解析 inspect 参数。返回 ``(live, as_json, shot, root)``。"""

    live = False
    as_json = False
    shot: Path | None = None
    positional: list[str] = []
    index = 0
    while index < len(args):
        arg = args[index]
        if arg == "--live":
            live = True
        elif arg == "--json":
            as_json = True
        elif arg == "--shot":
            index += 1
            if index >= len(args) or args[index].startswith("-"):
                raise ValueError("--shot 需要 PNG 路径")
            shot = Path(args[index])
        elif arg.startswith("--shot="):
            value = arg.split("=", 1)[1]
            if not value:
                raise ValueError("--shot 需要 PNG 路径")
            shot = Path(value)
        elif arg.startswith("-"):
            raise ValueError(f"未知参数：{arg}")
        else:
            positional.append(arg)
        index += 1
    if not as_json and shot is None:
        raise ValueError("inspect 需要 --json 或 --shot")
    if len(positional) > 1:
        raise ValueError("inspect 只接受一个目录")
    root = Path(positional[0] if positional else ".").expanduser().resolve()
    return live, as_json, shot, root


def _inspect_live(*, as_json: bool, shot: Path | None) -> int:
    """从正在跑的 ``dev`` 检查口读取快照或截图。"""

    if shot is not None:
        fetch_live_screenshot(shot)
    if as_json:
        payload = fetch_live_snapshot()
        if shot is not None:
            payload = dict(payload)
            payload["screenshot"] = str(shot)
        sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    return 0


def _inspect_project(root: Path, *, as_json: bool, shot: Path | None) -> int:
    """启动项目窗口，导出快照或截图后退出。不打开 live 检查口。"""

    from psi6.runtime.reload import DevSession

    session = DevSession(root)
    try:
        window = session.prepare()
        session.app.adopt_window(window)
        _settle_window(window)
        if as_json:
            sys.stdout.write(snapshot_json(session.app, screenshot=shot) + "\n")
        elif shot is not None:
            capture_screenshot(shot, window=window)
        return 0
    finally:
        current = session.window
        if current is not None:
            current.hide()
        session.release()


def _settle_window(window: object) -> None:
    """显示窗口并等一拍，让布局和绘制完成后再抓快照。"""

    if not isinstance(window, QWidget):
        raise TypeError("inspect 需要窗口控件")
    window.show()
    window.raise_()
    qt = QApplication.instance()
    if isinstance(qt, QApplication):
        qt.processEvents()
    loop = QEventLoop()
    QTimer.singleShot(_SETTLE_MS, loop.quit)
    loop.exec()


class _InspectServer(QObject):
    """挂在 UI 线程上的只读 HTTP 检查口。"""

    def __init__(self, app: App) -> None:
        super().__init__(app.qt_app)
        self.app = app
        self._server = QTcpServer(self)
        self._server.newConnection.connect(self._on_connection)
        self._buffers: dict[QTcpSocket, bytearray] = {}
        self._sockets: set[QTcpSocket] = set()
        self.endpoint = InspectEndpoint(DEFAULT_INSPECT_HOST, 0)

    def listen(self, host: str, port: int) -> InspectEndpoint:
        address = QHostAddress(host)
        if not self._server.listen(address, port):
            message = self._server.errorString() or "listen 失败"
            raise RuntimeError(f"检查口无法绑定 {host}:{port}：{message}")
        bound = self._server.serverAddress().toString()
        if bound not in {_LOOPBACK_HOST, f"::ffff:{_LOOPBACK_HOST}"}:
            self.close()
            raise RuntimeError(f"检查口绑定到了非本机地址：{bound}")
        self.endpoint = InspectEndpoint(_LOOPBACK_HOST, int(self._server.serverPort()))
        return self.endpoint

    def is_listening(self) -> bool:
        return bool(self._server.isListening())

    def close(self) -> None:
        for socket in list(self._sockets):
            socket.close()
            socket.deleteLater()
        self._buffers.clear()
        self._sockets.clear()
        self._server.close()
        self.deleteLater()

    def _on_connection(self) -> None:
        while self._server.hasPendingConnections():
            socket = self._server.nextPendingConnection()
            if socket is None:
                continue
            peer = socket.peerAddress().toString()
            if peer not in {_LOOPBACK_HOST, f"::ffff:{_LOOPBACK_HOST}", "::1"}:
                socket.close()
                socket.deleteLater()
                continue
            socket.setParent(self)
            self._sockets.add(socket)
            self._buffers[socket] = bytearray()
            socket.readyRead.connect(lambda sock=socket: self._on_ready(sock))
            socket.disconnected.connect(lambda sock=socket: self._drop(sock))
            if socket.bytesAvailable():
                self._on_ready(socket)

    def _on_ready(self, socket: QTcpSocket) -> None:
        buf = self._buffers.get(socket)
        if buf is None:
            return
        chunk = bytes(socket.readAll().data())
        buf.extend(chunk)
        if len(buf) > _MAX_REQUEST_BYTES:
            self._write_response(socket, 413, b"request too large", "text/plain; charset=utf-8")
            return
        if b"\r\n\r\n" not in buf:
            return
        self._handle_request(socket, bytes(buf))

    def _handle_request(self, socket: QTcpSocket, raw: bytes) -> None:
        try:
            method, path = _parse_request_line(raw)
        except ValueError:
            self._write_response(socket, 400, b"bad request", "text/plain; charset=utf-8")
            return
        if method != "GET":
            self._write_response(socket, 405, b"method not allowed", "text/plain; charset=utf-8")
            return
        route = path.split("?", 1)[0]
        try:
            if route == "/health":
                body = b'{"ok":true}'
                self._write_response(socket, 200, body, "application/json; charset=utf-8")
                return
            if route == "/snapshot":
                body = snapshot_json(self.app).encode("utf-8")
                self._write_response(socket, 200, body, "application/json; charset=utf-8")
                return
            if route == "/screenshot":
                body = _screenshot_png_bytes()
                self._write_response(socket, 200, body, "image/png")
                return
        except Exception as exc:
            message = str(exc).encode("utf-8", errors="replace")
            self._write_response(socket, 500, message, "text/plain; charset=utf-8")
            return
        self._write_response(socket, 404, b"not found", "text/plain; charset=utf-8")

    def _write_response(
        self,
        socket: QTcpSocket,
        status: int,
        body: bytes,
        content_type: str,
    ) -> None:
        reason = {
            200: "OK",
            400: "Bad Request",
            404: "Not Found",
            405: "Method Not Allowed",
            413: "Payload Too Large",
            500: "Internal Server Error",
        }.get(status, "Error")
        header = (
            f"HTTP/1.1 {status} {reason}\r\n"
            f"Content-Type: {content_type}\r\n"
            f"Content-Length: {len(body)}\r\n"
            "Connection: close\r\n"
            "Cache-Control: no-store\r\n"
            "\r\n"
        ).encode("ascii")
        socket.write(header + body)
        socket.flush()
        socket.disconnectFromHost()
        self._buffers.pop(socket, None)

    def _drop(self, socket: QTcpSocket) -> None:
        self._buffers.pop(socket, None)
        self._sockets.discard(socket)
        socket.deleteLater()


def _qt_app() -> QApplication:
    qt = QApplication.instance()
    if not isinstance(qt, QApplication):
        raise RuntimeError("检查界面需要已经创建的 QApplication")
    return qt


def _require_loopback(host: str) -> str:
    name = str(host).strip()
    if name != _LOOPBACK_HOST:
        raise ValueError(f"检查口只能绑定 {_LOOPBACK_HOST}，收到 {host!r}")
    return name


def _resolved_tokens(app: App | None, qt: QApplication) -> Tokens:
    if app is not None:
        return app.tokens
    stored = qt.property("psi6ResolvedTokens")
    if isinstance(stored, Tokens):
        return stored
    return DEFAULT_TOKENS.resolve_states()


def _focus_ring_from_qt(qt: QApplication) -> bool:
    return qt.property("psi6FocusRingEnabled") is True


def _tokens_dict(tokens: Tokens) -> dict[str, Any]:
    data = asdict(tokens)
    return json.loads(json.dumps(data))


def _top_level_windows(qt: QApplication) -> list[QWidget]:
    windows: list[QWidget] = []
    for widget in qt.topLevelWidgets():
        if qt_alive(widget) and widget.isWindow():
            windows.append(widget)
    return windows


def _primary_window() -> QWidget | None:
    qt = QApplication.instance()
    if not isinstance(qt, QApplication):
        return None
    visible = [window for window in _top_level_windows(qt) if window.isVisible()]
    if visible:
        return visible[0]
    windows = _top_level_windows(qt)
    return windows[0] if windows else None


def _window_record(window: QWidget) -> dict[str, Any]:
    geo = window.geometry()
    return {
        "title": window.windowTitle(),
        "visible": bool(window.isVisible()),
        "geometry": {
            "x": int(geo.x()),
            "y": int(geo.y()),
            "width": int(geo.width()),
            "height": int(geo.height()),
        },
        "tree": _widget_node(window),
    }


def _widget_node(widget: QWidget) -> dict[str, Any]:
    geo = widget.geometry()
    children: list[dict[str, Any]] = []
    for child in widget.children():
        if isinstance(child, QWidget) and qt_alive(child):
            children.append(_widget_node(child))
    return {
        "class": type(widget).__name__,
        "objectName": widget.objectName(),
        "text": _widget_text(widget),
        "enabled": bool(widget.isEnabled()),
        "visible": bool(widget.isVisible()),
        "geometry": {
            "x": int(geo.x()),
            "y": int(geo.y()),
            "width": int(geo.width()),
            "height": int(geo.height()),
        },
        "children": children,
    }


def _widget_text(widget: QWidget) -> str:
    """抽出控件上给用户看的短文本。不读 ``windowTitle``，避免子控件带上窗口标题。"""

    readers: list[Any] = []
    if isinstance(widget, QLabel | QLineEdit):
        readers.append(widget.text)
    elif isinstance(widget, QComboBox):
        readers.append(widget.currentText)
    elif isinstance(widget, QGroupBox):
        readers.append(widget.title)
    elif isinstance(widget, QPlainTextEdit | QTextEdit):
        readers.append(widget.toPlainText)
    else:
        text = getattr(widget, "text", None)
        if callable(text):
            readers.append(text)
        title = getattr(widget, "title", None)
        if callable(title):
            readers.append(title)
    for reader in readers:
        try:
            value = reader()
        except Exception:
            continue
        if isinstance(value, str) and value:
            return value
    return ""


def _grab_window(window: QWidget) -> QPixmap:
    """复用现有 grab 路径：先 ``QScreen.grabWindow``，黑帧或空图再 ``widget.grab()``。"""

    screen = window.screen() or QApplication.primaryScreen()
    pixmap = QPixmap()
    if screen is not None:
        pixmap = screen.grabWindow(int(window.winId()))
    if pixmap.isNull() or pixmap.width() < 80 or pixmap.height() < 80 or _mostly_black(pixmap):
        return window.grab()
    return pixmap


def _mostly_black(pixmap: QPixmap) -> bool:
    image = pixmap.toImage()
    if image.isNull():
        return True
    black = 0
    total = 0
    step_x = max(1, image.width() // 24)
    step_y = max(1, image.height() // 24)
    for y in range(0, image.height(), step_y):
        for x in range(0, image.width(), step_x):
            color = image.pixelColor(x, y)
            total += 1
            if (
                color.red() < _BLACK_LUMA
                and color.green() < _BLACK_LUMA
                and color.blue() < _BLACK_LUMA
            ):
                black += 1
    return total > 0 and (black / total) >= _BLACK_RATIO


def _screenshot_png_bytes() -> bytes:
    window = _primary_window()
    if window is None:
        raise RuntimeError("没有可截图的顶层窗口")
    pixmap = _grab_window(window)
    if pixmap.isNull():
        raise RuntimeError("截图失败")
    payload = QByteArray()
    buffer = QBuffer(payload)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not pixmap.save(buffer, "PNG"):
        raise RuntimeError("截图编码失败")
    return bytes(payload.data())


def _parse_request_line(raw: bytes) -> tuple[str, str]:
    head = raw.split(b"\r\n", 1)[0].decode("ascii", errors="replace")
    parts = head.split()
    if len(parts) < 2:
        raise ValueError("bad request line")
    return parts[0].upper(), parts[1]


def _http_get(host: str, port: int, path: str) -> bytes:
    url = f"http://{host}:{port}{path}"
    try:
        with urlopen(url, timeout=_FETCH_TIMEOUT_S) as response:
            return response.read()
    except URLError as exc:
        raise RuntimeError(f"连不上检查口 {host}:{port}：{exc}") from exc
