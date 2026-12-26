"""Tests of requirement 0036: the web compose project is named from `web/.env` and the
web project holds no product name.

Each compose test copies `web/docker-compose.yml` into a temporary folder with a made-up
`.env` and reads what `docker compose config` resolves.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
WEB = REPO / "web"
ENV = {
    "WEB_HOST": "example.test",
    "BACKEND_HOST": "api.example.test",
    "MKCERT_CA_DIR": "/tmp",
}


def resolve(tmp_path: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    """Run `docker compose config` on a copy of the web compose file with the given `.env`."""
    shutil.copy(WEB / "docker-compose.yml", tmp_path / "docker-compose.yml")
    (tmp_path / ".env").write_text("".join(f"{key}={value}\n" for key, value in env.items()))
    environment = {
        key: value for key, value in os.environ.items() if not key.startswith("COMPOSE_")
    }
    return subprocess.run(
        ["docker", "compose", "config", "--format", "json"],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )


def env_of(path: Path) -> dict[str, str]:
    """The `KEY=value` lines of an env file."""
    pairs = (
        line.split("=", 1)
        for line in path.read_text().splitlines()
        if line.strip() and not line.startswith("#") and "=" in line
    )
    return {key.strip(): value.strip() for key, value in pairs}


def test_ac1_project_and_router_are_named_from_env(tmp_path: Path) -> None:
    """AC-1: the project, router and service take COMPOSE_PROJECT_NAME."""
    result = resolve(tmp_path, {**ENV, "COMPOSE_PROJECT_NAME": "example-web"})
    assert result.returncode == 0, result.stderr
    resolved = json.loads(result.stdout)
    assert resolved["name"] == "example-web"
    labels = resolved["services"]["web"]["labels"]
    assert labels["traefik.http.routers.example-web.rule"] == "Host(`example.test`)"
    assert labels["traefik.http.routers.example-web.entrypoints"] == "websecure"
    assert labels["traefik.http.services.example-web.loadbalancer.server.port"] == "3000"
    routers = {key.split(".")[3] for key in labels if key.startswith("traefik.http.routers.")}
    assert routers == {"example-web"}


def test_ac2_missing_project_name_stops_compose(tmp_path: Path) -> None:
    """AC-2: without COMPOSE_PROJECT_NAME, Compose fails and says to copy .env.example."""
    result = resolve(tmp_path, ENV)
    assert result.returncode != 0
    assert "copy .env.example to .env" in result.stderr


def test_ac3_env_example_names_a_project_apart_from_the_backend() -> None:
    """AC-3: web/.env.example has its own COMPOSE_PROJECT_NAME, not the backend's."""
    web = env_of(WEB / ".env.example").get("COMPOSE_PROJECT_NAME")
    backend = env_of(REPO / "backend" / ".env.example").get("COMPOSE_PROJECT_NAME")
    assert web
    assert web != backend


def test_ac4_web_is_clean_and_checked() -> None:
    """AC-4: check_identity.py exits 0 on web and is one of the web checks."""
    result = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "check_identity.py"), "web"],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout
    config = json.loads((REPO / "workflow.json").read_text())
    commands = [" ".join(item["command"]) for item in config["projects"]["web"]["checks"]]
    assert any("check_identity.py" in command for command in commands)
