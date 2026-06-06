# tests/test_schema.py
from __future__ import annotations

import json
from pathlib import Path

from resume_mcp.schema import load_schema, validate_structure

SAMPLE = Path(__file__).resolve().parents[1] / "samples" / "profile.json"


def _good():
    return {
        "schema_version": 1,
        "identity": {"first_name": "A", "last_name": "B"},
        "contact": {"email": "a@b.com"},
        "experiences": [{"company": "Acme", "role": "Eng", "start": "2024-01"}],
        "skills": {"languages": ["Python"]},
    }


def test_schema_loads():
    assert load_schema()["$schema"].startswith("https://json-schema.org/")


def test_real_sample_passes():
    profile = json.loads(SAMPLE.read_text())
    assert validate_structure(profile) == []


def test_missing_email_reports_contact_email_path():
    p = _good(); p["contact"] = {}
    findings = validate_structure(p)
    assert any(f["field"] == "contact.email" for f in findings), findings


def test_missing_experience_role_reports_indexed_path():
    p = _good(); del p["experiences"][0]["role"]
    findings = validate_structure(p)
    assert any(f["field"] == "experiences[0].role" for f in findings), findings


def test_skill_labels_and_custom_category_accepted():
    p = _good()
    p["skills"]["robotics"] = ["ROS"]
    p["skill_labels"] = {"robotics": "Robotics & Control"}
    assert validate_structure(p) == []


def test_bad_date_format_rejected():
    p = _good(); p["experiences"][0]["start"] = "Jan 2024"
    findings = validate_structure(p)
    assert any("start" in f["field"] for f in findings), findings
