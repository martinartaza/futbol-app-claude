"""Tests of requirement 0045, AC-12: the store builds and the debug builds register the
operation manifests of Android and iOS in the backend (ADR 0016 section 2).

`scripts/release.py <version>` registers both manifests with the release's build
counter, and `scripts/register_operations.py local|staging` registers the current debug
build: `local` reads the backend's admin URL and registration key from `web/.env`,
`staging` from `STAGING_ADMIN_URL` and `STAGING_OPERATIONS_REGISTRATION_KEY`. The
scripts run in a temporary workspace with copies of the real build files and two small
manifests in Apollo's format; a fake admin API on a local port answers and records.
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
GRADLE = Path("android/app/build.gradle.kts")
PROJECT = Path("ios/project.yml")
ANDROID_MANIFEST = Path("android/app/build/generated/manifest/operations.json")
IOS_MANIFEST = Path("ios/Packages/API/operations.json")
KEY = "registration-key"
STAGING_KEY = "staging-registration-key"
TOKEN = "session-token"


def apollo_manifest(*bodies: str) -> str:
    """A manifest in Apollo's persisted query format with one operation per body."""
    operations = [
        {
            "id": hashlib.sha256(body.encode()).hexdigest(),
            "body": body,
            "name": re.findall(r"\w+", body)[1],
            "type": re.findall(r"\w+", body)[0],
        }
        for body in bodies
    ]
    return json.dumps(
        {"format": "apollo-persisted-query-manifest", "version": 1, "operations": operations}
    )


ANDROID_BODIES = ("query Health { health { status } }", "query Me { me { id } }")
IOS_BODIES = ("query Health { health { __typename status } }",)


@dataclass
class FakeAdmin:
    """What the fake admin API answers and what it was asked."""

    refuse: bool = False
    registrations: list[dict[str, Any]] = field(default_factory=list)
    keys: list[str | None] = field(default_factory=list)
    paths: list[str] = field(default_factory=list)
    base: str = ""


@pytest.fixture
def admin() -> Iterator[FakeAdmin]:
    """The fake admin API: `signIn`, `release(version)` and `registerOperations`."""
    fake = FakeAdmin()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: Any) -> None:
            """Keep the test output quiet."""

        def do_POST(self) -> None:
            """Answer one admin GraphQL request."""
            request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            query = request["query"]
            if "registerOperations" in query:
                fake.registrations.append(request["variables"])
                fake.keys.append(self.headers.get("X-Operations-Registration-Key"))
                fake.paths.append(self.path)
                result = (
                    {"__typename": "ManifestRefused", "code": "HASH_MISMATCH"}
                    if fake.refuse
                    else {
                        "__typename": "RegisteredOperations",
                        "operations": len(request["variables"]["manifest"]),
                        "newOperations": len(request["variables"]["manifest"]),
                    }
                )
                body = {"data": {"registerOperations": result}}
            elif "signIn" in query:
                body = {"data": {"signIn": {"__typename": "SignedIn", "token": TOKEN}}}
            else:
                version = request["variables"]["version"]
                body = {"data": {"release": {"version": version, "themes": []}}}
            payload = json.dumps(body).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    fake.base = f"http://127.0.0.1:{server.server_address[1]}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield fake
    server.shutdown()
    server.server_close()


@pytest.fixture
def workspace(tmp_path: Path, admin: FakeAdmin) -> Path:
    """A workspace with the scripts, the client build files, both manifests and a
    `web/.env` pointing at the fake admin API."""
    shutil.copytree(REPO / "scripts", tmp_path / "scripts")
    for relative in (GRADLE, PROJECT, Path("ios/Config/App.xcconfig")):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / relative, target)
    write(tmp_path / ANDROID_MANIFEST, apollo_manifest(*ANDROID_BODIES))
    write(tmp_path / IOS_MANIFEST, apollo_manifest(*IOS_BODIES))
    write(
        tmp_path / "web/.env",
        f"BACKEND_ADMIN_URL={admin.base}/local-secret/graphql\nOPERATIONS_REGISTRATION_KEY={KEY}\n",
    )
    set_counters(tmp_path, android=8, ios=11)
    return tmp_path


def write(path: Path, text: str) -> None:
    """Write `text`, creating the folders."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def set_counters(workspace: Path, android: int, ios: int) -> None:
    """Write the two build counters, to start from known values."""
    gradle = workspace / GRADLE
    gradle.write_text(re.sub(r"versionCode = \d+", f"versionCode = {android}", gradle.read_text()))
    project = workspace / PROJECT
    project.write_text(
        re.sub(
            r"CURRENT_PROJECT_VERSION: \d+", f"CURRENT_PROJECT_VERSION: {ios}", project.read_text()
        )
    )


def run(
    workspace: Path, script: str, *args: str, **environment: str
) -> subprocess.CompletedProcess[str]:
    """Run one script of the workspace with `environment` over a clean one."""
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("RELEASE_", "STAGING_", "OPERATIONS_"))
    }
    return subprocess.run(
        [sys.executable, f"scripts/{script}", *args],
        cwd=workspace,
        env={**env, **environment},
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


def release(workspace: Path, admin: FakeAdmin, **extra: str) -> subprocess.CompletedProcess[str]:
    """Run `release.py 1.2.0` with the release environment and the registration key."""
    environment = {
        "RELEASE_ADMIN_URL": f"{admin.base}/secret/graphql",
        "RELEASE_ADMIN_USER": "dev",
        "RELEASE_ADMIN_PASSWORD": "pw",
        "OPERATIONS_REGISTRATION_KEY": KEY,
        **extra,
    }
    return run(workspace, "release.py", "1.2.0", **environment)


def output(result: subprocess.CompletedProcess[str]) -> str:
    """Everything the script printed."""
    return result.stdout + result.stderr


def entries(*bodies: str) -> list[dict[str, str]]:
    """The manifest as `registerOperations` takes it."""
    return [{"hash": hashlib.sha256(body.encode()).hexdigest(), "text": body} for body in bodies]


def by_platform(admin: FakeAdmin) -> dict[str, dict[str, Any]]:
    """The registrations the fake received, by platform."""
    return {registration["platform"]: registration for registration in admin.registrations}


def build_files(workspace: Path) -> tuple[str, str]:
    """The Android and iOS build files, to tell a change."""
    return (workspace / GRADLE).read_text(), (workspace / PROJECT).read_text()


def test_ac12_release_registers_both_manifests_with_the_build_counter(
    workspace: Path, admin: FakeAdmin
) -> None:
    """AC-12: the store build of each platform is registered with the release's counter,
    one above the higher of the two, and the registration key."""
    result = release(workspace, admin)

    assert result.returncode == 0, output(result)
    registered = by_platform(admin)
    assert set(registered) == {"android", "ios"}
    assert registered["android"]["version"] == "12"
    assert registered["ios"]["version"] == "12"
    assert registered["android"]["manifest"] == entries(*ANDROID_BODIES)
    assert registered["ios"]["manifest"] == entries(*IOS_BODIES)
    assert admin.keys == [KEY, KEY]
    assert set(admin.paths) == {"/secret/graphql"}


def test_ac12_release_without_the_registration_key_changes_nothing(
    workspace: Path, admin: FakeAdmin
) -> None:
    """AC-12: without `OPERATIONS_REGISTRATION_KEY` nothing is registered or written."""
    before = build_files(workspace)

    result = release(workspace, admin, OPERATIONS_REGISTRATION_KEY="")

    assert result.returncode == 1
    assert "OPERATIONS_REGISTRATION_KEY" in output(result)
    assert admin.registrations == []
    assert build_files(workspace) == before


@pytest.mark.parametrize("manifest", [ANDROID_MANIFEST, IOS_MANIFEST])
def test_ac12_release_without_a_manifest_changes_nothing(
    workspace: Path, admin: FakeAdmin, manifest: Path
) -> None:
    """AC-12: a manifest not generated yet stops the run and names it."""
    (workspace / manifest).unlink()
    before = build_files(workspace)

    result = release(workspace, admin)

    assert result.returncode == 1
    assert str(manifest) in output(result)
    assert admin.registrations == []
    assert build_files(workspace) == before


def test_ac12_release_with_a_refused_manifest_changes_nothing(
    workspace: Path, admin: FakeAdmin
) -> None:
    """AC-12: a manifest the backend refuses stops the run with its code."""
    admin.refuse = True
    before = build_files(workspace)

    result = release(workspace, admin)

    assert result.returncode == 1
    assert "HASH_MISMATCH" in output(result)
    assert build_files(workspace) == before


def test_ac12_register_local_uses_the_web_env_and_the_current_counters(
    workspace: Path, admin: FakeAdmin
) -> None:
    """AC-12: `local` registers the debug builds in the local backend, each with its own
    current build number, and prints the counts."""
    result = run(workspace, "register_operations.py", "local")

    assert result.returncode == 0, output(result)
    registered = by_platform(admin)
    assert registered["android"]["version"] == "8"
    assert registered["ios"]["version"] == "11"
    assert registered["android"]["manifest"] == entries(*ANDROID_BODIES)
    assert registered["ios"]["manifest"] == entries(*IOS_BODIES)
    assert admin.keys == [KEY, KEY]
    assert set(admin.paths) == {"/local-secret/graphql"}
    assert "android" in result.stdout and "ios" in result.stdout


def test_ac12_register_staging_uses_the_staging_environment(
    workspace: Path, admin: FakeAdmin
) -> None:
    """AC-12: `staging` registers in the backend of `STAGING_ADMIN_URL` with
    `STAGING_OPERATIONS_REGISTRATION_KEY`."""
    result = run(
        workspace,
        "register_operations.py",
        "staging",
        STAGING_ADMIN_URL=f"{admin.base}/staging-secret/graphql",
        STAGING_OPERATIONS_REGISTRATION_KEY=STAGING_KEY,
    )

    assert result.returncode == 0, output(result)
    assert set(by_platform(admin)) == {"android", "ios"}
    assert admin.keys == [STAGING_KEY, STAGING_KEY]
    assert set(admin.paths) == {"/staging-secret/graphql"}


def test_ac12_register_staging_without_its_environment_names_what_is_missing(
    workspace: Path, admin: FakeAdmin
) -> None:
    """AC-12: a missing staging variable is named and nothing is registered."""
    result = run(workspace, "register_operations.py", "staging")

    assert result.returncode == 1
    assert "STAGING_ADMIN_URL" in output(result)
    assert "STAGING_OPERATIONS_REGISTRATION_KEY" in output(result)
    assert admin.registrations == []


def test_ac12_register_without_a_manifest_names_it(workspace: Path, admin: FakeAdmin) -> None:
    """AC-12: a manifest not generated yet is named and nothing is registered."""
    (workspace / IOS_MANIFEST).unlink()

    result = run(workspace, "register_operations.py", "local")

    assert result.returncode == 1
    assert str(IOS_MANIFEST) in output(result)
    assert admin.registrations == []


def test_ac12_register_with_a_refused_manifest_fails(workspace: Path, admin: FakeAdmin) -> None:
    """AC-12: a refusal of the backend is reported with its code."""
    admin.refuse = True

    result = run(workspace, "register_operations.py", "local")

    assert result.returncode == 1
    assert "HASH_MISMATCH" in output(result)


@pytest.mark.parametrize("args", [(), ("production",)])
def test_ac12_register_needs_local_or_staging(
    workspace: Path, admin: FakeAdmin, args: tuple[str, ...]
) -> None:
    """AC-12: without `local` or `staging` it prints the usage."""
    result = run(workspace, "register_operations.py", *args)

    assert result.returncode == 2
    assert "local|staging" in output(result)
    assert admin.registrations == []
