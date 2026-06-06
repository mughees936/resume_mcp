# src/resume_mcp/schema.py
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator

_SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schema" / "profile.schema.json"
_REQUIRED_PROP = re.compile(r"'([^']+)' is a required property")


@lru_cache(maxsize=1)
def load_schema() -> dict:
    return json.loads(_SCHEMA_PATH.read_text())


def _fmt_path(path) -> str:
    out = ""
    for p in path:
        if isinstance(p, int):
            out += f"[{p}]"
        else:
            out += f".{p}" if out else str(p)
    return out or "(root)"


def validate_structure(profile: dict) -> list[dict]:
    validator = Draft202012Validator(load_schema())
    findings: list[dict] = []
    for err in sorted(validator.iter_errors(profile), key=lambda e: list(e.absolute_path)):
        field = _fmt_path(err.absolute_path)
        if err.validator == "required":
            m = _REQUIRED_PROP.search(err.message)
            if m:
                field = f"{field}.{m.group(1)}" if field != "(root)" else m.group(1)
        findings.append({"field": field, "message": err.message})
    return findings
