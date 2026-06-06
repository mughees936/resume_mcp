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


def _experience_bullets(content: str) -> list[str]:
    """Bullets inside experience role blocks only (excludes summary/skills itemize)."""
    out: list[str] = []
    for role in _role_blocks(content):
        out.extend(_bullets(role))
    return out


def _plain(s: str) -> str:
    """Strip LaTeX commands/braces to readable text. Preserve escaped ampersand."""
    s = s.replace(_LATEX_AMP, "\x00")
    s = _CMD_RE.sub(" ", s)
    s = _BRACE_RE.sub(" ", s)
    s = s.replace("\x00", "&")
    return _WS_RE.sub(" ", s).strip()


WEAK_OPENERS = (
    "responsible for",
    "worked on",
    "helped",
    "assisted",
    "various",
    "tasked with",
    "duties included",
)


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


def _check_weak_verbs(bullets: list[str]) -> list[dict]:
    findings = []
    for b in bullets:
        plain = _plain(b).lower().lstrip()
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


_MAX_BULLET_CHARS = 240
_MAX_TOTAL_CHARS = 8000  # ~2-page plain-text proxy


def _check_length(bullets: list[str], total_chars: int) -> tuple[list[dict], list[dict]]:
    errors, warnings = [], []
    for b in bullets:
        plain = _plain(b).strip()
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


_FIRST_PERSON_RE = re.compile(r"\b(I(?!/[Oo])|[Ww]e|[Mm]y|[Oo]ur|[Mm]e)\b")

_CONTEXT_WINDOW = 30


def _check_first_person(content: str) -> list[dict]:
    plain = _plain(content)
    matches = list(_FIRST_PERSON_RE.finditer(plain))
    if not matches:
        return []
    seen_tokens: set[str] = set()
    snippets: list[str] = []
    for m in matches:
        token = m.group(0)
        if token in seen_tokens:
            continue
        seen_tokens.add(token)
        start = max(0, m.start() - _CONTEXT_WINDOW)
        end = min(len(plain), m.end() + _CONTEXT_WINDOW)
        ctx = plain[start:end].strip()
        snippets.append(f'"{token}" in: \'...{ctx}...\'')
    return [{
        "rule": "first_person",
        "message": "First-person pronouns found; resumes use implied subject.",
        "evidence": "; ".join(snippets),
    }]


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


# {2,} minimum intentionally drops 1-char language names (Go, R, C) to avoid single-letter noise — known, accepted limitation
_TOKEN_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9+#.\-]{2,}")
_STOPWORDS = frozenset("""
the a an and or of for to in on with we you our your need needs require required
experience years strong plus etc using will work role team building build across
have has been their they them this that from into are is be as at by it its
""".split())


def _normalize_token(t: str) -> str:
    return t.rstrip(".,;:!?")


def _jd_coverage(resume_plain: str, jd_text: str | None) -> dict | None:
    if not jd_text:
        return None
    resume_tokens = {_normalize_token(t.lower()) for t in _TOKEN_RE.findall(resume_plain)}
    jd_tokens = [_normalize_token(t.lower()) for t in _TOKEN_RE.findall(jd_text)]
    candidates: list[str] = []
    seen = set()
    for t in jd_tokens:
        if t in _STOPWORDS or t in seen:
            continue
        seen.add(t)
        candidates.append(t)
    matched = [t for t in candidates if t in resume_tokens]
    missing = [t for t in candidates if t not in resume_tokens]
    return {"matched": matched, "missing": missing}


def _score(errors: list[dict], warnings: list[dict], jd_coverage: dict | None) -> int:
    structural = 100 - 20 * len(errors) - 3 * len(warnings)
    structural = max(0, min(100, structural))
    if jd_coverage is None:
        return structural
    total = len(jd_coverage["matched"]) + len(jd_coverage["missing"])
    cov_pct = 100 if total == 0 else round(100 * len(jd_coverage["matched"]) / total)
    return max(0, min(100, round(0.7 * structural + 0.3 * cov_pct)))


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
        roles = _role_blocks(content)
        exp_bullets = _experience_bullets(content)
        errors: list[dict] = []
        warnings: list[dict] = []
        errors += _check_weak_verbs(exp_bullets)
        errors += _check_quantification(roles)
        errors += _check_first_person(content)
        errors += _check_ats_safe(content)
        len_errors, len_warnings = _check_length(exp_bullets, total_chars=len(_plain(content)))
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
