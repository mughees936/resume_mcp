# tests/test_mutations.py
from __future__ import annotations

import pytest

from resume_mcp import mutations as m
from resume_mcp.mutations import MutationError


def _empty():
    return {"identity": {}, "contact": {}, "experiences": [], "skills": {},
            "skill_labels": {}, "projects": [], "education": [], "certifications": []}


def test_set_identity_sets_required_and_optional():
    p = m.set_identity(_empty(), "Ada", "Lovelace", headline="Engineer")
    assert p["identity"]["first_name"] == "Ada"
    assert p["identity"]["last_name"] == "Lovelace"
    assert p["identity"]["headline"] == "Engineer"


def test_set_identity_does_not_mutate_input():
    src = _empty()
    m.set_identity(src, "Ada", "Lovelace")
    assert src["identity"] == {}  # original untouched


def test_set_identity_requires_names():
    with pytest.raises(MutationError):
        m.set_identity(_empty(), "", "Lovelace")


def test_set_contact_merges_non_none():
    p = m.set_contact(_empty(), email="a@b.com")
    p = m.set_contact(p, city="London")
    assert p["contact"]["email"] == "a@b.com"  # preserved
    assert p["contact"]["city"] == "London"


def test_set_summary_and_headline():
    p = m.set_summary(_empty(), "Seven years backend.")
    p = m.set_headline(p, "Backend Engineer")
    assert p["identity"]["summary"] == "Seven years backend."
    assert p["identity"]["headline"] == "Backend Engineer"


def test_set_summary_rejects_empty():
    with pytest.raises(MutationError):
        m.set_summary(_empty(), "  ")
