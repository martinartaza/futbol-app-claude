"""Tests of requirement 0033: the product's glossary in `glossary.json` and
`scripts/check_identity.py`.

The glossary is read from this repository and from a throwaway copy with a made-up
`glossary.json`. `check_identity.py` runs as a subprocess on a throwaway workspace whose
project folder is its own git repository, as the code projects are.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType

REPO = Path(__file__).resolve().parents[1]
CHECK = REPO / "scripts" / "check_identity.py"


def load_glossary(root: Path) -> ModuleType:
    """Import `scripts/glossary.py` of the given workspace as a fresh module."""
    spec = importlib.util.spec_from_file_location(
        f"glossary_{id(root)}", root / "scripts" / "glossary.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def git(folder: Path, *args: str) -> None:
    """Run a git command quietly in a folder."""
    subprocess.run(["git", *args], cwd=folder, check=True, capture_output=True)


def workspace(tmp_path: Path) -> Path:
    """A throwaway workspace: `scripts/check_identity.py`, a `workflow.json` with one
    generated glob, the `.env.example` of two projects and a git-tracked `backend/`."""
    root = tmp_path / "ws"
    (root / "scripts").mkdir(parents=True)
    shutil.copy(CHECK, root / "scripts" / "check_identity.py")
    config = {
        "projects": {
            "backend": {
                "path": "backend",
                "generated": [{"glob": "gen/*", "generator": "x", "how": "x"}],
            },
            "android": {"path": "android"},
        }
    }
    (root / "workflow.json").write_text(json.dumps(config))
    backend = root / "backend"
    (backend / "gen").mkdir(parents=True)
    (root / "android").mkdir()
    (root / "android" / ".env.example").write_text(
        "APP_ID=com.acme.app\nAPP_DISPLAY_NAME=Acme Play\n"
    )
    (backend / ".env.example").write_text("COMPOSE_PROJECT_NAME=acme\nPOSTGRES_USER=acme\n")
    (backend / "clean.py").write_text("VALUE = 1\n")
    git(backend, "init", "-q")
    return root


def track(root: Path) -> None:
    """Add every file of the throwaway `backend/` to its git index."""
    git(root / "backend", "add", "-A")


def run_check(root: Path, folder: str) -> subprocess.CompletedProcess[str]:
    """Run the workspace's `check_identity.py` on one project folder."""
    return subprocess.run(
        [sys.executable, str(root / "scripts" / "check_identity.py"), folder],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )


def test_ac4_glossary_merges_generic_words_and_the_products_words(tmp_path: Path) -> None:
    """AC-4: GLOSSARY holds the generic words and those of glossary.json."""
    (tmp_path / "scripts").mkdir()
    shutil.copy(REPO / "scripts" / "glossary.py", tmp_path / "scripts" / "glossary.py")
    (tmp_path / "glossary.json").write_text(json.dumps({"torneo": "tournament"}))
    glossary = load_glossary(tmp_path)
    assert glossary.GLOSSARY["torneo"] == "tournament"
    assert glossary.GLOSSARY["usuario"] == "user"
    real = load_glossary(REPO)
    product = json.loads((REPO / "glossary.json").read_text())
    assert not set(product) & set(real.GENERIC)
    for word, english in product.items():
        assert real.GLOSSARY[word] == english


def test_ac5_a_word_in_both_lists_is_an_error(tmp_path: Path) -> None:
    """AC-5: a word in the generic list and in glossary.json raises an error naming it."""
    (tmp_path / "scripts").mkdir()
    shutil.copy(REPO / "scripts" / "glossary.py", tmp_path / "scripts" / "glossary.py")
    (tmp_path / "glossary.json").write_text(
        json.dumps({"usuario": "member", "torneo": "tournament"})
    )
    result = subprocess.run(
        [sys.executable, "-c", "import glossary"],
        cwd=tmp_path / "scripts",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "usuario" in result.stderr


def test_ac6_identity_values_are_reported_in_any_case(tmp_path: Path) -> None:
    """AC-6: identity values and their package path are reported as file:line: value."""
    root = workspace(tmp_path)
    backend = root / "backend"
    (backend / "compose.yml").write_text("services:\n  web:\n    name: ACME\n")
    (backend / "app.kt").write_text('val id = 1\nval x = "com.acme.app"\n')
    (backend / "path.txt").write_text("src/main/java/com/acme/app/Main.kt\n")
    (backend / "title.md").write_text("# acme play\n")
    track(root)
    result = run_check(root, "backend")
    assert result.returncode == 1
    assert "compose.yml:3: acme" in result.stdout.lower()
    assert "app.kt:2: com.acme.app" in result.stdout
    assert "path.txt:1: com/acme/app" in result.stdout
    assert "title.md:1: acme play" in result.stdout.lower()


def test_ac7_env_example_generated_and_untracked_files_are_ignored(tmp_path: Path) -> None:
    """AC-7: .env.example, generated files and untracked files are skipped; exit 0."""
    root = workspace(tmp_path)
    backend = root / "backend"
    (backend / "gen" / "schema.txt").write_text("acme\n")
    track(root)
    (backend / "notes.txt").write_text("acme\n")
    result = run_check(root, "backend")
    assert result.returncode == 0, result.stdout
    assert result.stdout.strip() == ""


def test_ac8_backend_is_clean_and_checked() -> None:
    """AC-8: check_identity.py exits 0 on backend and is one of the backend checks."""
    result = subprocess.run(
        [sys.executable, str(CHECK), "backend"],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    config = json.loads((REPO / "workflow.json").read_text())
    commands = [" ".join(check["command"]) for check in config["projects"]["backend"]["checks"]]
    assert any("check_identity.py" in command for command in commands)
