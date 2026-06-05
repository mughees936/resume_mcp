from __future__ import annotations

from resume_mcp.matcher import match_field


def test_first_name(profile):
    r = match_field(profile, "First Name")
    assert r is not None
    assert r["value"] == "Abdul"
    assert r["source"] == "identity.first_name"
    assert r["confidence"] in {"high", "medium"}


def test_full_name_synthesized(profile):
    r = match_field(profile, "Full Name")
    assert r is not None
    assert r["value"] == "Abdul Mughees"


def test_email(profile):
    r = match_field(profile, "Email Address")
    assert r is not None
    assert r["value"] == "mughis.mirza95@gmail.com"


def test_phone_formatted(profile):
    r = match_field(profile, "Phone")
    assert r is not None
    assert r["value"] == "+92 300 9695008"


def test_linkedin(profile):
    r = match_field(profile, "LinkedIn URL")
    assert r is not None
    assert "linkedin.com" in r["value"]


def test_us_work_authorization_no(profile):
    r = match_field(profile, "Are you authorized to work in the United States?")
    assert r is not None
    assert r["value"] == "No"
    assert r["source"] == "work_authorization.US"


def test_sponsorship_yes(profile):
    r = match_field(profile, "Will you now or in the future require sponsorship?")
    assert r is not None
    assert r["value"] == "Yes"


def test_relocation_yes(profile):
    r = match_field(profile, "Willing to relocate?")
    assert r is not None
    assert r["value"] == "Yes"


def test_salary_text(profile):
    r = match_field(profile, "Expected Salary")
    assert r is not None
    assert "60,000" in r["value"] and "90,000" in r["value"]


def test_hourly_rate(profile):
    r = match_field(profile, "Expected hourly rate")
    assert r is not None
    assert "35" in r["value"] and "/ hour" in r["value"]


def test_notice_period(profile):
    r = match_field(profile, "Notice period")
    assert r is not None
    assert "4-6 weeks" in r["value"]


def test_years_of_experience(profile):
    r = match_field(profile, "Years of experience")
    assert r is not None
    assert r["value"] == 7


def test_gender_options(profile):
    options = ["Male", "Female", "Non-binary", "Prefer not to say"]
    r = match_field(profile, "Gender", options=options)
    assert r is not None
    assert r["value"] == "Male"


def test_no_match(profile):
    r = match_field(profile, "favorite ice cream flavor")
    assert r is None


def test_empty_label(profile):
    r = match_field(profile, "")
    assert r is None
