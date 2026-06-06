# src/resume_mcp/render.py
from __future__ import annotations

_NON_ASCII_MAP = {
    "—": "---", "–": "--",
    "‘": "'", "’": "'", "“": '"', "”": '"',
    "…": "...",
}
_ESC = {
    "\\": "\\textbackslash{}",
    "&": "\\&", "%": "\\%", "$": "\\$", "#": "\\#",
    "_": "\\_", "{": "\\{", "}": "\\}",
    "~": "\\textasciitilde{}", "^": "\\textasciicircum{}",
}


def _escape(text: str) -> str:
    """Make profile text safe + ATS-clean LaTeX. Char-by-char so introduced
    backslashes/braces are not re-processed."""
    for uni, rep in _NON_ASCII_MAP.items():
        text = text.replace(uni, rep)
    out = []
    for c in text:
        if c in _ESC:
            out.append(_ESC[c])
        elif ord(c) < 128:
            out.append(c)
        # other non-ASCII dropped
    return "".join(out)


_MONTHS = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
           "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _fmt_month(ym: str) -> str:
    parts = (ym or "").split("-")
    if len(parts) == 2 and parts[1].isdigit():
        return f"{_MONTHS[int(parts[1])]} {parts[0]}"
    return ym or ""


def _fmt_date_range(start: str | None, end: str | None, current: bool | None) -> str:
    s = _fmt_month(start) if start else ""
    if current or not end:
        return f"{s} - Present" if s else "Present"
    return f"{s} - {_fmt_month(end)}"
