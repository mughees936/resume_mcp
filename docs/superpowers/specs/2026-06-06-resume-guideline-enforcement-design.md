# Resume Guideline Enforcement — Design

Date: 2026-06-06
Project: resume_mcp
Status: approved (design), pending implementation plan

## Problem

`tailor_resume` accepts whatever `tex_content` the calling agent drafts and only
compiles it. There is no mechanism that pushes the agent toward high-performing
resume content, and nothing that catches weak bullets, missing metrics,
ATS-unsafe formatting, or buzzwords before a PDF is produced. Resume quality
depends entirely on the agent remembering best practices.

Separately, `compile.py` runs `pdflatex` with `-halt-on-error`, which turns the
benign moderncv+microtype warning (`\MT@gobble@to@nil has an extra }`) into a
fatal failure even though a correct PDF is produced. Valid resumes are rejected.

## Goal

Force resume content through strict, deterministic guidelines so generated
resumes are high-performing and ATS-safe, while never pressuring the agent to
fabricate skills. Fix the compile false-failure that blocks valid output.

## Non-goals

- No LLM call inside the MCP server. Enforcement stays deterministic, fast,
  free, and unit-testable.
- The server cannot set the calling agent's system prompt; "system prompt that
  forces the LLM" is delivered as a guidelines tool plus a hard linter gate —
  the closest mechanism that actually forces compliance.
- No new template engine, no resume-content generation server-side. The agent
  still drafts `tex_content`.

## Architecture

Single source of truth, two consumers:

```
guidelines.py
  ├── RESUME_GUIDELINES (str)            → exposed via get_resume_guidelines()
  └── lint(tex, jd_text) -> LintResult   → called inside tailor_resume (gate)
```

`lint` is a pure function (no I/O), independently testable. Both the
human-readable guidelines and the machine checks live in one module so they
cannot drift apart.

### Components

**`guidelines.py`** (new)
- `RESUME_GUIDELINES: str` — the rules the agent reads before drafting.
- `BLOCKING_*` / `BANNED_*` constants — regexes and word lists for checks.
- `lint(tex_content: str, jd_text: str | None = None) -> dict` returning:
  ```
  {
    "errors":   [ {rule, message, evidence} ... ],   # blocking
    "warnings": [ {rule, message, evidence} ... ],   # advisory
    "score":    int,                                  # 0-100
    "jd_coverage": { "matched": [...], "missing": [...] } | None
  }
  ```
- Helper functions, each testable in isolation:
  - `_content_regions(tex)` → strips preamble/header, returns only the
    SUMMARY / SKILLS / EXPERIENCE / etc. body so header tables and contact
    glyphs are exempt from ATS checks.
  - `_bullets(tex)` → list of `\item` strings with their owning role section.
  - `_check_weak_verbs`, `_check_quantification`, `_check_first_person`,
    `_check_ats_safe`, `_check_length`, `_check_buzzwords` → each returns a
    list of findings.
  - `_jd_coverage(content, jd_text)` → tokenize JD, extract candidate
    skill/noun terms, diff against resume content.
  - `_score(errors, warnings, jd_coverage)` → weighted 0-100.

**`server.py`** (modify)
- Add `get_resume_guidelines() -> str` tool returning `RESUME_GUIDELINES`.
- `tailor_resume` gains `jd_text: str | None = None`; runs `lint` before
  compile; short-circuits on blocking errors.

**`compile.py`** (modify)
- Drop `-halt-on-error`; run `pdflatex` twice (cross-refs / stable layout);
  judge success by `pdf_path.exists()`. Keep `returncode` and `log_tail` as
  diagnostics; expose `warnings` extracted from the log.

## Data flow

```
agent → get_resume_guidelines()         # reads rules
agent → get_profile / get_template      # gathers material
agent drafts tex_content
agent → tailor_resume(tex_content, company, role, jd_text)
          │
          ├── lint(tex_content, jd_text)
          │     errors? ──yes──► return {rejected, errors, warnings, score}  (NO compile)
          │     errors? ──no───► compile_resume(...) twice
          │                        └── return {pdf_path, warnings, score, jd_coverage, log_tail}
          ▼
agent fixes on rejection and retries, or ships the PDF
```

## Linter rules

### Blocking (errors) — structural / content quality

| Rule | Fires when | Evidence |
|------|-----------|----------|
| `weak_verb` | a bullet opens with a passive/weak phrase | the phrase |
| `quantification` | a role section has zero numeric/metric tokens across its bullets | role name |
| `first_person` | `\b(I\|my\|we\|our\|me)\b` appears in a content region | the match |
| `ats_unsafe` | non-ASCII outside known LaTeX escapes, or tabular/multicol inside a content region | the token |
| `length` | bullet > ~240 chars (≈2 lines), or total content exceeds a 2-page budget proxy | the bullet / count |
| `buzzword` | a banned buzzword appears | the word |

Weak openers (initial set): `Responsible for`, `Worked on`, `Helped`,
`Assisted`, `Various`, `Tasked with`, `Duties included`.
Banned buzzwords (initial set): `synergy`, `rockstar`, `ninja`, `go-getter`,
`think outside the box`, `team player`, `hard worker`, `detail-oriented`.

Quantification token = digit, `%`, `$`, or a scale word (`K`, `M`, `B`, `x`).
Header/contact region is exempt from `ats_unsafe`, `first_person`, `length`.

### Warning + score (never blocks)

| Rule | Behavior |
|------|----------|
| `jd_coverage` | report matched vs missing JD terms. Surfaces gaps only — never instructs adding an untrue skill. A missing term the candidate doesn't possess is expected, not a defect. |

`score` (0-100): weighted blend — structural cleanliness (no errors) is the
dominant term; JD coverage contributes a secondary term when `jd_text` given.
Exact weights fixed in implementation; score is advisory, returned always.

## Guidelines content (`RESUME_GUIDELINES`)

Encodes, as imperative rules the agent must follow:
- Quantified, impact-first bullets (STAR; lead with the result/metric).
- Strong action-verb openers; the weak-opener and buzzword lists are forbidden.
- Tailor to the role: mirror JD terminology **only where the claim is true**.
- **No fabrication** (hard rule): never add a skill, tool, metric, or
  responsibility the candidate does not actually have. A JD keyword gap is left
  as a gap.
- ATS-safe formatting: no first person, ASCII or proper LaTeX escapes only,
  no content in tables/multicol, ≤ 2 pages, bullets ≤ 2 lines.
- One clear role title per entry; avoid implying multiple concurrent full-time
  jobs.

## Error handling

- Lint failure path returns structured `errors` with `rule` + `evidence` so the
  agent can fix precisely and retry. No partial compile on blocking errors.
- Compile keeps existing `pdflatex not found` and `timeout` guards. Success is
  now `pdf_path.exists()`, so a non-fatal LaTeX warning no longer fails a valid
  resume; the warning still surfaces in `warnings` / `log_tail`.
- `lint` never raises on malformed input — worst case returns empty findings
  with a `warnings` note; it must not crash `tailor_resume`.

## Testing

`tests/test_guidelines.py`:
- Each blocking rule: one sample that must fire, one clean sample that must pass.
- `quantification`: role with metrics passes; role with none fails.
- `ats_unsafe`: header glyphs / contact exempt; content non-ASCII fails.
- `jd_coverage`: known JD + resume yields correct matched/missing sets; missing
  term produces a warning, never an error.
- `_score`: monotonic — fewer errors / higher coverage ⇒ higher score.
- `lint` on garbage input returns without raising.

`tests/test_resume_tex.py` (or compile test):
- A tex that triggers the moderncv+microtype warning still returns `pdf_path`
  (guards the `-halt-on-error` regression).

## Affected files

- `src/resume_mcp/guidelines.py` (new)
- `src/resume_mcp/server.py` (add tool, extend `tailor_resume`)
- `src/resume_mcp/compile.py` (remove halt-on-error, double pass, success by PDF)
- `tests/test_guidelines.py` (new)
- existing compile/tex test (add microtype-warning regression case)

## Tradeoffs

- Heuristic regex/token linting, not a LaTeX parser — occasional false
  positives on weak-verb and quantification detection. Mitigation: keep the
  blocking set tight and conservative; everything fuzzy is a warning, not a
  block.
- Deterministic enforcement over an actual model system prompt — accepted,
  because the server cannot reach the calling agent's system prompt and
  determinism is more testable and free.
