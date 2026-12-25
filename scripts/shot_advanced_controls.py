"""截取「树表」「图表」两页的真实窗口截图（浅色 / 深色）。

用法：``uv run python scripts/shot_advanced_controls.py``
输出：``artifacts/advanced-controls/*.png``。验收看截图，不凭样式表字符串。
"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from psi6 import App
from psi6.examples.kit import KitWindow
from psi6.ui.tree_table import TreeTable

OUT = Path(__file__).resolve().parents[1] / "artifacts" / "advanced-controls"
COMBOS = (("light", "modern"), ("light", "compact"), ("dark", "modern"), ("dark", "compact"))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    app = App("psi6-shot-advanced", theme="light", density="auto")
    window = KitWindow(app)
    window.resize(1180, 760)
    window.show()
    for theme, density in COMBOS:
        app.set_theme(theme)
        app.set_density_mode(density)
        QApplication.processEvents()
        window.show_page("treetable")
        table = window.findChild(TreeTable)
        if table is not None:
            # 截图里直接呈现排序 + 展开后的层级。
            table.sort_by("size")
            table.expand_all()
        QApplication.processEvents()
        window.grab().save(str(OUT / f"treetable-{theme}-{density}.png"))
        window.show_page("charts")
        QApplication.processEvents()
        window.grab().save(str(OUT / f"charts-{theme}-{density}.png"))
    window.close()
    print(f"saved to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
