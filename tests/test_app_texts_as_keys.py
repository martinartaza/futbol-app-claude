"""Tests of requirement 0025 in the workspace: the `plain` key type and the keys of every
text of the apps in `texts/base.json` (ADR 0011 sections 2 and 5).

- AC-1: the contract accepts the type `plain`; `--check` fails, naming the key, when a
  plain value has a mark or more than one paragraph; the real contract holds every key of
  the requirement's table with its `where` and its two values.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from test_component_catalogue import REPO, output, sync
from test_first_text_key import (
    BOLD,
    document,
    failure,
    plain,
    text,
    texts_with,
    variable,
    workspace,
)

__all__ = ["workspace"]

KEY = "navigation.home"
KEYS = {
    "navigation.home": ("Inicio", "Home", "AppShell"),
    "navigation.groups": ("Grupos", "Groups", "AppShell"),
    "navigation.network": ("Contactos", "Contacts", "AppShell"),
    "navigation.feed": ("Novedades", "News", "AppShell"),
    "navigation.profile": ("Perfil", "Profile", "AppShell"),
    "navigation.notifications": ("Notificaciones", "Notifications", "AppShell"),
    "connection-error.message": (
        "No pudimos conectar con el servidor",
        "We could not reach the server",
        "ConnectionError",
    ),
    "connection-error.retry": ("Reintentar", "Try again", "ConnectionError"),
    "update.message": (
        "Hay una versión nueva de la app",
        "A new version of the app is available",
        "UpdateScreen",
    ),
    "update.action": ("Actualizar", "Update", "UpdateScreen"),
    "sign-in.title": ("Ingresar", "Sign in", "SignInScreen"),
    "date-time-picker.title-date": ("Elegí una fecha", "Choose a date", "DateTimePicker"),
    "date-time-picker.title-time": ("Elegí una hora", "Choose a time", "DateTimePicker"),
    "date-time-picker.title-date-time": (
        "Elegí fecha y hora",
        "Choose a date and time",
        "DateTimePicker",
    ),
    "date-time-picker.accept": ("Elegir", "Choose", "DateTimePicker"),
    "date-time-picker.cancel": ("Cancelar", "Cancel", "DateTimePicker"),
    "date-time-picker.time": ("Hora", "Time", "DateTimePicker"),
}


def plain_key(es_ar: dict[str, Any], en: dict[str, Any]) -> dict[str, Any]:
    """A contract with one plain key and the given values."""
    return {
        "keys": {
            KEY: {
                "type": "plain",
                "variables": {},
                "where": "catalogue:AppShell",
                "values": {"es-AR": es_ar, "en": en},
            }
        }
    }


def test_ac1_a_plain_key_generates_and_checks(workspace: Path) -> None:
    """AC-1: a plain key of one paragraph without marks is accepted."""
    texts_with(workspace, plain_key(document(text("Inicio")), document(text("Home"))))

    result = sync(workspace)
    check = sync(workspace, "--check")

    assert result.returncode == 0, output(result)
    assert check.returncode == 0, output(check)


def test_ac1_a_plain_key_with_variables_is_accepted(workspace: Path) -> None:
    """AC-1: a plain value may hold the key's variables."""
    tree = plain_key(
        document(text("Hola, "), variable("name")), document(text("Hi, "), variable("name"))
    )
    tree["keys"][KEY]["variables"] = {"name": "text"}
    texts_with(workspace, tree)

    result = sync(workspace)

    assert result.returncode == 0, output(result)


def test_ac1_a_plain_value_with_a_mark_is_refused(workspace: Path) -> None:
    """AC-1: a plain value has no bold, italic or link."""
    problems = failure(workspace, plain_key(document(text("Inicio", BOLD)), document(text("Home"))))

    assert KEY in problems
    assert "mark" in problems


def test_ac1_a_plain_value_with_two_paragraphs_is_refused(workspace: Path) -> None:
    """AC-1: a plain value is one paragraph."""
    two = {
        "type": "doc",
        "content": [
            {"type": "paragraph", "content": [text("Inicio")]},
            {"type": "paragraph", "content": [text("Otra")]},
        ],
    }

    problems = failure(workspace, plain_key(document(text("Inicio")), two))

    assert KEY in problems
    assert "paragraph" in problems


def test_ac1_the_real_contract_holds_every_text_of_the_apps() -> None:
    """AC-1: every key of the requirement's table, plain, with its `where` and values."""
    keys = json.loads((REPO / "texts" / "base.json").read_text(encoding="utf-8"))["keys"]

    for key, (es_ar, en, entry) in KEYS.items():
        declaration = keys[key]
        assert declaration["type"] == "plain", key
        assert declaration["where"] == f"catalogue:{entry}", key
        assert plain(declaration["values"]["es-AR"]) == es_ar, key
        assert plain(declaration["values"]["en"]) == en, key


def test_ac1_the_real_workspace_checks() -> None:
    """AC-1: the real contract passes `--check`."""
    result = sync(REPO, "--check")

    assert result.returncode == 0, output(result)
