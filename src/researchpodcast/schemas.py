"""Validate documents against the JSON Schema contracts in /schemas (DECISIONS D7)."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

SCHEMA_DIR = Path(__file__).resolve().parents[2] / "schemas"
BASE = "https://researchpodcast.local/schemas/"
SCHEMA_VERSION = "0.1.0"


@lru_cache(maxsize=1)
def _registry() -> tuple[Registry, dict[str, dict]]:
    schemas = {p.name: json.loads(p.read_text()) for p in SCHEMA_DIR.glob("*.schema.json")}
    registry = Registry().with_resources(
        [(BASE + name, Resource.from_contents(s)) for name, s in schemas.items()]
    )
    return registry, schemas


def validator(name: str) -> Draft202012Validator:
    registry, schemas = _registry()
    return Draft202012Validator(
        schemas[name], registry=registry, format_checker=Draft202012Validator.FORMAT_CHECKER
    )


def schema_errors(name: str, doc: dict) -> list[str]:
    """Return readable error messages; empty list means the document is valid."""
    return [
        f"{'/'.join(str(p) for p in e.absolute_path) or '<root>'}: {e.message}"
        for e in validator(name).iter_errors(doc)
    ]
