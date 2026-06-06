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
