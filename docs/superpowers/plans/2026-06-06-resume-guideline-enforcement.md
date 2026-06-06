# Resume Guideline Enforcement Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Force resume content through a deterministic guideline linter (hard gate in `tailor_resume`) and expose the guidelines to the drafting agent, while fixing the `pdflatex` false-failure that rejects valid resumes.

**Architecture:** A new pure module `guidelines.py` holds both the human-readable `RESUME_GUIDELINES` text and a `lint(tex, jd_text)` function. `server.py` exposes the guidelines as a tool and runs the linter inside `tailor_resume` before compiling — blocking errors short-circuit, JD gaps are warnings. `compile.py` drops `-halt-on-error`, runs `pdflatex` twice, and judges success by PDF existence.

**Tech Stack:** Python 3.11, FastMCP (`mcp.server.fastmcp`), pytest, stdlib `re`/`subprocess`. No new dependencies.

---

## File Structure

- `src/resume_mcp/guidelines.py` (new) — guidelines text + `lint()` + private check helpers. One responsibility: deterministic content quality.
- `src/resume_mcp/server.py` (modify) — add `get_resume_guidelines` tool; extend `tailor_resume` with `jd_text` + lint gate.
- `src/resume_mcp/compile.py` (modify) — remove `-halt-on-error`, double-pass, success by `pdf_path.exists()`.
- `tests/test_guidelines.py` (new) — unit tests per check + score + jd coverage.
- `tests/test_compile.py` (new) — regression: microtype-warning tex still yields a PDF (skips if `pdflatex` absent).

### Shared data shapes (used across tasks)

A **finding** is a dict: `{"rule": str, "message": str, "evidence": str}`.

`lint(tex_content, jd_text=None)` returns:
```python
{
  "errors":   list[finding],   # blocking
  "warnings": list[finding],   # advisory
  "score":    int,             # 0-100
  "jd_coverage": {"matched": list[str], "missing": list[str]} | None,
}
```

---

## Task 1: Module scaffold + content/bullet/role helpers

**Files:**
- Create: `src/resume_mcp/guidelines.py`
- Test: `tests/test_guidelines.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_guidelines.py
from __future__ import annotations

from resume_mcp.guidelines import _content_regions, _bullets, _role_blocks, _plain


SAMPLE = r"""
\name{A}{B}
\begin{center}\faMobile +92 contact me@x.com\end{center}
\section{SUMMARY}
Security engineer.
\section{PROFESSIONAL EXPERIENCE}
\customcventry{2024}{}{Senior Engineer,}{Remote}{}{
\begin{itemize}
\item \textbf{Architected} a KMS-backed PKI securing 20K+ devices.
\item Reduced telemetry 99.6\%.
\end{itemize}}
\customcventry{2016-2020}{}{BS CS}{Uni}{}{}
"""


def test_content_regions_drops_header():
    content = _content_regions(SAMPLE)
    assert "SUMMARY" in content
    assert "contact" not in content  # header before first \section excluded


def test_bullets_extracted():
    bullets = _bullets(_content_regions(SAMPLE))
    assert len(bullets) == 2
    assert "Architected" in bullets[0]


def test_plain_strips_latex():
    assert _plain(r"\textbf{Architected} a PKI \& mTLS") == "Architected a PKI & mTLS"


def test_role_blocks_only_with_bullets():
    roles = _role_blocks(_content_regions(SAMPLE))
    # the education customcventry has no \item, so only 1 role block with bullets
    assert len(roles) == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_guidelines.py -v`
Expected: FAIL — `ModuleNotFoundError`/`ImportError: cannot import name '_content_regions'`.

- [ ] **Step 3: Write minimal implementation**

```python
# src/resume_mcp/guidelines.py
from __future__ import annotations

import re

_SECTION_RE = re.compile(r"\\section\b")
_ITEM_RE = re.compile(r"\\item\b(.*?)(?=\\item\b|\\end\{itemize\}|$)", re.S)
_ROLE_RE = re.compile(
    r"\\customcventry.*?(?=\\customcventry|\\section|\\end\{document\}|$)", re.S
)
_CMD_RE = re.compile(r"\\[a-zA-Z]+\*?")
_BRACE_RE = re.compile(r"[{}]")
_WS_RE = re.compile(r"\s+")
_LATEX_AMP = "\\&"


def _content_regions(tex: str) -> str:
    """Everything from the first \\section onward (drops preamble + contact header)."""
    m = _SECTION_RE.search(tex)
    return tex[m.start():] if m else tex


def _bullets(content: str) -> list[str]:
    return [b.strip() for b in _ITEM_RE.findall(content)]


def _role_blocks(content: str) -> list[str]:
    """customcventry blocks that actually contain bullets (experience roles)."""
    return [b for b in _ROLE_RE.findall(content) if "\\item" in b]


def _plain(s: str) -> str:
    """Strip LaTeX commands/braces to readable text. Preserve escaped ampersand."""
    s = s.replace(_LATEX_AMP, "\x00")
    s = _CMD_RE.sub(" ", s)
    s = _BRACE_RE.sub(" ", s)
    s = s.replace("\x00", "&")
    return _WS_RE.sub(" ", s).strip()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_guidelines.py -v`
Expected: PASS (4 passed).

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/guidelines.py tests/test_guidelines.py
git commit -m "feat(guidelines): content/bullet/role parsing helpers"
```

---

## Task 2: Weak-verb check

**Files:**
- Modify: `src/resume_mcp/guidelines.py`
- Test: `tests/test_guidelines.py`

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_guidelines.py
from resume_mcp.guidelines import _check_weak_verbs


def test_weak_verb_fires_on_responsible_for():
    findings = _check_weak_verbs([r"\item Responsible for managing servers."])
    assert findings and findings[0]["rule"] == "weak_verb"
    assert "Responsible for" in findings[0]["evidence"]


def test_weak_verb_passes_strong_opener():
    findings = _check_weak_verbs([r"\item \textbf{Architected} a PKI."])
    assert findings == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_guidelines.py::test_weak_verb_fires_on_responsible_for -v`
Expected: FAIL — `ImportError: cannot import name '_check_weak_verbs'`.

- [ ] **Step 3: Write minimal implementation**

```python
# append to src/resume_mcp/guidelines.py
WEAK_OPENERS = (
    "responsible for",
    "worked on",
    "helped",
    "assisted",
    "various",
    "tasked with",
    "duties included",
)


def _check_weak_verbs(bullets: list[str]) -> list[dict]:
    findings = []
    for b in bullets:
        plain = _plain(b).lower().removeprefix("item ").lstrip()
        for phrase in WEAK_OPENERS:
            if plain.startswith(phrase):
                findings.append({
                    "rule": "weak_verb",
                    "message": f"Bullet opens with weak/passive phrase '{phrase}'. "
                               "Lead with a strong action verb.",
                    "evidence": _plain(b)[:80],
                })
                break
    return findings
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_guidelines.py -v`
Expected: PASS (all).

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/guidelines.py tests/test_guidelines.py
git commit -m "feat(guidelines): weak-verb blocking check"
```

---

## Task 3: Quantification check

**Files:**
- Modify: `src/resume_mcp/guidelines.py`
- Test: `tests/test_guidelines.py`

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_guidelines.py
from resume_mcp.guidelines import _check_quantification


def test_quantification_fails_role_without_numbers():
    role = r"\customcventry{}{}{Eng,}{X}{}{\item Built things. \item Did work.}"
    findings = _check_quantification([role])
    assert findings and findings[0]["rule"] == "quantification"


def test_quantification_passes_role_with_metric():
    role = r"\customcventry{}{}{Eng,}{X}{}{\item Cut latency 40\%. \item Shipped.}"
    findings = _check_quantification([role])
    assert findings == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_guidelines.py::test_quantification_fails_role_without_numbers -v`
Expected: FAIL — `ImportError`.

- [ ] **Step 3: Write minimal implementation**

```python
# append to src/resume_mcp/guidelines.py
_METRIC_RE = re.compile(r"[\d%$]")


def _check_quantification(role_blocks: list[str]) -> list[dict]:
    findings = []
    for role in role_blocks:
        body = "".join(_bullets(role))
        if not _METRIC_RE.search(body):
            title = _plain(role)[:60]
            findings.append({
                "rule": "quantification",
                "message": "Role has no quantified impact (no number, %, or $). "
                           "Add at least one metric.",
                "evidence": title,
            })
    return findings
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_guidelines.py -v`
Expected: PASS (all).

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/guidelines.py tests/test_guidelines.py
git commit -m "feat(guidelines): quantification blocking check"
```

---

## Task 4: First-person check

**Files:**
- Modify: `src/resume_mcp/guidelines.py`
- Test: `tests/test_guidelines.py`

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_guidelines.py
from resume_mcp.guidelines import _check_first_person


def test_first_person_fires():
    findings = _check_first_person("I built our platform for my team.")
    assert findings and findings[0]["rule"] == "first_person"


def test_first_person_ignores_us_market_acronyms():
    findings = _check_first_person("Delivered systems across US, EU, MENA markets.")
    assert findings == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_guidelines.py::test_first_person_fires -v`
Expected: FAIL — `ImportError`.

- [ ] **Step 3: Write minimal implementation**

```python
# append to src/resume_mcp/guidelines.py
_FIRST_PERSON_RE = re.compile(r"\b(I|[Ww]e|[Mm]y|[Oo]ur|[Mm]e)\b")


def _check_first_person(content: str) -> list[dict]:
    plain = _plain(content)
    hits = sorted({m.group(0) for m in _FIRST_PERSON_RE.finditer(plain)})
    if not hits:
        return []
    return [{
        "rule": "first_person",
        "message": "First-person pronouns found; resumes use implied subject.",
        "evidence": ", ".join(hits),
    }]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_guidelines.py -v`
Expected: PASS (all). Note: `_plain` runs on already-stripped text harmlessly; "US"/"EU"/"MENA" never match the pronoun set.

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/guidelines.py tests/test_guidelines.py
git commit -m "feat(guidelines): first-person blocking check"
```

---

## Task 5: ATS-safety check

**Files:**
- Modify: `src/resume_mcp/guidelines.py`
- Test: `tests/test_guidelines.py`

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_guidelines.py
from resume_mcp.guidelines import _check_ats_safe


def test_ats_unsafe_non_ascii_in_content():
    findings = _check_ats_safe(r"\section{X} Built a piñata pipeline.")
    rules = {f["rule"] for f in findings}
    assert "ats_unsafe" in rules


def test_ats_unsafe_tabular_in_content():
    findings = _check_ats_safe(r"\section{X}\begin{tabular}{cc}a&b\end{tabular}")
    rules = {f["rule"] for f in findings}
    assert "ats_unsafe" in rules


def test_ats_safe_clean_content_passes():
    findings = _check_ats_safe(r"\section{X} Cut latency 40\% via mTLS.")
    assert findings == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_guidelines.py::test_ats_unsafe_non_ascii_in_content -v`
Expected: FAIL — `ImportError`.

- [ ] **Step 3: Write minimal implementation**

```python
# append to src/resume_mcp/guidelines.py
_TABULAR_RE = re.compile(r"\\begin\{tabular\}|\\begin\{multicols\}|\\multicolumn")


def _check_ats_safe(content: str) -> list[dict]:
    findings = []
    non_ascii = sorted({ch for ch in content if ord(ch) > 127})
    if non_ascii:
        findings.append({
            "rule": "ats_unsafe",
            "message": "Non-ASCII characters in content break some ATS parsers. "
                       "Use ASCII or proper LaTeX escapes.",
            "evidence": " ".join(non_ascii)[:80],
        })
    if _TABULAR_RE.search(content):
        findings.append({
            "rule": "ats_unsafe",
            "message": "tabular/multicol inside content is unreliable for ATS. "
                       "Use itemize bullets.",
            "evidence": "tabular/multicol in body",
        })
    return findings
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_guidelines.py -v`
Expected: PASS (all).

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/guidelines.py tests/test_guidelines.py
git commit -m "feat(guidelines): ATS-safety blocking check"
```

---

## Task 6: Length checks (per-bullet blocks; total warns)

**Files:**
- Modify: `src/resume_mcp/guidelines.py`
- Test: `tests/test_guidelines.py`

Per-bullet length is a crisp signal → blocking error. Total length is a fuzzy
2-page proxy → warning (avoids false blocks), per the spec's "fuzzy ⇒ warning".

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_guidelines.py
from resume_mcp.guidelines import _check_length


def test_length_blocks_overlong_bullet():
    long_bullet = r"\item " + ("word " * 60)  # ~300 chars plain
    errors, warnings = _check_length([long_bullet], total_chars=500)
    assert any(f["rule"] == "length" for f in errors)


def test_length_warns_on_big_total_only():
    short = r"\item Cut latency 40\%."
    errors, warnings = _check_length([short], total_chars=9000)
    assert errors == []
    assert any(f["rule"] == "length_total" for f in warnings)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_guidelines.py::test_length_blocks_overlong_bullet -v`
Expected: FAIL — `ImportError`.

- [ ] **Step 3: Write minimal implementation**

```python
# append to src/resume_mcp/guidelines.py
_MAX_BULLET_CHARS = 240
_MAX_TOTAL_CHARS = 8000  # ~2-page plain-text proxy


def _check_length(bullets: list[str], total_chars: int) -> tuple[list[dict], list[dict]]:
    errors, warnings = [], []
    for b in bullets:
        plain = _plain(b).removeprefix("item ").strip()
        if len(plain) > _MAX_BULLET_CHARS:
            errors.append({
                "rule": "length",
                "message": f"Bullet exceeds {_MAX_BULLET_CHARS} chars (~2 lines). "
                           "Tighten to one impact per bullet.",
                "evidence": plain[:80] + "...",
            })
    if total_chars > _MAX_TOTAL_CHARS:
        warnings.append({
            "rule": "length_total",
            "message": f"Content ~{total_chars} chars may exceed 2 pages. "
                       "Consider trimming older roles.",
            "evidence": f"{total_chars} chars",
        })
    return errors, warnings
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_guidelines.py -v`
Expected: PASS (all).

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/guidelines.py tests/test_guidelines.py
git commit -m "feat(guidelines): length checks (bullet blocks, total warns)"
```

---

## Task 7: Buzzword check

**Files:**
- Modify: `src/resume_mcp/guidelines.py`
- Test: `tests/test_guidelines.py`

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_guidelines.py
from resume_mcp.guidelines import _check_buzzwords


def test_buzzword_fires():
    findings = _check_buzzwords("A rockstar ninja who loves synergy.")
    rules = {f["rule"] for f in findings}
    assert rules == {"buzzword"}
    assert len(findings) == 3


def test_buzzword_clean_passes():
    findings = _check_buzzwords("Architected a KMS-backed PKI.")
    assert findings == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_guidelines.py::test_buzzword_fires -v`
Expected: FAIL — `ImportError`.

- [ ] **Step 3: Write minimal implementation**

```python
# append to src/resume_mcp/guidelines.py
BANNED_BUZZWORDS = (
    "synergy",
    "rockstar",
    "ninja",
    "go-getter",
    "think outside the box",
    "team player",
    "hard worker",
    "detail-oriented",
)


def _check_buzzwords(content: str) -> list[dict]:
    plain = _plain(content).lower()
    findings = []
    for word in BANNED_BUZZWORDS:
        if word in plain:
            findings.append({
                "rule": "buzzword",
                "message": f"Buzzword '{word}' adds no signal. Replace with a "
                           "concrete, evidenced claim.",
                "evidence": word,
            })
    return findings
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_guidelines.py -v`
Expected: PASS (all).

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/guidelines.py tests/test_guidelines.py
git commit -m "feat(guidelines): buzzword blocking check"
```

---

## Task 8: JD coverage (warning + data)

**Files:**
- Modify: `src/resume_mcp/guidelines.py`
- Test: `tests/test_guidelines.py`

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_guidelines.py
from resume_mcp.guidelines import _jd_coverage


def test_jd_coverage_matched_and_missing():
    resume = "Built Kubernetes and Terraform pipelines on AWS."
    jd = "We need Kubernetes, Terraform, and Datadog experience on AWS."
    cov = _jd_coverage(resume, jd)
    assert "kubernetes" in cov["matched"]
    assert "terraform" in cov["matched"]
    assert "datadog" in cov["missing"]


def test_jd_coverage_none_without_jd():
    assert _jd_coverage("anything", None) is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_guidelines.py::test_jd_coverage_matched_and_missing -v`
Expected: FAIL — `ImportError`.

- [ ] **Step 3: Write minimal implementation**

```python
# append to src/resume_mcp/guidelines.py
_TOKEN_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9+#.\-]{2,}")
_STOPWORDS = frozenset("""
the a an and or of for to in on with we you our your need needs require required
experience years strong plus etc using will work role team building build across
have has been their they them this that from into are is be as at by it its
""".split())


def _jd_coverage(resume_plain: str, jd_text: str | None) -> dict | None:
    if not jd_text:
        return None
    resume_tokens = {t.lower() for t in _TOKEN_RE.findall(resume_plain)}
    jd_tokens = [t.lower() for t in _TOKEN_RE.findall(jd_text)]
    candidates: list[str] = []
    seen = set()
    for t in jd_tokens:
        if t in _STOPWORDS or t in seen:
            continue
        seen.add(t)
        candidates.append(t)
    matched = [t for t in candidates if t in resume_tokens]
    missing = [t for t in candidates if t not in resume_tokens][:40]
    return {"matched": matched, "missing": missing}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_guidelines.py -v`
Expected: PASS (all).

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/guidelines.py tests/test_guidelines.py
git commit -m "feat(guidelines): JD keyword coverage (advisory)"
```

---

## Task 9: Score

**Files:**
- Modify: `src/resume_mcp/guidelines.py`
- Test: `tests/test_guidelines.py`

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_guidelines.py
from resume_mcp.guidelines import _score


def test_score_fewer_errors_scores_higher():
    one_err = _score([{"rule": "weak_verb"}], [], None)
    no_err = _score([], [], None)
    assert no_err > one_err


def test_score_higher_coverage_scores_higher():
    low = _score([], [], {"matched": ["a"], "missing": ["b", "c", "d"]})
    high = _score([], [], {"matched": ["a", "b", "c"], "missing": ["d"]})
    assert high > low


def test_score_clamped_0_100():
    assert _score([{"rule": "x"}] * 20, [], None) == 0
    assert _score([], [], None) == 100
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_guidelines.py::test_score_fewer_errors_scores_higher -v`
Expected: FAIL — `ImportError`.

- [ ] **Step 3: Write minimal implementation**

```python
# append to src/resume_mcp/guidelines.py
def _score(errors: list[dict], warnings: list[dict], jd_coverage: dict | None) -> int:
    structural = 100 - 20 * len(errors) - 3 * len(warnings)
    structural = max(0, min(100, structural))
    if jd_coverage is None:
        return structural
    total = len(jd_coverage["matched"]) + len(jd_coverage["missing"])
    cov_pct = 100 if total == 0 else round(100 * len(jd_coverage["matched"]) / total)
    return max(0, min(100, round(0.7 * structural + 0.3 * cov_pct)))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_guidelines.py -v`
Expected: PASS (all).

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/guidelines.py tests/test_guidelines.py
git commit -m "feat(guidelines): advisory 0-100 score"
```

---

## Task 10: `lint()` orchestrator + `RESUME_GUIDELINES`

**Files:**
- Modify: `src/resume_mcp/guidelines.py`
- Test: `tests/test_guidelines.py`

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_guidelines.py
from resume_mcp.guidelines import lint, RESUME_GUIDELINES


GOOD = r"""
\section{SUMMARY}
Security engineer with 7+ years.
\section{EXPERIENCE}
\customcventry{2024}{}{Senior Engineer,}{Remote}{}{
\begin{itemize}
\item \textbf{Architected} a KMS-backed PKI securing 20K+ devices.
\item Cut telemetry 99.6\% via custom compression.
\end{itemize}}
"""

BAD = r"""
\section{EXPERIENCE}
\customcventry{2024}{}{Engineer,}{Remote}{}{
\begin{itemize}
\item Responsible for various tasks; I am a rockstar.
\end{itemize}}
"""


def test_lint_good_resume_no_errors():
    result = lint(GOOD)
    assert result["errors"] == []
    assert result["score"] >= 90
    assert result["jd_coverage"] is None


def test_lint_bad_resume_collects_errors():
    result = lint(BAD)
    rules = {f["rule"] for f in result["errors"]}
    assert {"weak_verb", "first_person", "buzzword", "quantification"} <= rules
    assert result["score"] < 60


def test_lint_with_jd_populates_coverage():
    result = lint(GOOD, jd_text="Need Kubernetes and PKI experience.")
    assert result["jd_coverage"] is not None
    assert "kubernetes" in result["jd_coverage"]["missing"]


def test_lint_never_raises_on_garbage():
    result = lint("\\section{} not really latex {{{")
    assert "errors" in result and "score" in result


def test_guidelines_text_mentions_no_fabrication():
    assert "fabricat" in RESUME_GUIDELINES.lower() or "true" in RESUME_GUIDELINES.lower()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_guidelines.py::test_lint_good_resume_no_errors -v`
Expected: FAIL — `ImportError: cannot import name 'lint'`.

- [ ] **Step 3: Write minimal implementation**

```python
# append to src/resume_mcp/guidelines.py
RESUME_GUIDELINES = """\
RESUME GUIDELINES (follow strictly when drafting tex_content)

CONTENT
- Lead every bullet with a strong action verb and the impact/result first.
- Quantify: every role must show numbers (%, $, counts, scale, latency, uptime).
- One impact per bullet; keep each bullet to <= 2 lines (~240 chars).
- Use STAR shape (Situation/Task -> Action -> measurable Result), compressed.

HONESTY (HARD RULE)
- Never fabricate a skill, tool, metric, title, or responsibility.
- Mirror the job description's terminology ONLY where the claim is true.
- A JD keyword you do not actually have is left as a gap. Do not invent it.

FORBIDDEN
- Weak/passive openers: Responsible for, Worked on, Helped, Assisted, Various,
  Tasked with, Duties included.
- Buzzwords: synergy, rockstar, ninja, go-getter, think outside the box,
  team player, hard worker, detail-oriented.
- First-person pronouns (I, we, my, our, me). Use implied subject.

FORMAT (ATS-SAFE)
- ASCII only in content, or proper LaTeX escapes (\\&, \\%, ---, $\\rightarrow$).
- No tables/multicol inside content sections; use itemize bullets.
- Keep to <= 2 pages; trim or compress older roles first.
- One clear title per role; avoid implying multiple concurrent full-time jobs.

The linter in tailor_resume enforces the FORBIDDEN and FORMAT rules as hard
blocks and reports JD coverage as advisory. Fix all reported errors and retry.
"""


def lint(tex_content: str, jd_text: str | None = None) -> dict:
    try:
        content = _content_regions(tex_content)
        bullets = _bullets(content)
        roles = _role_blocks(content)
        errors: list[dict] = []
        warnings: list[dict] = []
        errors += _check_weak_verbs(bullets)
        errors += _check_quantification(roles)
        errors += _check_first_person(content)
        errors += _check_ats_safe(content)
        len_errors, len_warnings = _check_length(bullets, total_chars=len(_plain(content)))
        errors += len_errors
        warnings += len_warnings
        errors += _check_buzzwords(content)
        jd_coverage = _jd_coverage(_plain(content), jd_text)
        if jd_coverage and jd_coverage["missing"]:
            warnings.append({
                "rule": "jd_coverage",
                "message": "JD terms not found in resume (add only if genuinely true): "
                           + ", ".join(jd_coverage["missing"][:15]),
                "evidence": f"{len(jd_coverage['matched'])} matched / "
                            f"{len(jd_coverage['missing'])} missing",
            })
        return {
            "errors": errors,
            "warnings": warnings,
            "score": _score(errors, warnings, jd_coverage),
            "jd_coverage": jd_coverage,
        }
    except Exception as exc:  # never crash the caller
        return {
            "errors": [],
            "warnings": [{"rule": "lint_error", "message": str(exc), "evidence": ""}],
            "score": 0,
            "jd_coverage": None,
        }
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_guidelines.py -v`
Expected: PASS (all). If `test_lint_bad_resume_collects_errors` misses `quantification`, confirm BAD's role has no digit — it doesn't, so the role fails quantification as intended.

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/guidelines.py tests/test_guidelines.py
git commit -m "feat(guidelines): lint() orchestrator + RESUME_GUIDELINES"
```

---

## Task 11: `get_resume_guidelines` tool

**Files:**
- Modify: `src/resume_mcp/server.py:79-104` (insert new tool before `tailor_resume`)

- [ ] **Step 1: Write the implementation**

Add this tool definition immediately after the `save_answer` tool (after line 88) and before `tailor_resume`:

```python
# src/resume_mcp/server.py — new tool
from .guidelines import RESUME_GUIDELINES, lint  # add to imports near top (line ~11)


@mcp.tool()
def get_resume_guidelines() -> str:
    """Strict rules for drafting high-performing, ATS-safe resume tex_content.

    Read this BEFORE drafting tex_content for tailor_resume. tailor_resume
    enforces the forbidden/format rules as hard blocks.
    """
    return RESUME_GUIDELINES
```

- [ ] **Step 2: Verify it imports and the server lists the tool**

Run:
```bash
cd /home/mughis/resume_mcp && .venv/bin/python -c "from resume_mcp import server; print('get_resume_guidelines' in dir(server))"
```
Expected: `True`

- [ ] **Step 3: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/server.py
git commit -m "feat(server): expose get_resume_guidelines tool"
```

---

## Task 12: `tailor_resume` lint gate + `jd_text`

**Files:**
- Modify: `src/resume_mcp/server.py:91-104`

- [ ] **Step 1: Replace the `tailor_resume` body**

```python
# src/resume_mcp/server.py — replace existing tailor_resume
@mcp.tool()
def tailor_resume(
    tex_content: str,
    company: str,
    role: str,
    template_name: str | None = None,
    jd_text: str | None = None,
) -> dict:
    """Lint tex_content against resume guidelines, then compile to PDF.

    Blocking lint errors short-circuit (no compile). Pass jd_text for advisory
    keyword-coverage scoring. The agent drafts tex_content using
    get_resume_guidelines + get_template + get_profile + JD context.
    """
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
        tex_content, company, role, get_config().output_dir, template_name
    )
    result["warnings"] = report["warnings"]
    result["score"] = report["score"]
    result["jd_coverage"] = report["jd_coverage"]
    return result
```

- [ ] **Step 2: Verify import + signature**

Run:
```bash
cd /home/mughis/resume_mcp && .venv/bin/python -c "
import inspect
from resume_mcp.guidelines import lint
r = lint(r'\\section{X}\\customcventry{}{}{Eng,}{R}{}{\\begin{itemize}\\item Responsible for stuff.\\end{itemize}}')
print('errors:', [e['rule'] for e in r['errors']])
assert r['errors'], 'expected rejection'
print('OK')
"
```
Expected: prints rule list incl. `weak_verb` and `quantification`, then `OK`.

- [ ] **Step 3: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/server.py
git commit -m "feat(server): lint gate + jd_text in tailor_resume"
```

---

## Task 13: Fix `compile.py` false-failure

**Files:**
- Modify: `src/resume_mcp/compile.py:43-82`

- [ ] **Step 1: Replace the subprocess + success logic**

Replace the `try/except` subprocess block and the success/failure return (lines 43–82) with a double-pass run, no `-halt-on-error`, success judged by PDF existence:

```python
# src/resume_mcp/compile.py — replace from the `try:` block through the final return
    cmd = [
        "pdflatex",
        "-interaction=nonstopmode",
        "-output-directory", str(output_dir),
        str(tex_path),
    ]
    result = None
    try:
        for _ in range(2):  # second pass settles cross-refs / layout
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=timeout_seconds
            )
    except subprocess.TimeoutExpired:
        return {
            "error": f"pdflatex timed out after {timeout_seconds}s",
            "tex_path": str(tex_path),
            "log_tail": "",
        }

    log_tail = ""
    if log_path.exists():
        log_text = log_path.read_text(errors="replace")
        log_tail = "\n".join(log_text.splitlines()[-50:])
    elif result is not None and result.stdout:
        log_tail = "\n".join(result.stdout.splitlines()[-50:])

    if not pdf_path.exists():
        return {
            "error": "pdflatex produced no PDF",
            "returncode": result.returncode if result else None,
            "tex_path": str(tex_path),
            "log_tail": log_tail,
        }

    return {
        "pdf_path": str(pdf_path),
        "tex_path": str(tex_path),
        "log_tail": log_tail,
        "template_name": template_name,
        "returncode": result.returncode if result else None,
    }
```

- [ ] **Step 2: Confirm `-halt-on-error` is gone**

Run: `cd /home/mughis/resume_mcp && grep -c "halt-on-error" src/resume_mcp/compile.py`
Expected: `0`

- [ ] **Step 3: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/compile.py
git commit -m "fix(compile): drop halt-on-error, double-pass, success by PDF existence"
```

---

## Task 14: Compile regression test (microtype warning still yields PDF)

**Files:**
- Create: `tests/test_compile.py`

- [ ] **Step 1: Write the test**

```python
# tests/test_compile.py
from __future__ import annotations

import shutil

import pytest

from resume_mcp.compile import compile_resume

pytestmark = pytest.mark.skipif(
    shutil.which("pdflatex") is None, reason="pdflatex not installed"
)

# moderncv banking style is what triggers the microtype warning in production;
# a minimal article doc still exercises the no-halt-on-error + PDF-existence path.
MINIMAL_TEX = r"""
\documentclass{article}
\usepackage{microtype}
\begin{document}
\section{Experience}
\textbf{Architected} a KMS-backed PKI securing 20K+ devices.
\end{document}
"""


def test_compile_returns_pdf_path(tmp_path):
    result = compile_resume(MINIMAL_TEX, "Acme", "Engineer", tmp_path)
    assert "pdf_path" in result, result
    assert result["pdf_path"].endswith(".pdf")
    from pathlib import Path
    assert Path(result["pdf_path"]).exists()
```

- [ ] **Step 2: Run the test**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_compile.py -v`
Expected: PASS (or SKIP if `pdflatex` missing).

- [ ] **Step 3: Commit**

```bash
cd /home/mughis/resume_mcp
git add tests/test_compile.py
git commit -m "test(compile): regression for PDF-existence success path"
```

---

## Task 15: Full suite + manual smoke

**Files:** none (verification only)

- [ ] **Step 1: Run the whole test suite**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest -v`
Expected: all pass (compile test may SKIP without pdflatex).

- [ ] **Step 2: Smoke the gate end-to-end on a real bad resume**

Run:
```bash
cd /home/mughis/resume_mcp && .venv/bin/python -c "
from resume_mcp.guidelines import lint
bad = r'\\section{E}\\customcventry{}{}{Eng,}{R}{}{\\begin{itemize}\\item Responsible for various things.\\end{itemize}}'
r = lint(bad, jd_text='Need Kubernetes and Terraform.')
print('score', r['score'])
print('errors', [e['rule'] for e in r['errors']])
print('missing', r['jd_coverage']['missing'])
"
```
Expected: low score, errors include `weak_verb`/`quantification`/`buzzword`, missing includes `kubernetes`/`terraform`.

- [ ] **Step 3: Final commit (if any cleanup)**

```bash
cd /home/mughis/resume_mcp
git status   # should be clean; commit only if cleanup was needed
```

---

## Task 16: Scope `length` and `weak_verb` to experience bullets only

**Discovered during end-to-end testing** against the canonical moderncv resume.

**Problem:** A moderncv resume places the SUMMARY paragraph and the CORE SKILLS keyword list inside bare `\begin{itemize}\item ...\end{itemize}` containers. The original `lint()` called `_bullets(content)` — which returns ALL `\item` entries in the document — and fed that list to both `_check_length` (per-bullet) and `_check_weak_verbs`. This caused legitimately-long summary and skills items (a summary bio running ~300 chars, a skills line listing dozens of technologies) to be false-flagged as `length` errors, and any summary starting with a weak phrase to be false-flagged as `weak_verb`.

**Rationale:** `quantification` was already correctly scoped to `_role_blocks()` (only `\customcventry` blocks containing `\item`), because summary/skills are bare itemize — not customcventry. The same principle applies: only PROFESSIONAL EXPERIENCE bullets warrant the per-bullet length and verb-quality rules; summary/skills content is intentionally structured differently.

**Fix:** Added `_experience_bullets(content)` helper that collects `_bullets()` from each `_role_blocks()` entry only, then replaced the `bullets` variable in `lint()` with `exp_bullets = _experience_bullets(content)` for both `_check_weak_verbs` and `_check_length`. The `total_chars` argument to `_check_length` remains `len(_plain(content))` — the total-length warning still considers the whole document. `_MAX_BULLET_CHARS` (240) is unchanged; genuine overlong experience bullets still block.

**Result:** Before fix — 4 `length` errors (2 false positives: summary bio, skills line; 2 real: KMS PKI bullet, secure OTA bullet). After fix — 2 `length` errors (only the real experience bullets remain). Tests grew from 59 to 63 (4 new tests covering the scoping logic and `_experience_bullets` unit test).

---

## Self-Review Notes

- **Spec coverage:** guidelines.py + lint (Tasks 1-10), get_resume_guidelines tool (11), tailor_resume gate + jd_text (12), compile fix (13-14), tests (1-10,14,15). Two-tier severity: blocks in Tasks 2-7 (length per-bullet), warnings = length_total + jd_coverage. No-fabrication encoded in RESUME_GUIDELINES (Task 10) and JD coverage never blocks (Task 8/12). All spec sections mapped.
- **Refinement vs spec:** total-length is a warning, not a block (spec called length "blocking" but flagged the 2-page proxy as fuzzy; fuzzy ⇒ warning per the spec's own severity principle). Per-bullet length still blocks.
- **Type consistency:** finding dict `{rule,message,evidence}` used uniformly; `lint` return keys (`errors/warnings/score/jd_coverage`) consistent across Tasks 10/12; `_check_length` returns a 2-tuple (errors, warnings) — caller in Task 10 unpacks it correctly.
