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
