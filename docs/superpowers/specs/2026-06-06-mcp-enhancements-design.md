# MCP Enhancements — Design (profile.json as source of truth)

Date: 2026-06-06
Project: resume_mcp
Status: approved (design), pending implementation plan

## Problem

`profile.json` is meant to be the single source of truth, but the current flow
has the agent hand-draft `tex_content` from a hardcoded `master.tex` whose
content can silently diverge from the profile. Three further gaps:
- Every compile writes a new timestamped PDF, piling up clutter.
- No validation catches profile defects (e.g. 3 concurrent `current:true`
  roles) before tailoring.
- The moderncv layout uses brittle spacing hacks (`\vspace*{-16mm}`, per-role
  `\vspace{10pt}`) and untuned margins/sizes.

## Goal

Make the MCP assemble resumes deterministically FROM `profile.json`, keep
output tidy, validate the profile, and produce a polished layout — while
keeping per-role tailoring possible without mutating the source.

## Non-goals

- No template-engine dependency; rendering is plain Python string composition.
- No inline bold/emphasis inside bullets in v1 (current manual bolding is
  dropped from assembled output; section titles/labels stay bold via layout).
  Revisit later if scannability needs it.
- No change to the linter (`guidelines.py`) or the lint gate in `tailor_resume`.
- Not switching away from moderncv banking / Palatino.

## Overview of the four features

1. Profile-driven assembly — new `render.py` + `assemble_resume` tool.
2. Output hygiene — stable PDF naming in `compile.py`.
3. Profile validation — new `validate.py` + `validate_profile` tool.
4. Template tuning — refine the layout that `render.py` emits.

Features 1 and 4 share the layout constants in `render.py`. The rest are
independent.

---

## Feature 1: Profile-driven assembly (`render.py`)

### Interface

```python
render(profile: dict, spec: dict | None = None) -> str   # full LaTeX document
```

Pure function (no I/O). `spec` is transient per-application tailoring, ALL keys
optional; omitted ⇒ render the full profile. `spec` is NEVER persisted.

```python
spec = {
  "headline": str,                       # overrides identity.headline
  "summary": str,                        # overrides identity.summary
  "skills_order": list[str],             # category keys, in order (subset allowed)
  "include": list[str],                  # experience company names to include
  "order": list[str],                    # experience company names, in order
  "bullets": {company_name: list[int]},  # which bullet indices per company
  "bullet_overrides": {company_name: {int: str}},  # transient replacement text
  "sections": list[str],                 # section keys to emit, in order
}
```

Defaults: include = all experiences in profile order; bullets = all; sections =
`["summary","skills","experience","projects","education","certifications"]`;
skills_order = the default category order below.

### LaTeX escaping (critical)

`_escape(text: str) -> str` runs on EVERY string pulled from profile before it
enters the document. Rules:
- Backslash first: `\` → `\textbackslash{}`
- `&`→`\&`, `%`→`\%`, `$`→`\$`, `#`→`\#`, `_`→`\_`, `{`→`\{`, `}`→`\}`
- `~`→`\textasciitilde{}`, `^`→`\textasciicircum{}`
- Unicode dashes: `—` (U+2014) → `---`, `–` (U+2013) → `--`
- Curly quotes `‘ ’ “ ”` → `' ' " "`; ellipsis `…` → `...`
- Any remaining non-ASCII → dropped (logged via a returned-tex comment is NOT
  needed; just strip) so output stays ATS-safe and passes `guidelines.lint`.

Order matters: escape `\` before introducing backslashes; map dashes/quotes
before the non-ASCII strip.

### Layout constants (also the Feature-4 tuning surface)

`render.py` holds the document skeleton as constants:
- `PREAMBLE`: documentclass, packages, `\customcventry` macro, geometry. This is
  where Feature 4's margin/spacing/size tuning lands.
- `DOC_BEGIN` / `DOC_END`.
- Section renderers compose between them.

`samples/templates/master.tex` is left in place for `get_template` /
`get_resume_sections` back-compat but is NO LONGER the assembly source. (Minor
preamble duplication accepted; assembly path is render.py.)

### Section renderers (each pure, independently testable)

- `_render_header(profile, headline) -> str` — name, headline line, contact row
  (phone, email, city, linkedin, github, website) from `profile.contact`.
- `_render_summary(profile, spec) -> str` — `spec.summary` or
  `identity.summary`.
- `_render_skills(profile, spec) -> str` — for each category in
  `spec.skills_order` (default order), emit a `\textbf{Label:} v1, v2, ...`
  line. Skip categories absent/empty in profile.
- `_render_experience(profile, spec) -> str` — for each selected experience (per
  include/order), a `\customcventry{dates}{company-href}{role,}{location}{}{...}`
  with an itemize of selected bullets (applying `bullet_overrides`).
- `_render_projects`, `_render_education`, `_render_certifications`.
- `_fmt_date_range(start, end, current) -> str` — `"2024-11"` → `"Nov 2024"`;
  end null & current ⇒ `"Nov 2024 - Present"`; both ⇒ `"Nov 2024 - May 2023"`
  style. Education uses year-only (`"2016-2020"`).

### Skill category → label map (default)

```
security            -> "Security Engineering"
distributed_systems -> "Distributed Systems & Architecture"
cloud_devops        -> "Cloud & DevOps"
observability       -> "Observability"
databases           -> "Databases"
ai_ml               -> "AI / ML Integration"
languages           -> "Languages"
frameworks          -> "Frameworks"
payments_integrations -> "Payments & Integrations"
leadership          -> "Leadership"
```
Default `skills_order = ["security","distributed_systems","cloud_devops",
"observability","databases","ai_ml","languages","frameworks"]`
(payments/leadership off by default to control length; opt in via spec).

### Tool

```python
@mcp.tool()
def assemble_resume(spec: dict | None = None) -> dict:
    """Assemble a full resume .tex from profile.json (source of truth) + optional
    transient tailoring spec. Returns {"tex": "..."}. Pass the tex to
    tailor_resume to lint + compile."""
    return {"tex": render(load_profile(get_config().profile_path), spec)}
```

Agent flow: `assemble_resume(spec)` → `tailor_resume(tex, company, role, jd_text)`.

---

## Feature 2: Output hygiene (`compile.py`)

`compile_resume(..., keep_history: bool = False)`:
- Default: base name = `{slug(company)}_{slug(role)}` (no timestamp); overwrite
  on recompile. One PDF per company+role.
- `keep_history=True`: append `_{YYYYMMDD_HHMMSS}` as today.

`tailor_resume` gains `keep_history: bool = False`, passed through.

All other compile behavior (double-pass, success-by-PDF, guards) unchanged.

---

## Feature 3: Profile validation (`validate.py`)

```python
validate(profile: dict) -> {"errors": list[finding], "warnings": list[finding]}
```
finding = `{"field": str, "message": str}`. Pure; advisory (blocks nothing).

ERRORS:
- Missing `identity.first_name` or `identity.last_name`.
- Missing `contact.email`.
- Any experience missing `company`, `role`, or `start`.
- Any experience with `end` set and `start > end` (string compare on `YYYY-MM`).

WARNINGS:
- More than one experience with `current: true` (the concurrent-roles smell).
- Any experience with an empty `bullets` list.
- Empty `skills` or missing `identity.summary`.

Tool:
```python
@mcp.tool()
def validate_profile() -> dict:
    """Schema + consistency check of profile.json. Advisory."""
    return validate(load_profile(get_config().profile_path))
```

---

## Feature 4: Template tuning

Tune the `render.py` layout constants (and per-section spacing the renderers
emit):
- `geometry`: consistent margins (replace `scale=0.915` hack with explicit
  `margin`), balanced left/right/top/bottom.
- Remove `\vspace*{-16mm}` title hack; set title/headline spacing cleanly.
- Uniform inter-role spacing via one constant instead of trailing `\vspace{10pt}`
  per entry.
- Section-title rule weight, font sizes for name/headline/body, summary and
  skills block spacing.

Verification is visual: assemble a full resume from the real profile, compile,
render PNGs of both pages, confirm it reads clean and fits ~2 pages. Iterate.

---

## Data flow

```
agent → validate_profile()                      # optional pre-flight
agent → assemble_resume(spec)  ── render(profile, spec) ──► tex
agent → tailor_resume(tex, company, role, jd_text, keep_history)
            ├── lint(tex, jd_text)   errors? → reject
            └── compile_resume(...)  → {company}_{role}.pdf (overwrite)
```

## Affected files

- `src/resume_mcp/render.py` (new) — escaping, layout constants, section
  renderers, `render`.
- `src/resume_mcp/validate.py` (new) — `validate`.
- `src/resume_mcp/compile.py` (modify) — stable naming + `keep_history`.
- `src/resume_mcp/server.py` (modify) — `assemble_resume`, `validate_profile`
  tools; `keep_history` on `tailor_resume`.
- `tests/test_render.py` (new) — escaping, date formatting, selection/order,
  bullet_overrides, section presence, skills labels, full-render smoke.
- `tests/test_validate.py` (new) — each error/warning fires + clean profile
  passes.
- `tests/test_compile.py` (modify) — stable name default; `keep_history` adds
  timestamp.

## Testing strategy

- `render` and `validate` are pure → exhaustive unit tests. Key render tests:
  `_escape` handles `& % _ # $ { } ~ ^ \` and `—`→`---`, strips other non-ASCII;
  assembled tex of the real profile passes `guidelines.lint` with zero errors
  (integration test tying Feature 1 to the existing linter).
- Naming: unit-test default base vs `keep_history`.
- Template: visual (compiled PNG) — not unit tested beyond "compiles + lint
  clean".

## Tradeoffs

- `master.tex` demoted to legacy; content edits move to profile.json (intended).
- Assembled bullets are plain (no inline bold) — small scannability cost for a
  clean source-of-truth pipeline. Revisit if needed.
- Stable naming overwrites prior PDFs for the same company+role; use
  `keep_history` to retain iterations.
- Slight preamble duplication between `master.tex` (legacy) and `render.LAYOUT`;
  acceptable since assembly no longer reads master.tex.
