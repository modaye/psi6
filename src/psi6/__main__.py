"""``python -m psi6`` 打开示例画廊。

``python -m psi6 --json`` 列出画廊用例，``--check`` 做安装验收。
``catalog`` / ``check`` / ``theme`` / ``shot`` 是工具命令，不是演示入口。
"""

from __future__ import annotations

import os
import sys

_TOOL_COMMANDS = {
    "check": "检查业务代码是否绕开框架",
    "catalog": "打印控件索引",
    "theme": "列出或检查主题",
    "shot": "离屏截取画廊页面",
}


def main() -> None:
    """按参数打开画廊，或分发到工具命令。"""

    args = sys.argv[1:]
    if args and args[0] in {"-h", "--help"}:
        _print_help()
        return
    if args and args[0] in _TOOL_COMMANDS:
        _run_tool(args[0], args[1:])
        return
    if args and args[0] in {"gallery", "--gallery"}:
        args = args[1:]
    elif args and not args[0].startswith("-"):
        sys.stderr.write(
            f"未知命令 {args[0]!r}。演示入口是 python -m psi6；"
            "工具命令是 check、catalog、theme、shot。\n"
        )
        raise SystemExit(2)
    from psi6.examples.gallery import main as gallery_main

    raise SystemExit(gallery_main(args))


def _run_tool(command: str, args: list[str]) -> None:
    if command == "check":
        from psi6.spec import main as check_main

        raise SystemExit(check_main(args))
    if command == "catalog":
        from psi6.ui.catalog import main as catalog_main

        raise SystemExit(catalog_main(args))
    if command == "theme":
        from psi6.theme.cli import main as theme_main

        raise SystemExit(theme_main(args))
    from psi6.runtime.qt_env import install_qt_message_filter, prepare_qt_environment

    prepare_qt_environment()
    install_qt_message_filter()
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from psi6.examples.visual_qa import main as shot_main

    sys.argv = [sys.argv[0], *args]
    shot_main()


def _print_help() -> None:
    lines = [
        "psi6 — 示例画廊与开发工具",
        "",
        "  python -m psi6              打开示例画廊",
        "  python -m psi6 --json       列出画廊用例",
        "  python -m psi6 --check      安装验收",
        "  python -m psi6 check [路径] 检查业务代码",
        "  python -m psi6 catalog      打印控件索引",
        "  python -m psi6 theme        列出或检查主题",
        "  python -m psi6 shot         离屏截图",
    ]
    sys.stdout.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
