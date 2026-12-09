"""主题自带字体文件：相对解析、缺失校验与登记。"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

import psi6.theme.apply as apply_module
import psi6.theme.fonts as fonts_module
from psi6.theme.apply import register_font_files
from psi6.theme.theme import Theme
from psi6.theme.tokens import Tokens


def _load_theme_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def test_theme_resolves_absolute_font_files(tmp_path: Path) -> None:
    font = tmp_path / "brand.ttf"
    font.write_bytes(b"")

    class Brand(Theme):
        font_files = (str(font),)

    assert Brand().tokens().font_files == (str(font),)


def test_theme_resolves_relative_font_files_next_to_module(tmp_path: Path) -> None:
    folder = tmp_path / "fonts"
    folder.mkdir()
    (folder / "brand.ttf").write_bytes(b"")
    module_path = tmp_path / "brand_theme.py"
    module_path.write_text(
        "from psi6.theme.theme import Theme\n\n"
        "class Brand(Theme):\n"
        '    font_files = ("fonts/brand.ttf",)\n',
        encoding="utf-8",
    )
    module = _load_theme_module(module_path, "psi6_test_brand_theme")
    expected = str((folder / "brand.ttf").resolve())
    assert module.Brand().tokens().font_files == (expected,)


def test_theme_rejects_missing_font_file(tmp_path: Path) -> None:
    class Brand(Theme):
        font_files = (str(tmp_path / "missing.ttf"),)

    with pytest.raises(FileNotFoundError, match="字体文件不存在"):
        Brand().tokens()


def test_overlay_accepts_single_path() -> None:
    tokens = Tokens.light().overlay({"font_files": "fonts/brand.ttf"})
    assert tokens.font_files == (str(Path("fonts/brand.ttf")),)


def test_register_font_files_skips_registered_files(
    qapp: QApplication, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    font = tmp_path / "brand.ttf"
    font.write_bytes(b"")
    calls: list[str] = []

    class FakeDatabase:
        @staticmethod
        def addApplicationFont(path: str) -> int:
            calls.append(path)
            return 0

        @staticmethod
        def applicationFontFamilies(_font_id: int) -> list[str]:
            return ["Brand"]

    monkeypatch.setattr(fonts_module, "QFontDatabase", FakeDatabase)
    files = (str(font),)
    assert register_font_files(qapp, files) == ["Brand"]
    assert calls == [str(font)]
    assert register_font_files(qapp, files) == []
    assert calls == [str(font)]


def test_apply_theme_registers_theme_fonts(
    qapp: QApplication, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    font = tmp_path / "brand.ttf"
    font.write_bytes(b"")
    calls: list[str] = []

    class FakeDatabase:
        @staticmethod
        def addApplicationFont(path: str) -> int:
            calls.append(path)
            return 0

        @staticmethod
        def applicationFontFamilies(_font_id: int) -> list[str]:
            return ["Brand"]

    monkeypatch.setattr(fonts_module, "QFontDatabase", FakeDatabase)
    qapp.setProperty("psi6LoadedFontFiles", "")
    tokens = Tokens.light().overlay({"font_files": (str(font),)})
    apply_module.apply_theme(qapp, tokens, focus_ring=False)
    assert calls == [str(font)]
