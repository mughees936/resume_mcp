from __future__ import annotations

from resume_mcp.interview import INTERVIEW_GUIDE, profile_status


def _full():
    return {
        "identity": {"first_name": "A", "last_name": "B", "summary": "x"},
        "contact": {"email": "a@b.com"},
        "experiences": [{"company": "Acme", "role": "Eng", "start": "2024-01",
                         "bullets": ["Did X.", "Did Y."]}],
        "skills": {"languages": ["Python"]},
        "education": [{"institution": "MIT"}],
        "projects": [{"name": "Site"}],
    }


def test_guide_nonempty_and_mentions_sections():
    assert isinstance(INTERVIEW_GUIDE, str) and len(INTERVIEW_GUIDE) > 100
    low = INTERVIEW_GUIDE.lower()
    for token in ("experience", "skills", "summary"):
        assert token in low


def test_empty_profile_low_and_not_ready():
    s = profile_status({})
    assert s["ready"] is False
    assert s["completeness"] < 30
    gap_fields = [g["field"] for g in s["next_gaps"]]
    assert any("identity" in f for f in gap_fields)
    assert any("contact" in f for f in gap_fields)


def test_full_profile_ready_and_complete():
    s = profile_status(_full())
    assert s["ready"] is True
    assert s["completeness"] == 100
    assert s["sections"]["experience"] == "filled"


def test_next_gaps_ordered_by_weight():
    # profile missing only experience (weight 30) and summary (weight 10)
    p = {"identity": {"first_name": "A", "last_name": "B", "summary": None},
         "contact": {"email": "a@b.com"}, "skills": {"x": ["y"]},
         "experiences": [], "education": [{"institution": "X"}],
         "projects": [{"name": "P"}]}
    s = profile_status(p)
    fields = [g["field"] for g in s["next_gaps"]]
    assert fields[0].startswith("experiences")  # highest weight gap first
