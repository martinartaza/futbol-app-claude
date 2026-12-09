"""Tests of requirement 0026 in the workspace: the keys of the language field in
`texts/base.json` (ADR 0011 section 4).

- AC-1: `language.label` and `language.name` are plain keys edited on the catalogue entry
  `LanguagePicker`, with their `es-AR` and `en` values.
"""

from __future__ import annotations

import json
from typing import Any

from test_component_catalogue import REPO

KEYS = {
    "language.label": ("Idioma", "Language"),
    "language.name": ("Español (Argentina)", "English"),
}


def flat(node: dict[str, Any]) -> str:
    """The text of a document: its text nodes, in order."""
    own = str(node.get("text", ""))
    return own + "".join(flat(child) for child in node.get("content", []))


def test_ac1_the_contract_holds_the_language_keys() -> None:
    """AC-1: both keys are plain, edited on `LanguagePicker`, in Spanish and English."""
    keys = json.loads((REPO / "texts" / "base.json").read_text(encoding="utf-8"))["keys"]

    for key, (spanish, english) in KEYS.items():
        declaration = keys[key]
        assert declaration["type"] == "plain", key
        assert declaration["variables"] == {}, key
        assert declaration["where"] == "catalogue:LanguagePicker", key
        assert flat(declaration["values"]["es-AR"]) == spanish, key
        assert flat(declaration["values"]["en"]) == english, key
