"""把 token 编译成 QApplication 样式。"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from contextlib import suppress
from inspect import Parameter, signature

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QColor, QFocusEvent, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication, QLayout, QPushButton, QStyleFactory, QWidget

from psi6.theme.chrome import chrome_images
from psi6.theme.colors import mix_hex
from psi6.theme.tokens import DEFAULT_TOKENS, Tokens

_FAMILY_RE = re.compile(r'"[^"]*"|\'[^\']*\'|[^,]+')

# 焦点环由 App(focus_ring=...) 决定是否绘制。App 默认关闭。
# 存成 QApplication 的 property，让逐控件重刷按钮的所有路径（restyle /
# PaletteChange 事件过滤器）都读到同一份开关。
_FOCUS_RING_KEY = "psi6FocusRingEnabled"
_FUSION_KEY = "psi6FusionStyle"
# 键盘焦点标记。QSS 把 ``:focus`` 收成 ``:focus[psi6KbdFocus="1"]``，
# 鼠标点击不会带上这个值，环就不会铺开。画廊预览用的是属性 ``psi6State``，不走这里。
_KBD_FOCUS_PROP = "psi6KbdFocus"
_KBD_FOCUS_ON = "1"
_KBD_FOCUS_OFF = "0"
# Tab / Backtab / Shortcut / Other 算键盘。鼠标、窗口激活、弹层不算。
# Other 覆盖程序里的 setFocus()，和浏览器的 focus-visible 一样保留环。
_KEYBOARD_FOCUS_REASONS = frozenset(
    {
        Qt.FocusReason.TabFocusReason,
        Qt.FocusReason.BacktabFocusReason,
        Qt.FocusReason.ShortcutFocusReason,
        Qt.FocusReason.OtherFocusReason,
    }
)
# 只改伪类 ``:focus``。后面已是属性、标识符或 ``:focus-within`` 这类延伸时不动。
_FOCUS_PSEUDO = re.compile(r":focus(?![\w\[-])")
# setStyleSheet 会同步再发 PaletteChange。正在写的按钮记在这里，避免过滤器把自己叫进去。
_BUTTON_STYLE_DEPTH: set[int] = set()

_FOCUS_SELECTORS: dict[str, str] = {
    "inputs": (
        "QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus,\n"
        "QPlainTextEdit:focus, QTextEdit:focus, QDateEdit:focus, QTimeEdit:focus,\n"
        'QDateTimeEdit:focus, QLineEdit[psi6State="focus"]'
    ),
    "buttons": 'QPushButton:focus, QPushButton[psi6State="focus"]',
    "dropzone": "QWidget#psi6DropZone:focus",
    "tabs": "QTabBar::tab:focus",
    "icon_button": "QToolButton#psi6IconButton:focus",
}


def _focus_rules(
    t: Tokens,
    *,
    focus_ring: bool,
    ring: int,
    focus_pad: int,
    focus_min_h: int,
) -> dict[str, str]:
    """生成全局 QSS 里的焦点规则片段。

    开启时用 ``border`` 画品牌色焦点环，并按差值收紧 padding / min-height，
    保证聚焦时外框尺寸不变、内容不位移。关闭时只留 ``outline: none`` 抑制 Qt
    原生焦点框：不画环，也不改边框 / 间距 / 高度，聚焦不产生任何视觉变化。
    选择器原样保留（含 ``psi6State`` 状态预览），所以开关只影响声明内容。
    """

    if focus_ring:
        declarations: dict[str, str] = {
            "inputs": (
                f"border: {ring}px solid {t.color_focus};\n"
                f"padding: 0 {focus_pad}px;\n"
                f"min-height: {focus_min_h}px;\n"
                "outline: none;"
            ),
            "buttons": (
                f"border: {ring}px solid {t.color_focus};\n"
                f"padding: 0 {focus_pad}px;\n"
                f"min-height: {focus_min_h}px;\n"
                "outline: none;"
            ),
            "dropzone": f"border: 2px solid {t.color_focus};",
            "tabs": (
                f"border: {ring}px solid {t.color_focus};\n"
                f"padding: {t.space_sm}px {focus_pad}px;\n"
                f"min-height: {focus_min_h}px;\n"
                "outline: none;"
            ),
            "icon_button": f"border: {ring}px solid {t.color_focus};\noutline: none;",
        }
    else:
        declarations = {key: "outline: none;" for key in _FOCUS_SELECTORS}
    rules: dict[str, str] = {}
    for key, selector in _FOCUS_SELECTORS.items():
        body = "\n".join(f"    {line}" for line in declarations[key].splitlines())
        rules[key] = f"{selector} {{\n{body}\n}}"
    return rules


def _gate_focus_keyboard(sheet: str) -> str:
    """把样式表里的 ``:focus`` 收成键盘焦点。

    ``psi6State="focus"`` 是属性选择器，文本里没有 ``:focus`` 伪类，预览环保持原样。
    已经门控过的选择器不再套第二层。
    """

    return _FOCUS_PSEUDO.sub(f':focus[{_KBD_FOCUS_PROP}="{_KBD_FOCUS_ON}"]', sheet)


def font_families(declaration: str) -> list[str]:
    """把 ``"A", "B", sans-serif`` 拆成 Qt 用的字体族回退列表。"""

    return [item.strip().strip("\"'") for item in _FAMILY_RE.findall(declaration) if item.strip()]


def build_font(tokens: Tokens) -> QFont:
    """由 ``font_family`` / ``font_size`` 造应用字体。``font_size`` 是像素，直接用 ``setPixelSize``。"""

    font = QFont()
    families = font_families(tokens.font_family)
    if families:
        font.setFamilies(families)
    font.setPixelSize(max(1, int(tokens.font_size)))
    return font


_FONT_FILES_KEY = "psi6LoadedFontFiles"


def register_font_files(app: QApplication, files: tuple[str, ...]) -> list[str]:
    """把主题自带的字体文件登记进 ``QFontDatabase``，同一套文件只登记一次。

    返回本次新登记的字体族名；文件无效时静默跳过，不影响其他字体。
    """

    if not files:
        return []
    key = "\n".join(files)
    if app.property(_FONT_FILES_KEY) == key:
        return []
    loaded: list[str] = []
    for path in files:
        font_id = QFontDatabase.addApplicationFont(str(path))
        if font_id != -1:
            loaded.extend(QFontDatabase.applicationFontFamilies(font_id))
    app.setProperty(_FONT_FILES_KEY, key)
    return loaded


def _arrow_css(tokens: Tokens) -> str:
    """下拉/步进箭头用着色 chevron，不要 Fusion 默认三角。"""

    t = tokens
    images = chrome_images(t)
    arrow = max(12, min(t.icon_size, 16))
    slot = max(22, arrow + 10)
    spin = max(16, arrow + 4)
    return f"""
QComboBox, QDateEdit, QTimeEdit, QDateTimeEdit {{
    padding-right: {slot}px;
}}
QSpinBox, QDoubleSpinBox {{
    padding-right: {spin}px;
}}
QComboBox::drop-down, QDateEdit::drop-down, QTimeEdit::drop-down, QDateTimeEdit::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: center right;
    width: {slot}px;
    border: none;
    background: transparent;
}}
QComboBox::down-arrow, QDateEdit::down-arrow, QTimeEdit::down-arrow, QDateTimeEdit::down-arrow {{
    image: url({images["down"]});
    width: {arrow}px;
    height: {arrow}px;
}}
QComboBox::down-arrow:on, QDateEdit::down-arrow:on, QTimeEdit::down-arrow:on, QDateTimeEdit::down-arrow:on {{
    image: url({images["down_on"]});
}}
QComboBox::down-arrow:disabled, QDateEdit::down-arrow:disabled,
QTimeEdit::down-arrow:disabled, QDateTimeEdit::down-arrow:disabled {{
    image: url({images["down_disabled"]});
}}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{
    subcontrol-origin: border;
    width: {spin}px;
    border: none;
    background: transparent;
}}
QAbstractSpinBox::up-button {{
    subcontrol-position: top right;
}}
QAbstractSpinBox::down-button {{
    subcontrol-position: bottom right;
}}
QAbstractSpinBox::up-arrow {{
    image: url({images["up"]});
    width: {arrow}px;
    height: {arrow}px;
}}
QAbstractSpinBox::down-arrow {{
    image: url({images["down"]});
    width: {arrow}px;
    height: {arrow}px;
}}
QAbstractSpinBox::up-arrow:disabled {{
    image: url({images["up_disabled"]});
}}
QAbstractSpinBox::down-arrow:disabled {{
    image: url({images["down_disabled"]});
}}
"""


def _derived_radius(radius: int, *, extra: int = 0, floor: int = 0) -> int:
    """由控件半径推导局部圆角。``radius=0`` 是显式直角，不被 ``floor`` 抬起。"""

    if radius <= 0:
        return 0
    return max(radius + extra, floor)


def _indicator_css(tokens: Tokens, *, focus_ring: bool = True) -> str:
    """勾选框与单选框的指示器：一旦控件沾了 QSS，指示器必须全部自己画。"""

    t = tokens
    images = chrome_images(t)
    box = max(14, t.icon_size)
    check_radius = _derived_radius(t.radius, extra=-2, floor=2)
    # 焦点环画在整行外侧，不画在指示器上。指示器边一旦从 1px 加粗，
    # 内容盒缩小，勾选图被裁；失焦后旧边像素还留在原处。
    # ``focus_ring`` 只决定整行要不要环，两种模式的指示器都只关掉原生虚线框。
    _ = focus_ring
    selector = "QCheckBox::indicator:focus, QRadioButton::indicator:focus"
    indicator_focus = f"{selector} {{\n    outline: none;\n}}"
    return f"""
QCheckBox::indicator, QRadioButton::indicator {{
    width: {box}px;
    height: {box}px;
    border: 1px solid {t.color_control_border};
    background: {t.color_sunken};
}}
QCheckBox::indicator {{
    border-radius: {check_radius}px;
}}
QRadioButton::indicator {{
    border: none;
    border-radius: 0;
    background: transparent;
    image: url({images["radio_off"]});
}}
QCheckBox::indicator:hover, QRadioButton::indicator:hover {{
    border-color: {t.color_primary};
}}
QRadioButton::indicator:hover {{
    border: none;
    background: transparent;
    image: url({images["radio_hover"]});
}}
{indicator_focus}
QCheckBox::indicator:checked {{
    background: {t.color_primary};
    border-color: {t.color_primary};
    image: url({images["check_on"]});
}}
QCheckBox::indicator:indeterminate {{
    background: {t.color_primary};
    border-color: {t.color_primary};
    image: url({images["minus_on"]});
}}
QRadioButton::indicator:checked {{
    border: none;
    background: transparent;
    image: url({images["radio_on"]});
}}
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{
    background: {t.color_bg};
    border-color: {t.color_border_subtle};
}}
QRadioButton::indicator:disabled {{
    border: none;
    background: transparent;
    image: url({images["radio_off_disabled"]});
}}
QCheckBox::indicator:checked:disabled, QCheckBox::indicator:indeterminate:disabled {{
    background: {t.color_border};
    border-color: {t.color_border_subtle};
    image: url({images["check_muted"]});
}}
QRadioButton::indicator:checked:disabled {{
    border: none;
    background: transparent;
    image: url({images["radio_on_disabled"]});
}}
"""


def build_stylesheet(tokens: Tokens, *, focus_ring: bool = True) -> str:
    """由 token 生成全局 QSS。覆盖内部工具会碰到的原生控件。

    ``focus_ring=False`` 时不画焦点环，只抑制 Qt 原生焦点框，选择器保持 ``:focus``。
    ``True`` 时环仍在，但 ``:focus`` 会收成 ``:focus[psi6KbdFocus="1"]``，只有键盘
    焦点才画。``psi6State="focus"`` 不受影响。这个函数默认仍是 ``True``。
    ``App`` 默认关掉。
    """

    t = tokens.resolve_states()
    r = t.radius
    br = t.button_radius if t.button_radius > 0 else t.radius
    wr = t.window_radius
    ch = t.control_height
    ring = max(1, t.focus_ring_width)
    pressed = t.color_pressed
    selected = t.color_selected
    primary_hover = t.color_primary_hover
    danger_pressed = t.color_danger_pressed
    pad_x = t.space_md
    # 焦点环用 border 绘制：Qt 的 outline 会在内容矩形内画框（加 offset 还会向内
    # 收缩压住文字），不能用来画外圈。边框从 1px 加宽到 ring px 会挤动内容，这里
    # 按差值收紧 padding 与 min-height，保证聚焦时控件外框尺寸不变、内容不位移。
    focus_pad = max(0, pad_x - (ring - 1))
    focus_min_h = max(12, ch - 2 * (ring - 1))
    title_fs = t.font_size_title
    title_w = t.font_weight_title
    body_w = t.font_weight_body
    setting_h = max(ch + t.space_md, 36)
    # 以下几何全部由 token 推导，不再写字面量圆角。01 §圆角规定只有三档：
    # 控件/容器用 ``radius``、复选框用 ``radius - 2``、自绘窗口用 ``window_radius``。
    # 小方标（快捷键、标签角标）也取 ``radius - 2``，圆形标记取半边宽。
    # 半径 0 是显式直角，``_derived_radius`` 不再把局部下限套上去。
    small_r = _derived_radius(r, extra=-2, floor=2)
    # 圆形标记（步骤点）的半径：边长取 ``control_height_sm``，圆角取半边。
    disc_r = max(6, t.control_height_sm // 2)
    # 菜单勾选/单选标记边长，与图标同档但不超过 14，避免撑高菜单行。
    mark = max(10, min(t.icon_size, 14))
    # 滚动条与滑块手柄：轨道用一半高度做胶囊，手柄本身是正圆。
    bar = max(8, t.icon_size - 6)
    groove = max(0, small_r)
    knob = max(10, t.icon_size - 2)
    arrows = _arrow_css(t)
    indicators = _indicator_css(t, focus_ring=focus_ring)
    # 勾选框 / 单选框的环包住「指示器 + 标签」整行，边宽始终预留，
    # 聚焦只改颜色，外框不跳。指示器自己的边保持 1px。
    if focus_ring:
        choice_frame = f"""\
QCheckBox, QRadioButton {{
    spacing: {t.space_sm}px;
    background: transparent;
    border: {ring}px solid transparent;
    border-radius: {small_r}px;
    padding: 1px {t.space_sm}px;
    outline: none;
}}
QCheckBox:hover, QRadioButton:hover {{
    color: {t.color_text};
}}
QCheckBox:disabled, QRadioButton:disabled {{
    color: {t.color_disabled};
    border-color: transparent;
}}
QCheckBox:focus, QRadioButton:focus {{
    color: {t.color_text};
    border-color: {t.color_focus};
}}
QCheckBox:disabled:focus, QRadioButton:disabled:focus {{
    border-color: transparent;
    outline: none;
}}
"""
    else:
        choice_frame = f"""\
QCheckBox, QRadioButton {{
    spacing: {t.space_sm}px;
    background: transparent;
    outline: none;
}}
QCheckBox:hover, QRadioButton:hover {{
    color: {t.color_text};
}}
QCheckBox:disabled, QRadioButton:disabled {{
    color: {t.color_disabled};
}}
QCheckBox:focus, QRadioButton:focus {{
    color: {t.color_text};
    outline: none;
}}
"""
    icons = chrome_images(t)
    focus = _focus_rules(
        t,
        focus_ring=focus_ring,
        ring=ring,
        focus_pad=focus_pad,
        focus_min_h=focus_min_h,
    )
    sheet = f"""
QWidget {{
    font-family: {t.font_family};
    font-size: {t.font_size}px;
    font-weight: {body_w};
    color: {t.color_text};
}}
QMainWindow {{
    background: {t.color_bg};
}}
QMainWindow[frameless="true"] {{
    background: transparent;
}}
QWidget#psi6DesktopBody {{
    background: {t.color_bg};
}}
QDialog {{
    background: {t.color_elevated};
    border: 1px solid {t.color_border};
}}
QLabel {{
    background: transparent;
}}
QLabel#psi6Hint, QLabel#psi6SectionHint, QLabel#psi6EmptyHint, QLabel#psi6Breadcrumb {{
    color: {t.color_muted};
    font-size: {t.font_size_sm}px;
}}
QLabel#psi6Hint[tone="success"] {{
    color: {t.color_success};
}}
QLabel#psi6Error {{
    color: {t.color_danger};
    font-size: {t.font_size_sm}px;
}}
QLabel#psi6SectionTitle, QLabel#psi6EmptyTitle, QLabel#psi6PageTitle, QLabel#psi6StatValue,
QLabel#psi6FormGroup, QLabel#psi6BreadcrumbCurrent {{
    font-weight: {title_w};
    font-size: {title_fs}px;
    color: {t.color_text};
}}
QLabel#psi6SectionTitle, QLabel#psi6EmptyTitle {{
    font-size: {t.font_size}px;
}}
QLabel#psi6StatSuccess {{ color: {t.color_success}; font-weight: {title_w}; }}
QLabel#psi6StatWarning {{ color: {t.color_warning}; font-weight: {title_w}; }}
QLabel#psi6StatError {{ color: {t.color_danger}; font-weight: {title_w}; }}
/* 输入框、普通按钮、勾选框描边用 color_control_border，和分隔线 / 卡片的 color_border 分开。 */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit, QTextEdit,
QDateEdit, QTimeEdit, QDateTimeEdit {{
    border: 1px solid {t.color_control_border};
    border-radius: {r}px;
    padding: 0 {pad_x}px;
    background: {t.color_sunken};
    min-height: {ch}px;
    selection-background-color: {selected};
    selection-color: {t.color_text};
}}
QLineEdit:hover, QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover,
QPlainTextEdit:hover, QTextEdit:hover, QLineEdit[psi6State="hover"] {{
    border-color: {t.color_primary};
}}
QWidget#psi6Stage {{
    background: {t.color_bg};
    border-radius: {r}px;
}}
QPlainTextEdit#psi6Paper, QPlainTextEdit#psi6Paper:hover, QPlainTextEdit#psi6Paper:focus {{
    background: {t.color_surface};
    border: none;
    padding: {t.space_lg}px {t.space_lg}px;
    color: {t.color_text};
    font-size: {t.font_size}px;
}}
QSplitter#psi6WorkspaceSplit::handle {{
    background: {t.color_border_subtle};
}}
QTextBrowser#psi6LogConsole, QTextEdit#psi6LogConsole {{
    font-family: {t.font_mono};
    font-size: {t.font_size_sm}px;
    background: {t.color_sunken};
    border: 1px solid {t.color_control_border};
    border-radius: {r}px;
    padding: {t.space_sm}px;
}}
{focus["inputs"]}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled,
QPlainTextEdit:disabled, QDateEdit:disabled, QTimeEdit:disabled, QDateTimeEdit:disabled {{
    color: {t.color_disabled};
    background: {t.color_bg};
    border: 1px solid {t.color_border_subtle};
}}
/* 错误边要压过焦点规则。Qt 样式表只有一条边，错误聚焦时保留红色控件边，
   不能再在它外面加一圈 color_focus。错误句子仍在控件下方。 */
QLineEdit[invalid="true"], QComboBox[invalid="true"],
QSpinBox[invalid="true"], QDoubleSpinBox[invalid="true"],
QPlainTextEdit[invalid="true"], QTextEdit[invalid="true"],
QDateEdit[invalid="true"], QTimeEdit[invalid="true"], QDateTimeEdit[invalid="true"],
QWidget#psi6PathPicker[invalid="true"] QLineEdit,
QLineEdit[invalid="true"]:focus, QComboBox[invalid="true"]:focus,
QSpinBox[invalid="true"]:focus, QDoubleSpinBox[invalid="true"]:focus,
QPlainTextEdit[invalid="true"]:focus, QTextEdit[invalid="true"]:focus,
QDateEdit[invalid="true"]:focus, QTimeEdit[invalid="true"]:focus,
QDateTimeEdit[invalid="true"]:focus,
QWidget#psi6PathPicker[invalid="true"] QLineEdit:focus {{
    border: 1px solid {t.color_danger};
    padding: 0 {pad_x}px;
    min-height: {ch}px;
}}
QLineEdit[invalid="true"], QWidget#psi6PathPicker[invalid="true"] QLineEdit {{
    background: {t.color_surface};
}}
QLineEdit#psi6SearchField {{
    min-width: 180px;
}}
{arrows}
{indicators}
QComboBox QAbstractItemView {{
    background: {t.color_surface};
    border: 1px solid {t.color_border};
    selection-background-color: {selected};
    selection-color: {t.color_text};
    outline: 0;
}}
QPushButton {{
    border: 1px solid {t.color_control_border};
    border-radius: {br}px;
    padding: 0 {pad_x}px;
    min-height: {ch}px;
    background: {t.color_surface};
    color: {t.color_text};
}}
QPushButton:hover, QPushButton[psi6State="hover"] {{
    background: {t.color_hover};
    border-color: {t.color_primary};
}}
QPushButton:pressed, QPushButton[psi6State="pressed"] {{
    background: {pressed};
    border-color: {t.color_primary};
}}
QPushButton:disabled, QPushButton[psi6State="disabled"] {{
    color: {t.color_disabled};
    background: {t.color_bg};
    border: 1px solid {t.color_border_subtle};
}}
{focus["buttons"]}
/* Themed buttons (Primary/Danger/Ghost/Link/Segment/Tag/CollapsibleHeader/NavItem)
   are styled per-widget via psi6.ui helpers (apply_psi6_button_style), not here:
   Qt's QSS engine silently drops QPushButton#psi6* rules that fall more than a few
   top-level rules after the generic QPushButton rule in a large sheet, so a single
   global sheet can never cover all eight groups. See apply_psi6_button_style. */
QWidget#psi6DropZone {{
    background: {t.color_surface};
    border: 2px dashed {t.color_border};
    border-radius: {_derived_radius(r, extra=4, floor=8)}px;
}}
QWidget#psi6DropZone:hover, QWidget#psi6DropZone[dropHover="true"] {{
    border-color: {t.color_primary};
    background: {t.color_hover};
}}
QWidget#psi6DropZone[pressed="true"] {{
    background: {pressed};
    border-color: {t.color_focus};
    border-style: solid;
}}
{focus["dropzone"]}
QWidget#psi6DropZoneIcon {{
    background: {t.color_selected};
    border: none;
    border-radius: {_derived_radius(r, extra=2, floor=8)}px;
}}
QLabel#psi6DropZoneTitle {{
    color: {t.color_text};
    font-size: {t.font_size}px;
    font-weight: {title_w};
}}
QLabel#psi6DropZoneHint {{
    color: {t.color_muted};
    font-size: {t.font_size_sm}px;
}}
QWidget#psi6Segmented {{
    background: {t.color_sunken};
    border: 1px solid {t.color_border};
    border-radius: {r}px;
}}
QWidget#psi6CheckList {{
    background: {t.color_surface};
    border: 1px solid {t.color_border};
    border-radius: {r}px;
}}
QWidget#psi6CheckRow {{
    background: transparent;
}}
QDialog#psi6ContentDialog {{
    background: {t.color_elevated};
}}
QLabel#psi6DialogTitle {{
    font-weight: {title_w};
    font-size: {title_fs}px;
}}
QWidget#psi6ImageWell {{
    background: {t.color_surface};
    border: 1px dashed {t.color_border};
    border-radius: {r}px;
}}
QWidget#psi6ImageWellThumb {{
    background: {t.color_sunken};
    border-radius: {r}px;
}}
QProgressBar {{
    border: 1px solid {t.color_control_border};
    border-radius: {r}px;
    background: {t.color_hover};
    text-align: center;
    min-height: {t.icon_size}px;
    max-height: {t.icon_size}px;
}}
QProgressBar::chunk {{
    background: {t.color_primary};
    border-radius: {_derived_radius(r, extra=-1, floor=1)}px;
}}
QTableWidget, QTableView, QTreeView, QListView {{
    border: 1px solid {t.color_border};
    border-radius: {r}px;
    background: {t.color_surface};
    gridline-color: {t.color_border_subtle};
    selection-background-color: {selected};
    selection-color: {t.color_text};
    alternate-background-color: {t.color_surface};
    outline: 0;
}}
QTableWidget, QTableView {{
    font-size: {t.font_size_sm}px;
}}
QTableView::item, QTreeView::item, QListView::item {{
    min-height: {t.row_height}px;
    padding: 0 {t.space_sm}px;
}}
QTableView::item:hover, QTreeView::item:hover, QListView::item:hover {{
    background: {t.color_hover};
}}
QTableView::item:selected, QTreeView::item:selected, QListView::item:selected {{
    background: {selected};
    color: {t.color_text};
}}
QHeaderView::section {{
    background: {t.color_surface};
    min-height: {t.row_height}px;
    padding: {t.space_sm}px {t.space_md}px;
    border: none;
    border-bottom: 1px solid {t.color_border};
    border-right: 1px solid {t.color_border_subtle};
    font-weight: 600;
    color: {t.color_muted};
}}
QHeaderView::down-arrow {{
    image: url({icons["sort_desc"]});
    subcontrol-origin: padding;
    subcontrol-position: center right;
    width: {max(8, t.icon_size - 4)}px;
    height: {max(8, t.icon_size - 4)}px;
    right: {t.space_sm}px;
}}
QHeaderView::up-arrow {{
    image: url({icons["sort_asc"]});
    subcontrol-origin: padding;
    subcontrol-position: center right;
    width: {max(8, t.icon_size - 4)}px;
    height: {max(8, t.icon_size - 4)}px;
    right: {t.space_sm}px;
}}
QTableView QTableCornerButton::section, QTreeView QTableCornerButton::section {{
    background: {t.color_surface};
    border: none;
    border-bottom: 1px solid {t.color_border};
    border-right: 1px solid {t.color_border_subtle};
}}
QTreeView::branch {{
    background: transparent;
}}
QTreeView::branch:has-children:closed {{
    image: url({icons["branch_closed"]});
}}
QTreeView::branch:has-children:open {{
    image: url({icons["branch_open"]});
}}
QTreeView::branch:has-children:closed:disabled {{
    image: url({icons["branch_closed_disabled"]});
}}
QTreeView::branch:selected {{
    background: {selected};
}}
QStatusBar {{
    background: {t.color_surface};
    border-top: 1px solid {t.color_border};
    color: {t.color_muted};
    min-height: {max(ch - 8, 20)}px;
}}
{choice_frame}
QGroupBox, QWidget#psi6Section {{
    font-weight: 600;
    border: 1px solid {t.color_border};
    border-radius: {r}px;
    margin-top: {t.space_md + t.space_sm}px;
    padding: {t.space_lg}px;
    background: {t.color_surface};
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: {t.space_md}px;
    padding: 0 {t.space_sm}px;
    color: {t.color_muted};
}}
QWidget#psi6EmptyState, QWidget#psi6Banner, QWidget#psi6ActionBar {{
    background: transparent;
}}
QWidget#psi6Banner {{
    border: 1px solid {t.color_border};
    border-radius: {r}px;
    padding: {t.space_sm}px {t.space_md}px;
    background: {t.color_surface};
}}
QWidget#psi6Banner[tone="success"] {{
    border-color: {t.color_success};
}}
QWidget#psi6Banner[tone="warning"] {{
    border-color: {t.color_warning};
}}
QWidget#psi6Banner[tone="error"] {{
    border-color: {t.color_danger};
}}
QWidget#psi6Banner[tone="info"] {{
    border-color: {t.color_info};
}}
QLabel#psi6Badge {{
    padding: 2px 8px;
    border-radius: {r}px;
    font-size: {t.font_size_sm}px;
    font-weight: 600;
    background: {t.color_hover};
    color: {t.color_muted};
    max-height: 22px;
}}
QLabel#psi6Badge[tone="success"] {{
    background: {t.color_hover};
    color: {t.color_success};
}}
QLabel#psi6Badge[tone="warning"] {{
    background: {t.color_warning};
    color: {t.color_on_warning};
}}
QLabel#psi6Badge[tone="error"] {{
    background: {t.color_danger};
    color: {t.color_on_danger};
}}
QLabel#psi6Badge[tone="info"] {{
    background: {t.color_info};
    color: {t.color_on_info};
}}
QWidget#psi6BusyOverlay {{
    background: {t.color_overlay};
}}
QWidget#psi6ToastHost {{
    background: transparent;
}}
QWidget#psi6Toast {{
    background: {t.color_surface};
    border: 1px solid {t.color_border};
    border-radius: {r}px;
}}
QWidget#psi6Toast[tone="success"] {{
    border-color: {t.color_success};
}}
QWidget#psi6Toast[tone="warning"] {{
    border-color: {t.color_warning};
}}
QWidget#psi6Toast[tone="error"] {{
    border-color: {t.color_danger};
}}
QWidget#psi6Toast[tone="info"] {{
    border-color: {t.color_info};
}}
QTabWidget::pane {{
    border: 1px solid {t.color_border};
    border-radius: {r}px;
    background: {t.color_surface};
    top: -1px;
}}
QTabBar::tab {{
    background: {t.color_bg};
    border: 1px solid {t.color_border};
    border-bottom: none;
    padding: {t.space_sm}px {pad_x}px;
    min-height: {ch}px;
    margin-right: 2px;
    color: {t.color_muted};
}}
QTabBar::tab:selected, QTabBar::tab[psi6State="selected"] {{
    background: {selected};
    color: {t.color_text};
    font-weight: {title_w};
}}
QTabBar::tab:hover {{
    color: {t.color_text};
    background: {t.color_hover};
}}
{focus["tabs"]}
QTabBar::tab:disabled {{
    color: {t.color_disabled};
    background: {t.color_bg};
}}
/* 关闭按钮：只要 QSS 写了 background / border / image，Qt 就不再画自带的叉号，
   所以图形自己提供；悬停用危险色提示这是「关掉」而不是普通图标。 */
QTabBar::close-button {{
    image: url("{icons["tab_close"]}");
    subcontrol-position: right;
    margin: 0 0 0 2px;
    padding: 2px;
    border: none;
    border-radius: {br}px;
    background: transparent;
}}
QTabBar::close-button:hover {{
    image: url("{icons["tab_close_on"]}");
    background: {t.color_hover};
}}
QTabBar::close-button:pressed {{
    image: url("{icons["tab_close_on"]}");
    background: {pressed};
}}
/* 文档工作区自己绘制标签。这里只清掉传统页签的边框，避免和自绘叠成两层。 */
QTabWidget#psi6TabViewTabs::pane {{
    border: none;
    border-radius: 0;
    background: {t.color_surface};
    top: 0px;
}}
QTabWidget#psi6TabViewTabs QTabBar::tab {{
    background: transparent;
    border: none;
    border-radius: 0;
    padding: 0;
    margin: 0;
    min-height: 0px;
}}
QTabWidget#psi6TabViewTabs QTabBar::tab:selected,
QTabWidget#psi6TabViewTabs QTabBar::tab:hover {{
    background: transparent;
    font-weight: 400;
}}
QTabWidget#psi6TabViewTabs QTabBar::tab:focus {{
    border: none;
    outline: none;
    padding: 0;
    min-height: 0px;
}}
QMenuBar {{
    background: {t.color_surface};
    border-bottom: 1px solid {t.color_border};
}}
QMenuBar::item:selected {{
    background: {t.color_hover};
}}
QMenu {{
    background: {t.color_surface};
    border: 1px solid {t.color_border};
    padding: 4px;
}}
QMenu::item {{
    padding: {t.space_sm}px {t.space_lg}px {t.space_sm}px {t.space_md + mark + t.space_sm}px;
    border-radius: {small_r}px;
    margin: 1px 2px;
}}
QMenu::item:disabled {{
    color: {t.color_disabled};
}}
QMenu::item:selected {{
    background: {t.color_hover};
}}
QMenu::separator {{
    height: 1px;
    background: {t.color_border};
    margin: 4px 8px;
}}
/* 勾选与单选标记：QSS 一旦接管 QMenu::indicator，Qt 就不再代画，图形要自己给。
   菜单项左侧留出标记位，勾选出现时文字不左右跳动。 */
QMenu::indicator {{
    width: {mark}px;
    height: {mark}px;
    left: {t.space_sm}px;
}}
QMenu::indicator:checked {{
    image: url({icons["menu_check"]});
}}
QMenu::indicator:exclusive:checked {{
    image: url({icons["menu_dot"]});
}}
QMenu::indicator:checked:disabled {{
    image: url({icons["menu_check_disabled"]});
}}
QMenu::indicator:exclusive:checked:disabled {{
    image: url({icons["menu_dot_disabled"]});
}}
QToolTip {{
    background: {t.color_surface};
    color: {t.color_text};
    border: 1px solid {t.color_border};
    padding: 4px 8px;
}}
QSplitter::handle {{
    background: {t.color_border};
}}
QSplitter::handle:horizontal {{
    width: 1px;
}}
QSplitter::handle:vertical {{
    height: 1px;
}}
/* 日历弹窗：QDateEdit 的 calendarPopup 打开后是一个独立顶层控件，
   不接管的话会露出 Fusion 的蓝选中块，和周围不是一套。 */
QCalendarWidget {{
    background: {t.color_surface};
    border: 1px solid {t.color_border};
}}
QCalendarWidget QWidget#qt_calendar_navigationbar {{
    background: {t.color_surface};
    border-bottom: 1px solid {t.color_border};
}}
QCalendarWidget QToolButton {{
    background: transparent;
    border: none;
    border-radius: {small_r}px;
    padding: 2px 6px;
    color: {t.color_text};
    font-weight: {title_w};
}}
QCalendarWidget QToolButton:hover {{
    background: {t.color_hover};
}}
QCalendarWidget QToolButton::menu-indicator {{
    image: none;
}}
QCalendarWidget QSpinBox {{
    background: transparent;
    border: 1px solid {t.color_control_border};
    border-radius: {small_r}px;
    color: {t.color_text};
}}
QCalendarWidget QAbstractItemView {{
    background: {t.color_surface};
    color: {t.color_text};
    selection-background-color: {selected};
    selection-color: {t.color_text};
    border: none;
    outline: none;
}}
QCalendarWidget QAbstractItemView:disabled {{
    color: {t.color_disabled};
}}
QScrollBar:vertical {{
    background: transparent;
    width: {bar}px;
    margin: 0;
    border: none;
}}
QScrollBar::handle:vertical {{
    background: {t.color_border};
    min-height: {bar * 2 + 4}px;
    border-radius: {bar // 2}px;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: {bar}px;
    margin: 0;
    border: none;
}}
QScrollBar::handle:horizontal {{
    background: {t.color_border};
    min-width: {bar * 2 + 4}px;
    border-radius: {bar // 2}px;
}}
QScrollBar::handle:vertical:hover,
QScrollBar::handle:horizontal:hover {{
    background: {t.color_muted};
}}
QScrollBar::add-line, QScrollBar::sub-line {{
    width: 0;
    height: 0;
}}
QScrollBar::add-page, QScrollBar::sub-page {{
    background: none;
}}
QAbstractScrollArea::corner {{
    background: {t.color_bg};
}}
QSlider::groove:horizontal {{
    height: {groove}px;
    background: {t.color_border};
    border-radius: {groove // 2}px;
}}
QSlider::sub-page:horizontal {{
    background: {t.color_primary};
    border-radius: {groove // 2}px;
}}
QSlider::add-page:horizontal {{
    background: {t.color_border};
    border-radius: {groove // 2}px;
}}
QSlider::handle:horizontal {{
    width: {knob}px;
    height: {knob}px;
    margin: -{(knob - groove) // 2}px 0;
    border-radius: {knob // 2}px;
    background: {t.color_primary};
    border: none;
}}
QSlider::handle:horizontal:hover {{
    background: {primary_hover};
}}
QSlider::groove:vertical {{
    width: {groove}px;
    background: {t.color_border};
    border-radius: {groove // 2}px;
}}
QSlider::sub-page:vertical {{
    background: {t.color_border};
    border-radius: {groove // 2}px;
}}
QSlider::add-page:vertical {{
    background: {t.color_primary};
    border-radius: {groove // 2}px;
}}
QSlider::handle:vertical {{
    width: {knob}px;
    height: {knob}px;
    margin: 0 -{(knob - groove) // 2}px;
    border-radius: {knob // 2}px;
    background: {t.color_primary};
    border: none;
}}
QSlider::handle:vertical:hover {{
    background: {primary_hover};
}}
QSlider:disabled::handle:horizontal, QSlider:disabled::handle:vertical {{
    background: {t.color_disabled};
}}
QSlider:disabled::add-page:horizontal, QSlider:disabled::sub-page:vertical {{
    background: {t.color_border_subtle};
}}
QSlider:disabled::sub-page:horizontal, QSlider:disabled::add-page:vertical {{
    background: {t.color_border_subtle};
}}
QToolButton {{
    border: 1px solid transparent;
    border-radius: {r}px;
    padding: 4px 8px;
    background: transparent;
}}
QToolButton:hover {{
    background: {t.color_hover};
    border-color: {t.color_control_border};
}}
QToolButton:pressed {{
    background: {pressed};
    border-color: {t.color_control_border};
}}
QMessageBox {{
    background: {t.color_bg};
}}
QFrame#psi6Rule {{
    color: {t.color_border};
    max-height: 1px;
}}
QWidget#psi6Sidebar {{
    background: {t.color_sidebar};
    border-right: 1px solid {t.color_border};
}}
QLabel#psi6SidebarTitle, QLabel#psi6BrandTitle {{
    font-weight: {title_w};
    font-size: {title_fs}px;
    color: {t.color_text};
    background: transparent;
    padding: 0;
}}
QLabel#psi6Eyebrow {{
    color: {t.color_muted};
    font-size: {t.font_size_sm}px;
    font-weight: {title_w};
    background: transparent;
    letter-spacing: 1px;
}}
/* 没有 Display 档：页面标题到 ``font_size_title`` 为止（01 §字体）。 */
QLabel#psi6Display {{
    font-size: {title_fs}px;
    font-weight: {title_w};
    color: {t.color_text};
    background: transparent;
}}
QLineEdit#psi6TitleInput, QLineEdit#psi6TitleInput:hover, QLineEdit#psi6TitleInput:focus {{
    border: none;
    background: transparent;
    font-size: {title_fs}px;
    font-weight: {title_w};
    padding: 0;
    min-height: {t.control_height_sm}px;
}}
QLabel#psi6NavSection {{
    color: {t.color_muted};
    font-size: {t.font_size_sm}px;
    font-weight: {title_w};
    background: transparent;
    padding: 14px 8px 4px 8px;
}}
QWidget#psi6BrandMark {{
    background: {t.color_selected};
    border-radius: {_derived_radius(r, floor=8)}px;
}}
QWidget#psi6MetricIcon {{
    background: {t.color_selected};
    border-radius: {small_r}px;
}}
QLabel#psi6MiniMark {{
    background: {t.color_selected};
    color: {t.color_primary};
    border-radius: {small_r}px;
    font-weight: {title_w};
}}
QWidget#psi6ContentHeader {{
    background: {t.color_surface};
    border-bottom: 1px solid {t.color_border};
}}
QWidget#psi6Callout {{
    background: {t.color_bg};
    border-radius: {r}px;
}}
QWidget#psi6ListRow {{
    background: transparent;
    border-bottom: 1px solid {t.color_border_subtle};
}}
QWidget#psi6ListRow:hover {{
    background: {t.color_hover};
}}
QWidget#psi6Stepper {{
    background: {t.color_surface};
    border: 1px solid {t.color_border};
    border-radius: {r}px;
}}
QToolButton#psi6IconButton {{
    border: 1px solid transparent;
    border-radius: {r}px;
    background: transparent;
    padding: 0;
    color: {t.color_text};
}}
QToolButton#psi6IconButton:hover {{
    background: {t.color_hover};
    border-color: {t.color_control_border};
}}
QToolButton#psi6IconButton:pressed {{
    background: {pressed};
    border-color: {t.color_control_border};
}}
{focus["icon_button"]}
QToolButton#psi6IconButton:disabled {{
    color: {t.color_disabled};
    background: transparent;
    border: 1px solid transparent;
}}
QLabel#psi6PageHint {{
    color: {t.color_muted};
    font-size: {t.font_size_sm}px;
    font-weight: {body_w};
}}
QWidget#psi6StatCard, QWidget#psi6Panel {{
    background: {t.color_surface};
    border: 1px solid {t.color_border};
    border-radius: {r}px;
}}
QWidget#psi6Card {{
    background: {t.color_surface};
    border: 1px solid {t.color_border_subtle};
    border-radius: {r}px;
}}
QLabel#psi6StatValue {{
    font-size: {title_fs}px;
    font-weight: {title_w};
}}
QWidget#psi6ToolTile {{
    background: {t.color_surface};
    border: 1px solid {t.color_border};
    border-radius: {r}px;
}}
QWidget#psi6ToolTile:hover {{
    border-color: {t.color_primary};
    background: {t.color_hover};
}}

/* 示例画廊：首屏与用例卡片 */
QWidget#psi6GalleryHeader {{
    background: {t.color_surface};
    border-bottom: 1px solid {t.color_border_subtle};
}}
QWidget#psi6GalleryBrand {{
    background: {t.color_primary};
    border-radius: {_derived_radius(r, floor=8)}px;
}}
QLabel#psi6GalleryTitle {{
    font-size: {title_fs}px;
    font-weight: {title_w};
    color: {t.color_text};
}}
QLabel#psi6GallerySub {{
    color: {t.color_muted};
    font-size: {t.font_size}px;
}}
QLabel#psi6GalleryCat {{
    color: {t.color_text};
    font-size: {t.font_size}px;
    font-weight: {title_w};
}}
QWidget#psi6Tile {{
    background: {t.color_surface};
    border: 1px solid {t.color_border};
    border-radius: {r}px;
}}
QWidget#psi6Tile:hover {{
    border-color: {t.color_primary};
    background: {t.color_hover};
}}
QLabel#psi6TileTitle {{
    font-weight: {title_w};
    color: {t.color_text};
    font-size: {t.font_size}px;
}}
QLabel#psi6TileDesc {{
    color: {t.color_muted};
    font-size: {t.font_size_sm}px;
}}
QLabel#psi6TileArrow {{
    color: {t.color_muted};
    font-size: {title_fs}px;
}}
QWidget#psi6Tile:hover QLabel#psi6TileArrow {{
    color: {t.color_primary};
}}
QLabel#psi6TileTag {{
    color: {t.color_muted};
    font-size: {t.font_size_sm}px;
    background: {t.color_sunken};
    border: 1px solid {t.color_border_subtle};
    border-radius: {small_r}px;
    padding: 2px 8px;
}}
QWidget#psi6Bubble[role="assistant"] {{
    background: {t.color_surface};
    border: 1px solid {t.color_border};
    border-radius: {r}px;
}}
QWidget#psi6Bubble[role="user"] {{
    background: {t.color_user_bubble};
    color: {t.color_user_on_bubble};
    border-radius: {r}px;
}}
QWidget#psi6Bubble[role="user"] QLabel {{
    color: {t.color_user_on_bubble};
}}
QWidget#psi6Composer {{
    background: {t.color_surface};
    border: 1px solid {t.color_control_border};
    border-radius: {r}px;
}}
QWidget#psi6Transport {{
    background: {t.color_surface};
    border: 1px solid {t.color_border};
    border-radius: {r}px;
}}
QWidget#psi6ChangeRow {{
    background: {t.color_surface};
    border: 1px solid {t.color_border};
    border-radius: {r}px;
}}
QWidget#psi6ChangeRow[selected="true"] {{
    border-color: {t.color_primary};
    background: {selected};
}}
QWidget#psi6DesktopRoot {{
    background: {t.color_bg};
    border: 1px solid {t.color_border};
}}
QWidget#psi6EdgeGrip {{
    background: transparent;
}}
QWidget#psi6DesktopRoot[rounded="true"] {{
    border-radius: {wr}px;
}}
QWidget#psi6TitleBar {{
    background: {t.color_sidebar};
    border-bottom: 1px solid {t.color_border};
}}
QWidget#psi6TitleBar[rounded="true"] {{
    border-top-left-radius: {wr}px;
    border-top-right-radius: {wr}px;
}}
QStatusBar#psi6WindowStatus {{
    background: {t.color_surface};
    border-top: 1px solid {t.color_border};
    border-bottom-left-radius: 0;
    border-bottom-right-radius: 0;
}}
QStatusBar#psi6WindowStatus[rounded="true"] {{
    border-bottom-left-radius: {wr}px;
    border-bottom-right-radius: {wr}px;
}}
QLabel#psi6TitleText {{
    font-weight: {title_w};
}}
QToolButton#psi6TitleButton {{
    border: 1px solid transparent;
    background: transparent;
    padding: 0;
}}
QToolButton#psi6TitleButton:hover {{
    background: {t.color_hover};
    border-color: {t.color_control_border};
}}
QToolButton#psi6TitleButton:pressed {{
    background: {pressed};
    border-color: {t.color_control_border};
}}
QToolButton#psi6TitleClose {{
    border: 1px solid transparent;
    background: transparent;
    padding: 0;
}}
QToolButton#psi6TitleClose:hover {{
    background: {t.color_danger};
    border-color: {t.color_danger};
}}
QToolButton#psi6TitleClose:pressed {{
    background: {danger_pressed};
    border-color: {danger_pressed};
}}
QDialog#psi6CommandPalette {{
    background: {t.color_surface};
    border: 1px solid {t.color_border};
    border-radius: {r}px;
}}
QLabel#psi6Kbd {{
    font-family: {t.font_mono};
    font-size: {t.font_size_sm}px;
    padding: 1px 6px;
    border: 1px solid {t.color_border};
    border-radius: {small_r}px;
    background: {t.color_sunken};
    color: {t.color_muted};
}}
QScrollArea#psi6DiffView {{
    background: {t.color_surface};
    border: 1px solid {t.color_border};
    border-radius: {r}px;
}}
QWidget#psi6DiffHost {{
    background: {t.color_surface};
}}
QLabel#psi6DiffAdd, QLabel#psi6DiffDel, QLabel#psi6DiffCtx {{
    font-family: {t.font_mono};
    font-size: {t.font_size_sm}px;
    background: transparent;
    padding: 2px 8px;
}}
QLabel#psi6DiffAdd {{
    color: {t.color_success};
}}
QLabel#psi6DiffDel {{
    color: {t.color_danger};
}}
QLabel#psi6DiffCtx {{
    color: {t.color_text};
}}
QLabel#psi6StepMark {{
    border-radius: {disc_r}px;
    background: {t.color_hover};
    color: {t.color_muted};
    font-size: {t.font_size_sm}px;
    font-weight: 600;
}}
QLabel#psi6StepTitle {{
    font-weight: {title_w};
    font-size: {t.font_size}px;
    color: {t.color_text};
    background: transparent;
}}
QWidget#psi6StepNode[state="todo"] QLabel#psi6StepTitle {{
    color: {t.color_muted};
    font-weight: {body_w};
}}
QWidget#psi6StepNode[state="current"] QLabel#psi6StepMark,
QWidget#psi6StepNode[state="done"] QLabel#psi6StepMark {{
    background: {t.color_primary};
    color: {t.color_on_primary};
}}
QWidget#psi6Sparkline {{
    background: transparent;
}}
QAbstractButton#psi6Switch {{
    background: transparent;
    border: none;
}}
QWidget#psi6SettingRow {{
    background: transparent;
    min-height: {setting_h}px;
}}
QLabel#psi6SettingTitle {{
    font-weight: 600;
    color: {t.color_text};
}}
"""
    if focus_ring:
        return _gate_focus_keyboard(sheet)
    return sheet


def apply_theme(
    app: QApplication, tokens: Tokens | None = None, *, focus_ring: bool = True
) -> None:
    """安装字体、Fusion、调色板与样式表，使未封装的原生控件也可直接使用。

    ``focus_ring=False`` 关闭全局与逐控件按钮的焦点环，并卸下键盘焦点过滤器。
    ``True`` 时样式表按键盘焦点门控，过滤器随这次调用幂等安装。这个函数默认仍是打开；
    ``App`` 默认关掉。开关要写在
    ``setPalette`` 之前：PaletteChange 事件过滤器会立刻按它重刷主题化按钮。
    """

    t = (tokens or DEFAULT_TOKENS).resolve_states()
    app.setProperty(_FOCUS_RING_KEY, bool(focus_ring))
    _sync_keyboard_focus_filter(app, enabled=bool(focus_ring))
    # Token 必须在 setPalette / setStyleSheet 之前写入：那些调用会触发
    # IconButton.changeEvent，若仍读到上一套 psi6Color*，深色里就会变成深色图标。
    from psi6.icons.registry import apply_theme_icons
    from psi6.theme.runtime import publish_tokens

    publish_tokens(app, t)
    apply_theme_icons(icon_dir=t.icon_dir, icons=t.icons)
    register_font_files(app, t.font_files)
    app.setFont(build_font(t))
    # 样式表会把 Fusion 包进 QStyleSheetStyle，objectName 不再是 fusion。
    # 重复 setStyle 会让整棵控件树再打磨一遍。
    if not app.property(_FUSION_KEY):
        fusion = QStyleFactory.create("Fusion")
        if fusion is not None:
            app.setStyle(fusion)
            app.setProperty(_FUSION_KEY, True)
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(t.color_bg))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(t.color_text))
    palette.setColor(QPalette.ColorRole.Base, QColor(t.color_sunken))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(t.color_surface))
    palette.setColor(QPalette.ColorRole.Text, QColor(t.color_text))
    palette.setColor(QPalette.ColorRole.Button, QColor(t.color_surface))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(t.color_text))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(t.color_selected))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(t.color_text))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(t.color_muted))
    palette.setColor(QPalette.ColorRole.Link, QColor(t.color_primary))
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor(t.color_disabled)
    )
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor(t.color_disabled)
    )
    palette.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, QColor(t.color_disabled)
    )
    # 主题化按钮是逐控件设置样式表的（见 KNOWN_KINDS 注释），
    # 它们的样式表由 apply_psi6_button_style 依据这份 token 生成，
    # 所以 token 必须在 setPalette 之前写入：setPalette 会立刻派发 PaletteChange，
    # 过滤器读到旧 token 就会把按钮刷成上一套主题的颜色。
    app.setProperty(_RESOLVED_TOKENS_KEY, t)
    install_button_style_sync(app)
    app.setPalette(palette)
    _set_app_stylesheet(app, build_stylesheet(t, focus_ring=focus_ring))
    # 先清空再写入时，Qt 只发 StyleChange，不发 FontChange / PaletteChange：
    # 未显示的控件不会重新打磨字体，用 token 名写的控件样式也不会跟着换色。
    # 这里显式补一遍，合计十几毫秒。
    app.setFont(build_font(t))
    for widget in app.allWidgets():
        widget.ensurePolished()
        app.sendEvent(widget, QEvent(QEvent.Type.FontChange))
    restyle_themed_buttons(app)
    refresh_metrics(app)
    for widget in app.topLevelWidgets():
        sync = getattr(widget, "sync_shape", None)
        if callable(sync):
            sync()


def _set_app_stylesheet(app: QApplication, sheet: str) -> None:
    """换一张全局样式表。

    直接往非空样式表上换新内容时，Qt 会把新旧两套规则一起解析并重打磨整棵控件树，
    组件库上要多花一秒多。先清空再写入只走一次。内容没变就完全跳过，因为 Qt 不做
    这套比对。
    """

    if app.styleSheet() == sheet:
        return
    if app.styleSheet():
        app.setStyleSheet("")
    app.setStyleSheet(sheet)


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
# 以下是内置种类；主题可用 ``register_button_kind`` 追加自己的种类。
# 加载态圆弧的尺寸与它和文字之间的间隙。``ui.buttons._LoadMark`` 用这两个值
# 定尺寸、算位置；这里的 QSS 用同样的和预留左侧内边距，两边一起改才能整组居中。
LOAD_MARK_SIZE = 14
LOAD_MARK_GAP = 6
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
# 主题注册的按钮种类：名字 -> 工厂 ``(已解析 token, focus_ring) -> QSS``。
# 注册后与内置种类一样参与逐控件套用、换肤重刷与 PaletteChange 重刷。
_BUTTON_KIND_FACTORIES: dict[str, Callable[[Tokens, bool], str]] = {}


def register_button_kind(kind: str, factory: Callable[[Tokens, bool], str]) -> None:
    """登记一种主题化按钮，让主题不必改 psi6 源码就能加按钮种类。

    ``factory`` 收到已解析状态的 token 与焦点环开关，返回这种按钮的
    standalone QSS（选择器直接写 ``QPushButton`` 及其伪类/属性变体）。
    注册后 ``apply_psi6_button_style``、``restyle_themed_buttons`` 与
    PaletteChange 过滤器都会把它当作内置种类；``:focus`` 仍按键盘焦点门控。
    同名重复注册会替换旧工厂并清空样式缓存，内置种类名不可覆盖。
    """

    name = str(kind or "").strip()
    if not name:
        raise ValueError("按钮种类名不能为空")
    if name in KNOWN_KINDS:
        raise ValueError(f"{name} 是内置按钮种类，不能重新登记")
    if not callable(factory):
        raise TypeError("factory 必须可调用")
    _BUTTON_KIND_FACTORIES[name] = factory
    _BUTTON_SHEETS.clear()


def unregister_button_kind(kind: str) -> None:
    """撤销一种主题注册的按钮种类。已刷上的控件保留当前样式，下次重刷时跳过。"""

    if _BUTTON_KIND_FACTORIES.pop(str(kind), None) is not None:
        _BUTTON_SHEETS.clear()


def themed_button_kinds() -> set[str]:
    """当前生效的主题化按钮种类：内置 + 主题注册。"""

    return KNOWN_KINDS | set(_BUTTON_KIND_FACTORIES)


def _is_themed_kind(kind: str) -> bool:
    """是否主题化按钮；事件过滤器每帧都走这里，不做集合拼接。"""

    return kind in KNOWN_KINDS or kind in _BUTTON_KIND_FACTORIES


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

    factory = _BUTTON_KIND_FACTORIES.get(kind)
    if factory is not None:
        return factory(t, focus_ring)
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
    # 导航竖条与焦点环互不绑定：环宽 ``focus_ring_width``，条宽 ``nav_accent_width``。
    # 聚焦时左边让给竖条，左右内边距各自扣掉对应宽度，文字位置不动。
    nav_accent = max(1, t.nav_accent_width)
    nav_pad_l = max(0, t.space_sm - nav_accent)
    title_w = t.font_weight_title
    # 加载态：左侧多留一个圆弧槽位。基类 QPushButton 的左右内边距都是
    # ``space_md``，只把左侧加到「右侧 + 槽位」，文字中心正好右移半个槽位；
    # 圆弧贴着文字左侧留有 ``LOAD_MARK_GAP``，整组就以按钮中心对称。
    load_pad = t.space_md + LOAD_MARK_SIZE + LOAD_MARK_GAP
    link_load_pad = t.space_sm + LOAD_MARK_SIZE + LOAD_MARK_GAP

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
            f"    border-left-width: {nav_accent}px;\n"
            f"    padding: 0 {nav_focus_pad}px 0 {nav_pad_l}px;\n"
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
QPushButton:hover {{ background: {primary_hover}; color: {t.color_on_primary_hover}; }}
QPushButton:pressed {{ background: {primary_pressed}; color: {t.color_on_primary_pressed}; }}
QPushButton:disabled {{
    background: {t.color_bg};
    color: {t.color_disabled};
    border: {disabled_edge}px solid {t.color_border_subtle};
}}
{primary_focus}
QPushButton[psi6Loading="true"] {{
    padding-left: {load_pad}px;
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
    color: {t.color_on_danger};
    {frame}
    font-weight: {title_w};
}}
QPushButton:hover {{ background: {danger_hover}; color: {t.color_on_danger_hover}; }}
QPushButton:pressed {{ background: {danger_pressed}; color: {t.color_on_danger_pressed}; }}
QPushButton:disabled {{
    background: {t.color_bg};
    color: {t.color_disabled};
    border: {disabled_edge}px solid {t.color_border_subtle};
}}
{danger_focus}
QPushButton[psi6Loading="true"] {{
    padding-left: {load_pad}px;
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
    padding-left: {load_pad}px;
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
    padding-left: {link_load_pad}px;
}}"""
    if kind == "psi6Segment":
        return f"""\
QPushButton {{
    border: none;
    background: transparent;
    color: {t.color_muted};
    min-height: {ch}px;
    border-radius: {_derived_radius(r, extra=-1, floor=1)}px;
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
QPushButton:checked {{ background: {t.color_info}; color: {t.color_on_info}; border: none; }}
QPushButton:disabled {{ color: {t.color_disabled}; background: {t.color_bg}; border-color: {t.color_border_subtle}; }}"""
    if kind == "psi6NavItem":
        # 选中项：``color_selected`` 填充 + 左侧主色竖条 + 主色图标（02 §2、D11）。
        # 竖条宽度取 ``nav_accent_width``，不再跟着焦点环走；留空时两者同宽。
        # 竖条占的是 ``border-left``，因此左侧内边距扣掉同样的宽度：选中前后文字
        # 的水平位置不变，聚焦时（整圈环替换边框）也停在同一个位置。
        return f"""\
QPushButton {{
    text-align: left;
    padding: 0 {t.space_sm}px 0 {nav_pad_l}px;
    min-height: {ch}px;
    border: none;
    border-left: {nav_accent}px solid transparent;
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
   选中只留填充，文字位置不变。颜色始终是 color_primary，宽度取 nav_accent_width。 */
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
    border-radius: {_derived_radius(r, extra=-2, floor=2)}px;
    padding: 1px {t.space_sm - 2}px;
    font-size: {t.font_size_sm}px;
}}
QLabel#psi6MiniMark {{
    background: {t.color_selected};
    color: {t.color_primary};
    border-radius: {_derived_radius(r, extra=-2, floor=2)}px;
    font-weight: {title_w};
}}"""
    return ""


def apply_psi6_button_style(widget, kind: str | None = None) -> None:
    """Style ``widget`` as a themed psi6 button using the active resolved tokens."""

    kind = kind or widget.objectName()
    if not _is_themed_kind(kind):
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
        if isinstance(widget, QPushButton) and _is_themed_kind(widget.objectName()):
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
                and _is_themed_kind(obj.objectName())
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


def keyboard_focus_ring(widget: QWidget) -> bool:
    """自绘控件是否该画焦点环。

    应用打开了焦点环，控件正拥有焦点，并且这次焦点来自键盘
    （``psi6KbdFocus`` 为 ``"1"``）。鼠标点上的焦点不画。
    """

    app = QApplication.instance()
    if app is None or app.property(_FOCUS_RING_KEY) is not True:
        return False
    return bool(widget.hasFocus() and widget.property(_KBD_FOCUS_PROP) == _KBD_FOCUS_ON)


class _KeyboardFocusFilter(QObject):
    """按 ``QFocusEvent.reason()`` 给控件打 ``psi6KbdFocus``。

    键盘来源（Tab、Backtab、Shortcut、Other）写 ``"1"``，鼠标、窗口激活和弹层写
    ``"0"``。失焦清零。样式表只在 ``"1"`` 上画环，所以鼠标点选不再出环。
    过滤器挂在 ``QApplication`` 上，能看见所有控件的焦点事件。
    """

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        try:
            if not isinstance(watched, QWidget):
                return False
            kind = event.type()
            if kind == QEvent.Type.FocusIn and isinstance(event, QFocusEvent):
                _mark_keyboard_focus(watched, event.reason() in _KEYBOARD_FOCUS_REASONS)
            elif kind == QEvent.Type.FocusOut:
                _mark_keyboard_focus(watched, False)
        except RuntimeError:
            # 控件已销毁时不要打断 Qt 的事件派发。
            return False
        return False


def _mark_keyboard_focus(widget: QWidget, keyboard: bool) -> None:
    """写入标记并重新打磨，让 QSS 立刻改用新的属性选择器。"""

    value = _KBD_FOCUS_ON if keyboard else _KBD_FOCUS_OFF
    if widget.property(_KBD_FOCUS_PROP) == value:
        return
    widget.setProperty(_KBD_FOCUS_PROP, value)
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


_kbd_filter: _KeyboardFocusFilter | None = None


def _sync_keyboard_focus_filter(app: QApplication, *, enabled: bool) -> None:
    """``focus_ring`` 打开时安装过滤器，关掉时卸下。重复调用不叠两层。"""

    global _kbd_filter
    if enabled:
        if _kbd_filter is None:
            _kbd_filter = _KeyboardFocusFilter(app)
        app.removeEventFilter(_kbd_filter)
        app.installEventFilter(_kbd_filter)
        return
    if _kbd_filter is not None:
        app.removeEventFilter(_kbd_filter)
