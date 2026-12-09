"""Tests of requirement 0019 in the workspace: the token contract published to the
backend, the native `withOverrides`, the web token types and the token groups of the web
catalogue entries (ADR 0008 sections 4 and 9).

- The contract: `scripts/sync_contracts.py` writes
  `backend/app/modules/app_config/token_contract.json` with every token but the
  backoffice's: its type, its kind (`palette`, `role`, `component`), its white and dark
  values as written and its pair; `--check` finds it stale. A group's kind is
  `$extensions.kind` of its top-level group; a top-level token is a role.
- AC-6: every web catalogue entry declares its token groups (`tokens: [...]`) and
  `--check` fails naming a component group no entry declares, or a declared group that
  does not exist.
- AC-8: the generated Android and iOS `Tokens` read overrides by token name
  (`withOverrides`), and the web gets the type of every token (`TOKEN_TYPES`).

Each test runs the script in a temporary workspace; the last ones read the real one.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from test_component_catalogue import (
    ADMIN_SCHEMA,
    ANDROID,
    ANDROID_FILES,
    IOS,
    IOS_FILES,
    REPO,
    SCHEMA,
    WEB_FILES,
    color,
    output,
    sync,
    write,
)

CONTRACT = Path("backend/app/modules/app_config/token_contract.json")
ANDROID_TOKENS = Path(
    "android/app/src/main/java/com/sebastianartaza/fulbito/ui/theme/generated/Tokens.kt"
)
IOS_TOKENS = Path("ios/Packages/UI/Theme/Generated/Tokens.swift")
WEB_TOKENS = Path("web/src/generated/tokens.ts")


def dimension(value: str) -> dict[str, Any]:
    """A dimension token with the same value in white and dark."""
    return {"$type": "dimension", "$extensions": {"modes": {"white": value, "dark": value}}}


TOKENS: dict[str, Any] = {
    "color": {
        "$extensions": {"kind": "palette"},
        "neutral": {
            "0": color("#FFFFFF", "#FFFFFF"),
            "950": color("#121614", "#121614"),
        },
    },
    "space": {"$extensions": {"kind": "palette"}, "3": dimension("12px")},
    "surface": color("{color.neutral.0}", "{color.neutral.950}", pair="on-surface"),
    "on-surface": color("#1B1F1C", "#E8EDE9"),
    "team": {"$extensions": {"kind": "role"}, "red": color("#D63B32", "#F08A82")},
    "message": {
        "text": {"color": color("{on-surface}", "{on-surface}")},
        "gap": dimension("{space.3}"),
    },
    "coming-soon": {"title": {"color": color("{on-surface}", "{on-surface}")}},
    "backoffice": {"background": color("#F4F5F7", "#F4F5F7")},
    "font": {"family": {"$extensions": {"bundled": ["Inter"]}}},
}

ENTRIES = {
    "src/catalogue/entries/ComingSoon.tsx": (
        'export const entry = { component: "ComingSoon", tokens: ["coming-soon"] };\n'
    ),
    "src/catalogue/entries/Message.tsx": (
        'export const entry = { component: "Message", tokens: ["message"] };\n'
    ),
    "src/catalogue/entries/Button.tsx": (
        'export const entry = { component: "Button", tokens: [] };\n'
    ),
}


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    """A workspace with the scripts, a token tree with kinds, the schemas, a backend
    folder and one client of each kind whose web entries declare their groups."""
    shutil.copytree(REPO / "scripts", tmp_path / "scripts")
    (tmp_path / "design-tokens").mkdir()
    (tmp_path / "design-tokens" / "base.json").write_text(json.dumps(TOKENS))
    (tmp_path / "backend").mkdir()
    (tmp_path / "backend" / "schema.graphql").write_text(SCHEMA)
    (tmp_path / "backend" / "admin_schema.graphql").write_text(ADMIN_SCHEMA)
    write(tmp_path / "web", {**WEB_FILES, **ENTRIES})
    write(tmp_path / ANDROID, ANDROID_FILES)
    write(tmp_path / IOS, IOS_FILES)
    return tmp_path


def contract(workspace: Path) -> dict[str, Any]:
    """The tokens of the published contract, by name."""
    return dict(json.loads((workspace / CONTRACT).read_text())["tokens"])


def tokens_with(workspace: Path, tree: dict[str, Any]) -> None:
    """Replace the workspace's token tree."""
    (workspace / "design-tokens" / "base.json").write_text(json.dumps(tree))


def test_the_contract_is_published_for_the_backend(workspace: Path) -> None:
    """Every token with its type, kind, values as written and pair."""
    result = sync(workspace)

    assert result.returncode == 0, output(result)
    tokens = contract(workspace)
    assert tokens["surface"] == {
        "type": "color",
        "kind": "role",
        "modes": {"white": "{color.neutral.0}", "dark": "{color.neutral.950}"},
        "pair": "on-surface",
    }
    assert tokens["color.neutral.0"]["kind"] == "palette"
    assert tokens["space.3"] == {
        "type": "dimension",
        "kind": "palette",
        "modes": {"white": "12px", "dark": "12px"},
        "pair": None,
    }
    assert tokens["team.red"]["kind"] == "role"
    assert tokens["message.gap"]["kind"] == "component"
    assert tokens["message.gap"]["modes"] == {"white": "{space.3}", "dark": "{space.3}"}


def test_the_contract_leaves_out_the_backoffice(workspace: Path) -> None:
    """ADR 0008 section 8: `backoffice.*` is never published to the backend."""
    assert sync(workspace).returncode == 0

    assert not any(name.startswith("backoffice.") for name in contract(workspace))


def test_check_finds_the_contract_stale(workspace: Path) -> None:
    """`--check` names the contract when `base.json` changed after the last run."""
    assert sync(workspace).returncode == 0
    tree = json.loads(json.dumps(TOKENS))
    tree["on-surface"] = color("#000000", "#E8EDE9")
    tokens_with(workspace, tree)

    stale = sync(workspace, "--check")

    assert stale.returncode == 1
    assert "token_contract.json is out of date" in output(stale)


def test_an_unknown_kind_is_a_problem(workspace: Path) -> None:
    """A group's kind is `palette` or `role`; anything else is reported."""
    tree = json.loads(json.dumps(TOKENS))
    tree["team"]["$extensions"]["kind"] = "roles"
    tokens_with(workspace, tree)

    result = sync(workspace)

    assert result.returncode == 1
    assert "team: unknown kind 'roles'" in output(result)


def test_ac6_check_passes_when_every_group_belongs_to_an_entry(workspace: Path) -> None:
    """AC-6: palette, roles and the backoffice need no entry; the component groups do."""
    assert sync(workspace).returncode == 0

    result = sync(workspace, "--check")

    assert result.returncode == 0, output(result)


def test_ac6_a_component_group_without_entry_fails_naming_it(workspace: Path) -> None:
    """AC-6: a new component group that no web entry declares is reported."""
    tree = json.loads(json.dumps(TOKENS))
    tree["avatar"] = {"border": color("{on-surface}", "{on-surface}")}
    tokens_with(workspace, tree)
    assert sync(workspace).returncode == 0

    result = sync(workspace, "--check")

    assert result.returncode == 1
    assert "web: token group avatar belongs to no catalogue entry" in output(result)


def test_ac6_an_entry_declaring_an_unknown_group_fails_naming_it(workspace: Path) -> None:
    """AC-6: a declared group that is not a component group of the contract is reported."""
    write(
        workspace / "web",
        {
            "src/catalogue/entries/Button.tsx": (
                'export const entry = { component: "Button", tokens: ["buton"] };\n'
            )
        },
    )
    assert sync(workspace).returncode == 0

    result = sync(workspace, "--check")

    assert result.returncode == 1
    assert "web: Button declares unknown token group buton" in output(result)


def test_ac8_android_tokens_read_overrides_by_name(workspace: Path) -> None:
    """AC-8: `Tokens.withOverrides` maps each token name to its property and parser."""
    assert sync(workspace).returncode == 0
    source = (workspace / ANDROID_TOKENS).read_text()

    assert "fun Tokens.withOverrides(values: Map<String, String>): Tokens" in source
    assert '"surface" to ' in source
    assert '"message.gap" to ' in source
    assert '"backoffice.background"' not in source


def test_ac8_ios_tokens_read_overrides_by_name(workspace: Path) -> None:
    """AC-8: `Tokens.withOverrides(_:)` maps each token name to its property and parser."""
    assert sync(workspace).returncode == 0
    source = (workspace / IOS_TOKENS).read_text()

    assert "func withOverrides(_ values: [String: String]) -> Tokens" in source
    assert 'case "surface":' in source
    assert 'case "message.gap":' in source
    assert '"backoffice.background"' not in source


def test_ac8_web_tokens_carry_the_type_of_every_token(workspace: Path) -> None:
    """AC-8: `TOKEN_TYPES` gives the web the type of every token it may override, and
    `TOKEN_KINDS` the kind the catalogue's Paleta and Roles boards draw."""
    assert sync(workspace).returncode == 0
    source = (workspace / WEB_TOKENS).read_text()

    assert "export const TOKEN_TYPES: Record<TokenName, TokenType> = {" in source
    assert '"surface": "color",' in source
    assert '"message.gap": "dimension",' in source
    assert "export const TOKEN_KINDS: Record<TokenName, TokenKind> = {" in source
    assert '"color.neutral.0": "palette",' in source
    assert '"surface": "role",' in source
    assert '"message.gap": "component",' in source
    assert '"backoffice.background": "backoffice",' in source


def test_the_contract_is_a_generated_file_never_edited() -> None:
    """`workflow.json` lists the contract as generated by `sync_contracts`, `edit: deny`."""
    config = json.loads((REPO / "workflow.json").read_text())
    rules = config["projects"]["backend"]["generated"]

    rule = next(
        item for item in rules if item["glob"] == "app/modules/app_config/token_contract.json"
    )
    assert rule["generator"] == "sync_contracts"
    assert rule["edit"] == "deny"


def test_the_real_contract_marks_palette_roles_and_components() -> None:
    """The committed contract carries the kinds the editor lists (Paleta, Roles)."""
    tokens = contract(REPO)

    assert tokens["color.red.500"]["kind"] == "palette"
    assert tokens["font.weight.bold"]["kind"] == "palette"
    assert tokens["primary"]["kind"] == "role"
    assert tokens["team.red"]["kind"] == "role"
    assert tokens["radar.grid"]["kind"] == "role"
    assert tokens["button.background"]["kind"] == "component"
    assert not any(name.startswith("backoffice.") for name in tokens)


def test_ac6_the_real_web_catalogue_declares_every_group() -> None:
    """AC-6: the committed web entries cover every component group of `base.json`."""
    result = subprocess.run(
        [sys.executable, "scripts/sync_contracts.py", "--check"],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, output(result)
    entries = (REPO / "web/src/catalogue/entries/Navigation.tsx").read_text()
    assert 'tokens: ["nav"]' in entries
