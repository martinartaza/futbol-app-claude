"""Tests of requirement 0030 in the workspace: the key `language.system` and the check
that the bundled fonts cover the Western languages (ADR 0011 section 10).

- AC-1: `language.system` is a plain key edited on `LanguagePicker`; `scripts/fonts.py`
  reads the character map of a TrueType or OpenType font and reports what it lacks of
  Latin-1 Supplement and Latin Extended-A; the real Android and iOS fonts pass, the web
  bundles both Inter subsets, and `sync_contracts.py --check` runs the check.
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path
from typing import Any

from test_component_catalogue import REPO

sys.path.insert(0, str(REPO / "scripts"))

import fonts  # noqa: E402

LATIN_1 = range(0xA0, 0x100)
LATIN_EXTENDED_A = range(0x100, 0x180)


def flat(node: dict[str, Any]) -> str:
    """The text of a document: its text nodes, in order."""
    own = str(node.get("text", ""))
    return own + "".join(flat(child) for child in node.get("content", []))


def font_with(characters: list[int]) -> bytes:
    """A minimal sfnt font whose only table is a format 12 `cmap` of these characters."""
    groups = b"".join(
        struct.pack(">III", code, code, index) for index, code in enumerate(characters)
    )
    subtable = struct.pack(">HHIII", 12, 0, 16 + len(groups), 0, len(characters)) + groups
    cmap = struct.pack(">HH", 0, 1) + struct.pack(">HHI", 3, 10, 12) + subtable
    header = struct.pack(">IHHHH", 0x00010000, 1, 16, 0, 0)
    record = struct.pack(">4sIII", b"cmap", 0, 12 + 16, len(cmap))
    return header + record + cmap


def test_ac1_the_contract_holds_the_system_language_key() -> None:
    """AC-1: `language.system` is plain, edited on `LanguagePicker`."""
    keys = json.loads((REPO / "texts" / "base.json").read_text(encoding="utf-8"))["keys"]

    declaration = keys["language.system"]
    assert declaration["type"] == "plain"
    assert declaration["variables"] == {}
    assert declaration["where"] == "catalogue:LanguagePicker"
    assert flat(declaration["values"]["es-AR"]) == "Idioma del sistema"
    assert flat(declaration["values"]["en"]) == "System language"


def test_ac1_a_font_with_both_ranges_has_nothing_missing() -> None:
    """AC-1: every character of both ranges in the map: nothing missing."""
    font = font_with([0x41, *LATIN_1, *LATIN_EXTENDED_A])

    assert fonts.missing_characters(font) == []


def test_ac1_a_font_without_some_letters_reports_them() -> None:
    """AC-1: a map without ç, ã, ß and ő reports exactly those."""
    lacking = {ord("ç"), ord("ã"), ord("ß"), ord("ő")}
    font = font_with([code for code in [*LATIN_1, *LATIN_EXTENDED_A] if code not in lacking])

    assert sorted(fonts.missing_characters(font)) == sorted(lacking)


def test_ac1_the_real_fonts_cover_the_western_languages() -> None:
    """AC-1: the bundled fonts of the workspace pass the check."""
    assert fonts.font_problems(REPO) == []


def test_ac1_a_missing_web_subset_is_a_problem(tmp_path: Path) -> None:
    """AC-1: the web needs both Inter subsets, latin and latin-ext."""
    for relative in fonts.MOBILE_FONTS:
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(font_with([*LATIN_1, *LATIN_EXTENDED_A]))
    web = tmp_path / fonts.WEB_FONTS[0]
    web.parent.mkdir(parents=True, exist_ok=True)
    web.write_bytes(b"woff2")

    problems = fonts.font_problems(tmp_path)

    assert len(problems) == 1
    assert fonts.WEB_FONTS[1] in problems[0]


def test_ac1_sync_contracts_runs_the_font_check() -> None:
    """AC-1: `sync_contracts.py` calls the font check."""
    source = (REPO / "scripts" / "sync_contracts.py").read_text(encoding="utf-8")

    assert "font_problems" in source
