# tests/test_validate.py
from __future__ import annotations

from resume_mcp.validate import validate


def _good():
    return {
        "identity": {"first_name": "A", "last_name": "B", "summary": "x"},
        "contact": {"email": "a@b.com"},
        "skills": {"languages": ["Python"]},
        "experiences": [
            {"company": "Acme", "role": "Eng", "start": "2024-01",
             "end": None, "current": True, "bullets": ["Did X."]},
        ],
    }


def test_clean_profile_no_errors():
    r = validate(_good())
    assert r["errors"] == []


def test_missing_email_is_error():
    p = _good(); p["contact"] = {}
    r = validate(p)
    assert any("email" in e["field"] for e in r["errors"])


def test_experience_missing_role_is_error():
    p = _good(); del p["experiences"][0]["role"]
    r = validate(p)
    assert any(e["field"].startswith("experiences[0]") for e in r["errors"])


def test_start_after_end_is_error():
    p = _good(); p["experiences"][0]["end"] = "2020-01"; p["experiences"][0]["current"] = False
    r = validate(p)
    assert any("start" in e["message"].lower() for e in r["errors"])


def test_multiple_current_is_warning():
    p = _good()
    p["experiences"].append({"company": "Beta", "role": "Dev", "start": "2023-01",
                             "end": None, "current": True, "bullets": ["Y."]})
    r = validate(p)
    assert any("current" in w["message"].lower() for w in r["warnings"])


def test_empty_bullets_is_warning():
    p = _good(); p["experiences"][0]["bullets"] = []
    r = validate(p)
    assert any("bullet" in w["message"].lower() for w in r["warnings"])


def test_structural_error_surfaced_via_validate():
    p = _good(); p["contact"] = {}
    r = validate(p)
    assert any(e["field"] == "contact.email" for e in r["errors"]), r["errors"]


def test_semantic_and_structural_both_present():
    p = _good()
    p["experiences"][0]["end"] = "2020-01"   # start 2024-01 > end -> semantic
    p["experiences"][0]["current"] = False
    del p["contact"]["email"]                # structural
    r = validate(p)
    assert any("start" in e["message"].lower() for e in r["errors"])
    assert any(e["field"] == "contact.email" for e in r["errors"])
