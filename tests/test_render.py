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
