"""QSS 用的图标：写成逻辑尺寸的 SVG，由样式表引擎按当前分辨率绘制。

位图在 QSS ``image`` 里的高 DPI 行为不可控：按 ``devicePixelRatio`` 出图会被
放大裁切、涂出控件边界；按逻辑像素出图会被引擎继续放大并留下毛边。SVG 在
绘制时才栅格化，任何缩放比例下几何都正确。路径用搜索前缀，Windows 上
``file:///`` 不会画出来。
"""

from __future__ import annotations

import hashlib
import re
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import QDir

from psi6.icons.registry import svg_for
from psi6.theme.tokens import Tokens

SEARCH_PREFIX = "psi6icon"
_CACHE_MAX_AGE = 30 * 24 * 60 * 60
_pruned = False
_IMAGES: dict[tuple[int, int], dict[str, str]] = {}
# 本进程写过的文件：路径 -> (内容, 大小, mtime)。同一主题重复建表不再 read_text；
# 记录大小与 mtime，外部（另一个进程、清理任务）改过或删过文件时能发现并重写。
_WRITTEN: dict[Path, tuple[str, int, int]] = {}
# 只改根 ``<svg>`` 的 width/height，不碰 ``stroke-width`` 这类以 -width 结尾的属性。
_ROOT_SVG = re.compile(r"<svg\b(?P<attrs>[^>]*)>", re.IGNORECASE)
_SIZE_ATTR = re.compile(r"(?<![\w-])(?:width|height)\s*=\s*(?:\"[^\"]*\"|'[^']*')", re.IGNORECASE)


def _resize_root_svg(markup: str, extent: int) -> str:
    """把根标签的宽高换成逻辑像素。固定色、任意 viewBox、无尺寸属性都适用。"""

    def replace(match: re.Match[str]) -> str:
        attrs = " ".join(_SIZE_ATTR.sub("", match.group("attrs")).split())
        prefix = f" {attrs}" if attrs else ""
        return f'<svg{prefix} width="{extent}" height="{extent}">'

    return _ROOT_SVG.sub(replace, markup, count=1)


def cache_dir() -> Path:
    """主题箭头缓存目录。文件名含颜色，换肤写成另一份。"""

    folder = Path(tempfile.gettempdir()) / "psi6-qss-icons"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def cleanup_cache(*, max_age: float = _CACHE_MAX_AGE) -> int:
    """删掉长期不用的缓存 SVG，避免不断换肤把临时目录堆满。

    只清超过 ``max_age`` 秒的文件，并吞掉 Windows 上被占用的文件。
    """

    folder = Path(tempfile.gettempdir()) / "psi6-qss-icons"
    if not folder.is_dir():
        return 0
    cutoff = time.time() - max_age
    removed = 0
    for path in folder.glob("*.svg"):
        try:
            if path.stat().st_mtime >= cutoff:
                continue
            path.unlink()
            removed += 1
        except OSError:
            continue
    return removed


def _color_slug(color: str) -> str:
    text = color.strip().lower()
    if text.startswith("#") and len(text) > 1:
        return text[1:]
    return "c" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]


def _ensure_svg(path: Path, markup: str) -> None:
    """按内容写 SVG：本进程写过且文件未被动过就跳过，否则读一次比对再写。"""

    stamp = _WRITTEN.get(path)
    if stamp is not None and stamp[0] == markup:
        try:
            stat = path.stat()
        except OSError:
            stat = None
        if stat is not None and (stat.st_size, stat.st_mtime_ns) == (stamp[1], stamp[2]):
            return
    try:
        same = path.read_text(encoding="utf-8") == markup
    except OSError:
        same = False
    if not same:
        path.write_text(markup, encoding="utf-8")
    try:
        stat = path.stat()
    except OSError:
        _WRITTEN.pop(path, None)
        return
    _WRITTEN[path] = (markup, stat.st_size, stat.st_mtime_ns)


def qss_icon_ref(name: str, *, color: str, size: int) -> str:
    """着色后写成逻辑尺寸的 SVG，返回 ``psi6icon:file.svg`` 这种 QSS 前缀路径。"""

    global _pruned
    if not _pruned:
        _pruned = True
        cleanup_cache()
    extent = max(8, int(size))
    stem = f"{name}_{_color_slug(color)}_{extent}"
    folder = cache_dir()
    QDir.setSearchPaths(SEARCH_PREFIX, [str(folder.resolve())])
    path = folder / f"{stem}.svg"
    markup = svg_for(name).replace("currentColor", color)
    markup = _resize_root_svg(markup, extent)
    _ensure_svg(path, markup)
    return f"{SEARCH_PREFIX}:{path.name}"


def qss_svg_ref(stem: str, markup: str) -> str:
    """把完整 SVG 交给样式表。用于样式表圆边会发虚、必须整张绘制的指示器。"""

    global _pruned
    if not _pruned:
        _pruned = True
        cleanup_cache()
    folder = cache_dir()
    QDir.setSearchPaths(SEARCH_PREFIX, [str(folder.resolve())])
    path = folder / f"{stem}.svg"
    _ensure_svg(path, markup)
    return f"{SEARCH_PREFIX}:{path.name}"


def _radio_markup(box: int, *, fill: str, stroke: str, dot: str | None) -> str:
    """整枚单选。描边内收，避免贴着图像边缘被裁成毛边。"""

    stroke_w = 1.5
    center = box / 2
    radius = center - stroke_w / 2 - 0.5
    rings = (
        f'<circle cx="{center:.2f}" cy="{center:.2f}" r="{radius:.2f}" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="{stroke_w}"/>'
    )
    if dot is not None:
        rings += (
            f'<circle cx="{center:.2f}" cy="{center:.2f}" r="{radius * 0.46:.2f}" fill="{dot}"/>'
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{box}" height="{box}" '
        f'viewBox="0 0 {box} {box}">{rings}</svg>'
    )


def _radio_ref(kind: str, box: int, *, fill: str, stroke: str, dot: str | None) -> str:
    parts = [_color_slug(fill), _color_slug(stroke), _color_slug(dot or "none"), str(box)]
    stem = f"radio_{kind}_{'_'.join(parts)}"
    return qss_svg_ref(stem, _radio_markup(box, fill=fill, stroke=stroke, dot=dot))


def chrome_images(tokens: Tokens) -> dict[str, str]:
    """下拉与步进箭头的 QSS 图。同一套 token 只算一次，避免换肤时反复读盘比对。"""

    key = (hash(tokens.resolve_states()), tokens.icon_size)
    cached = _IMAGES.get(key)
    if cached is not None:
        return dict(cached)
    images = _build_chrome_images(tokens)
    if len(_IMAGES) > 16:
        _IMAGES.clear()
    _IMAGES[key] = dict(images)
    return images


def _build_chrome_images(tokens: Tokens) -> dict[str, str]:

    size = max(12, min(tokens.icon_size, 16))
    radio_box = max(14, tokens.icon_size)
    surface = tokens.color_surface
    primary = tokens.color_primary
    # 页签关闭按钮：QSS 一旦写 background / border / image 就会接管掉 Qt 原生
    # 的叉号，所以必须自己给一份图形。
    close = max(8, min(tokens.icon_size, 12))
    # 表头排序指示器比图标更小一档，否则会把表头文字挤开。
    small = max(8, min(tokens.icon_size - 4, 12))
    return {
        "down": qss_icon_ref("chevron-down", color=tokens.color_muted, size=size),
        "up": qss_icon_ref("chevron-up", color=tokens.color_muted, size=size),
        "down_on": qss_icon_ref("chevron-up", color=tokens.color_text, size=size),
        "down_disabled": qss_icon_ref("chevron-down", color=tokens.color_disabled, size=size),
        "up_disabled": qss_icon_ref("chevron-up", color=tokens.color_disabled, size=size),
        "check_on": qss_icon_ref("check", color=tokens.color_on_control, size=size),
        "minus_on": qss_icon_ref("minus", color=tokens.color_on_control, size=size),
        "dot_on": qss_icon_ref("dot", color=tokens.color_primary, size=size),
        "check_muted": qss_icon_ref("check", color=tokens.color_muted, size=size),
        "dot_muted": qss_icon_ref("dot", color=tokens.color_muted, size=size),
        # 单选整枚绘制。样式表的 border-radius 圆在 1px 边上会发虚。
        "radio_off": _radio_ref(
            "off", radio_box, fill=surface, stroke=tokens.color_control_border, dot=None
        ),
        "radio_hover": _radio_ref("hover", radio_box, fill=surface, stroke=primary, dot=None),
        "radio_on": _radio_ref("on", radio_box, fill=surface, stroke=primary, dot=primary),
        "radio_off_disabled": _radio_ref(
            "off_disabled",
            radio_box,
            fill=tokens.color_bg,
            stroke=tokens.color_border_subtle,
            dot=None,
        ),
        "radio_on_disabled": _radio_ref(
            "on_disabled",
            radio_box,
            fill=surface,
            stroke=tokens.color_muted,
            dot=tokens.color_muted,
        ),
        "tab_close": qss_icon_ref("x", color=tokens.color_muted, size=close),
        "tab_close_on": qss_icon_ref("x", color=tokens.color_text, size=close),
        # 树的分支箭头：收起为右向、展开为下向。同一份图形在两种状态下着色，
        # 悬停和选中不改色，改的是行填充。
        "branch_closed": qss_icon_ref("chevron-right", color=tokens.color_muted, size=size),
        "branch_open": qss_icon_ref("chevron-down", color=tokens.color_muted, size=size),
        "branch_closed_disabled": qss_icon_ref(
            "chevron-right", color=tokens.color_disabled, size=size
        ),
        # 菜单的勾选与单选标记。QSS 一旦接管 QMenu::indicator，Qt 不再代画。
        "menu_check": qss_icon_ref("check", color=tokens.color_text, size=size),
        "menu_dot": qss_icon_ref("dot", color=tokens.color_text, size=size),
        "menu_check_disabled": qss_icon_ref("check", color=tokens.color_disabled, size=size),
        "menu_dot_disabled": qss_icon_ref("dot", color=tokens.color_disabled, size=size),
        # 表头排序指示器。Qt 原生三角在浅色主题下是灰块，与箭头语言不一致。
        "sort_asc": qss_icon_ref("chevron-up", color=tokens.color_muted, size=small),
        "sort_desc": qss_icon_ref("chevron-down", color=tokens.color_muted, size=small),
    }
