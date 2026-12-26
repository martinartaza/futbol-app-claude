"""Tests of requirement 0022, AC-8: `scripts/release.py <version>` prepares both clients
for a store release.

The script runs in a temporary workspace with copies of the real
`android/app/build.gradle.kts`, `ios/project.yml` and `ios/Config/App.xcconfig`. A fake
admin API runs in a thread on a local port: it answers `signIn`, `release(version)` and
the icon files, and records what it was asked. The generated files live in the
`:release-icons` Android module, the `ReleaseIcons.xcassets` catalogue, the
`ReleaseIcons.xcconfig` build setting and the `ReleaseIcons.swift` map (ADR 0008
section 10).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from collections.abc import Iterator
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[1]
TOKEN = "session-token"
DENSITIES = ("mdpi", "hdpi", "xhdpi", "xxhdpi", "xxxhdpi")
CHRISTMAS = "8a3c1f6e-0000-4000-8000-000000000001"
EASTER = "8a3c1f6e-0000-4000-8000-000000000002"
ICON_A = "1b2c3d4e-0000-4000-8000-00000000000a"
ICON_B = "1b2c3d4e-0000-4000-8000-00000000000b"
GRADLE = Path("android/app/build.gradle.kts")
PROJECT = Path("ios/project.yml")
ANDROID_MODULE = Path("android/release-icons/src/main")
MANIFEST = ANDROID_MODULE / "AndroidManifest.xml"
KOTLIN_MAP = ANDROID_MODULE / "java/app/base/releaseicons/ReleaseIcons.kt"
COLOURS = ANDROID_MODULE / "res/values/release_icons.xml"
CATALOGUE = Path("ios/App/ReleaseIcons.xcassets")
XCCONFIG = Path("ios/Config/ReleaseIcons.xcconfig")
SWIFT_MAP = Path("ios/App/Generated/ReleaseIcons.swift")


def png(label: str) -> bytes:
    """Distinct bytes standing for one PNG file, so a copy can be told from another."""
    return b"\x89PNG\r\n\x1a\n" + label.encode()


def alias(icon_id: str) -> str:
    """The generated name of an icon: `ReleaseIcon` and its id without dashes."""
    return "ReleaseIcon" + icon_id.replace("-", "")


def resource(icon_id: str) -> str:
    """The generated Android resource name of an icon."""
    return "release_icon_" + icon_id.replace("-", "")


@dataclass
class FakeAdmin:
    """What the fake admin API answers and what it was asked."""

    release: dict[str, Any] | None = None
    files: dict[str, bytes] = field(default_factory=dict)
    missing: set[str] = field(default_factory=set)
    asked: list[dict[str, Any]] = field(default_factory=list)
    authorizations: list[str | None] = field(default_factory=list)
    base: str = ""

    def icon(
        self, icon_id: str, background: str, status: str = "READY", monochrome: bool = True
    ) -> dict[str, Any]:
        """An icon as `release(version)` answers it, with its files served by the fake."""
        foreground = []
        monochromes = []
        for density in DENSITIES:
            path = f"/files/{icon_id}/foreground-{density}.png"
            self.files[path] = png(f"{icon_id}-foreground-{density}")
            foreground.append({"density": density, "url": self.base + path})
            if monochrome:
                path = f"/files/{icon_id}/monochrome-{density}.png"
                self.files[path] = png(f"{icon_id}-monochrome-{density}")
                monochromes.append({"density": density, "url": self.base + path})
        self.files[f"/files/{icon_id}/ios.png"] = png(f"{icon_id}-ios")
        return {
            "id": icon_id,
            "background": background,
            "status": status,
            "ios": f"{self.base}/files/{icon_id}/ios.png",
            "androidForeground": foreground,
            "androidMonochrome": monochromes,
        }

    def give(self, version: str, *themes: tuple[str, str, dict[str, Any] | None]) -> None:
        """Make the fake answer one release whose themes are `(id, name, icon)`."""
        self.release = {
            "version": version,
            "themes": [
                {"theme": {"id": theme_id, "name": name}, "icon": icon}
                for theme_id, name, icon in themes
            ],
        }


@pytest.fixture
def admin() -> Iterator[FakeAdmin]:
    """The fake admin API, served on a free local port while the test runs."""
    fake = FakeAdmin()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: Any) -> None:
            """Keep the test output quiet."""

        def answer(self, status: int, body: bytes, content_type: str) -> None:
            """Send one response."""
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self) -> None:
            """The admin GraphQL endpoint: `signIn` and `release`."""
            request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            fake.asked.append(request)
            fake.authorizations.append(self.headers.get("Authorization"))
            if "registerOperations" in request["query"]:
                manifest = request["variables"]["manifest"]
                result = {
                    "__typename": "RegisteredOperations",
                    "operations": len(manifest),
                    "newOperations": 0,
                }
                body = {"data": {"registerOperations": result}}
            elif "signIn" in request["query"]:
                variables = request.get("variables", {})
                signed = variables.get("user") == "dev" and variables.get("password") == "pw"
                result = (
                    {"__typename": "SignedIn", "token": TOKEN}
                    if signed
                    else {"__typename": "SignInRefused", "code": "WRONG_CREDENTIALS"}
                )
                body = {"data": {"signIn": result}}
            else:
                body = {"data": {"release": fake.release}}
            self.answer(200, json.dumps(body).encode(), "application/json")

        def do_GET(self) -> None:
            """The image server: the icon files."""
            if self.path in fake.missing or self.path not in fake.files:
                self.answer(404, b"not found", "text/plain")
                return
            self.answer(200, fake.files[self.path], "image/png")

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    fake.base = f"http://127.0.0.1:{server.server_address[1]}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield fake
    server.shutdown()
    server.server_close()


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    """A workspace with the scripts and copies of the real client build files."""
    shutil.copytree(REPO / "scripts", tmp_path / "scripts")
    for relative in (GRADLE, PROJECT, Path("ios/Config/App.xcconfig")):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / relative, target)
    body = "query Health { health { status } }"
    manifest = json.dumps(
        {
            "format": "apollo-persisted-query-manifest",
            "version": 1,
            "operations": [
                {
                    "id": hashlib.sha256(body.encode()).hexdigest(),
                    "body": body,
                    "name": "Health",
                    "type": "query",
                }
            ],
        }
    )
    for relative in (
        Path("android/app/build/generated/manifest/operations.json"),
        Path("ios/Packages/API/operations.json"),
    ):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(manifest)
    return tmp_path


def run(
    workspace: Path, admin: FakeAdmin, *args: str, password: str = "pw"
) -> subprocess.CompletedProcess[str]:
    """Run the release script in the workspace against the fake admin API."""
    env = {
        **os.environ,
        "RELEASE_ADMIN_URL": f"{admin.base}/secret/graphql",
        "RELEASE_ADMIN_USER": "dev",
        "RELEASE_ADMIN_PASSWORD": password,
        "OPERATIONS_REGISTRATION_KEY": "registration-key",
    }
    return subprocess.run(
        [sys.executable, "scripts/release.py", *args],
        cwd=workspace,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


def output(result: subprocess.CompletedProcess[str]) -> str:
    """Everything the script printed."""
    return result.stdout + result.stderr


def snapshot(workspace: Path) -> dict[str, str]:
    """A digest of every file under `android/` and `ios/`, to tell a change."""
    found = {}
    for root in ("android", "ios"):
        for path in sorted((workspace / root).rglob("*")):
            if path.is_file():
                found[str(path.relative_to(workspace))] = hashlib.sha256(
                    path.read_bytes()
                ).hexdigest()
    return found


def gradle_versions(workspace: Path) -> tuple[int, str]:
    """Android `versionCode` and `versionName`."""
    source = (workspace / GRADLE).read_text()
    code = re.search(r"versionCode = (\d+)", source)
    name = re.search(r'versionName = "([^"]+)"', source)
    assert code and name
    return int(code.group(1)), name.group(1)


def project_versions(workspace: Path) -> tuple[int, str]:
    """iOS `CURRENT_PROJECT_VERSION` and `MARKETING_VERSION`."""
    source = (workspace / PROJECT).read_text()
    build = re.search(r"CURRENT_PROJECT_VERSION: (\d+)", source)
    marketing = re.search(r"MARKETING_VERSION: (\S+)", source)
    assert build and marketing
    return int(build.group(1)), marketing.group(1)


def set_counters(workspace: Path, android: int, ios: int) -> None:
    """Write the two build counters by hand, to start from known values."""
    gradle = workspace / GRADLE
    gradle.write_text(re.sub(r"versionCode = \d+", f"versionCode = {android}", gradle.read_text()))
    project = workspace / PROJECT
    project.write_text(
        re.sub(
            r"CURRENT_PROJECT_VERSION: \d+", f"CURRENT_PROJECT_VERSION: {ios}", project.read_text()
        )
    )


def with_two_icons(admin: FakeAdmin) -> None:
    """Release 1.2.0: Christmas with a transparent icon, Easter with an opaque one."""
    admin.give(
        "1.2.0",
        (CHRISTMAS, "Navidad", admin.icon(ICON_A, "#AA0000")),
        (EASTER, "Pascua", admin.icon(ICON_B, "#00AA00", monochrome=False)),
        ("8a3c1f6e-0000-4000-8000-000000000003", "Sin ícono", None),
    )


def test_ac8_sets_both_version_names_and_one_counter_above_the_higher(
    workspace: Path, admin: FakeAdmin
) -> None:
    """AC-8: `versionName` and `MARKETING_VERSION` get the version; both counters become one
    above the higher of the two."""
    set_counters(workspace, android=8, ios=11)
    admin.give("1.2.0")

    result = run(workspace, admin, "1.2.0")

    assert result.returncode == 0, output(result)
    assert gradle_versions(workspace) == (12, "1.2.0")
    assert project_versions(workspace) == (12, "1.2.0")


def test_ac8_signs_in_and_asks_for_the_release_with_the_session(
    workspace: Path, admin: FakeAdmin
) -> None:
    """AC-8: it signs in with the environment's credentials and asks for its version."""
    admin.give("1.2.0")

    assert run(workspace, admin, "1.2.0").returncode == 0

    assert "signIn" in admin.asked[0]["query"]
    assert admin.asked[0]["variables"] == {"user": "dev", "password": "pw"}
    assert "release" in admin.asked[1]["query"]
    assert admin.asked[1]["variables"] == {"version": "1.2.0"}
    assert admin.authorizations[1] == f"Bearer {TOKEN}"


def test_ac8_generates_one_disabled_alias_per_icon_on_the_main_activity(
    workspace: Path, admin: FakeAdmin
) -> None:
    """AC-8: the module's manifest has one disabled launcher alias per icon."""
    with_two_icons(admin)

    assert run(workspace, admin, "1.2.0").returncode == 0, "script failed"

    manifest = (workspace / MANIFEST).read_text()
    aliases = re.findall(r"<activity-alias(.*?)</activity-alias>", manifest, re.DOTALL)
    assert len(aliases) == 2
    for icon_id, block in zip((ICON_A, ICON_B), aliases, strict=True):
        assert f'android:name="app.base.{alias(icon_id)}"' in block
        assert 'android:targetActivity="app.base.MainActivity"' in block
        assert 'android:enabled="false"' in block
        assert 'android:exported="true"' in block
        assert f'android:icon="@mipmap/{resource(icon_id)}"' in block
        assert "android.intent.action.MAIN" in block
        assert "android.intent.category.LAUNCHER" in block


def test_ac8_copies_the_android_layers_and_writes_the_adaptive_icons(
    workspace: Path, admin: FakeAdmin
) -> None:
    """AC-8: foregrounds and monochromes per density, as downloaded; the background colour;
    an adaptive icon with a monochrome layer only when the icon has one."""
    with_two_icons(admin)

    assert run(workspace, admin, "1.2.0").returncode == 0

    res = workspace / ANDROID_MODULE / "res"
    for density in DENSITIES:
        folder = res / f"mipmap-{density}"
        assert (folder / f"{resource(ICON_A)}_foreground.png").read_bytes() == png(
            f"{ICON_A}-foreground-{density}"
        )
        assert (folder / f"{resource(ICON_A)}_monochrome.png").read_bytes() == png(
            f"{ICON_A}-monochrome-{density}"
        )
        assert (folder / f"{resource(ICON_B)}_foreground.png").is_file()
        assert not (folder / f"{resource(ICON_B)}_monochrome.png").exists()
    colours = (workspace / COLOURS).read_text()
    assert f'<color name="{resource(ICON_A)}_background">#AA0000</color>' in colours
    assert f'<color name="{resource(ICON_B)}_background">#00AA00</color>' in colours
    adaptive_a = (res / "mipmap-anydpi-v26" / f"{resource(ICON_A)}.xml").read_text()
    assert "<adaptive-icon" in adaptive_a
    assert f'android:drawable="@color/{resource(ICON_A)}_background"' in adaptive_a
    assert f'android:drawable="@mipmap/{resource(ICON_A)}_foreground"' in adaptive_a
    assert f'<monochrome android:drawable="@mipmap/{resource(ICON_A)}_monochrome"' in adaptive_a
    adaptive_b = (res / "mipmap-anydpi-v26" / f"{resource(ICON_B)}.xml").read_text()
    assert "<monochrome" not in adaptive_b


def test_ac8_writes_the_kotlin_map_from_theme_to_alias(workspace: Path, admin: FakeAdmin) -> None:
    """AC-8: `ReleaseIcons.aliasByTheme` maps each theme with an icon to its alias."""
    with_two_icons(admin)

    assert run(workspace, admin, "1.2.0").returncode == 0

    source = (workspace / KOTLIN_MAP).read_text()
    assert source.startswith("// Generated by scripts/release.py")
    assert "package app.base.releaseicons" in source
    assert "object ReleaseIcons" in source
    assert "val aliasByTheme: Map<String, String>" in source
    assert f'"{CHRISTMAS}" to "app.base.{alias(ICON_A)}"' in source
    assert f'"{EASTER}" to "app.base.{alias(ICON_B)}"' in source
    assert "000000000003" not in source


def test_ac8_writes_one_ios_alternate_icon_set_per_icon(workspace: Path, admin: FakeAdmin) -> None:
    """AC-8: one app icon set per icon with its 1024 px PNG, as downloaded."""
    with_two_icons(admin)

    assert run(workspace, admin, "1.2.0").returncode == 0

    catalogue = workspace / CATALOGUE
    assert json.loads((catalogue / "Contents.json").read_text())["info"]["author"] == "xcode"
    for icon_id in (ICON_A, ICON_B):
        folder = catalogue / f"{alias(icon_id)}.appiconset"
        contents = json.loads((folder / "Contents.json").read_text())
        [image] = contents["images"]
        assert image["idiom"] == "universal"
        assert image["platform"] == "ios"
        assert image["size"] == "1024x1024"
        assert (folder / image["filename"]).read_bytes() == png(f"{icon_id}-ios")


def test_ac8_writes_the_ios_build_setting_and_swift_map(workspace: Path, admin: FakeAdmin) -> None:
    """AC-8: the build setting names the alternate icons; `ReleaseIcons.iconByTheme` maps
    each theme to its icon name."""
    with_two_icons(admin)

    assert run(workspace, admin, "1.2.0").returncode == 0

    setting = (workspace / XCCONFIG).read_text()
    assert (
        f"ASSETCATALOG_COMPILER_ALTERNATE_APPICON_NAMES = {alias(ICON_A)} {alias(ICON_B)}"
        in setting
    )
    source = (workspace / SWIFT_MAP).read_text()
    assert source.startswith("// Generated by scripts/release.py")
    assert "enum ReleaseIcons" in source
    assert "static let iconByTheme: [String: String]" in source
    assert f'"{CHRISTMAS}": "{alias(ICON_A)}"' in source
    assert f'"{EASTER}": "{alias(ICON_B)}"' in source


def test_ac8_a_release_without_icons_generates_empty_maps(
    workspace: Path, admin: FakeAdmin
) -> None:
    """AC-8: no icons → no aliases, no icon sets, no alternate names, empty maps."""
    admin.give("1.2.0", (CHRISTMAS, "Navidad", None))

    assert run(workspace, admin, "1.2.0").returncode == 0

    assert "<activity-alias" not in (workspace / MANIFEST).read_text()
    assert "emptyMap()" in (workspace / KOTLIN_MAP).read_text()
    assert list((workspace / CATALOGUE).glob("*.appiconset")) == []
    setting = (workspace / XCCONFIG).read_text()
    assert re.search(r"ASSETCATALOG_COMPILER_ALTERNATE_APPICON_NAMES =\s*$", setting, re.M)
    assert "[:]" in (workspace / SWIFT_MAP).read_text()


def test_ac8_a_new_run_replaces_every_file_of_the_previous_one(
    workspace: Path, admin: FakeAdmin
) -> None:
    """AC-8: the files of icons no longer in the release are removed."""
    with_two_icons(admin)
    assert run(workspace, admin, "1.2.0").returncode == 0
    admin.give("1.3.0", (EASTER, "Pascua", admin.icon(ICON_B, "#00AA00", monochrome=False)))

    assert run(workspace, admin, "1.3.0").returncode == 0

    module = workspace / ANDROID_MODULE
    assert list(module.rglob(f"{resource(ICON_A)}*")) == []
    assert alias(ICON_A) not in (workspace / MANIFEST).read_text()
    assert not (workspace / CATALOGUE / f"{alias(ICON_A)}.appiconset").exists()
    assert (workspace / CATALOGUE / f"{alias(ICON_B)}.appiconset").is_dir()
    assert CHRISTMAS not in (workspace / SWIFT_MAP).read_text()


def test_ac8_prints_what_it_wrote(workspace: Path, admin: FakeAdmin) -> None:
    """AC-8: the output names the version, the counter and the generated files."""
    with_two_icons(admin)

    result = run(workspace, admin, "1.2.0")

    printed = output(result)
    assert "1.2.0" in printed
    assert str(GRADLE) in printed
    assert str(PROJECT) in printed
    assert str(MANIFEST) in printed
    assert str(SWIFT_MAP) in printed


def test_ac8_a_missing_release_changes_nothing(workspace: Path, admin: FakeAdmin) -> None:
    """AC-8: a version the backend does not have is refused, with nothing written."""
    before = snapshot(workspace)

    result = run(workspace, admin, "1.2.0")

    assert result.returncode != 0
    assert "1.2.0" in output(result)
    assert snapshot(workspace) == before


def test_ac8_an_icon_not_ready_changes_nothing(workspace: Path, admin: FakeAdmin) -> None:
    """AC-8: an icon still `PROCESSING` is refused, naming its theme, with nothing written."""
    admin.give("1.2.0", (CHRISTMAS, "Navidad", admin.icon(ICON_A, "#AA0000", "PROCESSING")))
    before = snapshot(workspace)

    result = run(workspace, admin, "1.2.0")

    assert result.returncode != 0
    assert "Navidad" in output(result)
    assert snapshot(workspace) == before


def test_ac8_a_failed_download_changes_nothing(workspace: Path, admin: FakeAdmin) -> None:
    """AC-8: one file that cannot be downloaded refuses the run, with nothing written, even
    over the files of a previous run."""
    with_two_icons(admin)
    assert run(workspace, admin, "1.2.0").returncode == 0
    before = snapshot(workspace)
    admin.missing.add(f"/files/{ICON_B}/ios.png")

    result = run(workspace, admin, "1.2.0")

    assert result.returncode != 0
    assert "ios.png" in output(result)
    assert snapshot(workspace) == before


def test_ac8_wrong_credentials_or_missing_environment_change_nothing(
    workspace: Path, admin: FakeAdmin
) -> None:
    """AC-8: a refused sign-in or a missing variable stops the run with its reason."""
    admin.give("1.2.0")
    before = snapshot(workspace)

    refused = run(workspace, admin, "1.2.0", password="wrong")
    env = {key: value for key, value in os.environ.items() if not key.startswith("RELEASE_")}
    missing = subprocess.run(
        [sys.executable, "scripts/release.py", "1.2.0"],
        cwd=workspace,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert refused.returncode != 0
    assert missing.returncode != 0
    assert "RELEASE_ADMIN_URL" in output(missing)
    assert snapshot(workspace) == before


def test_ac8_the_generated_files_are_declared_in_workflow() -> None:
    """AC-8: `workflow.json` lists every file the script writes as `generated`."""
    projects = json.loads((REPO / "workflow.json").read_text())["projects"]
    android = {entry["glob"] for entry in projects["android"]["generated"]}
    ios = {entry["glob"] for entry in projects["ios"]["generated"]}

    assert "release-icons/src/main/**" in android
    assert {
        "App/ReleaseIcons.xcassets/**",
        "Config/ReleaseIcons.xcconfig",
        "App/Generated/ReleaseIcons.swift",
    } <= ios
