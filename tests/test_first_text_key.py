"""Tests of requirement 0024 in the workspace: the text contract `texts/base.json`, its
validation and its generation into the backend and the three clients by
`scripts/sync_contracts.py` (ADR 0011 sections 2, 5 and 12).

- AC-1: `--check` fails naming the key when a key lacks its `es-AR` or `en` value, lacks
  `where`, has different variables in the two languages, uses a variable it does not
  declare, or a rich value uses a node or a mark outside the schema (paragraph, text,
  bold, italic, link, variable); it passes on the real `texts/base.json`.
- AC-2: the script generates the accessor `comingSoonBody(screen, appVersion)`
  (`coming_soon_body` in Python) and the bundled values of both languages in the
  backend, web, Android and iOS; `--check` finds a generated file stale after a change.

A workspace without `texts/` (the older tests' temporary workspaces) generates no text
files. Each test runs the script in a temporary workspace; the last ones read the real
one.
"""

from __future__ import annotations

import importlib.util
import inspect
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
    TOKENS,
    WEB_FILES,
    output,
    sync,
    write,
)

TEXTS = Path("texts/base.json")
BACKEND_CONTRACT = Path("backend/app/modules/app_config/text_contract.json")
BACKEND_TEXTS = Path("backend/app/modules/app_config/generated_texts.py")
WEB_TEXTS = Path("web/src/generated/texts.ts")
ANDROID_TEXTS = Path(
    "android/app/src/main/java/com/sebastianartaza/fulbito/ui/text/generated/Texts.kt"
)
IOS_TEXTS = Path("ios/Packages/UI/Text/Generated/Texts.swift")
GENERATED = (BACKEND_CONTRACT, BACKEND_TEXTS, WEB_TEXTS, ANDROID_TEXTS, IOS_TEXTS)
KEY = "coming-soon.body"
ES_AR = "Próximamente. Estamos preparando {screen}; tenés la versión {app.version}."
EN = "Coming soon. We are getting {screen} ready; you have version {app.version}."


def text(value: str, *marks: dict[str, Any]) -> dict[str, Any]:
    """A text node, with its marks when given."""
    node: dict[str, Any] = {"type": "text", "text": value}
    if marks:
        node["marks"] = list(marks)
    return node


def variable(name: str) -> dict[str, Any]:
    """A variable node."""
    return {"type": "variable", "attrs": {"name": name}}


def document(*inline: dict[str, Any]) -> dict[str, Any]:
    """A rich document of one paragraph."""
    return {"type": "doc", "content": [{"type": "paragraph", "content": list(inline)}]}


BOLD = {"type": "bold"}


def coming_soon(opening: str, middle: str, ending: str, closing: str) -> dict[str, Any]:
    """The document of `coming-soon.body` in one language."""
    return document(
        text(opening, BOLD),
        text(middle),
        variable("screen"),
        text(ending),
        variable("app.version"),
        text(closing),
    )


def key() -> dict[str, Any]:
    """The declaration of `coming-soon.body` with both languages."""
    return {
        "type": "rich",
        "variables": {"screen": "text", "app.version": "text"},
        "where": "catalogue:ComingSoon",
        "values": {
            "es-AR": coming_soon(
                "Próximamente.", " Estamos preparando ", "; tenés la versión ", "."
            ),
            "en": coming_soon("Coming soon.", " We are getting ", " ready; you have version ", "."),
        },
    }


def contract(*changes: tuple[list[str], Any]) -> dict[str, Any]:
    """The text contract with one key; each change sets a path inside the key (a value of
    `None` removes it)."""
    declaration = key()
    for path, value in changes:
        node = declaration
        for part in path[:-1]:
            node = node[part]
        if value is None:
            node.pop(path[-1])
        else:
            node[path[-1]] = value
    return {"keys": {KEY: declaration}}


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    """A workspace with the scripts, the tokens, the schemas, one client of each kind, a
    backend module folder and the text contract."""
    shutil.copytree(REPO / "scripts", tmp_path / "scripts")
    (tmp_path / "design-tokens").mkdir()
    (tmp_path / "design-tokens" / "base.json").write_text(json.dumps(TOKENS))
    (tmp_path / "backend" / "app" / "modules" / "app_config").mkdir(parents=True)
    (tmp_path / "backend" / "schema.graphql").write_text(SCHEMA)
    (tmp_path / "backend" / "admin_schema.graphql").write_text(ADMIN_SCHEMA)
    write(tmp_path / "web", WEB_FILES)
    write(tmp_path / ANDROID, ANDROID_FILES)
    write(tmp_path / IOS, IOS_FILES)
    texts_with(tmp_path, contract())
    return tmp_path


def texts_with(workspace: Path, tree: dict[str, Any]) -> None:
    """Replace the workspace's text contract."""
    (workspace / "texts").mkdir(exist_ok=True)
    (workspace / TEXTS).write_text(json.dumps(tree, ensure_ascii=False))


def failure(workspace: Path, tree: dict[str, Any]) -> str:
    """What `--check` prints for a contract it must refuse."""
    texts_with(workspace, tree)
    result = sync(workspace, "--check")
    assert result.returncode != 0, output(result)
    return output(result)


def plain(node: dict[str, Any]) -> str:
    """A document read as text, each variable as `{name}`."""
    if node["type"] == "text":
        return str(node["text"])
    if node["type"] == "variable":
        return "{" + node["attrs"]["name"] + "}"
    return "".join(plain(child) for child in node.get("content", []))


def test_ac1_a_valid_contract_generates_and_checks(workspace: Path) -> None:
    """AC-1: the contract of the requirement generates, and `--check` then passes."""
    result = sync(workspace)
    assert result.returncode == 0, output(result)

    check = sync(workspace, "--check")

    assert check.returncode == 0, output(check)


@pytest.mark.parametrize("language", ["es-AR", "en"])
def test_ac1_a_key_without_a_bundled_language_is_refused(workspace: Path, language: str) -> None:
    """AC-1: every key has its `es-AR` and `en` values."""
    problems = failure(workspace, contract((["values", language], None)))

    assert KEY in problems
    assert language in problems


def test_ac1_a_key_without_where_is_refused(workspace: Path) -> None:
    """AC-1: every key says where it is edited."""
    problems = failure(workspace, contract((["where"], None)))

    assert KEY in problems
    assert "where" in problems


def test_ac1_different_variables_in_the_two_languages_are_refused(workspace: Path) -> None:
    """AC-1: a language that loses a variable of the key is refused."""
    without_version = document(text("Coming soon. We are getting "), variable("screen"))

    problems = failure(workspace, contract((["values", "en"], without_version)))

    assert KEY in problems
    assert "app.version" in problems


def test_ac1_an_undeclared_variable_is_refused(workspace: Path) -> None:
    """AC-1: a value may only use the variables the key declares."""
    value = coming_soon("Próximamente.", " Estamos preparando ", "; tenés la versión ", ".")
    value["content"][0]["content"].append(variable("player"))

    problems = failure(workspace, contract((["values", "es-AR"], value)))

    assert KEY in problems
    assert "player" in problems


def test_ac1_a_node_outside_the_schema_is_refused(workspace: Path) -> None:
    """AC-1: a rich value has paragraphs, text and variables only."""
    value = key()["values"]["es-AR"]
    value["content"].append({"type": "heading", "content": [text("Título")]})

    problems = failure(workspace, contract((["values", "es-AR"], value)))

    assert KEY in problems
    assert "heading" in problems


def test_ac1_a_mark_outside_the_schema_is_refused(workspace: Path) -> None:
    """AC-1: a rich value is marked with bold, italic and link only."""
    value = document(
        text("Próximamente.", {"type": "underline"}),
        variable("screen"),
        variable("app.version"),
    )

    problems = failure(workspace, contract((["values", "es-AR"], value)))

    assert KEY in problems
    assert "underline" in problems


def test_ac1_bold_italic_and_link_are_accepted(workspace: Path) -> None:
    """AC-1: the four marks and nodes of the schema pass."""
    value = document(
        text("Próximamente.", BOLD, {"type": "italic"}),
        text(" Mirá ", {"type": "link", "attrs": {"href": "https://fulbito.app"}}),
        variable("screen"),
        variable("app.version"),
    )
    texts_with(workspace, contract((["values", "es-AR"], value)))

    result = sync(workspace)

    assert result.returncode == 0, output(result)


def test_ac2_the_backend_contract_holds_the_key_and_both_languages(workspace: Path) -> None:
    """AC-2: the backend reads the keys, their variables, `where` and both values."""
    assert sync(workspace).returncode == 0

    published = json.loads((workspace / BACKEND_CONTRACT).read_text())

    assert published["languages"] == ["es-AR", "en"]
    declaration = published["keys"][KEY]
    assert declaration["type"] == "rich"
    assert declaration["variables"] == {"screen": "text", "app.version": "text"}
    assert declaration["where"] == "catalogue:ComingSoon"
    assert plain(declaration["values"]["es-AR"]) == ES_AR
    assert plain(declaration["values"]["en"]) == EN


def test_ac2_the_python_accessor_requires_every_variable(workspace: Path) -> None:
    """AC-2: `coming_soon_body` takes the key's variables as required keyword
    parameters and names the key and the variables it fills."""
    assert sync(workspace).returncode == 0
    spec = importlib.util.spec_from_file_location("generated_texts", workspace / BACKEND_TEXTS)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    parameters = inspect.signature(module.coming_soon_body).parameters
    call = module.coming_soon_body(screen="Grupos", app_version="11")

    assert list(parameters) == ["screen", "app_version"]
    assert all(
        parameter.kind is inspect.Parameter.KEYWORD_ONLY
        and parameter.default is inspect.Parameter.empty
        for parameter in parameters.values()
    )
    assert call.key == KEY
    assert call.variables == {"screen": "Grupos", "app.version": "11"}
    with pytest.raises(TypeError):
        module.coming_soon_body(screen="Grupos")


def test_ac2_the_web_accessor_and_bundled_values(workspace: Path) -> None:
    """AC-2: the web gets a typed accessor and the bundled documents of both languages."""
    assert sync(workspace).returncode == 0

    source = (workspace / WEB_TEXTS).read_text()

    assert "comingSoonBody" in source
    assert "screen: string" in source
    assert "appVersion: string" in source
    assert '"es-AR"' in source and '"en"' in source
    assert "Estamos preparando" in source and "We are getting" in source


def test_ac2_the_android_accessor_and_bundled_values(workspace: Path) -> None:
    """AC-2: Android gets `Texts.comingSoonBody(screen, appVersion)` and both values."""
    assert sync(workspace).returncode == 0

    source = (workspace / ANDROID_TEXTS).read_text()

    assert "package com.sebastianartaza.fulbito.ui.text.generated" in source
    assert "fun comingSoonBody(screen: String, appVersion: String): TextCall" in source
    assert "Estamos preparando" in source and "We are getting" in source


def test_ac2_the_ios_accessor_and_bundled_values(workspace: Path) -> None:
    """AC-2: iOS gets `Texts.comingSoonBody(screen:appVersion:)` and both values."""
    assert sync(workspace).returncode == 0

    source = (workspace / IOS_TEXTS).read_text()

    assert "static func comingSoonBody(screen: String, appVersion: String) -> TextCall" in source
    assert "Estamos preparando" in source and "We are getting" in source


def test_ac2_check_finds_the_generated_texts_stale(workspace: Path) -> None:
    """AC-2: after a value changes, `--check` fails until the script runs again."""
    assert sync(workspace).returncode == 0
    changed = coming_soon("Muy pronto.", " Estamos preparando ", "; tenés la versión ", ".")
    texts_with(workspace, contract((["values", "es-AR"], changed)))

    stale = sync(workspace, "--check")
    assert stale.returncode != 0
    assert str(WEB_TEXTS) in output(stale)

    assert sync(workspace).returncode == 0
    assert sync(workspace, "--check").returncode == 0


def test_ac2_a_workspace_without_texts_generates_no_text_files(workspace: Path) -> None:
    """AC-2: the text files are generated only from a text contract."""
    shutil.rmtree(workspace / "texts")

    result = sync(workspace)

    assert result.returncode == 0, output(result)
    assert not any((workspace / path).exists() for path in GENERATED)


def test_ac1_the_real_contract_holds_the_first_key() -> None:
    """AC-1: `texts/base.json` declares `coming-soon.body` as the requirement says."""
    declaration = json.loads((REPO / TEXTS).read_text())["keys"][KEY]

    assert declaration["type"] == "rich"
    assert declaration["variables"] == {"screen": "text", "app.version": "text"}
    assert declaration["where"] == "catalogue:ComingSoon"
    assert plain(declaration["values"]["es-AR"]) == ES_AR
    assert plain(declaration["values"]["en"]) == EN
    assert declaration["values"]["es-AR"]["content"][0]["content"][0]["marks"] == [BOLD]


def test_ac2_the_real_workspace_is_generated_and_checks() -> None:
    """AC-2: every generated text file exists and `--check` passes on the workspace."""
    assert all((REPO / path).exists() for path in GENERATED)

    result = sync(REPO, "--check")

    assert result.returncode == 0, output(result)
