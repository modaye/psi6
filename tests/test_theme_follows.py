"""主题跟随：投影这类「看起来像装饰」的颜色也必须来自 token。

这一组只查最容易漏的一处：`Card(elevated=True)` 的投影。写死的深色在浅色画布上
是柔和的一层，在深色画布上却比背景更黑，会变成一圈硬边。
"""

from __future__ import annotations

from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from psi6.theme.apply import apply_theme
from psi6.theme.runtime import token_color
from psi6.theme.tokens import resolve_tokens
from psi6.ui.chrome import Card


def _luminance(color_name: str) -> int:
    return int(color_name[1:3], 16)


def test_card_shadow_stays_darker_than_canvas_in_both_themes(qtbot: QtBot) -> None:
    """两种主题下投影都要比画布暗，且不能压成纯黑。

    深色画布本身只有 26 的亮度，要它「暗 60」是不可能的。真正的判据是
    **相对**的：投影比画布暗，但还留着一点层次（不是 #000000）。
    """

    app = QApplication.instance()
    assert app is not None
    for theme in ("light", "dark"):
        apply_theme(app, resolve_tokens(theme))
        card = Card(elevated=True)
        qtbot.addWidget(card)
        effect = card.graphicsEffect()
        assert effect is not None, f"{theme}: 没有投影效果"
        shadow = effect.color()
        canvas = token_color("bg")
        gap = _luminance(canvas) - shadow.red()
        assert gap > 0, f"{theme}: 投影没有比画布暗（画布 {canvas}，投影 {shadow.name()}）"
        assert shadow.red() > 0, f"{theme}: 投影压成了纯黑"
        # 深色主题里画布本来就暗，允许差得少；浅色主题必须有明显一层。
        if theme == "light":
            assert gap >= 60, f"{theme}: 投影太淡，看不出浮起（差 {gap}）"


def test_card_shadow_follows_theme_switch(qtbot: QtBot) -> None:
    """换主题后投影色必须重算，否则深色窗口里还留着浅色的阴影。"""

    app = QApplication.instance()
    assert app is not None
    apply_theme(app, resolve_tokens("light"))
    card = Card(elevated=True)
    qtbot.addWidget(card)
    effect = card.graphicsEffect()
    assert effect is not None
    light_shadow = effect.color().name()

    apply_theme(app, resolve_tokens("dark"))
    dark_shadow = effect.color().name()

    assert light_shadow != dark_shadow, "换主题后投影色没变"
    assert _luminance(dark_shadow) < _luminance(light_shadow), "深色主题的投影应该更深"


def test_flat_card_has_no_shadow(qtbot: QtBot) -> None:
    card = Card(elevated=False)
    qtbot.addWidget(card)
    assert card.graphicsEffect() is None
