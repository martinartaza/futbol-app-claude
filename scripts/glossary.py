"""Domain glossary: the one English name of every Spanish business term.

`check_language.py` reports an identifier built from a Spanish word listed here and
suggests its English name. Add a term **before** using it in code: one concept, one
translation. Keys are lowercase ASCII (no accents); plurals may be listed apart.

The generic words below travel with every project born from the base. The product's own
words live in `glossary.json` at the workspace root (ADR 0013); `GLOSSARY` holds both,
and a word listed in both is an error.
"""

from __future__ import annotations

import json
from pathlib import Path

PRODUCT_GLOSSARY = Path(__file__).resolve().parents[1] / "glossary.json"

GENERIC: dict[str, str] = {
    "usuario": "user",
    "usuarios": "users",
    "contrasena": "password",
    "clave": "key",
    "nombre": "name",
    "telefono": "phone_number",
    "celular": "mobile_phone",
    "fecha": "date",
    "hora": "time",
    "estado": "status",
    "datos": "data",
    "lista": "list",
    "cantidad": "quantity",
    "monto": "amount",
    "descripcion": "description",
    "mensaje": "message",
    "respuesta": "reply",
    "pregunta": "question",
    "configuracion": "settings",
    "notificacion": "notification",
    "imagen": "image",
    "foto": "photo",
    "perfil": "profile",
    "ubicacion": "location",
    "provincia": "province",
    "ciudad": "city",
    "obtener": "get",
    "crear": "create",
    "calcular": "calculate",
    "buscar": "search",
    "guardar": "save",
    "actualizar": "update",
    "borrar": "delete",
    "eliminar": "delete",
    "enviar": "send",
    "consultar": "query",
    "sincronizar": "sync",
    "validar": "validate",
    "procesar": "process",
}


def product_words(path: Path) -> dict[str, str]:
    """The product's own words, empty when the workspace has no `glossary.json`.

    Raises:
        ValueError: a word of the file is also a generic word.
    """
    if not path.is_file():
        return {}
    words: dict[str, str] = json.loads(path.read_text(encoding="utf-8"))
    repeated = sorted(set(words) & set(GENERIC))
    if repeated:
        raise ValueError(
            f"{path.name} repeats generic words of scripts/glossary.py: {', '.join(repeated)}"
        )
    return words


GLOSSARY: dict[str, str] = {**GENERIC, **product_words(PRODUCT_GLOSSARY)}
