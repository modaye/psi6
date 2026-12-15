"""把 token 编译成 QApplication 样式。"""

from __future__ import annotations

from PySide6.QtCore import QEvent
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QStyleFactory

from psi6.theme.buttons import (
    _RESOLVED_TOKENS_KEY,
    KNOWN_KINDS,
    LOAD_MARK_GAP,
    LOAD_MARK_SIZE,
    _sync_button_style_sync,
    apply_psi6_button_style,
    button_kind_revision,
    install_button_style_sync,
    mark_themed_rules_covered,
    psi6_button_stylesheet,
    refresh_metrics,
    register_button_kind,
    restyle_themed_buttons,
    themed_button_kinds,
    themed_button_rules,
    unregister_button_kind,
)
from psi6.theme.calendar import apply_calendar_theme
from psi6.theme.chrome import chrome_images
from psi6.theme.focus import (
    _FOCUS_RING_KEY,
    _focus_rules,
    _gate_focus_keyboard,
    _sync_keyboard_focus_filter,
    keyboard_focus_ring,
)
from psi6.theme.fonts import build_font, font_families, register_font_files
from psi6.theme.tokens import DEFAULT_TOKENS, Tokens, derived_radius

_FUSION_KEY = "psi6FusionStyle"

# 这些名字原先定义在本模块；保留导出，现有 ``psi6.theme.apply`` 导入路径不变。
__all__ = [
    "KNOWN_KINDS",
    "LOAD_MARK_GAP",
    "LOAD_MARK_SIZE",
    "apply_psi6_button_style",
    "apply_theme",
    "build_font",
    "build_stylesheet",
    "font_families",
    "install_button_style_sync",
    "keyboard_focus_ring",
    "psi6_button_stylesheet",
    "refresh_metrics",
    "register_button_kind",
    "register_font_files",
    "restyle_themed_buttons",
    "themed_button_kinds",
    "themed_button_rules",
    "unregister_button_kind",
]
# 已解析 token + 焦点环 + 按钮种类集合决定全局 QSS；同一组合只拼一次。
# 首次调用要写 SVG 临时文件（约 60ms），换肤时直接命中，只付 setStyleSheet 的钱。
_SHEET_CACHE: dict[tuple[Tokens, bool, int], str] = {}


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


def _indicator_css(tokens: Tokens, *, focus_ring: bool = True) -> str:
    """勾选框与单选框的指示器：一旦控件沾了 QSS，指示器必须全部自己画。"""

    t = tokens
    images = chrome_images(t)
    box = max(14, t.icon_size)
    check_radius = derived_radius(t.radius, extra=-2, floor=2)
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
    ``App`` 默认关掉。同一套 token / 开关 / 按钮种类只拼一次，结果缓存。
    """

    t = tokens.resolve_states()
    key = (t, focus_ring, button_kind_revision())
    cached = _SHEET_CACHE.get(key)
    if cached is not None:
        return cached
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
    # 半径 0 是显式直角，``derived_radius`` 不再把局部下限套上去。
    small_r = derived_radius(r, extra=-2, floor=2)
    # 圆形标记（步骤点）的半径：边长取 ``control_height_sm``，圆角取半边。
    disc_r = max(6, t.control_height_sm // 2)
    # 菜单勾选/单选标记边长，与图标同档但不超过 14，避免撑高菜单行。
    mark = max(10, min(t.icon_size, 14))
    # 滚动条：窄轨道、静置弱边色，悬停/按下逐档加深，避免常驻一条粗杠。
    bar = max(8, t.icon_size - 8)
    groove = max(0, small_r)
    knob = max(10, t.icon_size - 2)
    arrows = _arrow_css(t)
    indicators = _indicator_css(t, focus_ring=focus_ring)
    button_rules = themed_button_rules(t, focus_ring=focus_ring)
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
/* 字体（族 / 字号 / 字重）不写通用 ``QWidget`` 规则：它已经在应用 ``QFont``
   里，QSS 再写一遍只会给每个控件多一层字体解析。颜色同理，走调色板。 */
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
QTextBrowser#psi6Markdown {{
    background: {t.color_surface};
    border: 1px solid {t.color_border_subtle};
    border-radius: {r}px;
    padding: {t.space_sm}px;
    selection-background-color: {selected};
    selection-color: {t.color_text};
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
{button_rules}
QWidget#psi6DropZone {{
    background: {t.color_surface};
    border: 2px dashed {t.color_border};
    border-radius: {derived_radius(r, extra=4, floor=8)}px;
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
    border-radius: {derived_radius(r, extra=2, floor=8)}px;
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
    border-radius: {derived_radius(r, extra=-1, floor=1)}px;
}}
QTableWidget, QTableView, QTreeView, QListView {{
    border: 1px solid {t.color_border_subtle};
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
    font-weight: {title_w};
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
    font-weight: {title_w};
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
    font-weight: {title_w};
    background: {t.color_hover};
    color: {t.color_muted};
    max-height: 22px;
}}
QLabel#psi6Badge[tone="success"] {{
    background: {t.color_success_tint};
    color: {t.color_success_ink};
}}
QLabel#psi6Badge[tone="warning"] {{
    background: {t.color_warning_tint};
    color: {t.color_warning_ink};
}}
QLabel#psi6Badge[tone="error"] {{
    background: {t.color_danger_tint};
    color: {t.color_danger_ink};
}}
QLabel#psi6Badge[tone="info"] {{
    background: {t.color_info_tint};
    color: {t.color_info_ink};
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
/* 页签走底部指示条：整条不打分隔线，悬停只提亮文字，选中用主色下划线 + 标题字重。
   面板的 1px 边框与指示条上下两行，合起来就是页签与内容之间的分隔。 */
QTabWidget::pane {{
    border: 1px solid {t.color_border};
    border-radius: {r}px;
    background: {t.color_surface};
}}
QTabBar {{
    background: transparent;
}}
QTabBar::tab {{
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    padding: {t.space_sm}px {pad_x}px;
    min-height: {ch}px;
    margin-right: {t.space_sm}px;
    color: {t.color_muted};
}}
QTabBar::tab:hover {{
    color: {t.color_text};
    background: transparent;
    border-bottom-color: {t.color_border};
}}
QTabBar::tab:selected, QTabBar::tab[psi6State="selected"] {{
    background: transparent;
    color: {t.color_text};
    border-bottom: 2px solid {t.color_primary};
    font-weight: {title_w};
}}
{focus["tabs"]}
QTabBar::tab:disabled {{
    color: {t.color_disabled};
    background: transparent;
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
/* 日历把星期名和周数也画成表格单元格。全局 QTableView::item 的
   min-height（row_height）和左右内边距会把 20px 行里的文字整行裁掉，
   只剩选中底色；日历内部的单元格必须回到内容尺寸。 */
QCalendarWidget QTableView::item {{
    min-height: 0;
    padding: 0;
}}
QScrollBar:vertical {{
    background: transparent;
    width: {bar}px;
    margin: 0;
    border: none;
}}
QScrollBar::handle:vertical {{
    background: {t.color_border_subtle};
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
    background: {t.color_border_subtle};
    min-width: {bar * 2 + 4}px;
    border-radius: {bar // 2}px;
}}
QScrollBar::handle:vertical:hover,
QScrollBar::handle:horizontal:hover {{
    background: {t.color_border};
}}
QScrollBar::handle:vertical:pressed,
QScrollBar::handle:horizontal:pressed {{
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
    border-radius: {derived_radius(r, floor=8)}px;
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
    border-radius: {derived_radius(r, floor=8)}px;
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
/* 箭头悬停挂在卡片写入的 psi6Hover 属性上：Qt 的后代选择器不识别祖先 :hover */
QLabel#psi6TileArrow[psi6Hover="on"] {{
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
QPlainTextEdit#psi6DiffView {{
    font-family: {t.font_mono};
    font-size: {t.font_size_sm}px;
    background: {t.color_surface};
    border: 1px solid {t.color_border};
    border-radius: {r}px;
    /* 通用输入框规则带左右内边距，会把行号栏和底色从边框里推开。 */
    padding: 0;
}}
QWidget#psi6DiffGutter {{
    background: {t.color_surface};
}}
QLabel#psi6StepMark {{
    border-radius: {disc_r}px;
    background: {t.color_hover};
    color: {t.color_muted};
    font-size: {t.font_size_sm}px;
    font-weight: {title_w};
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
    font-weight: {title_w};
    color: {t.color_text};
}}
"""
    if focus_ring:
        sheet = _gate_focus_keyboard(sheet)
    if len(_SHEET_CACHE) > 8:
        _SHEET_CACHE.clear()
    _SHEET_CACHE[key] = sheet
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
    font = build_font(t)
    font_changed = app.font() != font
    app.setFont(font)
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
    # 主题化按钮的规则就在全局表里（``QPushButton#<kind>``），换肤不需要逐个重刷；
    # 只在全局表没盖到的种类上才装 PaletteChange 兑底监听。
    app.setProperty(_RESOLVED_TOKENS_KEY, t)
    covered = frozenset(themed_button_kinds())
    mark_themed_rules_covered(app, covered)
    _sync_button_style_sync(app, covered)
    app.setPalette(palette)
    sheet = build_stylesheet(t, focus_ring=focus_ring)
    sheet_changed = app.styleSheet() != sheet
    _set_app_stylesheet(app, sheet)
    # 日历的周末字色不走样式表（weekdayTextFormat），换主题时一起换。
    apply_calendar_theme(app, t)
    # 先清空再写入时，Qt 只发 StyleChange，不发 FontChange / PaletteChange：
    # 未显示的控件不会重新打磨字体，用 token 名写的控件样式也不会跟着换色。
    # 全局表不再用通用 ``QWidget`` 规则写字体，所以还要把新字体落到每个控件上：
    # 旧样式表曾给控件落的字体缓存不会自己跟应用字体走。
    # 表与字体都没变（同主题重入）时整段跳过，不给整棵树白白派一遍事件。
    if sheet_changed or font_changed:
        app.setFont(font)
        for widget in app.allWidgets():
            widget.setFont(font)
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
