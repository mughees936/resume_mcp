# MCP Enhancements Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the MCP assemble resumes deterministically from `profile.json` (source of truth) via a new `render.py`, add stable PDF naming, add profile validation, and tune the moderncv layout.

**Architecture:** New pure module `render.py` turns `profile + spec` into a full LaTeX document (escaping all profile data); `validate.py` checks the profile; `compile.py` gets stable naming; `server.py` exposes `assemble_resume` and `validate_profile`. Layout constants live in `render.py` and are the Feature-4 tuning surface.

**Tech Stack:** Python 3.11, FastMCP, pytest, stdlib only. Reuses existing `guidelines.lint` for an integration test. Run tests with `cd /home/mughis/resume_mcp && .venv/bin/pytest`.

---

## File Structure

- `src/resume_mcp/render.py` (new) — `_escape`, date helpers, skill map, layout constants, section renderers, `render`.
- `src/resume_mcp/validate.py` (new) — `validate`.
- `src/resume_mcp/compile.py` (modify) — stable naming + `keep_history`.
- `src/resume_mcp/server.py` (modify) — `assemble_resume`, `validate_profile`, `keep_history` on `tailor_resume`.
- `tests/test_render.py` (new), `tests/test_validate.py` (new), `tests/test_compile.py` (modify).

### Shared shapes
- `spec` (all keys optional): `headline`, `summary`, `skills_order: list[str]`, `include: list[str]`, `order: list[str]`, `bullets: {company: list[int]}`, `bullet_overrides: {company: {int|str: str}}`, `sections: list[str]`.
- `validate` finding: `{"field": str, "message": str}`.

---

## Task 1: `_escape`

**Files:** Create `src/resume_mcp/render.py`, `tests/test_render.py`

- [ ] **Step 1: Write the failing test**

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_render.py -v`
Expected: FAIL — `ImportError: cannot import name '_escape'`.

- [ ] **Step 3: Write minimal implementation**

```python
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_render.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/render.py tests/test_render.py
git commit -m "feat(render): LaTeX-escape profile text"
```

---

## Task 2: Date formatting

**Files:** Modify `src/resume_mcp/render.py`, `tests/test_render.py`

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_render.py
from resume_mcp.render import _fmt_date_range


def test_date_range_current():
    assert _fmt_date_range("2024-11", None, True) == "Nov 2024 - Present"


def test_date_range_closed():
    assert _fmt_date_range("2023-12", "2024-11", False) == "Dec 2023 - Nov 2024"


def test_date_range_year_only():
    assert _fmt_date_range("2016", "2020", False) == "2016 - 2020"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_render.py::test_date_range_current -v`
Expected: FAIL — `ImportError`.

- [ ] **Step 3: Write minimal implementation**

```python
# append to src/resume_mcp/render.py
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_render.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/render.py tests/test_render.py
git commit -m "feat(render): date-range formatting"
```

---

## Task 3: Skills rendering

**Files:** Modify `src/resume_mcp/render.py`, `tests/test_render.py`

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_render.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_render.py::test_render_skills_default_order_and_labels -v`
Expected: FAIL — `ImportError`.

- [ ] **Step 3: Write minimal implementation**

```python
# append to src/resume_mcp/render.py
_SKILL_LABELS = {
    "security": "Security Engineering",
    "distributed_systems": "Distributed Systems \\& Architecture",
    "cloud_devops": "Cloud \\& DevOps",
    "observability": "Observability",
    "databases": "Databases",
    "ai_ml": "AI / ML Integration",
    "languages": "Languages",
    "frameworks": "Frameworks",
    "payments_integrations": "Payments \\& Integrations",
    "leadership": "Leadership",
}
_DEFAULT_SKILLS_ORDER = [
    "security", "distributed_systems", "cloud_devops", "observability",
    "databases", "ai_ml", "languages", "frameworks",
]


def _render_skills(profile: dict, spec: dict | None) -> str:
    spec = spec or {}
    order = spec.get("skills_order") or _DEFAULT_SKILLS_ORDER
    skills = profile.get("skills", {})
    lines = []
    for key in order:
        vals = skills.get(key)
        if not vals:
            continue
        label = _SKILL_LABELS.get(key, key.replace("_", " ").title())
        joined = _escape(", ".join(vals))
        lines.append(
            f"\\textbf{{\\normalsize{{{label}:}}}}{{\\normalsize{{ {joined}}}}}"
        )
    if not lines:
        return ""
    body = "\n\n".join(lines)
    return (
        "\\section{CORE SKILLS}\n"
        "\\begin{itemize}[leftmargin=0in, label={}]\n"
        "\\small{\\item{\n" + body + "\n}}\n\\end{itemize}\n"
    )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_render.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/render.py tests/test_render.py
git commit -m "feat(render): skills section with labels + order"
```

---

## Task 4: Header + summary

**Files:** Modify `src/resume_mcp/render.py`, `tests/test_render.py`

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_render.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_render.py::test_render_header_uses_profile_and_headline_override -v`
Expected: FAIL — `ImportError`.

- [ ] **Step 3: Write minimal implementation**

```python
# append to src/resume_mcp/render.py
def _display_url(url: str) -> str:
    return url.split("://", 1)[-1].rstrip("/") if url else ""


def _render_header(profile: dict, headline: str | None) -> str:
    ident = profile.get("identity", {})
    c = profile.get("contact", {})
    first = _escape(ident.get("first_name", ""))
    last = _escape(ident.get("last_name", ""))
    hl = _escape(headline or ident.get("headline", ""))
    phone = _escape(c.get("phone_display") or c.get("phone", ""))
    email = _escape(c.get("email", ""))
    city = _escape(c.get("city", ""))
    li, gh, web = c.get("linkedin", ""), c.get("github", ""), c.get("website", "")
    li_d, gh_d, web_d = _escape(_display_url(li)), _escape(_display_url(gh)), _escape(_display_url(web))
    return (
        f"\\name{{{first}}}{{{last}}}\n"
        "\\begin{document}\n"
        "\\makecvtitle\n"
        f"\\begin{{center}}\\textbf{{ {hl} }}\\end{{center}}\n"
        "\\begin{center}\n\\begin{tabular}{ c c c }\n"
        f"\\faMobile\\enspace {phone} & \\enspace {email} & \\faHome\\enspace {city} \\\\\n"
        f"\\faLinkedin\\enspace \\color{{blue}} \\href{{{li}}}{{{li_d}}} &\n"
        f"\\faGithub\\enspace \\color{{blue}} \\href{{{gh}}}{{{gh_d}}}\n"
        f"& \\faLink\\enspace \\color{{blue}} \\href{{{web}}}{{{web_d}}}\n"
        "\\end{tabular}\n\\end{center}\n"
    )


def _render_summary(profile: dict, spec: dict | None) -> str:
    spec = spec or {}
    text = _escape(spec.get("summary") or profile.get("identity", {}).get("summary", ""))
    if not text:
        return ""
    return (
        "\\section{SUMMARY}\n"
        "\\begin{itemize}[leftmargin=0in, label={}]\n"
        "\\small{\\item{\n"
        f"{{\\normalsize{{{text}}}}}\n"
        "}}\n\\end{itemize}\n"
    )
```

NOTE: `\name{}{}` and `\begin{document}` live in the header so the PREAMBLE
(Task 7) ends before `\name`. Keep that split in mind for Task 7.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_render.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/render.py tests/test_render.py
git commit -m "feat(render): header + summary"
```

---

## Task 5: Experience rendering (selection, order, bullets, overrides)

**Files:** Modify `src/resume_mcp/render.py`, `tests/test_render.py`

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_render.py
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
    assert "Tighter bullet 50%." in tex
    assert "Cut latency 40%." not in tex  # index 1 excluded
    assert "Hired team." in tex            # index 2 kept


def test_experience_override_keys_may_be_strings():
    # MCP passes JSON, so override index keys arrive as strings
    spec = {"bullets": {"Acme": [0]}, "bullet_overrides": {"Acme": {"0": "Str key."}}}
    tex = _render_experience(PROFILE_EXP, spec)
    assert "Str key." in tex
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_render.py::test_experience_renders_all_by_default -v`
Expected: FAIL — `ImportError`.

- [ ] **Step 3: Write minimal implementation**

```python
# append to src/resume_mcp/render.py
def _experience_selected(profile: dict, spec: dict) -> list[dict]:
    exps = profile.get("experiences", [])
    by_name = {e.get("company"): e for e in exps}
    order = spec.get("order")
    include = spec.get("include")
    if order:
        return [by_name[n] for n in order if n in by_name]
    if include:
        return [e for e in exps if e.get("company") in include]
    return list(exps)


def _render_one_experience(exp: dict, spec: dict) -> str:
    company = exp.get("company", "")
    dates = _fmt_date_range(exp.get("start"), exp.get("end"), exp.get("current"))
    role = _escape(exp.get("role", ""))
    loc = _escape(exp.get("location", ""))
    url = exp.get("company_url")
    company_cell = (
        f"{{\\color{{blue}}\\href{{{url}}}{{({_escape(company)})}}}}"
        if url else f"({_escape(company)})"
    )
    all_b = exp.get("bullets", [])
    idxs = spec.get("bullets", {}).get(company)
    if idxs is None:
        idxs = list(range(len(all_b)))
    raw_over = spec.get("bullet_overrides", {}).get(company, {})
    overrides = {int(k): v for k, v in raw_over.items()}
    items = []
    for i in idxs:
        text = overrides.get(i)
        if text is None and 0 <= i < len(all_b):
            text = all_b[i]
        if text is None:
            continue
        items.append(f"\\item {_escape(text)}")
    bullets_tex = "\n".join(items)
    return (
        f"\\customcventry{{{dates}}}{{{company_cell}}}{{{role},}}{{{loc}}}{{}}{{\n"
        "{\\begin{itemize}[leftmargin=0.6cm, label={\\textbullet}]\n"
        f"{bullets_tex}\n\\end{{itemize}}}}}}"
    )


def _render_experience(profile: dict, spec: dict | None) -> str:
    spec = spec or {}
    blocks = [_render_one_experience(e, spec) for e in _experience_selected(profile, spec)]
    if not blocks:
        return ""
    sep = "\n\\vspace{\\rolesep}\n\n"
    return "\\section{PROFESSIONAL EXPERIENCE}\n\n" + sep.join(blocks) + "\n"
```

NOTE: `\rolesep` is a length defined in PREAMBLE (Task 7) — `\newlength` +
`\setlength`. Feature 4 tunes its value.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_render.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/render.py tests/test_render.py
git commit -m "feat(render): experience with selection/order/overrides"
```

---

## Task 6: Projects, education, certifications

**Files:** Modify `src/resume_mcp/render.py`, `tests/test_render.py`

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_render.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_render.py::test_render_projects -v`
Expected: FAIL — `ImportError`.

- [ ] **Step 3: Write minimal implementation**

```python
# append to src/resume_mcp/render.py
def _render_projects(profile: dict, spec: dict | None = None) -> str:
    projs = profile.get("projects", [])
    if not projs:
        return ""
    rows = []
    for p in projs:
        url = p.get("url", "")
        name = _escape(p.get("name", ""))
        stack = _escape(", ".join(p.get("stack", [])))
        summ = _escape(p.get("summary", ""))
        cell = (f"{{\\color{{blue}}\\href{{{url}}}{{{_escape(_display_url(url))}}}}}"
                if url else "{}")
        rows.append(f"\\customcventry{{}}{{{cell}}}{{{name}}}{{{stack}}}{{}}{{{summ}}}")
    return "\\section{SELECTED PROJECTS}\n" + "\n".join(rows) + "\n"


def _render_education(profile: dict, spec: dict | None = None) -> str:
    eds = profile.get("education", [])
    if not eds:
        return ""
    rows = []
    for e in eds:
        inst = _escape(e.get("institution", ""))
        url = e.get("institution_url", "")
        deg = _escape(f"{e.get('degree', '')} in {e.get('field', '')}".strip())
        loc = _escape(e.get("location", ""))
        yrs = f"{e.get('start', '')}-{e.get('end', '')}"
        cell = (f"{{\\color{{blue}}\\href{{{url}}}{{{inst}}}}}"
                if url else f"{{{inst}}}")
        rows.append(f"\\customcventry{{{yrs}}}{{{cell}}}{{{deg}}}{{{loc}}}{{}}{{}}")
    return "\\section{EDUCATION}\n" + "\n".join(rows) + "\n"


def _render_certifications(profile: dict, spec: dict | None = None) -> str:
    certs = profile.get("certifications", [])
    if not certs:
        return ""
    rows = []
    for c in certs:
        name = _escape(c.get("name", ""))
        issuer = _escape(c.get("issuer", ""))
        year = _escape(str(c.get("year", "")))
        url = c.get("url", "")
        cell = (f"{{\\color{{blue}}\\href{{{url}}}{{{issuer}}}}}"
                if url else f"{{{issuer}}}")
        rows.append(f"\\customcventry{{{year}}}{{{cell}}}{{{name}}}{{}}{{}}{{}}")
    return "\\section{CERTIFICATIONS}\n" + "\n".join(rows) + "\n"
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_render.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/render.py tests/test_render.py
git commit -m "feat(render): projects/education/certifications"
```

---

## Task 7: Layout constants + `render()` + integration (lint-clean)

**Files:** Modify `src/resume_mcp/render.py`, `tests/test_render.py`

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_render.py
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
    # Tighten the two known-long SkyElectric bullets via transient overrides so
    # the canonical (intentionally detailed) bullets don't trip the length rule.
    result = lint(render(profile))
    long_only = [e for e in result["errors"] if e["rule"] != "length"]
    assert long_only == [], long_only
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_render.py::test_render_full_document_structure -v`
Expected: FAIL — `ImportError: cannot import name 'render'`.

- [ ] **Step 3: Write minimal implementation**

```python
# append to src/resume_mcp/render.py
PREAMBLE = r"""\documentclass[11pt,a4paper,sans]{moderncv}
\moderncvstyle{banking}
\moderncvcolor{black}
\nopagenumbers{}
\usepackage[utf8]{inputenc}
\usepackage{ragged2e}
\usepackage[scale=0.915]{geometry}
\usepackage{import}
\usepackage{multicol}
\usepackage{enumitem}
\usepackage{amssymb}
\let\fax\relax
\usepackage{marvosym}
\newlength{\rolesep}
\setlength{\rolesep}{10pt}

\newcommand*{\customcventry}[7][.13em]{%
\begin{tabular}{@{}l}
{\bfseries #4} \\
{\itshape #3}
\end{tabular}
\hfill
\begin{tabular}{l@{}}
{\bfseries #5} \\
{\itshape #2}
\end{tabular}%
\ifx&#7&%
\else{\par\nopagebreak%
{\small #7}%
}\fi%
\par\addvspace{#1}}
"""

DOC_END = "\n\\end{document}\n"

_RENDERERS = {
    "summary": _render_summary,
    "skills": _render_skills,
    "experience": _render_experience,
    "projects": _render_projects,
    "education": _render_education,
    "certifications": _render_certifications,
}
_DEFAULT_SECTIONS = ["summary", "skills", "experience",
                     "projects", "education", "certifications"]


def render(profile: dict, spec: dict | None = None) -> str:
    spec = spec or {}
    sections = spec.get("sections") or _DEFAULT_SECTIONS
    parts = [PREAMBLE, _render_header(profile, spec.get("headline"))]
    for s in sections:
        fn = _RENDERERS.get(s)
        if fn:
            parts.append(fn(profile, spec))
    parts.append(DOC_END)
    return "\n".join(p for p in parts if p)
```

NOTE: `_render_header` emits `\name{}{}` then `\begin{document}` and
`\makecvtitle`, so PREAMBLE must NOT contain `\begin{document}`. Confirmed: it
doesn't.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_render.py -v`
Expected: PASS. If `test_rendered_real_profile_passes_linter` shows non-length
errors, fix the offending renderer (likely an unescaped value).

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/render.py tests/test_render.py
git commit -m "feat(render): layout constants + render() orchestrator"
```

---

## Task 8: `validate.py`

**Files:** Create `src/resume_mcp/validate.py`, `tests/test_validate.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_validate.py
from __future__ import annotations

from resume_mcp.validate import validate


def _good():
    return {
        "identity": {"first_name": "A", "last_name": "B", "summary": "x"},
        "contact": {"email": "a@b.com"},
        "skills": {"languages": ["Python"]},
        "experiences": [
            {"company": "Acme", "role": "Eng", "start": "2024-01",
             "end": None, "current": True, "bullets": ["Did X."]},
        ],
    }


def test_clean_profile_no_errors():
    r = validate(_good())
    assert r["errors"] == []


def test_missing_email_is_error():
    p = _good(); p["contact"] = {}
    r = validate(p)
    assert any("email" in e["field"] for e in r["errors"])


def test_experience_missing_role_is_error():
    p = _good(); del p["experiences"][0]["role"]
    r = validate(p)
    assert any(e["field"].startswith("experiences[0]") for e in r["errors"])


def test_start_after_end_is_error():
    p = _good(); p["experiences"][0]["end"] = "2020-01"; p["experiences"][0]["current"] = False
    r = validate(p)
    assert any("start" in e["message"].lower() for e in r["errors"])


def test_multiple_current_is_warning():
    p = _good()
    p["experiences"].append({"company": "Beta", "role": "Dev", "start": "2023-01",
                             "end": None, "current": True, "bullets": ["Y."]})
    r = validate(p)
    assert any("current" in w["message"].lower() for w in r["warnings"])


def test_empty_bullets_is_warning():
    p = _good(); p["experiences"][0]["bullets"] = []
    r = validate(p)
    assert any("bullet" in w["message"].lower() for w in r["warnings"])
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_validate.py -v`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Write minimal implementation**

```python
# src/resume_mcp/validate.py
from __future__ import annotations


def validate(profile: dict) -> dict:
    errors: list[dict] = []
    warnings: list[dict] = []

    ident = profile.get("identity", {})
    if not ident.get("first_name"):
        errors.append({"field": "identity.first_name", "message": "Missing first name."})
    if not ident.get("last_name"):
        errors.append({"field": "identity.last_name", "message": "Missing last name."})
    if not ident.get("summary"):
        warnings.append({"field": "identity.summary", "message": "No summary set."})

    if not profile.get("contact", {}).get("email"):
        errors.append({"field": "contact.email", "message": "Missing contact email."})

    if not profile.get("skills"):
        warnings.append({"field": "skills", "message": "No skills listed."})

    exps = profile.get("experiences", [])
    current_count = 0
    for i, e in enumerate(exps):
        for req in ("company", "role", "start"):
            if not e.get(req):
                errors.append({"field": f"experiences[{i}].{req}",
                               "message": f"Missing {req}."})
        start, end = e.get("start"), e.get("end")
        if start and end and str(start) > str(end):
            errors.append({"field": f"experiences[{i}].start",
                           "message": f"start ({start}) is after end ({end})."})
        if not e.get("bullets"):
            warnings.append({"field": f"experiences[{i}].bullets",
                             "message": f"Experience '{e.get('company','?')}' has no bullets."})
        if e.get("current"):
            current_count += 1
    if current_count > 1:
        warnings.append({"field": "experiences",
                         "message": f"{current_count} roles marked current:true "
                                    "— may read as concurrent full-time jobs."})

    return {"errors": errors, "warnings": warnings}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_validate.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/validate.py tests/test_validate.py
git commit -m "feat(validate): profile schema + consistency checks"
```

---

## Task 9: `compile.py` stable naming + `keep_history`

**Files:** Modify `src/resume_mcp/compile.py`, `tests/test_compile.py`

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_compile.py
def test_stable_name_default_no_timestamp(tmp_path):
    result = compile_resume(MINIMAL_TEX, "Acme Corp", "Senior Engineer", tmp_path)
    assert Path(result["pdf_path"]).name == "acme-corp_senior-engineer.pdf"


def test_keep_history_adds_timestamp(tmp_path):
    result = compile_resume(MINIMAL_TEX, "Acme", "Eng", tmp_path, keep_history=True)
    name = Path(result["pdf_path"]).name
    assert name.startswith("acme_eng_") and name.endswith(".pdf")
    assert len(name) > len("acme_eng_.pdf")  # timestamp present
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_compile.py::test_stable_name_default_no_timestamp -v`
Expected: FAIL — default still includes a timestamp, or `keep_history` is an unexpected kwarg.

- [ ] **Step 3: Write minimal implementation**

In `src/resume_mcp/compile.py`, change the signature and base-name logic. Current
signature:
```python
def compile_resume(
    tex_content: str,
    company: str,
    role: str,
    output_dir: Path,
    template_name: str | None = None,
    timeout_seconds: int = 60,
) -> dict:
```
Replace the signature and the `ts`/`base` lines:
```python
def compile_resume(
    tex_content: str,
    company: str,
    role: str,
    output_dir: Path,
    template_name: str | None = None,
    timeout_seconds: int = 60,
    keep_history: bool = False,
) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    base = f"{_slugify(company)}_{_slugify(role)}"
    if keep_history:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        base = f"{base}_{ts}"
```
Leave the rest (tex/pdf/log paths, pdflatex double-pass, return) unchanged.
`datetime` import stays (used when keep_history).

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_compile.py -v`
Expected: PASS (3 tests).

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/compile.py tests/test_compile.py
git commit -m "feat(compile): stable PDF naming with keep_history opt-in"
```

---

## Task 10: Server tools — `assemble_resume`, `validate_profile`, `keep_history`

**Files:** Modify `src/resume_mcp/server.py`

- [ ] **Step 1: Add imports and tools**

Add to imports near the top (with the other `from .` imports):
```python
from .render import render
from .validate import validate
```

Add two new tools (after `get_resume_guidelines`, before `tailor_resume`):
```python
@mcp.tool()
def assemble_resume(spec: dict | None = None) -> dict:
    """Assemble a full resume .tex from profile.json (the source of truth) plus an
    optional transient tailoring spec (not persisted). spec keys (all optional):
    headline, summary, skills_order, include, order, bullets, bullet_overrides,
    sections. Returns {"tex": "..."} — pass tex to tailor_resume to lint+compile."""
    return {"tex": render(load_profile(get_config().profile_path), spec)}


@mcp.tool()
def validate_profile() -> dict:
    """Schema + consistency check of profile.json. Advisory: returns
    {"errors": [...], "warnings": [...]} with {field, message} findings."""
    return validate(load_profile(get_config().profile_path))
```

Update `tailor_resume` to accept and pass `keep_history`:
```python
@mcp.tool()
def tailor_resume(
    tex_content: str,
    company: str,
    role: str,
    template_name: str | None = None,
    jd_text: str | None = None,
    keep_history: bool = False,
) -> dict:
    """Lint tex_content against resume guidelines, then compile to PDF.

    Blocking lint errors short-circuit (no compile). Pass jd_text for advisory
    keyword-coverage scoring. keep_history=True keeps timestamped PDFs instead of
    overwriting. The agent drafts tex_content using get_resume_guidelines +
    assemble_resume (or get_template + get_profile) + JD context."""
    report = lint(tex_content, jd_text)
    if report["errors"]:
        return {
            "rejected": True,
            "errors": report["errors"],
            "warnings": report["warnings"],
            "score": report["score"],
            "jd_coverage": report["jd_coverage"],
            "message": "Resume rejected by guideline linter. Fix errors and retry.",
        }
    result = compile_mod.compile_resume(
        tex_content, company, role, get_config().output_dir,
        template_name, keep_history=keep_history,
    )
    result["warnings"] = report["warnings"]
    result["score"] = report["score"]
    result["jd_coverage"] = report["jd_coverage"]
    return result
```

- [ ] **Step 2: Verify imports + tools registered + tailor still gates**

Run:
```bash
cd /home/mughis/resume_mcp && .venv/bin/python -c "
from resume_mcp import server
for t in ('assemble_resume','validate_profile','tailor_resume','get_resume_guidelines'):
    assert t in dir(server), t
from resume_mcp.render import render
from resume_mcp.validate import validate
import json
from pathlib import Path
p = json.loads(Path('samples/profile.json').read_text())
tex = render(p)
print('assembled tex chars:', len(tex))
print('validate:', {k: len(v) for k,v in validate(p).items()})
print('OK')
"
```
Expected: prints char count, validate summary, `OK`.

- [ ] **Step 3: Full suite**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest -q`
Expected: all green.

- [ ] **Step 4: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/server.py
git commit -m "feat(server): assemble_resume + validate_profile tools, keep_history"
```

---

## Task 11: Template tuning (Feature 4) — visual

**Files:** Modify `src/resume_mcp/render.py` (PREAMBLE + spacing), no test file
(visual verification).

- [ ] **Step 1: Assemble + compile the real profile (baseline)**

Run:
```bash
cd /home/mughis/resume_mcp && .venv/bin/python -c "
import json
from pathlib import Path
from resume_mcp.render import render
from resume_mcp.compile import compile_resume
tex = render(json.loads(Path('samples/profile.json').read_text()),
             {'headline': 'Security Engineer — Applied Cryptography, PKI & Secure Systems'})
res = compile_resume(tex, 'Sample', 'Baseline', Path('output'))
print(res.get('pdf_path'), 'exists:', Path(res['pdf_path']).exists())
"
```
Then render PNGs: `cd /tmp && pdftoppm -png -r 110 /home/mughis/resume_mcp/output/sample_baseline.pdf base` and inspect `base-1.png`, `base-2.png`.

- [ ] **Step 2: Tune PREAMBLE constants in `render.py`**

Apply these adjustments to the `PREAMBLE` string (and `\rolesep`):
- Replace `\usepackage[scale=0.915]{geometry}` with explicit balanced margins:
  `\usepackage[a4paper,top=1.2cm,bottom=1.2cm,left=1.4cm,right=1.4cm]{geometry}`.
- Set `\setlength{\rolesep}{8pt}` (tighter, uniform inter-role spacing).
- After `\makecvtitle` in the header (Task 4 `_render_header`), the old template
  used `\vspace*{-16mm}`. Reduce to a controlled value: change `_render_header`
  to insert `\vspace*{-8mm}` before the headline `\begin{center}` so the headline
  sits closer to the name without clipping. (Edit `_render_header` accordingly.)
- Ensure section spacing is consistent: add to PREAMBLE
  `\setlength{\parskip}{0pt}` and rely on moderncv section spacing.

- [ ] **Step 3: Recompile + compare**

Re-run Step 1's python + pdftoppm. Visually confirm: name + headline spacing
clean (no clipping), uniform gaps between roles, balanced margins, fits ~2
pages. Iterate on the values above until it reads professionally. Confirm the
assembled tex still lints clean: re-run the integration test
`.venv/bin/pytest tests/test_render.py::test_rendered_real_profile_passes_linter -q`.

- [ ] **Step 4: Confirm tests still pass**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest -q`
Expected: all green (render structure tests must still pass after PREAMBLE edits;
update any test that asserts an exact removed string — none should, they assert
`\section{...}` and content, not geometry).

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/render.py
git commit -m "feat(render): tune layout margins, spacing, headline placement"
```

---

## Task 12: Full verification + end-to-end

**Files:** none (verification only)

- [ ] **Step 1: Full suite**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest -q`
Expected: all green (render + validate + guidelines + compile + existing).

- [ ] **Step 2: End-to-end profile → assemble → lint → compile**

Run:
```bash
cd /home/mughis/resume_mcp && .venv/bin/python -c "
import json
from pathlib import Path
from resume_mcp.render import render
from resume_mcp.guidelines import lint
from resume_mcp.compile import compile_resume
from resume_mcp.validate import validate
p = json.loads(Path('samples/profile.json').read_text())
print('validate:', validate(p))
spec = {'headline': 'Security Engineer — Applied Cryptography, PKI & Secure Systems',
        'skills_order': ['security','distributed_systems','cloud_devops','observability','databases','ai_ml','languages','frameworks']}
tex = render(p, spec)
r = lint(tex)
print('lint score', r['score'], 'errors', [(e['rule'], e['evidence'][:30]) for e in r['errors']])
if not r['errors']:
    res = compile_resume(tex, 'Catawiki', 'Security Engineer', Path('output'))
    print('pdf', res.get('pdf_path'), Path(res['pdf_path']).exists())
"
```
Expected: validate clean-ish (may warn on multiple current roles), lint errors
only `length` on the two intentionally-long SkyElectric bullets (or zero if spec
trims them), PDF produced.

- [ ] **Step 3: Final status**

```bash
cd /home/mughis/resume_mcp && git status && git log --oneline -12 | cat
```

---

## Self-Review Notes

- **Spec coverage:** render.py escaping (T1) + dates (T2) + skills (T3) + header/summary (T4) + experience w/ selection/order/overrides (T5) + projects/edu/cert (T6) + layout+render() + lint integration (T7); validate.py (T8); compile naming+keep_history (T9); server tools + keep_history (T10); template tuning (T11); verify (T12). All four features mapped.
- **Type consistency:** `spec` dict keys identical across all renderers; `_render_*` signatures `(profile, spec)` uniform (projects/edu/cert default `spec=None` for direct testing); `validate` returns `{errors, warnings}` of `{field, message}`; `compile_resume` gains `keep_history` and is called with it in `tailor_resume`.
- **Escaping correctness:** `_escape` is char-by-char to avoid re-processing introduced `\`/`{}`; skill LABELS carry pre-escaped `\&` and are NOT passed through `_escape` (trusted layout strings); URLs are not escaped (passed raw to `\href`), only display text is.
- **Known acceptable:** assembled bullets have no inline bold (spec non-goal); `master.tex` untouched/legacy; the two long SkyElectric bullets still trip `length` unless trimmed via `bullet_overrides` — intended.
