#!/usr/bin/env python3
"""Register the operation manifests of the Android and iOS builds (requirement 0045).

The apps send only the hash of each operation (trusted documents, ADR 0016 section 2),
so the backend they talk to must know their build's operations. `release.py` registers
the store builds; this script registers the current debug builds:

    python3 scripts/register_operations.py local
    python3 scripts/register_operations.py staging

`local` reads `BACKEND_ADMIN_URL` and `OPERATIONS_REGISTRATION_KEY` from `web/.env` (the
local backend, trusting the local mkcert authority when there is one); `staging` reads
`STAGING_ADMIN_URL` and `STAGING_OPERATIONS_REGISTRATION_KEY` from the environment (keep
them in the git-ignored root `.env.release`). Each platform is registered with its
current build number: Android `versionCode`, iOS `CURRENT_PROJECT_VERSION`. Run it again
after changing an operation; registering the same build twice changes nothing.
"""

from __future__ import annotations

import json
import os
import re
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
GRADLE = Path("android/app/build.gradle.kts")
PROJECT = Path("ios/project.yml")
WEB_ENV = Path("web/.env")
REGISTRATION_HEADER = "X-Operations-Registration-Key"
TIMEOUT = 30
STAGING = ("STAGING_ADMIN_URL", "STAGING_OPERATIONS_REGISTRATION_KEY")
# "versionCode = 8" -> "8"
VERSION_CODE = re.compile(r"versionCode = (\d+)")
# "CURRENT_PROJECT_VERSION: 9" -> "9"
PROJECT_VERSION = re.compile(r"CURRENT_PROJECT_VERSION: (\d+)")

REGISTER = """
mutation Register($platform: String!, $version: String!, $manifest: [OperationInput!]!) {
  registerOperations(platform: $platform, version: $version, manifest: $manifest) {
    __typename
    ... on RegisteredOperations { operations newOperations }
    ... on ManifestRefused { code }
  }
}
"""


@dataclass(frozen=True)
class Manifest:
    """Where a platform's build writes its manifest and how to generate it.

    Attributes:
        platform: `android` or `ios`.
        path: the manifest, relative to the workspace.
        how: the command that writes it.
    """

    platform: str
    path: Path
    how: str


MANIFESTS = (
    Manifest(
        "android",
        Path("android/app/build/generated/manifest/operations.json"),
        "cd android && ./gradlew :app:operationsManifest",
    ),
    Manifest(
        "ios",
        Path("ios/Packages/API/operations.json"),
        "cd ios/Packages && ./apollo-ios-cli generate",
    ),
)


class RegistrationError(Exception):
    """A reason to stop with nothing registered, or a refusal of the backend."""


@dataclass(frozen=True)
class Registered:
    """What the backend answered for one build.

    Attributes:
        operations: the operations of the build.
        new: the ones the backend did not know yet.
    """

    operations: int
    new: int


def main(argv: list[str]) -> int:
    """Run the script.

    Args:
        argv: the command line arguments, without the program.

    Returns:
        The exit code.
    """
    if len(argv) != 1 or argv[0] not in ("local", "staging"):
        print("Usage: python3 scripts/register_operations.py local|staging", file=sys.stderr)
        return 2
    target = argv[0]
    try:
        url, key = _destination(target, os.environ, ROOT)
        entries = {manifest.platform: manifest_entries(ROOT, manifest) for manifest in MANIFESTS}
        versions = {
            "android": str(counter(ROOT / GRADLE, VERSION_CODE)),
            "ios": str(counter(ROOT / PROJECT, PROJECT_VERSION)),
        }
        context = _local_context() if target == "local" else None
        for platform, manifest in entries.items():
            result = register(url, key, platform, versions[platform], manifest, context)
            print(
                f"{platform} build {versions[platform]}: {result.operations} operations, "
                f"{result.new} new"
            )
    except RegistrationError as error:
        print(f"Operations not registered: {error}", file=sys.stderr)
        return 1
    return 0


def manifest_entries(root: Path, manifest: Manifest) -> list[dict[str, str]]:
    """The operations of a platform's manifest as `registerOperations` takes them.

    Args:
        root: the workspace.
        manifest: the platform's manifest.

    Returns:
        Hash and text of each operation, in the manifest's order.

    Raises:
        RegistrationError: when the manifest was not generated or does not parse.
    """
    path = root / manifest.path
    if not path.is_file():
        raise RegistrationError(f"{manifest.path} is missing; generate it with `{manifest.how}`")
    try:
        operations = json.loads(path.read_text())["operations"]
        return [{"hash": item["id"], "text": item["body"]} for item in operations]
    except (ValueError, KeyError, TypeError) as error:
        raise RegistrationError(f"{manifest.path} is not an Apollo manifest ({error})") from error


def counter(path: Path, pattern: re.Pattern[str]) -> int:
    """A build counter read from a build file.

    Args:
        path: the build file.
        pattern: the counter's pattern, its number in the first group.

    Returns:
        The counter.

    Raises:
        RegistrationError: when the file has no counter.
    """
    found = pattern.search(path.read_text()) if path.is_file() else None
    if found is None:
        raise RegistrationError(f"no build number in {path.name}")
    return int(found.group(1))


def register(
    url: str,
    key: str,
    platform: str,
    version: str,
    manifest: list[dict[str, str]],
    context: ssl.SSLContext | None = None,
) -> Registered:
    """Register one build's manifest in the backend.

    Args:
        url: the admin GraphQL endpoint.
        key: the registration key.
        platform: `android` or `ios`.
        version: the build number.
        manifest: hash and text of each operation.
        context: the TLS context, or None for the default one.

    Returns:
        The counts the backend answered.

    Raises:
        RegistrationError: when the backend cannot be reached or refuses the manifest.
    """
    request = urllib.request.Request(
        url,
        data=json.dumps(
            {
                "query": REGISTER,
                "variables": {"platform": platform, "version": version, "manifest": manifest},
            }
        ).encode(),
        headers={"Content-Type": "application/json", REGISTRATION_HEADER: key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT, context=context) as response:
            answer: dict[str, Any] = json.loads(response.read())
    except (urllib.error.URLError, OSError, ValueError) as error:
        raise RegistrationError(f"the admin API did not answer ({error})") from error
    result = (answer.get("data") or {}).get("registerOperations") or {}
    if result.get("__typename") != "RegisteredOperations":
        reason = result.get("code") or answer.get("errors") or "no answer"
        raise RegistrationError(f"the backend refused the {platform} manifest: {reason}")
    return Registered(int(result.get("operations", 0)), int(result.get("newOperations", 0)))


def _destination(target: str, environment: os._Environ[str], root: Path) -> tuple[str, str]:
    """The admin URL and registration key of the target backend.

    Args:
        target: `local` or `staging`.
        environment: where the staging variables are read.
        root: the workspace.

    Returns:
        The admin GraphQL endpoint and the registration key.

    Raises:
        RegistrationError: when a value is missing.
    """
    if target == "staging":
        missing = [name for name in STAGING if not environment.get(name)]
        if missing:
            raise RegistrationError("missing " + ", ".join(missing))
        return environment[STAGING[0]], environment[STAGING[1]]
    values = _env_file(root / WEB_ENV)
    wanted = ("BACKEND_ADMIN_URL", "OPERATIONS_REGISTRATION_KEY")
    missing = [name for name in wanted if not values.get(name)]
    if missing:
        raise RegistrationError(f"missing {', '.join(missing)} in {WEB_ENV}")
    return values[wanted[0]], values[wanted[1]]


def _env_file(path: Path) -> dict[str, str]:
    """The `NAME=value` lines of a `.env` file; empty when it does not exist."""
    if not path.is_file():
        return {}
    values = {}
    for line in path.read_text().splitlines():
        name, separator, value = line.partition("=")
        if separator and not name.lstrip().startswith("#"):
            values[name.strip()] = value.strip().strip("'\"")
    return values


def _local_context() -> ssl.SSLContext:
    """The default TLS context plus the local mkcert authority, when mkcert is installed."""
    context = ssl.create_default_context()
    try:
        folder = subprocess.run(
            ["mkcert", "-CAROOT"], capture_output=True, text=True, check=True, timeout=10
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return context
    authority = Path(folder) / "rootCA.pem"
    if authority.is_file():
        context.load_verify_locations(authority)
    return context


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
