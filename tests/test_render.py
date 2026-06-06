# tests/test_render.py
from __future__ import annotations

from resume_mcp.render import _escape


def test_escape_latex_specials():
    assert _escape("a & b") == r"a \& b"
    assert _escape("100% done") == r"100\% done"
    assert _escape("a_b #c $d") == r"a\_b \#c \$d"
    assert _escape("x{y}z") == r"x\{y\}z"


def test_escape_backslash_and_carets():
    assert _escape("a\\b") == r"a\textbackslash{}b"
    assert _escape("a~b^c") == r"a\textasciitilde{}b\textasciicircum{}c"


def test_escape_unicode_dashes_and_quotes():
    assert _escape("end — to — end") == "end - to - end"
    assert _escape("‘q’ “r”") == "'q' \"r\""


def test_escape_strips_other_non_ascii():
    assert _escape("piñata café") == "piata caf"  # ñ, é dropped


def test_escape_handles_none():
    assert _escape(None) == ""


def test_render_tolerates_none_optional_fields():
    from resume_mcp import store, mutations as mut
    p = store.empty_skeleton()
    p = mut.set_identity(p, "Ada", "Lovelace")
    p = mut.set_contact(p, email="a@b.com")
    p = mut.add_experience(p, "Acme", "Eng", "2023-01", current=True)  # location/company_url None
    p = mut.add_bullet(p, 0, "Built X, cutting time 40%.")
    p = mut.add_project(p, "Site")  # url/summary None
    p = mut.add_education(p, "MIT")  # degree/field/dates None
    p = mut.add_certification(p, "Cert", "Issuer")  # year None
    tex = render(p)  # must not raise
    assert "\\section{PROFESSIONAL EXPERIENCE}" in tex
    assert "None" not in tex  # no literal "None" leaked from a null field


def test_escape_maps_arrows_to_ascii():
    assert _escape("team 1 → 5") == "team 1 -> 5"
    assert _escape("subs → Broadway") == "subs -> Broadway"


from resume_mcp.render import _fmt_date_range


def test_date_range_current():
    assert _fmt_date_range("2024-11", None, True) == "Nov 2024 - Present"


def test_date_range_closed():
    assert _fmt_date_range("2023-12", "2024-11", False) == "Dec 2023 - Nov 2024"


def test_date_range_year_only():
    assert _fmt_date_range("2016", "2020", False) == "2016 - 2020"


from resume_mcp.render import _render_skills


PROFILE_SKILLS = {
    "skills": {
        "security": ["PKI", "mTLS"],
        "languages": ["Python", "Elixir (OTP)"],
        "leadership": ["Mentorship"],
    }
}


def test_render_skills_default_order_and_labels():
    tex = _render_skills(PROFILE_SKILLS, None)
    assert "\\section{CORE SKILLS}" in tex
    assert "Security Engineering:" in tex
    assert "PKI, mTLS" in tex
    assert "Languages:" in tex
    # default order now = all categories present in the profile
    assert "Mentorship" in tex


def test_render_skills_respects_spec_order_subset():
    tex = _render_skills(PROFILE_SKILLS, {"skills_order": ["languages"]})
    assert "Languages:" in tex
    assert "Security Engineering:" not in tex


def test_render_skills_escapes_values():
    p = {"skills": {"security": ["A & B"]}}
    tex = _render_skills(p, None)
    assert r"A \& B" in tex


from resume_mcp.render import _skill_label


def test_skill_label_resolution_order():
    profile = {"skill_labels": {"robotics": "Robotics & Control"}}
    # profile-supplied label wins, and is escaped
    assert _skill_label(profile, "robotics") == r"Robotics \& Control"
    # built-in known key keeps its pre-escaped label
    assert _skill_label({}, "cloud_devops") == "Cloud \\& DevOps"
    # unknown key with no label -> humanized
    assert _skill_label({}, "data_engineering") == "Data Engineering"


def test_render_skills_uses_profile_order_and_custom_label():
    profile = {"skills": {"robotics": ["ROS", "Gazebo"], "languages": ["Python"]},
               "skill_labels": {"robotics": "Robotics"}}
    tex = _render_skills(profile, None)
    assert "Robotics:" in tex
    assert "ROS, Gazebo" in tex
    assert tex.index("Robotics:") < tex.index("Languages:")  # profile order preserved


from resume_mcp.render import _render_header, _render_summary, _display_url


PROFILE_HEAD = {
    "identity": {"first_name": "Abdul", "last_name": "Mughees",
                 "headline": "Backend Engineer", "summary": "7+ years."},
    "contact": {"phone_display": "+92 300", "email": "a@b.com", "city": "Islamabad",
                "linkedin": "https://www.linkedin.com/in/abdul-mughees/",
                "github": "https://github.com/mughees936",
                "website": "https://mughees.dev/"},
}


def test_display_url_strips_scheme():
    assert _display_url("https://mughees.dev/") == "mughees.dev"


def test_render_header_uses_profile_and_headline_override():
    tex = _render_header(PROFILE_HEAD, None)
    assert "\\name{Abdul}{Mughees}" in tex
    assert "Backend Engineer" in tex
    assert "a@b.com" in tex
    tex2 = _render_header(PROFILE_HEAD, "Security Engineer")
    assert "Security Engineer" in tex2
    assert "Backend Engineer" not in tex2


def test_render_summary_override():
    assert "7+ years." in _render_summary(PROFILE_HEAD, None)
    assert "Custom." in _render_summary(PROFILE_HEAD, {"summary": "Custom."})


from resume_mcp.render import _render_experience


PROFILE_EXP = {
    "experiences": [
        {"company": "Acme", "company_url": "https://acme.test", "role": "Eng",
         "location": "Remote", "start": "2024-01", "end": None, "current": True,
         "bullets": ["Built A & B.", "Cut latency 40%.", "Hired team."]},
        {"company": "Beta", "company_url": None, "role": "Dev",
         "location": "NYC", "start": "2020-01", "end": "2023-01", "current": False,
         "bullets": ["Shipped X."]},
    ]
}


def test_experience_renders_all_by_default():
    tex = _render_experience(PROFILE_EXP, None)
    assert "\\section{PROFESSIONAL EXPERIENCE}" in tex
    assert "Acme" in tex and "Beta" in tex
    assert "Nov" not in tex  # Acme is Jan
    assert "Jan 2024 - Present" in tex
    assert r"Built A \& B." in tex  # escaped


def test_experience_include_and_order():
    tex = _render_experience(PROFILE_EXP, {"order": ["Beta", "Acme"]})
    assert tex.index("Beta") < tex.index("Acme")
    tex2 = _render_experience(PROFILE_EXP, {"include": ["Beta"]})
    assert "Acme" not in tex2


def test_experience_bullet_selection_and_override():
    spec = {"bullets": {"Acme": [0, 2]},
            "bullet_overrides": {"Acme": {0: "Tighter bullet 50%."}}}
    tex = _render_experience(PROFILE_EXP, spec)
    assert r"Tighter bullet 50\%." in tex  # override applied + escaped
    assert "Cut latency 40" not in tex  # index 1 excluded
    assert "Hired team." in tex            # index 2 kept


def test_experience_override_keys_may_be_strings():
    # MCP passes JSON, so override index keys arrive as strings
    spec = {"bullets": {"Acme": [0]}, "bullet_overrides": {"Acme": {"0": "Str key."}}}
    tex = _render_experience(PROFILE_EXP, spec)
    assert "Str key." in tex


from resume_mcp.render import (
    _render_projects, _render_education, _render_certifications,
)


def test_render_projects():
    p = {"projects": [{"name": "Site", "url": "https://x.dev/",
                        "stack": ["Next.js", "TS"], "summary": "A & B site."}]}
    tex = _render_projects(p, None)
    assert "\\section{SELECTED PROJECTS}" in tex
    assert "Site" in tex and "x.dev" in tex
    assert r"A \& B site." in tex


def test_render_education():
    p = {"education": [{"institution": "COMSATS", "institution_url": "https://c.pk",
                        "degree": "BS", "field": "CS", "location": "ISB",
                        "start": "2016", "end": "2020"}]}
    tex = _render_education(p, None)
    assert "\\section{EDUCATION}" in tex
    assert "COMSATS" in tex and "BS in CS" in tex and "2016-2020" in tex


def test_render_certifications():
    p = {"certifications": [{"name": "Auto", "issuer": "Google",
                             "year": "2021", "url": "https://g.co"}]}
    tex = _render_certifications(p, None)
    assert "\\section{CERTIFICATIONS}" in tex
    assert "Auto" in tex and "Google" in tex and "2021" in tex


def test_render_empty_sections_return_blank():
    assert _render_projects({}, None) == ""
    assert _render_education({}, None) == ""
    assert _render_certifications({}, None) == ""


import json
from pathlib import Path

from resume_mcp.render import render
from resume_mcp.guidelines import lint

SAMPLE_PROFILE = Path(__file__).resolve().parents[1] / "samples" / "profile.json"


def test_render_full_document_structure():
    profile = json.loads(SAMPLE_PROFILE.read_text())
    tex = render(profile)
    assert tex.startswith("\\documentclass")
    assert "\\begin{document}" in tex
    assert tex.rstrip().endswith("\\end{document}")
    for sec in ("SUMMARY", "CORE SKILLS", "PROFESSIONAL EXPERIENCE", "EDUCATION"):
        assert f"\\section{{{sec}}}" in tex


def test_render_sections_spec_limits_output():
    profile = json.loads(SAMPLE_PROFILE.read_text())
    tex = render(profile, {"sections": ["summary"]})
    assert "\\section{SUMMARY}" in tex
    assert "\\section{PROFESSIONAL EXPERIENCE}" not in tex


def test_rendered_real_profile_passes_linter():
    """Integration: assembled tex from the real profile must be lint-clean
    (no blocking errors) — proves escaping + structure are ATS-safe."""
    profile = json.loads(SAMPLE_PROFILE.read_text())
    result = lint(render(profile))
    long_only = [e for e in result["errors"] if e["rule"] != "length"]
    assert long_only == [], long_only


from resume_mcp.render import _escape_url


def test_escape_url_neutralizes_breakout_chars():
    assert _escape_url("https://x}{\\evil") == r"https://x\}\{\textbackslash{}evil"
    assert _escape_url("https://safe.dev/path?a=b") == "https://safe.dev/path?a=b"


def test_header_url_target_is_escaped():
    p = {"identity": {"first_name": "A", "last_name": "B", "headline": "H", "summary": "s"},
         "contact": {"email": "a@b.com", "website": "https://x}{q"}}
    tex = _render_header(p, None)
    assert "x}{q" not in tex  # raw breakout must not survive


def test_fmt_month_out_of_range_does_not_crash():
    from resume_mcp.render import _fmt_month
    assert _fmt_month("2024-13") == "2024-13"
    assert _fmt_month("2024-00") == "2024-00"


def test_experience_dates_are_escaped():
    p = {"experiences": [{"company": "X", "role": "R", "location": "L",
                          "start": "20}{\\evil", "end": None, "current": False,
                          "bullets": ["b"]}]}
    tex = _render_experience(p, None)
    assert "20}{\\evil" not in tex  # raw breakout must not survive


def test_education_years_are_escaped():
    p = {"education": [{"institution": "I", "degree": "D", "field": "F",
                        "location": "L", "start": "20}{x", "end": "2020"}]}
    tex = _render_education(p, None)
    assert "20}{x" not in tex


def test_render_education_sparse_no_orphan_connectors():
    p = {"education": [{"institution": "MIT"}]}  # no degree/field/dates
    tex = _render_education(p, None)
    assert "MIT" in tex
    assert "in" not in tex.replace("\\begin", "").replace("\\section", "")  # no orphan ' in '
    assert "{-}" not in tex  # no orphan date dash
