"""Engelse beschrijvingen in het OpenAPI-document.

De code beschrijft endpoints, velden en antwoorden in het Nederlands (de brontaal, net als de
foutmeldingen). Het gepubliceerde schema (`/api/v1/openapi.json`, `backend/openapi.json`,
de frontend-types) is Engels: `openapi/en.json` geeft per Nederlandse `summary` of
`description` de Engelse tekst. `tests/unit/test_openapi_english.py` controleert dat elke
tekst in het schema een vertaling heeft.
"""

import json
from functools import cache
from pathlib import Path
from typing import Any

_FILE = Path(__file__).parent / "openapi" / "en.json"
_KEYS = ("summary", "description")


@cache
def catalog() -> dict[str, str]:
    data: dict[str, str] = json.loads(_FILE.read_text(encoding="utf-8"))
    return data


def translate_spec(node: Any) -> Any:
    """Vervangt in het schema (ter plaatse) elke `summary`/`description` met een vertaling."""
    texts = catalog()
    if isinstance(node, dict):
        for key, value in node.items():
            if key in _KEYS and isinstance(value, str):
                node[key] = texts.get(value, value)
            else:
                translate_spec(value)
    elif isinstance(node, list):
        for item in node:
            translate_spec(item)
    return node


def source_texts(node: Any) -> set[str]:
    """Alle `summary`/`description`-teksten in een (onvertaald) schema."""
    found: set[str] = set()
    if isinstance(node, dict):
        for key, value in node.items():
            if key in _KEYS and isinstance(value, str):
                found.add(value)
            else:
                found |= source_texts(value)
    elif isinstance(node, list):
        for item in node:
            found |= source_texts(item)
    return found
