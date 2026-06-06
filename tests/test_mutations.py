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


def test_add_experience_and_required():
    p = m.add_experience(_empty(), "Acme", "Eng", "2024-01")
    assert p["experiences"][0]["company"] == "Acme"
    assert p["experiences"][0]["bullets"] == []
    with pytest.raises(MutationError):
        m.add_experience(_empty(), "Acme", "Eng", "Jan 2024")  # bad date


def test_update_and_remove_experience_index_guard():
    p = m.add_experience(_empty(), "Acme", "Eng", "2024-01")
    p = m.update_experience(p, 0, end="2025-01", current=False)
    assert p["experiences"][0]["end"] == "2025-01"
    with pytest.raises(MutationError):
        m.update_experience(p, 5, end="2025-01")
    p = m.remove_experience(p, 0)
    assert p["experiences"] == []


def test_bullets_add_update_remove():
    p = m.add_experience(_empty(), "Acme", "Eng", "2024-01")
    p = m.add_bullet(p, 0, "Built A.")
    p = m.add_bullet(p, 0, "Built B.")
    p = m.update_bullet(p, 0, 1, "Built B better.")
    assert p["experiences"][0]["bullets"] == ["Built A.", "Built B better."]
    p = m.remove_bullet(p, 0, 0)
    assert p["experiences"][0]["bullets"] == ["Built B better."]
    with pytest.raises(MutationError):
        m.remove_bullet(p, 0, 9)


def test_skill_category_set_remove_and_labels():
    p = m.set_skill_category(_empty(), "languages", ["Python", "Elixir"])
    assert p["skills"]["languages"] == ["Python", "Elixir"]
    p = m.set_skill_labels(p, {"languages": "Programming Languages"})
    assert p["skill_labels"]["languages"] == "Programming Languages"
    p = m.remove_skill_category(p, "languages")
    assert "languages" not in p["skills"]
    with pytest.raises(MutationError):
        m.remove_skill_category(p, "nope")
    with pytest.raises(MutationError):
        m.set_skill_category(_empty(), "x", "not-a-list")


def test_project_add_update_remove():
    p = m.add_project(_empty(), "Site", url="https://x.dev", stack=["Next.js"])
    assert p["projects"][0]["name"] == "Site"
    p = m.update_project(p, 0, summary="A site.")
    assert p["projects"][0]["summary"] == "A site."
    p = m.remove_project(p, 0)
    assert p["projects"] == []


def test_education_and_certification():
    p = m.add_education(_empty(), "MIT", degree="BS", field="CS", start="2016", end="2020")
    assert p["education"][0]["institution"] == "MIT"
    p = m.add_certification(p, "AWS SAA", "Amazon", year="2023")
    assert p["certifications"][0]["issuer"] == "Amazon"
    p = m.remove_education(p, 0)
    p = m.remove_certification(p, 0)
    assert p["education"] == [] and p["certifications"] == []
    with pytest.raises(MutationError):
        m.add_certification(_empty(), "X", "")  # missing issuer
