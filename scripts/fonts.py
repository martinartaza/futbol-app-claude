"""The bundled fonts cover the Western languages (ADR 0011 section 10, requirement 0030).

`sync_contracts.py --check` reads the character map (`cmap`) of the TrueType fonts of
Android and iOS and reports any character of Latin-1 Supplement or Latin Extended-A
they lack; the web bundles Inter in its two subsets, `latin` and `latin-ext`, which
together cover both ranges.
"""

from __future__ import annotations

import struct
from pathlib import Path

UNUSED = {0xAD, 0x149}
"""The soft hyphen, never drawn, and `ŉ`, deprecated by Unicode and absent from Inter."""

WESTERN = [code for code in [*range(0xA0, 0x100), *range(0x100, 0x180)] if code not in UNUSED]
"""Latin-1 Supplement and Latin Extended-A: ç, ã, õ, ß, é, ñ, ő..."""

MOBILE_FONTS = (
    "android/app/src/main/res/font/inter.ttf",
    "ios/Packages/UI/Resources/Inter.ttf",
)
WEB_FONTS = (
    "web/public/fonts/inter-latin-wght-normal.woff2",
    "web/public/fonts/inter-latin-ext-wght-normal.woff2",
)


def _tables(font: bytes) -> dict[bytes, tuple[int, int]]:
    """The table directory of an sfnt font.

    Args:
        font: the font file's bytes.

    Returns:
        Table tag to its offset and length.
    """
    count = struct.unpack_from(">H", font, 4)[0]
    tables: dict[bytes, tuple[int, int]] = {}
    for index in range(count):
        tag, _, offset, length = struct.unpack_from(">4sIII", font, 12 + 16 * index)
        tables[tag] = (offset, length)
    return tables


def _format_4(font: bytes, start: int) -> set[int]:
    """The characters of a format 4 subtable (Basic Multilingual Plane segments).

    Args:
        font: the font file's bytes.
        start: the subtable's offset.

    Returns:
        Every character that maps to a glyph.
    """
    segments = struct.unpack_from(">H", font, start + 6)[0] // 2
    ends = struct.unpack_from(f">{segments}H", font, start + 14)
    starts = struct.unpack_from(f">{segments}H", font, start + 16 + 2 * segments)
    deltas = struct.unpack_from(f">{segments}h", font, start + 16 + 4 * segments)
    ranges_at = start + 16 + 6 * segments
    offsets = struct.unpack_from(f">{segments}H", font, ranges_at)
    found: set[int] = set()
    for index in range(segments):
        for code in range(starts[index], ends[index] + 1):
            if code == 0xFFFF:
                continue
            if offsets[index] == 0:
                glyph = (code + deltas[index]) & 0xFFFF
            else:
                at = ranges_at + 2 * index + offsets[index] + 2 * (code - starts[index])
                glyph = struct.unpack_from(">H", font, at)[0]
            if glyph:
                found.add(code)
    return found


def _format_12(font: bytes, start: int) -> set[int]:
    """The characters of a format 12 subtable (groups of consecutive characters).

    Args:
        font: the font file's bytes.
        start: the subtable's offset.

    Returns:
        Every character of its groups.
    """
    groups = struct.unpack_from(">I", font, start + 12)[0]
    found: set[int] = set()
    for index in range(groups):
        first, last, _ = struct.unpack_from(">III", font, start + 16 + 12 * index)
        found.update(range(first, last + 1))
    return found


def characters(font: bytes) -> set[int]:
    """The characters a TrueType or OpenType font maps to glyphs, from its Unicode `cmap`.

    Args:
        font: the font file's bytes.

    Returns:
        Their code points.
    """
    offset, _ = _tables(font)[b"cmap"]
    count = struct.unpack_from(">H", font, offset + 2)[0]
    found: set[int] = set()
    for index in range(count):
        platform, encoding, at = struct.unpack_from(">HHI", font, offset + 4 + 8 * index)
        if (platform, encoding) not in {(0, 3), (0, 4), (3, 1), (3, 10)}:
            continue
        start = offset + at
        kind = struct.unpack_from(">H", font, start)[0]
        if kind == 4:
            found |= _format_4(font, start)
        elif kind == 12:
            found |= _format_12(font, start)
    return found


def missing_characters(font: bytes) -> list[int]:
    """What a font lacks of Latin-1 Supplement and Latin Extended-A.

    Args:
        font: the font file's bytes.

    Returns:
        The missing code points, in order; empty when it covers both ranges.
    """
    have = characters(font)
    return [code for code in WESTERN if code not in have]


def font_problems(root: Path) -> list[str]:
    """The problems of the fonts bundled in the clients present under `root`.

    A font file that is not there is the build's concern; this check reads the ones that
    are.

    Args:
        root: the workspace.

    Returns:
        One sentence per font that lacks characters, and per web subset missing next to
        the other.
    """
    problems: list[str] = []
    for relative in MOBILE_FONTS:
        path = root / relative
        if not path.is_file():
            continue
        lacking = missing_characters(path.read_bytes())
        if lacking:
            shown = "".join(chr(code) for code in lacking[:20])
            problems.append(f"{relative} lacks {len(lacking)} Western characters: {shown}")
    present = [relative for relative in WEB_FONTS if (root / relative).is_file()]
    if present:
        problems += [f"{relative} is missing" for relative in WEB_FONTS if relative not in present]
    return problems
