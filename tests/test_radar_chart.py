"""Tests of requirement 0050 in the workspace: the text keys of both radars (AC-10).

The keys live in `texts/base.json`; every key of the two radars (their names, sides and
skills) is plain and edited in the catalogue entry `RadarChart` (ADR 0011).
"""

from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SIDES = [
    "pace",
    "shooting",
    "passing",
    "dribbling",
    "defending",
    "physical",
    "diving",
    "handling",
    "kicking",
    "reflexes",
    "speed",
    "positioning",
]
SKILLS = [
    "acceleration",
    "sprint-speed",
    "finishing",
    "shot-power",
    "short-passing",
    "long-passing",
    "dribbling",
    "ball-control",
    "standing-tackle",
    "interceptions",
    "strength",
    "stamina",
    "side-dive",
    "aerial-reach",
    "catching",
    "parrying",
    "kick",
    "throw",
    "reactions",
    "recovery",
    "positioning",
    "coming-out",
]
KEYS = (
    ["radar.outfield", "radar.goalkeeper"]
    + [f"radar.side.{side}" for side in SIDES]
    + [f"radar.skill.{skill}" for skill in SKILLS]
)


def _keys() -> dict:
    """The text keys of the contract."""
    return json.loads((REPO / "texts" / "base.json").read_text())["keys"]


def test_ac10_every_radar_key_exists_in_both_languages():
    """AC-10: the 36 keys exist, with an es-AR and an en value."""
    keys = _keys()
    missing = [key for key in KEYS if key not in keys]
    assert missing == []
    for key in KEYS:
        assert set(keys[key]["values"]) >= {"es-AR", "en"}, key


def test_ac10_radar_keys_are_plain_and_edited_in_the_radar_chart_entry():
    """AC-10: each key is plain, without variables, edited in catalogue entry RadarChart."""
    keys = _keys()
    for key in KEYS:
        assert keys[key]["type"] == "plain", key
        assert keys[key]["variables"] == {}, key
        assert keys[key]["where"] == "catalogue:RadarChart", key
