"""Validate v7 label structure and verbatim grounding."""

import json
import re

from app.services.prompt_v7 import SCHEMA, TOP_KEYS

_TEMPLATE = json.loads(SCHEMA)
_BULLET = re.compile(r"^[\-•«\*●–▪➢→>+o]\s*")
_INTS = {"start_year", "end_year", "team_size"}


def schema_errors(label: dict) -> list[str]:
    """Return schema and type errors without assuming the input is well formed."""
    errors = []

    def check(value, template, path):
        if isinstance(template, dict):
            if not isinstance(value, dict):
                errors.append(f"type {path}")
                return
            if list(value) != list(template):
                errors.append(f"keys {path}")
            for key in template.keys() & value.keys():
                check(value[key], template[key], f"{path}.{key}" if path else key)
        elif isinstance(template, list):
            if not isinstance(value, list):
                errors.append(f"type {path}")
            elif template:
                for item in value:
                    check(item, template[0], path)
            elif path in ("skills", "certificates", "honours") or path.endswith(
                (".description", ".tech_stack")
            ):
                if any(not isinstance(item, str) for item in value):
                    errors.append(f"non-str in {path}")
        elif path.rsplit(".", 1)[-1] in _INTS:
            if value is not None and type(value) is not int:
                errors.append(f"type {path}")
        elif value is not None and not isinstance(value, str):
            errors.append(f"type {path}")

    if not isinstance(label, dict):
        return ["type label"]
    if list(label) != list(TOP_KEYS):
        errors.append("keys label")
    # Check children separately to avoid reporting the top-level key order twice.
    for key in _TEMPLATE.keys() & label.keys():
        check(label[key], _TEMPLATE[key], key)
    return errors


def ungrounded(text: str, label: dict) -> list[str]:
    """Return leaf values not found in text after whitespace and bullet normalization."""
    normalized = re.sub(r"\s+", "", text).casefold()
    missing = []

    def walk(value, path=""):
        if isinstance(value, dict):
            for key, child in value.items():
                walk(child, f"{path}.{key}" if path else key)
        elif isinstance(value, list):
            for child in value:
                walk(child, path)
        elif isinstance(value, (str, int, float)) and not isinstance(value, bool):
            cleaned = _BULLET.sub("", str(value))
            if re.sub(r"\s+", "", cleaned).casefold() not in normalized:
                missing.append(f"{path}: {cleaned}")

    walk(label)
    return missing
