"""主题化按钮：种类表、逐控件样式表、度量刷新与换肤同步。"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import suppress
from inspect import Parameter, signature

from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QApplication, QLayout, QPushButton, QWidget

from psi6.theme.colors import mix_hex
from psi6.theme.focus import _FOCUS_RING_KEY, _gate_focus_keyboard
from psi6.theme.tokens import DEFAULT_TOKENS, Tokens

# setStyleSheet 会同步再发 PaletteChange。正在写的按钮记在这里，避免过滤器把自己叫进去。
_BUTTON_STYLE_DEPTH: set[int] = set()

# ---------------------------------------------------------------------------
# Themed buttons styled per-widget
# ---------------------------------------------------------------------------
# Qt's QSS engine silently drops ``QPushButton#psi6*`` ID rules that appear more
# than a handful of top-level rules after the generic ``QPushButton`` rule in a
# large global sheet (verified empirically: ~7-rule window, non-resettable even
# by repeating the type selector). With 8 themed button groups (~38 top-level
# rules) one global sheet can never satisfy that, so themed buttons are styled
# per-widget instead. A per-widget stylesheet is parsed standalone and is immune
# to the global cascade bug, so every themed button renders correctly.
KNOWN_KINDS = {
    "psi6Primary",
    "psi6Danger",
    "psi6Ghost",
    "psi6Link",
    "psi6Segment",
    "psi6Tag",
    "psi6CollapsibleHeader",
    "psi6NavItem",
}
_RESOLVED_TOKENS_KEY = "psi6ResolvedTokens"
_style_filter: QObject | None = None
# 同一套 token、同一种按钮，样式串相同。换肤时几十个按钮共用一份。
_BUTTON_SHEETS: dict[tuple[str, int, bool], str] = {}


def psi6_button_stylesheet(
    kind: str, tokens: Tokens | None = None, *, focus_ring: bool = True
) -> str:
    """Standalone QSS for a themed button kind, resolved to token colors.

    The widget styles itself, so selectors are plain ``QPushButton`` (plus
    attribute / pseudo-state variants). ``widget.setStyleSheet(result)`` applies
    reliably regardless of the global sheet's cascade bug. 同一套 token 只生成一次。
    """

    resolved = (tokens or DEFAULT_TOKENS).resolve_states()
    key = (kind, hash(resolved), focus_ring)
    cached = _BUTTON_SHEETS.get(key)
    if cached is not None:
        return cached
    sheet = _build_button_stylesheet(kind, resolved, focus_ring=focus_ring)
    if focus_ring:
        sheet = _gate_focus_keyboard(sheet)
    if len(_BUTTON_SHEETS) > 64:
        _BUTTON_SHEETS.clear()
    _BUTTON_SHEETS[key] = sheet
    return sheet


def _build_button_stylesheet(kind: str, t: Tokens, *, focus_ring: bool) -> str:
    """按一套已解析的 token 拼出这一种按钮的样式表。"""

    r = t.radius
    ch = t.control_height
    ring = max(1, t.focus_ring_width)
    primary_hover = t.color_primary_hover
    primary_pressed = t.color_primary_pressed
    danger_hover = t.color_danger_hover
    danger_pressed = t.color_danger_pressed
    pad_x = t.space_md
    # 有边框按钮的焦点环：按差值收紧 padding 与 min-height，聚焦时外框尺寸不变
    focus_pad = max(0, pad_x - (ring - 1))
    focus_min_h = max(12, ch - 2 * (ring - 1))
    # 无边框的导航和分段按钮，焦点环要按整圈边框再收一截高度。
    focus_min_h_nb = max(12, ch - 2 * ring)
    nav_focus_pad = max(0, t.space_sm - ring)
    title_w = t.font_weight_title

    # 焦点环开关与全局 QSS 一致：关闭时只抑制原生焦点框，聚焦不改外观与尺寸。
    if focus_ring:
        primary_focus = (
            f"QPushButton:focus {{\n    border-color: {t.color_focus};\n    outline: none;\n}}"
        )
        danger_focus = primary_focus
        ghost_focus = (
            "QPushButton:focus {\n"
            f"    border: {ring}px solid {t.color_focus};\n"
            f"    padding: 0 {focus_pad}px;\n"
            f"    min-height: {focus_min_h}px;\n"
            "    outline: none;\n"
            "}"
        )
        link_focus = (
            "QPushButton:focus { border: none; text-decoration: underline; outline: none; }"
        )
        segment_focus = (
            f"QPushButton:focus {{ border: {ring}px solid {t.color_focus}; "
            f"min-height: {focus_min_h_nb}px; outline: none; }}"
        )
        nav_focus = (
            'QPushButton:focus, QPushButton[psi6State="focus"] {\n'
            f"    border: {ring}px solid {t.color_focus};\n"
            f"    padding: 0 {nav_focus_pad}px;\n"
            f"    min-height: {focus_min_h_nb}px;\n"
            "    outline: none;\n"
            "}"
        )
    else:
        neutral_focus = 'QPushButton:focus, QPushButton[psi6State="focus"] {\n    outline: none;\n}'
        primary_focus = danger_focus = ghost_focus = neutral_focus
        link_focus = segment_focus = nav_focus = neutral_focus

    # Qt 样式表画不出「填充和环之间」的父级色缝：outline 不绘制，边框紧贴填充。
    # 焦点环预留成透明边框，2px 父级表面缝放在 margin。缝因此在环的外侧。
    # 聚焦只改 border-color，padding 与 min-height 不动，外框尺寸不跳。
    disabled_edge = ring if focus_ring else 1
    if kind == "psi6Primary":
        frame = (
            f"border: {ring}px solid transparent;\n    margin: 2px;"
            if focus_ring
            else "border: none;"
        )
        return f"""\
QPushButton {{
    background: {t.color_primary};
    color: {t.color_on_primary};
    {frame}
    font-weight: {title_w};
}}
QPushButton:hover {{ background: {primary_hover}; }}
QPushButton:pressed {{ background: {primary_pressed}; }}
QPushButton:disabled {{
    background: {t.color_bg};
    color: {t.color_disabled};
    border: {disabled_edge}px solid {t.color_border_subtle};
}}
{primary_focus}
QPushButton[psi6Loading="true"] {{
    padding-left: {t.icon_size + t.space_md}px;
}}"""
    if kind == "psi6Danger":
        frame = (
            f"border: {ring}px solid transparent;\n    margin: 2px;"
            if focus_ring
            else "border: none;"
        )
        return f"""\
QPushButton {{
    background: {t.color_danger};
    color: {t.color_on_primary};
    {frame}
    font-weight: {title_w};
}}
QPushButton:hover {{ background: {danger_hover}; }}
QPushButton:pressed {{ background: {danger_pressed}; }}
QPushButton:disabled {{
    background: {t.color_bg};
    color: {t.color_disabled};
    border: {disabled_edge}px solid {t.color_border_subtle};
}}
{danger_focus}
QPushButton[psi6Loading="true"] {{
    padding-left: {t.icon_size + t.space_md}px;
}}"""
    if kind == "psi6Ghost":
        return f"""\
QPushButton {{
    background: {t.color_elevated};
    border: 1px solid {t.color_border};
    color: {t.color_text};
}}
QPushButton:hover {{ background: {t.color_hover}; }}
QPushButton:pressed {{ background: {t.color_pressed}; }}
{ghost_focus}
QPushButton:disabled {{ color: {t.color_disabled}; background: {t.color_bg}; border-color: {t.color_border_subtle}; }}
QPushButton[psi6Loading="true"] {{
    padding-left: {t.icon_size + t.space_md}px;
}}"""
    if kind == "psi6Link":
        return f"""\
QPushButton {{
    background: transparent;
    border: none;
    color: {t.color_primary};
    min-height: {max(ch - 8, 20)}px;
    padding: 0 {t.space_sm}px;
    font-weight: {title_w};
}}
QPushButton:hover {{ background: transparent; border: none; color: {t.color_focus}; }}
QPushButton:pressed {{ background: transparent; }}
{link_focus}
QPushButton:disabled {{ color: {t.color_disabled}; }}
QPushButton[psi6Loading="true"] {{
    padding-left: {t.icon_size + t.space_md}px;
}}"""
    if kind == "psi6Segment":
        return f"""\
QPushButton {{
    border: none;
    background: transparent;
    color: {t.color_muted};
    min-height: {ch}px;
    border-radius: {max(r - 1, 1)}px;
}}
QPushButton:hover {{ background: {t.color_hover}; color: {t.color_text}; border: none; }}
QPushButton:checked {{ background: {t.color_selected}; color: {t.color_text}; font-weight: {title_w}; border: none; }}
{segment_focus}
QPushButton:disabled {{ color: {t.color_disabled}; }}"""
    if kind == "psi6CollapsibleHeader":
        return f"""\
QPushButton {{
    text-align: left;
    font-weight: 600;
    background: transparent;
    border: none;
    padding: 4px 0;
    color: {t.color_muted};
}}
QPushButton:hover {{ color: {t.color_text}; background: transparent; border: none; }}"""
    if kind == "psi6Tag":
        # 语气表：成功、警告、错误、信息用对应语义色作字色，填充是该色与
        # ``color_bg`` 的弱混合（04 §展示）。不再新增 token 字段。
        tones = {
            "neutral": (t.color_hover, t.color_muted, t.color_control_border),
            "info": (
                mix_hex(t.color_info, t.color_bg, 0.88),
                t.color_info,
                mix_hex(t.color_info, t.color_bg, 0.72),
            ),
            "success": (
                mix_hex(t.color_success, t.color_bg, 0.88),
                t.color_success,
                mix_hex(t.color_success, t.color_bg, 0.72),
            ),
            "warning": (
                mix_hex(t.color_warning, t.color_bg, 0.88),
                t.color_warning,
                mix_hex(t.color_warning, t.color_bg, 0.72),
            ),
            "error": (
                mix_hex(t.color_danger, t.color_bg, 0.88),
                t.color_danger,
                mix_hex(t.color_danger, t.color_bg, 0.72),
            ),
        }
        tone_rules = "\n".join(
            f'QPushButton[tone="{name}"] {{\n'
            f"    background: {bg};\n"
            f"    color: {fg};\n"
            f"    border-color: {edge};\n"
            f"}}"
            for name, (bg, fg, edge) in tones.items()
        )
        return f"""\
QPushButton {{
    padding: 0 {t.space_md}px;
    min-height: {t.control_height_sm}px;
    max-height: {t.control_height_sm}px;
    border-radius: {t.control_height_sm // 2}px;
    font-size: {t.font_size_sm}px;
    font-weight: {title_w};
    background: transparent;
    color: {t.color_muted};
    border: none;
}}
{tone_rules}
QPushButton:hover {{ border-color: {t.color_primary}; color: {t.color_text}; }}
QPushButton:checked {{ background: {t.color_info}; color: {t.color_on_primary}; border: none; }}
QPushButton:disabled {{ color: {t.color_disabled}; background: {t.color_bg}; border-color: {t.color_border_subtle}; }}"""
    if kind == "psi6NavItem":
        # 选中项：``color_selected`` 填充 + 左侧 2px 主色竖条 + 主色图标（02 §2、D11）。
        # 竖条占的是 ``border-left``，因此左侧内边距扣掉同样的宽度：选中前后文字
        # 的水平位置不变，聚焦时（整圈环替换边框）也停在同一个位置。
        accent = max(2, ring)
        nav_pad_l = max(0, t.space_sm - accent)
        return f"""\
QPushButton {{
    text-align: left;
    padding: 0 {t.space_sm}px 0 {nav_pad_l}px;
    min-height: {ch}px;
    border: none;
    border-left: {accent}px solid transparent;
    border-radius: {r}px;
    background: transparent;
    color: {t.color_sidebar_text};
}}
QPushButton:hover, QPushButton[psi6State="hover"] {{ background: {t.color_hover}; color: {t.color_text}; }}
QPushButton:pressed, QPushButton[psi6State="pressed"] {{ background: {t.color_pressed}; color: {t.color_text}; }}
QPushButton:checked, QPushButton[psi6State="selected"] {{
    background: {t.color_selected};
    border-left-color: {t.color_primary};
    color: {t.color_text};
    font-weight: {title_w};
}}
{nav_focus}
/* 聚焦时整圈环替换了边框，选中的主色竖条要补回来，否则当前页在键盘操作中
   会失去唯一的形状标记（选中填充对比侧栏底只有约 1.1）。 */
QPushButton:checked:focus, QPushButton[psi6State="selected"]:focus {{
    border-left-color: {t.color_primary};
}}
/* 竖条可以关掉：``AppShell.set_nav_accent(False)`` 把属性写成 off，
   选中只留填充，文字位置不变。颜色始终是 color_primary，不另开字段。 */
QPushButton[psi6NavAccent="off"]:checked,
QPushButton[psi6NavAccent="off"][psi6State="selected"],
QPushButton[psi6NavAccent="off"]:checked:focus,
QPushButton[psi6NavAccent="off"][psi6State="selected"]:focus {{
    border-left-color: transparent;
}}
QPushButton:disabled {{ color: {t.color_disabled}; background: transparent; }}
QPushButton[compact="true"] {{ text-align: center; padding: 0; }}
QLabel#psi6NavLabel {{
    color: {t.color_sidebar_text};
    background: transparent;
}}
/* 选中墨色挂在标签自己的属性上，不写 ``QPushButton:checked QLabel``：
   Qt 的后代选择器不识别祖先的伪状态，那条规则对每个导航项都成立，
   所有标签都会被画成选中态。文字用 ``color_text`` 而不是 ``color_primary``，
   主色留给图标与竖条（D11），浅色选中填充上的小字才保得住对比度。 */
QLabel#psi6NavLabel[psi6Selected="on"] {{
    color: {t.color_text};
    font-weight: {title_w};
}}
QLabel#psi6NavCaption {{
    color: {t.color_muted};
    font-size: {t.font_size_sm}px;
    background: transparent;
}}
QLabel#psi6NavBadge {{
    background: {t.color_hover};
    color: {t.color_muted};
    border-radius: {max(2, r - 2)}px;
    padding: 1px {t.space_sm - 2}px;
    font-size: {t.font_size_sm}px;
}}
QLabel#psi6MiniMark {{
    background: {t.color_selected};
    color: {t.color_primary};
    border-radius: {max(2, r - 2)}px;
    font-weight: {title_w};
}}"""
    return ""


def apply_psi6_button_style(widget, kind: str | None = None) -> None:
    """Style ``widget`` as a themed psi6 button using the active resolved tokens."""

    kind = kind or widget.objectName()
    if kind not in KNOWN_KINDS:
        return
    app = QApplication.instance()
    tokens = app.property(_RESOLVED_TOKENS_KEY) if app is not None else None
    enabled = app.property(_FOCUS_RING_KEY) if app is not None else None
    focus_ring = True if enabled is None else bool(enabled)
    key = id(widget)
    if key in _BUTTON_STYLE_DEPTH:
        return
    sheet = psi6_button_stylesheet(kind, tokens, focus_ring=focus_ring)
    if widget.styleSheet() == sheet:
        return
    _BUTTON_STYLE_DEPTH.add(key)
    try:
        widget.setStyleSheet(sheet)
    finally:
        _BUTTON_STYLE_DEPTH.discard(key)


def restyle_themed_buttons(app: QApplication) -> None:
    """按当前 token 重刷所有主题化按钮。

    主题化按钮的样式是逐控件设置的，不会随全局样式表级联更新，
    所以换肤后必须显式重刷一遍，否则按钮会留在上一套主题的颜色上。
    """

    for widget in app.allWidgets():
        if isinstance(widget, QPushButton) and widget.objectName() in KNOWN_KINDS:
            apply_psi6_button_style(widget)


# ---------------------------------------------------------------------------
# Metric hooks: QSS cannot resize geometry cached at construction time
# ---------------------------------------------------------------------------
def _metrics_hook(target: object) -> Callable[[], None] | None:
    """取无必填参数的 ``apply_metrics``；签名不合约定就跳过，不猜参数。"""

    hook = getattr(target, "apply_metrics", None)
    if not callable(hook):
        return None
    try:
        parameters = signature(hook).parameters
    except (TypeError, ValueError):
        return None
    for parameter in parameters.values():
        if parameter.default is Parameter.empty and parameter.kind not in (
            Parameter.VAR_POSITIONAL,
            Parameter.VAR_KEYWORD,
        ):
            return None
    return hook


def _widget_layouts(widget: QWidget) -> Iterator[QLayout]:
    """迭代控件的整棵布局树；自定义 ``QLayout`` 不是 widget，收不到 StyleChange。"""

    pending: list[QLayout] = []
    with suppress(Exception):
        root = widget.layout()
        if root is not None:
            pending.append(root)
    seen: set[int] = set()
    while pending:
        layout = pending.pop()
        key = id(layout)
        if key in seen:
            continue
        seen.add(key)
        yield layout
        try:
            for index in range(layout.count()):
                item = layout.itemAt(index)
                if item is None:
                    continue
                child = item.layout()
                if child is not None:
                    pending.append(child)
        except Exception:
            # 某个布局在遍历中失效（控件已 deleteLater）不应中断其余刷新。
            continue


def refresh_metrics(app: QApplication) -> int:
    """按当前 token 重算所有带 ``apply_metrics()`` 的控件与布局，返回刷新数量。

    ``apply_theme`` 只重设字体、调色板和样式表：构造时把间距 / 固定宽高缓存下来的
    组件不会因此重排，自定义 ``QLayout`` 更是连 ``StyleChange`` 都收不到。主题或
    响应式密度切换后显式刷一遍，这些控件才有机会按新尺寸重算。

    约定 ``apply_metrics`` 可无参调用；单个 hook 抛错（含 C++ 对象已销毁）只跳过它，
    不污染 Qt 事件派发，也不影响其余控件——沿用 Toast 段错误复盘的做法。
    """

    widgets: list[QWidget] = []
    with suppress(Exception):
        widgets = list(app.allWidgets())
    seen: set[int] = set()
    refreshed = 0
    for widget in widgets:
        targets: list[object] = [widget, *_widget_layouts(widget)]
        for target in targets:
            key = id(target)
            if key in seen:
                continue
            seen.add(key)
            hook = _metrics_hook(target)
            if hook is None:
                continue
            with suppress(Exception):
                hook()
                refreshed += 1
    return refreshed


class _Psi6ButtonStyleFilter(QObject):
    """Re-apply themed button styles when the palette (theme) changes."""

    def eventFilter(self, obj, event):
        try:
            # 只认 PaletteChange：setStyleSheet 自身也会发 StyleChange，
            # 若一并处理就会自触发成无限递归（栈溢出崩溃）。
            if (
                int(event.type()) == int(QEvent.Type.PaletteChange)
                and isinstance(obj, QPushButton)
                and obj.objectName() in KNOWN_KINDS
            ):
                apply_psi6_button_style(obj)
        except Exception:
            # Never let a styling hiccup corrupt Qt's event dispatch.
            pass
        return False


def install_button_style_sync(app: QApplication) -> None:
    """Install the palette-change hook that re-styles themed buttons."""

    global _style_filter
    if _style_filter is not None:
        return
    _style_filter = _Psi6ButtonStyleFilter(app)
    app.installEventFilter(_style_filter)
