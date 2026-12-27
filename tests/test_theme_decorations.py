"""Tests of requirement 0021 in the workspace: the token type image, the decoration slot
`home.background-image`, its scrim and the favicon `app.favicon` in `design-tokens/`,
published to the backend and generated into the three clients by
`scripts/sync_contracts.py` (ADR 0008 sections 3 and 6).

- AC-1: an image token is `"$type": "image"`, empty (`null`) in white and dark, with the
  variant the clients receive in `$extensions.variant` (`XS` to `XL`). The contract
  carries its `variant`; the scrim carries `over`, the image it is drawn over. The
  Android and iOS `Tokens` hold an image as an optional URL read by `withOverrides`; the
  web gets the type `image` and an empty custom property (`none`).

Each test runs the script in a temporary workspace; the last ones read the real one.
"""

from __future__ import annotations

import json
import shutil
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
from test_theme_editor import ENTRIES, TOKENS

CONTRACT = Path("backend/app/modules/app_config/token_contract.json")
ANDROID_TOKENS = Path("android/app/src/main/java/app/base/ui/theme/generated/Tokens.kt")
IOS_TOKENS = Path("ios/Packages/UI/Theme/Generated/Tokens.swift")
WEB_TOKENS = Path("web/src/generated/tokens.ts")
WEB_CSS = Path("web/src/generated/tokens.css")


def image(variant: str | None = "XL", white: str | None = None) -> dict[str, Any]:
    """An image token, empty in white and dark unless `white` is given."""
    extensions: dict[str, Any] = {"modes": {"white": white, "dark": None}}
    if variant is not None:
        extensions["variant"] = variant
    return {"$type": "image", "$extensions": extensions}


def scrim() -> dict[str, Any]:
    """The scrim: a colour with alpha, paired with the page text, drawn over the image."""
    token = color("#FFFFFFCC", "#121614CC", pair="on-surface")
    token["$extensions"]["over"] = "home.background-image"
    return token


def decorated() -> dict[str, Any]:
    """The tree of requirement 0019's tests with the home slot, its scrim and the favicon."""
    tree = json.loads(json.dumps(TOKENS))
    tree["home"] = {"background-image": image("XL"), "background-scrim": scrim()}
    tree["app"] = {"favicon": image("XS")}
    return tree


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    """A workspace with the scripts, the decorated token tree, the schemas, a backend
    folder and one client of each kind; a web entry declares `home` and `app`."""
    shutil.copytree(REPO / "scripts", tmp_path / "scripts")
    (tmp_path / "design-tokens").mkdir()
    (tmp_path / "design-tokens" / "base.json").write_text(json.dumps(decorated()))
    (tmp_path / "backend").mkdir()
    (tmp_path / "backend" / "schema.graphql").write_text(SCHEMA)
    (tmp_path / "backend" / "admin_schema.graphql").write_text(ADMIN_SCHEMA)
    shell = 'export const entry = { component: "AppShell", tokens: ["home", "app"] };\n'
    write(
        tmp_path / "web",
        {**WEB_FILES, **ENTRIES, "src/catalogue/entries/AppShell.tsx": shell},
    )
    write(tmp_path / ANDROID, ANDROID_FILES)
    write(tmp_path / IOS, IOS_FILES)
    return tmp_path


def contract(workspace: Path) -> dict[str, Any]:
    """The tokens of the published contract, by name."""
    return dict(json.loads((workspace / CONTRACT).read_text())["tokens"])


def tokens_with(workspace: Path, tree: dict[str, Any]) -> None:
    """Replace the workspace's token tree."""
    (workspace / "design-tokens" / "base.json").write_text(json.dumps(tree))


def test_ac1_an_image_token_is_published_with_its_variant(workspace: Path) -> None:
    """AC-1: the contract carries the type, the empty modes and the variant."""
    result = sync(workspace)

    assert result.returncode == 0, output(result)
    tokens = contract(workspace)
    assert tokens["home.background-image"] == {
        "type": "image",
        "kind": "component",
        "modes": {"white": None, "dark": None},
        "pair": None,
        "variant": "XL",
    }
    assert tokens["app.favicon"]["variant"] == "XS"


def test_ac1_the_scrim_is_published_with_the_image_it_covers(workspace: Path) -> None:
    """AC-1: the scrim is a colour with its pair and `over`, the image under it."""
    assert sync(workspace).returncode == 0

    scrim_token = contract(workspace)["home.background-scrim"]

    assert scrim_token["type"] == "color"
    assert scrim_token["modes"] == {"white": "#FFFFFFCC", "dark": "#121614CC"}
    assert scrim_token["pair"] == "on-surface"
    assert scrim_token["over"] == "home.background-image"


def test_ac1_other_tokens_carry_neither_variant_nor_over(workspace: Path) -> None:
    """AC-1: the contract of requirement 0019 keeps its shape for every other token."""
    assert sync(workspace).returncode == 0

    surface = contract(workspace)["surface"]

    assert set(surface) == {"type", "kind", "modes", "pair"}


def test_ac1_an_image_without_variant_is_a_problem(workspace: Path) -> None:
    """AC-1: every image token names the variant the clients receive."""
    tree = decorated()
    tree["home"]["background-image"] = image(None)
    tokens_with(workspace, tree)

    result = sync(workspace)

    assert result.returncode == 1
    assert "home.background-image: an image needs its variant (XS, S, M, L or XL)" in output(result)


def test_ac1_an_unknown_variant_is_a_problem(workspace: Path) -> None:
    """AC-1: the variant is one the images module generates."""
    tree = decorated()
    tree["app"]["favicon"] = image("XXL")
    tokens_with(workspace, tree)

    result = sync(workspace)

    assert result.returncode == 1
    assert "app.favicon: an image needs its variant (XS, S, M, L or XL)" in output(result)


def test_ac1_an_image_with_a_value_in_white_is_a_problem(workspace: Path) -> None:
    """AC-1, ADR 0008 section 3: a decoration is empty in white and dark."""
    tree = decorated()
    tree["home"]["background-image"] = image("XL", white="6f1c0000-0000-0000-0000-000000000000")
    tokens_with(workspace, tree)

    result = sync(workspace)

    assert result.returncode == 1
    assert "home.background-image: an image is empty in white and dark" in output(result)


def test_ac1_over_must_name_an_image_token(workspace: Path) -> None:
    """AC-1: the scrim is drawn over an image token of the tree."""
    tree = decorated()
    tree["home"]["background-scrim"]["$extensions"]["over"] = "surface"
    tokens_with(workspace, tree)

    result = sync(workspace)

    assert result.returncode == 1
    assert "home.background-scrim: over names surface, which is not an image" in output(result)


def test_ac1_android_tokens_hold_an_image_as_an_optional_url(workspace: Path) -> None:
    """AC-1: an optional `String`, `null` in white and dark, read by `withOverrides`."""
    assert sync(workspace).returncode == 0
    source = (workspace / ANDROID_TOKENS).read_text()

    assert (
        'val homeBackgroundImage: String? = values.getValue("home.background-image") as String?'
        in source
    )
    assert '"home.background-image" to null,' in source
    assert '"home.background-image" to "image",' in source
    assert '"image" -> readImage(value)' in source
    assert 'val appFavicon: String? = values.getValue("app.favicon") as String?' in source


def test_ac1_ios_tokens_hold_an_image_as_an_optional_url(workspace: Path) -> None:
    """AC-1: an optional `URL`, `nil` in white and dark, read by `withOverrides(_:)`."""
    assert sync(workspace).returncode == 0
    source = (workspace / IOS_TOKENS).read_text()

    assert "public private(set) var homeBackgroundImage: URL?" in source
    assert "homeBackgroundImage: nil," in source
    assert (
        'case "home.background-image": if let read = TokenValue.image(value) '
        "{ homeBackgroundImage = read }" in source
    )


def test_ac1_web_tokens_type_an_image_and_leave_it_empty(workspace: Path) -> None:
    """AC-1: `TokenType` has `image`; the custom property of an empty image is `none`."""
    assert sync(workspace).returncode == 0
    types = (workspace / WEB_TOKENS).read_text()
    css = (workspace / WEB_CSS).read_text()

    assert '"image"' in types.split("export type TokenType =")[1].split(";")[0]
    assert '"home.background-image": "image",' in types
    assert "--home-background-image: none;" in css
    assert "--app-favicon: none;" in css
    assert "--home-background-scrim: #FFFFFFCC;" in css


def test_ac1_the_real_tree_has_the_decorations() -> None:
    """AC-1: `base.json` declares the slot, the scrim at 80 % and the favicon."""
    tree = json.loads((REPO / "design-tokens/base.json").read_text())

    assert tree["home"]["background-image"]["$type"] == "image"
    assert tree["home"]["background-image"]["$extensions"]["variant"] == "XL"
    assert tree["app"]["favicon"]["$extensions"]["variant"] == "XS"
    scrim_modes = tree["home"]["background-scrim"]["$extensions"]["modes"]
    assert scrim_modes == {"white": "#FFFFFFCC", "dark": "#121614CC"}


def test_ac1_the_real_contract_and_catalogue_carry_them() -> None:
    """AC-1: the committed contract has the three tokens; `AppShell` declares their
    groups, so the editor lists them in its entry."""
    tokens = contract(REPO)

    assert tokens["home.background-image"]["variant"] == "XL"
    assert tokens["app.favicon"]["variant"] == "XS"
    assert tokens["home.background-scrim"]["over"] == "home.background-image"
    assert tokens["home.background-scrim"]["pair"] == "page.text"
    shell = (REPO / "web/src/catalogue/entries/AppShell.tsx").read_text()
    assert 'tokens: ["page", "home", "app"]' in shell
