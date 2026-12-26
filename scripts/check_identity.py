#!/usr/bin/env python3
"""Keep the product's identity out of the code (ADR 0013).

The identity lives only in each project's `.env`; `.env.example` carries this product's
values as the example. This check reads the identity variables of every project's
`.env.example`, then reports each tracked file of the given folders that holds one of
those values as a whole word, in any letter case. The package path of an `APP_ID` or
`APP_BUNDLE_ID` (dots as slashes) is reported as well.

Skipped: `.env.example` files, the files of `generated` in `workflow.json` and untracked
files. An identity value equal to a part of the fixed namespace `app.base` is refused,
because every line of code would match it.

    python3 scripts/check_identity.py <folder>...

Prints `file:line: value` per finding and exits 1 when there is one, 0 otherwise.
Requires Python 3.13 or newer.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
IDENTITY = ("APP_ID", "APP_BUNDLE_ID", "APP_DISPLAY_NAME", "COMPOSE_PROJECT_NAME")
PACKAGES = ("APP_ID", "APP_BUNDLE_ID")
NAMESPACE = "app.base"
EXAMPLE = ".env.example"


class IdentityError(Exception):
    """An identity value the check cannot tell apart from the code."""


def projects() -> dict[str, dict[str, object]]:
    """The projects of `workflow.json`, by name."""
    config = json.loads((ROOT / "workflow.json").read_text(encoding="utf-8"))
    found: dict[str, dict[str, object]] = config["projects"]
    return found


def env_values(path: Path) -> dict[str, str]:
    """The `KEY=value` lines of an env file, empty when it does not exist."""
    if not path.is_file():
        return {}
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key.strip()] = value.strip().strip("\"'")
    return values


def forbidden() -> list[str]:
    """Every identity value of the projects' examples, as text and as package path.

    Longest first, so a finding names the most precise value.

    Raises:
        IdentityError: a value is a part of the namespace `app.base`.
    """
    values: set[str] = set()
    for project in projects().values():
        example = env_values(ROOT / str(project["path"]) / EXAMPLE)
        for key in IDENTITY:
            value = example.get(key, "")
            if not value:
                continue
            if value.lower() in NAMESPACE.split(".") or value.lower() == NAMESPACE:
                raise IdentityError(
                    f"{key}={value} in {project['path']}/{EXAMPLE} is part of the code "
                    f"namespace {NAMESPACE}: choose a value of the product's own."
                )
            values.add(value)
            if key in PACKAGES:
                values.add(value.replace(".", "/"))
    return sorted(values, key=len, reverse=True)


def patterns(values: list[str]) -> list[tuple[str, re.Pattern[str]]]:
    """Each value with its whole-word, case-insensitive pattern.

    `acme` matches `acme-web`, `x.acme` and `ACME`, never `acmes` nor `myacme`.
    """
    return [
        (value, re.compile(rf"(?<![A-Za-z0-9]){re.escape(value)}(?![A-Za-z0-9])", re.IGNORECASE))
        for value in values
    ]


def generated_globs(folder: Path) -> list[str]:
    """The `generated` globs of the project whose path is the given folder."""
    resolved = folder.resolve()
    relative = resolved.relative_to(ROOT).as_posix() if resolved != ROOT else "."
    for project in projects().values():
        if str(project["path"]).strip("/") == relative:
            rules = project.get("generated") or []
            return [str(rule["glob"]) for rule in rules]  # type: ignore[attr-defined]
    return []


def tracked(folder: Path) -> list[str]:
    """The files git tracks in the folder, relative to it."""
    result = subprocess.run(
        ["git", "ls-files", "-z"], cwd=folder, capture_output=True, text=True, check=True
    )
    return [name for name in result.stdout.split("\0") if name]


def skipped(name: str, globs: list[str]) -> bool:
    """Whether a tracked file is an env example or a generated file."""
    path = PurePosixPath(name)
    return path.name == EXAMPLE or any(path.full_match(glob) for glob in globs)


def findings(folder: Path, checks: list[tuple[str, re.Pattern[str]]]) -> list[str]:
    """Every `file:line: value` of the folder's tracked files, named from the folder."""
    globs = generated_globs(folder)
    prefix = "" if folder == Path(".") else f"{folder.as_posix().rstrip('/')}/"
    found: list[str] = []
    for name in tracked(folder):
        if skipped(name, globs):
            continue
        path = folder / name
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            for value, pattern in checks:
                if pattern.search(line):
                    found.append(f"{prefix}{name}:{number}: {value}")
                    break
    return found


def main(arguments: list[str]) -> int:
    """Check the folders given as arguments."""
    if not arguments:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        checks = patterns(forbidden())
    except IdentityError as error:
        print(error, file=sys.stderr)
        return 2
    report = [line for folder in arguments for line in findings(Path(folder), checks)]
    for line in report:
        print(line)
    if report:
        print(
            "Product identity in code: read it from the project's .env (ADR 0013).",
            file=sys.stderr,
        )
    return 1 if report else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
