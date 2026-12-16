"""设计 token：组件与 QSS 唯一允许出现色值与度量的地方。"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, fields, replace
from pathlib import Path
from typing import Any

from psi6.theme.colors import is_color, mix_hex

_STATE_FIELDS = {
    "color_pressed",
    "color_selected",
    "color_primary_hover",
    "color_primary_pressed",
    "color_danger_hover",
    "color_danger_pressed",
    # 徽标的同族浅底与深字，也属于推导色。
    "color_success_tint",
    "color_success_ink",
    "color_warning_tint",
    "color_warning_ink",
    "color_info_tint",
    "color_info_ink",
    "color_danger_tint",
    "color_danger_ink",
}
# 留空表示「跟着另一条 token 走」，不是非法颜色。控件描边默认等于 color_border。
# 前景色 color_on_* 留空时回退 color_on_primary，现有主题不用补字段。
_ON_COLOR_FIELDS = {
    "color_on_primary_hover",
    "color_on_primary_pressed",
    "color_on_danger",
    "color_on_danger_hover",
    "color_on_danger_pressed",
    "color_on_success",
    "color_on_warning",
    "color_on_info",
}
_OPTIONAL_COLOR_FIELDS = (
    _STATE_FIELDS
    | _ON_COLOR_FIELDS
    | {
        "color_control_border",
        "color_on_control",
    }
)
_HOVER_SHADE = "#ffffff"
_PRESS_SHADE = "#10151c"

_NESTED_FIELDS: dict[str, dict[str, str]] = {
    "button": {"radius": "button_radius", "height": "control_height"},
    "title_bar": {"height": "title_bar_height"},
    "switch": {"width": "switch_width", "height": "switch_height"},
}
# ``Tokens`` 是 frozen 且可哈希，推导结果按值缓存：建树时上百次 ``resolve_states``
# 不再重复算混色。颜色只由字段值决定，缓存不会过期。
_RESOLVED_CACHE: dict[Tokens, Tokens] = {}

# ``modern`` 预设的字段集合：取值直接取 ``Tokens`` 的字段默认值（见类后的
# ``_MODERN_METRICS``），不再维护第二份度量表。``compact`` 才是独立的一套。
_METRIC_FIELDS: tuple[str, ...] = (
    "space_sm",
    "space_md",
    "space_lg",
    "radius",
    "button_radius",
    "icon_size",
    "control_height",
    "control_height_sm",
    "row_height",
    "focus_ring_width",
    "title_bar_height",
    "switch_width",
    "switch_height",
    "sidebar_width",
    "sidebar_compact_width",
    "font_size",
    "font_size_sm",
    "font_size_title",
)

_COMPACT_METRICS: dict[str, int] = {
    "space_sm": 4,
    "space_md": 8,
    "space_lg": 10,
    "radius": 4,
    "button_radius": 4,
    "icon_size": 14,
    "control_height": 24,
    "control_height_sm": 24,
    "row_height": 28,
    "focus_ring_width": 1,
    "title_bar_height": 32,
    "switch_width": 36,
    "switch_height": 20,
    "sidebar_width": 188,
    "sidebar_compact_width": 52,
    "font_size": 12,
    "font_size_sm": 11,
    "font_size_title": 16,
}


@dataclass(frozen=True)
class Tokens:
    """桌面工具视觉变量。

    默认浅色是石墨铜：画布暖白，面板纯白，主色、焦点和用户气泡是铜。
    成功是绿，警告是琥珀，危险是红，信息是青。深色是同一套角色的暖炭和浅铜。
    默认浅色和深色不含蓝、紫。卡片仍用 ``color_surface``，避免和画布贴成一片。
    用户自定义：子类化 ``psi6.theme.Theme``，或 ``overlay`` 覆盖字段。不要手写整份 QSS，
    也不要再用 JSON / TOML / YAML 描述主题。
    动画只暴露时长：``motion_fast_ms`` / ``motion_ms``（毫秒，``0`` 关闭）。
    ``Theme.style`` 取 ``modern`` 或 ``compact``，只决定尺寸。``base`` 取 ``light``、``dark`` 或 ``auto``，只决定配色。
    字体只有正文（``font_family`` / ``font_size``）和等宽（``font_mono``）两族，标题只用字号和字重区分。
    品牌字体放进 ``font_files``：``Theme`` 把相对路径按主题模块解析成绝对路径，``apply_theme``
    登记进 ``QFontDatabase``，``font_family`` 就能按族名引用，不用预装系统字体。
    文字只有标题、正文、辅助三档。表面是窗口、面板、输入、浮层四层。
    组件级覆盖可用嵌套：``button.radius``、``title_bar.height``、``switch.width``。
    状态色留空时按基础色推导：按下比悬停对比更强，选中是主色的浅底。写值即覆盖。
    前景色 ``color_on_*`` 留空时回退 ``color_on_primary``。按钮悬停/按下、危险、
    成功、警告、信息填充可以各自换字色，不必被同一个值绑住。
    ``color_control_border`` 是输入框、普通按钮、勾选框等交互控件的描边。留空时等于
    ``color_border``，因此浅色、深色和只改了 ``color_border`` 的自定义主题不用再写一份。
    分隔线、卡片、对话框仍用 ``color_border``。需要把控件边和结构边分开时再写值。
    ``color_on_control`` 是勾、减号和开关滑块的墨色，留空时等于 ``color_on_primary``；
    按钮文字要黑、控件指示器要求白的品牌可以只覆盖这一条。
    ``nav_accent_width`` 是导航选中竖条的宽度；留空（0）等于 ``focus_ring_width``，
    两者可以分开调，例如 2px 焦点环配 3px 竖条。
    图标：主题旁 ``icons/search.svg`` 与 ``Icon("search")`` 同名即覆盖。
    """

    color_bg: str = "#f6f4f1"
    color_surface: str = "#ffffff"
    color_elevated: str = "#ffffff"
    color_sunken: str = "#f4f2ef"
    color_hover: str = "#ece9e4"
    color_pressed: str = ""
    color_selected: str = ""
    color_text: str = "#2a2722"
    color_muted: str = "#5b554c"
    color_border: str = "#d8d3cb"
    color_border_subtle: str = "#e7e3dd"
    color_control_border: str = ""
    color_disabled: str = "#a8a199"
    color_primary: str = "#955836"
    color_on_primary: str = "#ffffff"
    color_on_primary_hover: str = ""
    color_on_primary_pressed: str = ""
    color_on_control: str = ""
    color_primary_hover: str = ""
    color_primary_pressed: str = ""
    color_danger: str = "#b23b2e"
    color_on_danger: str = ""
    color_on_danger_hover: str = ""
    color_on_danger_pressed: str = ""
    color_danger_hover: str = ""
    color_danger_pressed: str = ""
    color_danger_tint: str = ""
    color_danger_ink: str = ""
    color_success: str = "#3f7d53"
    color_on_success: str = ""
    color_success_tint: str = ""
    color_success_ink: str = ""
    color_warning: str = "#8d6214"
    color_on_warning: str = ""
    color_warning_tint: str = ""
    color_warning_ink: str = ""
    color_info: str = "#37666e"
    color_on_info: str = ""
    color_info_tint: str = ""
    color_info_ink: str = ""
    color_focus: str = "#7c482c"
    color_overlay: str = "rgba(27, 25, 22, 150)"
    color_sidebar: str = "#efece7"
    color_sidebar_text: str = "#5b554c"
    color_user_bubble: str = "#955836"
    color_user_on_bubble: str = "#ffffff"
    space_sm: int = 8
    space_md: int = 8
    space_lg: int = 16
    radius: int = 6
    button_radius: int = 6
    focus_ring_width: int = 1
    nav_accent_width: int = 0
    window_radius: int = 10
    sidebar_width: int = 212
    sidebar_compact_width: int = 56
    icon_size: int = 16
    control_height: int = 28
    control_height_sm: int = 24
    row_height: int = 32
    title_bar_height: int = 36
    switch_width: int = 42
    switch_height: int = 24
    font_family: str = '"Segoe UI Variable Text", "Segoe UI", "Microsoft YaHei UI", sans-serif'
    font_mono: str = '"Cascadia Mono", "Consolas", monospace'
    font_files: tuple[str, ...] = ()
    font_size: int = 13
    font_size_sm: int = 12
    font_size_title: int = 18
    font_weight_body: int = 400
    font_weight_title: int = 600
    motion_fast_ms: int = 160
    motion_ms: int = 220
    reduced_motion: int = 0
    icon_dir: str = ""
    icons: tuple[tuple[str, str], ...] = ()

    @classmethod
    def light(cls) -> Tokens:
        """浅色工作台。``App`` 默认主题。"""

        return cls()

    @classmethod
    def dark(cls) -> Tokens:
        """深色工作台：暖炭分层，浅铜只做强调。成功仍是绿。"""

        return cls(
            color_bg="#1a1816",
            color_surface="#221f1c",
            color_elevated="#2b2723",
            color_sunken="#12100e",
            color_hover="#342f2a",
            color_text="#f4f0ea",
            color_muted="#b7afa4",
            color_border="#3f3832",
            color_border_subtle="#2e2a26",
            color_disabled="#7a736a",
            color_primary="#e2b08a",
            color_on_primary="#2a1810",
            color_danger="#e08b82",
            color_success="#8fcb9a",
            color_warning="#e4b45e",
            color_info="#8fb8be",
            color_focus="#f3d2bc",
            color_overlay="rgba(18, 16, 14, 210)",
            color_sidebar="#141210",
            color_sidebar_text="#d4cdc3",
            color_user_bubble="#5c3a28",
            color_user_on_bubble="#f6e6d8",
        )

    def overlay(self, data: Mapping[str, Any]) -> Tokens:
        """用字典覆盖部分字段。未知键抛出 ``ValueError``，避免拼写错误被静默丢掉。"""

        allowed = {item.name: item for item in fields(self)}
        flat = _flatten_overlay(data)
        unknown = sorted(key for key in flat if key not in allowed)
        if unknown:
            raise ValueError(f"未知 token：{', '.join(unknown)}")
        kwargs: dict[str, Any] = {}
        for key, value in flat.items():
            if key not in allowed:
                continue
            current = getattr(self, key)
            if key == "icons":
                kwargs[key] = _as_icon_pairs(value)
            elif key.startswith("color_"):
                color = str(value).strip()
                if not color and key in _OPTIONAL_COLOR_FIELDS:
                    kwargs[key] = ""
                    continue
                if not is_color(color):
                    raise ValueError(f"{key} 不是有效颜色：{value!r}")
                kwargs[key] = color
            elif isinstance(current, int):
                try:
                    number = int(value)
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"{key} 必须是整数，收到 {value!r}") from exc
                if number < 0:
                    raise ValueError(f"{key} 不能为负数：{number}")
                kwargs[key] = number
            elif key == "icon_dir":
                folder = str(value).strip()
                if folder and not Path(folder).expanduser().is_dir():
                    raise ValueError(f"icon_dir 不存在：{folder}")
                kwargs[key] = folder
            elif key == "font_files":
                kwargs[key] = _as_font_files(value)
            elif isinstance(current, tuple):
                kwargs[key] = _as_icon_pairs(value)
            else:
                kwargs[key] = str(value)
        if "radius" in kwargs and "button_radius" not in kwargs:
            kwargs["button_radius"] = kwargs["radius"]
        reduced = int(kwargs.get("reduced_motion", self.reduced_motion) or 0)
        if reduced:
            kwargs.setdefault("motion_fast_ms", 0)
            kwargs.setdefault("motion_ms", 0)
            kwargs["reduced_motion"] = 1
        return replace(self, **kwargs) if kwargs else self

    def resolve_states(self) -> Tokens:
        """补齐空的状态色与竖条宽度，并把空的控件描边收成 ``color_border``。显式值保留。"""

        cached = _RESOLVED_CACHE.get(self)
        if cached is not None:
            return cached
        updates: dict[str, Any] = {}
        if not self.color_pressed:
            updates["color_pressed"] = mix_hex(self.color_hover, self.color_text, 0.12)
        if not self.color_selected:
            updates["color_selected"] = mix_hex(self.color_primary, self.color_bg, 0.86)
        if not self.color_primary_hover:
            updates["color_primary_hover"] = mix_hex(self.color_primary, _HOVER_SHADE, 0.24)
        if not self.color_primary_pressed:
            updates["color_primary_pressed"] = mix_hex(self.color_primary, _PRESS_SHADE, 0.32)
        if not self.color_danger_hover:
            updates["color_danger_hover"] = mix_hex(self.color_danger, _HOVER_SHADE, 0.18)
        if not self.color_danger_pressed:
            updates["color_danger_pressed"] = mix_hex(self.color_danger, _PRESS_SHADE, 0.28)
        # 徽标：同族色混 88% 表面色做浅底，混 30% 正文色做字色。
        # 浅色主题的字自动更深、深色主题自动更亮，不必为两套主题各写一份。
        for role, color in (
            ("success", self.color_success),
            ("warning", self.color_warning),
            ("info", self.color_info),
            ("danger", self.color_danger),
        ):
            if not getattr(self, f"color_{role}_tint"):
                updates[f"color_{role}_tint"] = mix_hex(color, self.color_surface, 0.88)
            if not getattr(self, f"color_{role}_ink"):
                updates[f"color_{role}_ink"] = mix_hex(color, self.color_text, 0.30)
        if not self.color_control_border:
            updates["color_control_border"] = self.color_border
        # 前景色按「角色 → 状态」回退：先落到角色色，再落回 color_on_primary。
        on_danger = self.color_on_danger or self.color_on_primary
        updates["color_on_danger"] = on_danger
        updates["color_on_danger_hover"] = self.color_on_danger_hover or on_danger
        updates["color_on_danger_pressed"] = self.color_on_danger_pressed or on_danger
        updates["color_on_primary_hover"] = self.color_on_primary_hover or self.color_on_primary
        updates["color_on_primary_pressed"] = self.color_on_primary_pressed or self.color_on_primary
        updates["color_on_success"] = self.color_on_success or self.color_on_primary
        updates["color_on_warning"] = self.color_on_warning or self.color_on_primary
        updates["color_on_info"] = self.color_on_info or self.color_on_primary
        if not self.color_on_control:
            updates["color_on_control"] = self.color_on_primary
        if not self.nav_accent_width:
            updates["nav_accent_width"] = max(2, self.focus_ring_width)
        resolved = replace(self, **updates) if updates else self
        if len(_RESOLVED_CACHE) > 64:
            _RESOLVED_CACHE.clear()
        _RESOLVED_CACHE[self] = resolved
        return resolved


# ``modern`` 预设 == ``Tokens`` 的字段默认值。改默认值，modern 跟着变。
_MODERN_METRICS: dict[str, int] = {name: getattr(Tokens(), name) for name in _METRIC_FIELDS}


def derived_radius(radius: int, *, extra: int = 0, floor: int = 0) -> int:
    """由控件半径推导局部圆角。``radius=0`` 是显式直角，不被 ``floor`` 抬起。"""

    if radius <= 0:
        return 0
    return max(radius + extra, floor)


def merge_style(base: Tokens, style: str, updates: Mapping[str, Any]) -> Tokens:
    """把 ``modern`` / ``compact`` 度量套到配色上，再让 ``updates`` 覆盖。"""

    name = str(style).strip().lower()
    if name not in {"modern", "compact"}:
        raise ValueError(f"主题 style 只能是 modern 或 compact，收到 {style!r}")
    preset = dict(_COMPACT_METRICS if name == "compact" else _MODERN_METRICS)
    data = dict(updates)
    if "radius" in data and "button_radius" not in data:
        preset.pop("button_radius", None)
    return base.overlay({**preset, **data})


def style_metrics(style: str) -> dict[str, int]:
    """返回 ``modern`` / ``compact`` 的尺寸预设（控件高、间距、字号、圆角等）。

    供响应式密度（窗口变小 / 高 DPI 时自动收紧）按需覆盖用，只含度量字段，不动颜色。
    """

    name = str(style).strip().lower()
    if name == "compact":
        return dict(_COMPACT_METRICS)
    if name == "modern":
        return dict(_MODERN_METRICS)
    raise ValueError(f"style 只能是 modern 或 compact，收到 {style!r}")


DEFAULT_TOKENS = Tokens.light().resolve_states()


def resolve_tokens(theme: str | Tokens | Any | None = None) -> Tokens:
    """``light`` / ``dark`` / ``auto`` / ``Tokens`` / ``Theme`` 类或实例。

    主题文件路径会抛出 ``TypeError``。图标仍由主题类的模块目录解析。
    """

    from psi6.theme.system import system_prefers_dark
    from psi6.theme.theme import Theme

    if isinstance(theme, type) and issubclass(theme, Theme):
        theme = theme()
    if isinstance(theme, Theme):
        return theme.tokens()
    if isinstance(theme, Tokens):
        return theme.resolve_states()
    if isinstance(theme, str) and theme.lower() in {"auto", "system"}:
        return (Tokens.dark() if system_prefers_dark() else Tokens.light()).resolve_states()
    if theme == "dark":
        return Tokens.dark().resolve_states()
    if theme in {None, "light"}:
        return Tokens.light().resolve_states()
    if isinstance(theme, Path) or _looks_like_theme_file(theme):
        raise TypeError(
            "主题用 Python 类定义，例如 App(name, theme=MyTheme)。不再读取 JSON、TOML 或 YAML。"
        )
    raise TypeError(f"无法识别的主题：{theme!r}")


def _looks_like_theme_file(theme: Any) -> bool:
    if not isinstance(theme, str):
        return False
    suffix = Path(theme).suffix.lower()
    return suffix in {".json", ".toml", ".yaml", ".yml"}


def _flatten_overlay(data: Mapping[str, Any]) -> dict[str, Any]:
    """把 ``button.radius`` 这类嵌套键摊到 token 字段名。"""

    flat: dict[str, Any] = {}
    for key, value in data.items():
        if key in {"base"}:
            continue
        nested = _NESTED_FIELDS.get(key)
        if nested is not None and isinstance(value, Mapping):
            extra = sorted(set(value) - set(nested))
            if extra:
                joined = ", ".join(f"{key}.{item}" for item in extra)
                raise ValueError(f"未知 token：{joined}")
            for nested_key, field_name in nested.items():
                if nested_key in value:
                    flat[field_name] = value[nested_key]
            continue
        flat[key] = value
    return flat


def _as_icon_pairs(value: Any) -> tuple[tuple[str, str], ...]:
    if isinstance(value, Mapping):
        return tuple((str(name), str(markup)) for name, markup in value.items())
    if isinstance(value, (list, tuple)):
        pairs: list[tuple[str, str]] = []
        for item in value:
            if isinstance(item, (list, tuple)) and len(item) == 2:
                pairs.append((str(item[0]), str(item[1])))
        return tuple(pairs)
    return ()


def _as_font_files(value: Any) -> tuple[str, ...]:
    """单个路径或路径序列，统一成去空的字符串元组。"""

    if isinstance(value, (str, Path)):
        value = (value,)
    if not isinstance(value, (list, tuple)):
        return ()
    return tuple(str(Path(str(item)).expanduser()) for item in value if str(item).strip())
