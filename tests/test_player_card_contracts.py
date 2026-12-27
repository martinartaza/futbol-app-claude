"""Tests of requirement 0052 in the workspace: the text keys of the player card and the
tokens of its frame (AC-11).

The keys live in `texts/base.json`, edited in the catalogue entry `PlayerCard`
(ADR 0011); the frame tokens live in `design-tokens/base.json`, one per level and one
neutral for two teams, each paired with the text drawn on it so the contrast check of
`scripts/sync_contracts.py` covers them in white and dark (ADR 0008).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

from sync_contracts import flatten, validate  # noqa: E402

PLAIN = {
    "player-card.overall": ("Media", "Overall"),
    "player-card.level.bronze": ("Bronce", "Bronze"),
    "player-card.level.silver": ("Plata", "Silver"),
    "player-card.level.gold": ("Oro", "Gold"),
    "position.defender.short": ("DEF", "DEF"),
    "position.midfielder.short": ("MED", "MID"),
    "position.forward.short": ("DEL", "FWD"),
    "position.goalkeeper.short": ("ARQ", "GK"),
    "radar.side.pace.short": ("RIT", "PAC"),
    "radar.side.shooting.short": ("TIR", "SHO"),
    "radar.side.passing.short": ("PAS", "PAS"),
    "radar.side.dribbling.short": ("GAM", "DRI"),
    "radar.side.defending.short": ("DEF", "DEF"),
    "radar.side.physical.short": ("FÍS", "PHY"),
    "radar.side.diving.short": ("EST", "DIV"),
    "radar.side.handling.short": ("MAN", "HAN"),
    "radar.side.kicking.short": ("SAQ", "KIC"),
    "radar.side.reflexes.short": ("REF", "REF"),
    "radar.side.speed.short": ("VEL", "SPE"),
    "radar.side.positioning.short": ("UBI", "POS"),
}
LABEL = "player-card.label"
FRAMES = ["bronze", "silver", "gold", "neutral"]


def _keys() -> dict:
    """The text keys of the contract."""
    return json.loads((REPO / "texts" / "base.json").read_text())["keys"]


def _tree() -> dict:
    """The token tree of the contract."""
    return json.loads((REPO / "design-tokens" / "base.json").read_text())


def _plain(value: object) -> str:
    """The text of a plain value, a string or a document of one paragraph."""
    if isinstance(value, str):
        return value
    assert isinstance(value, dict)
    return (value.get("text") or "") + "".join(_plain(node) for node in value.get("content", []))


def test_ac11_the_plain_keys_of_the_card_exist_in_both_languages():
    """AC-11: every plain key of the card, with its es-AR and en value, edited in PlayerCard."""
    keys = _keys()
    missing = [key for key in PLAIN if key not in keys]
    assert missing == []
    for key, (spanish, english) in PLAIN.items():
        assert keys[key]["type"] == "plain", key
        assert keys[key]["variables"] == {}, key
        assert keys[key]["where"] == "catalogue:PlayerCard", key
        assert _plain(keys[key]["values"]["es-AR"]) == spanish, key
        assert _plain(keys[key]["values"]["en"]) == english, key


def test_ac11_the_accessible_name_of_the_card_has_its_variables():
    """AC-11 and AC-10: the card's accessible name reads name, overall, level and positions."""
    key = _keys()[LABEL]

    assert key["where"] == "catalogue:PlayerCard"
    assert set(key["variables"]) == {"name", "overall", "level", "positions"}
    assert set(key["values"]) >= {"es-AR", "en"}


def test_ac11_each_frame_has_its_token_paired_with_its_text():
    """AC-11: a frame token per level and a neutral one, each paired with its text."""
    tokens = flatten(_tree())

    for frame in FRAMES:
        path = f"player-card.frame.{frame}.color"
        assert path in tokens, path
        assert tokens[path].pair is not None, path


def test_ac11_the_frame_tokens_pass_the_contrast_check():
    """AC-11: the tree resolves in white and dark with no problem about the card."""
    _, problems = validate(_tree())

    assert [problem for problem in problems if "player-card" in problem] == []
