"""Minimal JSON Schema (draft 2020-12 subset) validator, stdlib only.

Supports: type (object/array/string/number/integer/boolean), required,
properties, items, enum, const, minimum, maximum, additionalProperties=false.
Used to keep validate_passport consistent with schema/passport.schema.json.
"""
import json
from pathlib import Path

_SCHEMA_CANDIDATES = (
    Path(__file__).resolve().parent / "passport.schema.json",
    Path(__file__).resolve().parent.parent / "schema" / "passport.schema.json",
)


def load_schema():
    """Return the JSON schema dict, or {} when it cannot be found."""
    for candidate in _SCHEMA_CANDIDATES:
        if candidate.is_file():
            try:
                return json.loads(candidate.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                return {}
    return {}


def _type_ok(value, expected):
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return True


def _check(value, schema, path, errors):
    if not isinstance(schema, dict):
        return
    expected = schema.get("type")
    if expected and not _type_ok(value, expected):
        errors.append(f"{path}: expected {expected}")
        return
    if isinstance(value, str) and "minLength" in schema and len(value) < schema["minLength"]:
        errors.append(f"{path}: must be at least {schema['minLength']} character(s)")
    if "const" in schema and value != schema["const"]:
        errors.append(f"{path}: must equal {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: must be one of {schema['enum']}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: must be >= {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: must be <= {schema['maximum']}")
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}: missing required '{key}'")
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in props:
                    errors.append(f"{path}: unexpected property '{key}'")
        for key, sub in props.items():
            if key in value:
                _check(value[key], sub, f"{path}.{key}", errors)
    if isinstance(value, list) and isinstance(schema.get("items"), dict):
        for i, item in enumerate(value):
            _check(item, schema["items"], f"{path}[{i}]", errors)


def schema_errors(data, schema=None):
    """Validate ``data`` against the bundled passport schema.

    Returns a list of human-readable strings (empty when valid or when no
    schema file is available, e.g. a bare source checkout without schema/).
    """
    if schema is None:
        schema = load_schema()
    if not schema:
        return []
    errors = []
    _check(data, schema, "$", errors)
    return errors
