"""Tests of requirement 0034: the Android build reads its identity from `android/.env`,
and the scripts write into the fixed namespace `app.base`.

Gradle runs against the real `android/` project with `-PenvFile` pointing at a made-up
file; the scripts are checked on this repository and on `release.py`'s own renderers.
"""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
from types import ModuleType

REPO = Path(__file__).resolve().parents[1]
ANDROID = REPO / "android"
BASE = ANDROID / "app" / "src" / "main" / "java" / "app" / "base"
SOURCES = ANDROID / "app" / "src" / "main" / "java"
GRADLE_TIMEOUT = 600
# "com.example.app" -> match; "app" -> no match; "Com.X" -> no match
APPLICATION_ID = re.compile(r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+")


def gradle(*args: str) -> subprocess.CompletedProcess[str]:
    """Run the Android Gradle wrapper quietly with the given arguments."""
    return subprocess.run(
        ["./gradlew", "--quiet", ":app:help", *args],
        cwd=ANDROID,
        capture_output=True,
        text=True,
        timeout=GRADLE_TIMEOUT,
        check=False,
    )


def load(name: str) -> ModuleType:
    """Import one script of `scripts/` as a fresh module."""
    sys.path.insert(0, str(REPO / "scripts"))
    spec = importlib.util.spec_from_file_location(f"{name}_0034", REPO / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_ac5_missing_env_file_stops_gradle(tmp_path: Path) -> None:
    """AC-5: a missing .env stops Gradle and says to copy .env.example."""
    result = gradle(f"-PenvFile={tmp_path / 'missing.env'}")
    assert result.returncode != 0
    assert "copy .env.example to .env" in result.stdout + result.stderr


def test_ac5_missing_app_id_is_named(tmp_path: Path) -> None:
    """AC-5: a .env without APP_ID stops Gradle naming APP_ID."""
    env = tmp_path / "partial.env"
    env.write_text("APP_DISPLAY_NAME=Example\nBACKEND_URL=https://api.example.test/graphql\n")
    result = gradle(f"-PenvFile={env}")
    assert result.returncode != 0
    output = result.stdout + result.stderr
    assert "APP_ID" in output
    assert "copy .env.example to .env" in output


def test_ac6_generated_tokens_and_texts_live_under_app_base() -> None:
    """AC-6: sync_contracts.py and texts.py write under app/base/ui and pass --check."""
    assert (BASE / "ui" / "theme" / "generated" / "Tokens.kt").is_file()
    assert (BASE / "ui" / "text" / "generated" / "Texts.kt").is_file()
    assert sorted(child.name for child in SOURCES.iterdir()) == ["app"]
    result = subprocess.run(
        [sys.executable, "scripts/sync_contracts.py", "--check"],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert load("sync_contracts").ANDROID_PACKAGE == "app.base.ui.theme.generated"
    assert load("texts").ANDROID_PACKAGE == "app.base.ui.text.generated"


def test_ac6_release_aliases_follow_the_namespace() -> None:
    """AC-6: release.py writes aliases under app.base targeting app.base.MainActivity."""
    release = load("release")
    icon = release.Icon(
        id="7639409d-edd7-4178-ac4c-0818d8b4ccb5",
        background="#000000",
        foreground={},
        monochrome={},
        ios=b"",
    )
    manifest = release._manifest([icon])
    assert f'android:name="app.base.{icon.alias}"' in manifest
    assert 'android:targetActivity="app.base.MainActivity"' in manifest
    source = release._kotlin_map({"christmas": icon})
    assert "package app.base.releaseicons" in source
    assert f'"christmas" to "app.base.{icon.alias}"' in source


def test_ac7_env_example_gitignore_and_check() -> None:
    """AC-7: .env.example has its variables (0047 added the web hosts), .env is ignored.

    The identity check is clean too.
    """
    example = dict(
        line.split("=", 1)
        for line in (ANDROID / ".env.example").read_text().splitlines()
        if line and not line.startswith("#")
    )
    assert set(example) == {
        "APP_ID",
        "APP_DISPLAY_NAME",
        "BACKEND_URL",
        "BACKEND_URL_RELEASE",
        "WEB_HOST",
        "WEB_HOST_RELEASE",
    }
    assert APPLICATION_ID.fullmatch(example["APP_ID"])
    assert example["APP_DISPLAY_NAME"].strip()
    ignored = subprocess.run(["git", "check-ignore", "-q", ".env"], cwd=ANDROID, check=False)
    assert ignored.returncode == 0
    check = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "check_identity.py"), "android"],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )
    assert check.returncode == 0, check.stdout
    config = json.loads((REPO / "workflow.json").read_text())
    commands = [" ".join(item["command"]) for item in config["projects"]["android"]["checks"]]
    assert any("check_identity.py" in command for command in commands)
