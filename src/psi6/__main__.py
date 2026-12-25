"""``python -m psi6`` 启动文件索引。

``python -m psi6 kit`` 打开样例工作台，``python -m psi6 kit --workbench`` 打开组件主题预览，
``python -m psi6 catalog`` 打印控件索引，
``python -m psi6 check`` 检查业务代码是否绕开框架。
``python -m psi6 dev [目录]`` 监视项目并热重载窗口。
``python -m psi6 inspect`` 导出当前界面的 JSON 快照或截图。
``dev`` / ``inspect`` 只服务开发，不进入 ``psi6.api.STABLE``。
"""

from __future__ import annotations

import os
import sys


def main() -> None:
    """按参数分发参考窗口、控件索引、规范检查或开发命令。"""

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    if len(sys.argv) > 1 and sys.argv[1] in {"-h", "--help"}:
        _print_help()
        return
    if len(sys.argv) > 1 and sys.argv[1] in {"check", "--check"}:
        from psi6.spec import main as check_main

        raise SystemExit(check_main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] in {"catalog", "--catalog"}:
        from psi6.ui.catalog import main as catalog_main

        raise SystemExit(catalog_main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] in {"theme", "--theme"}:
        from psi6.theme.cli import main as theme_main

        raise SystemExit(theme_main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] in {"kit", "--kit"}:
        from psi6.examples.kit import main as kit_main

        kit_main()
        return
    if len(sys.argv) > 1 and sys.argv[1] in {"gallery", "--gallery"}:
        from psi6.examples.gallery import main as gallery_main

        raise SystemExit(gallery_main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] in {"shot", "--screenshot"}:
        from psi6.runtime.qt_env import install_qt_message_filter, prepare_qt_environment

        prepare_qt_environment()
        install_qt_message_filter()
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from psi6.examples.visual_qa import main as shot_main

        sys.argv = [sys.argv[0], *sys.argv[2:]]
        shot_main()
        return
    if len(sys.argv) > 1 and sys.argv[1] in {"dev", "--dev"}:
        from psi6.runtime.reload import main as dev_main

        raise SystemExit(dev_main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] in {"inspect", "--inspect"}:
        from psi6.runtime.inspect import main as inspect_main

        raise SystemExit(inspect_main(sys.argv[2:]))
    from psi6.examples.file_index import main as index_main

    index_main()


def _print_help() -> None:
    """打印入口命令。``dev`` / ``inspect`` 写在这里，方便 Agent 发现。"""

    lines = [
        "psi6 — 示例与开发工具",
        "",
        "  python -m psi6                 打开文件索引",
        "  python -m psi6 kit             打开样例工作台",
        "  python -m psi6 gallery         打开示例画廊",
        "  python -m psi6 catalog         打印控件索引",
        "  python -m psi6 check [路径]    检查业务代码",
        "  python -m psi6 theme           列出或检查主题",
        "  python -m psi6 shot            离屏截图",
        "  python -m psi6 dev [目录]      监视项目并热重载窗口",
        "  python -m psi6 inspect [目录]  导出界面 JSON 或截图",
        "",
        "  python -m psi6 inspect [目录] --json",
        "  python -m psi6 inspect --live --json",
        "  python -m psi6 inspect --shot artifacts/inspect.png",
    ]
    sys.stdout.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
