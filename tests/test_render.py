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
    assert _escape("end — to — end") == "end --- to --- end"
    assert _escape("‘q’ “r”") == "'q' \"r\""


def test_escape_strips_other_non_ascii():
    assert _escape("piñata café") == "piata caf"  # ñ, é dropped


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
    # leadership not in default order -> omitted
    assert "Mentorship" not in tex


def test_render_skills_respects_spec_order_subset():
    tex = _render_skills(PROFILE_SKILLS, {"skills_order": ["languages"]})
    assert "Languages:" in tex
    assert "Security Engineering:" not in tex


def test_render_skills_escapes_values():
    p = {"skills": {"security": ["A & B"]}}
    tex = _render_skills(p, None)
    assert r"A \& B" in tex
