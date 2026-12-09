"""Tests of requirement 0015 in the workspace: `scripts/sync_contracts.py` and the
component catalogue (ADR 0008 section 9).

- AC-2: the doc block of every web component is generated into
  `web/src/generated/catalogue-docs.ts`, and `--check` finds it stale after a change.
- AC-3: `tokens.css` forces white or dark under `[data-theme]`, whatever the device.
- AC-4: `--check` fails naming the client and the component when a UI component has no
  catalogue entry, and leaves out private helpers, stateful wrappers (`*Destination`,
  `*Gate`), the theme layer and the primitives only the backoffice imports.

Each test runs the script in a temporary workspace with one small client of each kind.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[1]
SCHEMA = "type Query {\n  health: String!\n}\n"
ADMIN_SCHEMA = "type AdminQuery {\n  backofficeSession: String!\n}\n"
DOCS = Path("web/src/generated/catalogue-docs.ts")
CSS = Path("web/src/generated/tokens.css")
ANDROID = Path("android/app/src/main/java/com/sebastianartaza/fulbito")
IOS = Path("ios/Packages")
REGISTRY = IOS / "Catalogue" / "Catalogue.swift"

COMING_SOON_DOC = "A section that is not built yet: its title and Próximamente."
MESSAGE_DOC = "A text with one action, in a tone."


def color(white: str, dark: str, pair: str | None = None) -> dict[str, Any]:
    """A colour token with its white and dark values and, for a background, its pair."""
    extensions: dict[str, Any] = {"modes": {"white": white, "dark": dark}}
    if pair:
        extensions["pair"] = pair
    return {"$type": "color", "$extensions": extensions}


TOKENS = {
    "surface": color("#FFFFFF", "#121614", pair="on-surface"),
    "on-surface": color("#1B1F1C", "#E8EDE9"),
    "font": {"family": {"$extensions": {"bundled": ["Inter"]}}},
}

WEB_FILES = {
    "src/components/ComingSoon.tsx": f"""
/**
 * {COMING_SOON_DOC}
 *
 * @param props.title - the section's name.
 */
export function ComingSoon({{ title }}: {{ title: string }}) {{
  return <h1>{{title}}</h1>;
}}
""",
    "src/components/Message.tsx": f"""
import {{ Button }} from "@/components/ui/button";

/**
 * {MESSAGE_DOC}
 */
export function Message({{ text }}: {{ text: string }}) {{
  return <p>{{text}}<Button /></p>;
}}

function Hidden() {{
  return null;
}}
""",
    "src/components/ui/button.tsx": """
/**
 * The button primitive from iTuc.
 */
export function Button() {
  return <button />;
}
""",
    "src/components/ui/dialog.tsx": """
export function Dialog() {
  return <div />;
}
""",
    "src/backoffice/Operators.tsx": """
import { Dialog } from "@/components/ui/dialog";

export function Operators() {
  return <Dialog />;
}
""",
    "src/features/health/ConnectionGate.tsx": """
export function ConnectionGate() {
  return null;
}
""",
    "src/app/(shell)/page.tsx": """
export default function HomePage() {
  return null;
}
""",
    "src/catalogue/entries/ComingSoon.tsx": 'export const entry = { component: "ComingSoon" };\n',
    "src/catalogue/entries/Message.tsx": 'export const entry = { component: "Message" };\n',
    "src/catalogue/entries/Button.tsx": 'export const entry = { component: "Button" };\n',
}

ANDROID_FILES = {
    "ui/ComingSoon.kt": """
@Composable
fun ComingSoon(title: String) {
}

@ThemePreviews
@Composable
private fun ComingSoonSectionPreview() {
    ComingSoon("Inicio")
}
""",
    "ui/Message.kt": """
@Composable
fun Message(text: String) {
    Label(text)
}

@Composable
private fun Label(text: String) {
}

@Preview
@Composable
private fun MessageInfoPreview() {
    Message("Hola")
}
""",
    "ui/theme/AppTheme.kt": """
@Composable
fun AppTheme(content: @Composable () -> Unit) {
}
""",
    "features/appconfig/AppConfigNavigation.kt": """
@Composable
fun UpdateDestination() {
}
""",
    "features/health/HealthNavigation.kt": """
@Composable
fun rememberConnection(): Int = 0
""",
}

IOS_FILES = {
    "UI/ComingSoon.swift": """
public struct ComingSoon: View {
    public var body: some View { Text("") }
}

#if DEBUG
struct ComingSoonEntry: CatalogueEntry {}
#endif
""",
    "UI/Theme/AppTheme.swift": """
public struct AppTheme<Content: View>: View {
    public var body: some View { EmptyView() }
}
""",
    "FeaturesHealth/ConnectionError.swift": """
public struct ConnectionError: View {
    public var body: some View { Label() }
}

private struct Label: View {
    var body: some View { EmptyView() }
}

#if DEBUG
struct ConnectionErrorEntry: CatalogueEntry {}
#endif
""",
    "Catalogue/Catalogue.swift": """
public enum Catalogue {
    public static let entries: [any CatalogueEntry.Type] = [
        ComingSoonEntry.self,
        ConnectionErrorEntry.self,
    ]
}
""",
}


def write(base: Path, files: dict[str, str]) -> None:
    """Write each file under `base`."""
    for relative, content in files.items():
        path = base / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content.lstrip())


def sync(workspace: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run the script in the workspace."""
    return subprocess.run(
        [sys.executable, "scripts/sync_contracts.py", *args],
        cwd=workspace,
        capture_output=True,
        text=True,
        check=False,
    )


def output(result: subprocess.CompletedProcess[str]) -> str:
    """Everything the script printed."""
    return result.stdout + result.stderr


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    """A workspace with the scripts, a valid token tree, the schemas and one web, one
    Android and one iOS client, every UI component with its catalogue entry."""
    shutil.copytree(REPO / "scripts", tmp_path / "scripts")
    (tmp_path / "design-tokens").mkdir()
    (tmp_path / "design-tokens" / "base.json").write_text(json.dumps(TOKENS))
    (tmp_path / "backend").mkdir()
    (tmp_path / "backend" / "schema.graphql").write_text(SCHEMA)
    (tmp_path / "backend" / "admin_schema.graphql").write_text(ADMIN_SCHEMA)
    write(tmp_path / "web", WEB_FILES)
    write(tmp_path / ANDROID, ANDROID_FILES)
    write(tmp_path / IOS, IOS_FILES)
    return tmp_path


def test_ac4_check_passes_when_every_component_has_its_entry(workspace: Path) -> None:
    """AC-4: with an entry for every component, generate and check both succeed."""
    assert sync(workspace).returncode == 0, output(sync(workspace))
    result = sync(workspace, "--check")
    assert result.returncode == 0, output(result)


def test_ac4_a_web_component_without_entry_fails_naming_it(workspace: Path) -> None:
    """AC-4: removing the web entry of `Message` fails naming the client and component."""
    (workspace / "web/src/catalogue/entries/Message.tsx").unlink()
    result = sync(workspace, "--check")
    assert result.returncode == 1
    assert "web: Message has no catalogue entry" in output(result)


def test_ac4_an_android_component_without_preview_fails_naming_it(workspace: Path) -> None:
    """AC-4: an Android composable without a `<Component><State>Preview` fails."""
    (workspace / ANDROID / "ui/Button.kt").write_text("@Composable\nfun Button() {\n}\n")
    result = sync(workspace, "--check")
    assert result.returncode == 1
    assert "android: Button has no catalogue entry" in output(result)


def test_ac4_an_ios_view_not_in_the_registry_fails_naming_it(workspace: Path) -> None:
    """AC-4: an iOS entry type that `Catalogue.entries` does not list does not count."""
    registry = workspace / REGISTRY
    registry.write_text(registry.read_text().replace("        ConnectionErrorEntry.self,\n", ""))
    result = sync(workspace, "--check")
    assert result.returncode == 1
    assert "ios: ConnectionError has no catalogue entry" in output(result)


def test_ac4_every_missing_entry_is_reported_at_once(workspace: Path) -> None:
    """AC-4: one line per missing entry, in every client, in one run."""
    (workspace / "web/src/catalogue/entries/ComingSoon.tsx").unlink()
    (workspace / ANDROID / "ui/Message.kt").write_text("@Composable\nfun Message() {\n}\n")
    (workspace / REGISTRY).write_text("public enum Catalogue {}\n")
    text = output(sync(workspace, "--check"))
    for line in (
        "web: ComingSoon has no catalogue entry",
        "android: Message has no catalogue entry",
        "ios: ComingSoon has no catalogue entry",
        "ios: ConnectionError has no catalogue entry",
    ):
        assert line in text


@pytest.mark.parametrize(
    "left_out",
    [
        "web: Hidden",
        "web: Dialog",
        "web: Operators",
        "web: ConnectionGate",
        "web: HomePage",
        "android: Label",
        "android: AppTheme",
        "android: UpdateDestination",
        "android: rememberConnection",
        "ios: AppTheme",
        "ios: Label",
    ],
)
def test_ac4_helpers_wrappers_theme_and_backoffice_primitives_are_left_out(
    workspace: Path, left_out: str
) -> None:
    """AC-4: private helpers, `*Gate` and `*Destination` wrappers, route files, the theme
    layer and a primitive only the backoffice imports need no entry."""
    for entry in ("ComingSoon", "Message", "Button"):
        (workspace / f"web/src/catalogue/entries/{entry}.tsx").unlink()
    (workspace / REGISTRY).write_text("public enum Catalogue {}\n")
    for name in ("ComingSoonSectionPreview", "MessageInfoPreview"):
        for path in (workspace / ANDROID / "ui").glob("*.kt"):
            path.write_text(path.read_text().replace(name, "Other"))
    text = output(sync(workspace, "--check"))
    assert "web: Message has no catalogue entry" in text
    assert f"{left_out} has no catalogue entry" not in text


def test_ac4_a_primitive_the_app_imports_needs_its_entry(workspace: Path) -> None:
    """AC-4: `button` is imported by `Message`, so `Button` needs an entry."""
    (workspace / "web/src/catalogue/entries/Button.tsx").unlink()
    result = sync(workspace, "--check")
    assert result.returncode == 1
    assert "web: Button has no catalogue entry" in output(result)


def test_ac2_the_web_doc_blocks_are_generated(workspace: Path) -> None:
    """AC-2: `catalogue-docs.ts` holds each web component's doc block by name."""
    assert sync(workspace).returncode == 0
    docs = (workspace / DOCS).read_text()
    assert "export const CATALOGUE_DOCS" in docs
    assert '"ComingSoon"' in docs
    assert COMING_SOON_DOC in docs
    assert "@param props.title - the section's name." in docs
    assert MESSAGE_DOC in docs
    assert "/**" not in docs.split("CATALOGUE_DOCS", 1)[1]


def test_ac2_a_changed_doc_block_makes_the_docs_stale(workspace: Path) -> None:
    """AC-2: after a doc block changes, `--check` fails until the script runs again."""
    assert sync(workspace).returncode == 0
    component = workspace / "web/src/components/ComingSoon.tsx"
    component.write_text(component.read_text().replace(COMING_SOON_DOC, "New rules."))
    stale = sync(workspace, "--check")
    assert stale.returncode == 1
    assert "catalogue-docs.ts is out of date" in output(stale)
    assert sync(workspace).returncode == 0
    assert "New rules." in (workspace / DOCS).read_text()


def test_ac3_tokens_css_forces_white_and_dark_by_data_theme(workspace: Path) -> None:
    """AC-3: `[data-theme]` blocks after the device rule, so they win over it."""
    assert sync(workspace).returncode == 0
    css = (workspace / CSS).read_text()
    device = css.index("@media (prefers-color-scheme: dark)")
    white = css.index('[data-theme="white"]')
    dark = css.index('[data-theme="dark"]')
    assert device < white and device < dark
    white_block = css[white:].split("}", 1)[0]
    dark_block = css[dark:].split("}", 1)[0]
    assert "--surface: #FFFFFF;" in white_block
    assert "color-scheme: light;" in white_block
    assert "--surface: #121614;" in dark_block
    assert "color-scheme: dark;" in dark_block


def test_ac4_the_committed_clients_pass_the_catalogue_check() -> None:
    """AC-1, AC-4: the real workspace has an entry for every UI component."""
    result = subprocess.run(
        [sys.executable, "scripts/sync_contracts.py", "--check"],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, output(result)
