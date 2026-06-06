from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "schema" / "profile.schema.json"
DOC = ROOT / "docs" / "PROFILE_SCHEMA.md"
TEMPLATE = ROOT / "samples" / "profile.template.json"


def test_generated_doc_covers_every_top_level_property():
    schema = json.loads(SCHEMA.read_text())
    doc = DOC.read_text()
    for prop in schema["properties"]:
        assert prop in doc, f"{prop} missing from PROFILE_SCHEMA.md (regen needed)"


def test_template_is_schema_valid():
    from resume_mcp.schema import validate_structure
    assert validate_structure(json.loads(TEMPLATE.read_text())) == []
