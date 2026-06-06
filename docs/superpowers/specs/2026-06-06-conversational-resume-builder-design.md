# Conversational Resume Builder — Design

Date: 2026-06-06
Project: resume_mcp
Status: approved (design), pending implementation plan

## Problem

`profile.json` is a static, single-user dev file tightly coupled to the MCP and
to one person's data. There is no way for a stranger who installs the MCP to
produce a resume: the profile is read-only over MCP (`get_profile`,
`assemble_resume`, `validate_profile`, `tailor_resume`), there is no write path,
no empty-start, and no guidance for eliciting the data.

## Goal

A user installs the MCP, says "make me a resume," and the LLM runs an interview
loop: asks relevant questions, writes answers into a per-user profile store via
typed tools, tracks completeness, helps improve content, and — when the profile
is good enough — assembles, lints, and compiles a PDF. The user iterates and
leaves satisfied.

The profile becomes a **portable, schema-validated, writable data layer** that
any end-user can fill from empty through conversation. The MCP remains the only
runtime (no CLI, no library packaging).

## Non-goals

- No CLI or public Python library API. MCP is the only runtime surface.
- No multi-profile-per-instance / multi-tenant service. One profile per install.
- No database or remote storage backend. Local JSON file only.
- No package rename (`resume-mcp` stays). No change to the existing job-autofill
  tools (`match_field`, `save_answer`, `save_application`, `get_past_answer`).
- No inline bold/markdown inside assembled bullets (unchanged from prior design).

## Decisions (locked during brainstorming)

1. Reuse target: end-users authoring their own profile via conversation.
2. Schema contract: canonical JSON Schema + generated human docs.
3. Runtime: MCP only.
4. Write API: granular typed tools (one mutation concern each).
5. Storage: XDG user-data dir default, env-overridable, auto-created.
6. Guidance: static interview guide + dynamic `profile_status`.
7. Skill labels: optional `skill_labels` map in the profile; humanize fallback.
8. Render: schema-agnostic (default skills order = all categories in profile
   order; no hardcoded category allowlist).

---

## Architecture (4 internal concerns, no package rename)

```
                    server.py  (MCP adapter — wires everything as tools)
                        |
   ┌───────────────┬────┴───────────┬──────────────────┐
   │ Data store    │ Schema/Valid.  │ Mutations         │ Guidance
   │ store.py      │ schema.py +    │ mutations.py      │ interview.py
   │               │ profile.schema │                   │
   └───────────────┴────────────────┴──────────────────┘
                        │  (consumed by)
              Generation: render.py / guidelines.py / compile.py
```

Each concern is independently testable. The generation layer (render/lint/
compile) is a pure consumer of validated profile data.

---

## Component 1: Data store (`store.py`)

Per-user, single-file JSON store with safe writes.

```python
def profile_path() -> Path
def load() -> dict          # returns empty skeleton if file missing
def save(profile: dict) -> None   # atomic: write temp + os.replace; mkdir -p
def empty_skeleton() -> dict
```

### Path resolution (in order)
1. `RESUME_PROFILE_PATH` env var, if set.
2. `$XDG_CONFIG_HOME/resume-mcp/profile.json`, if `XDG_CONFIG_HOME` set.
3. `~/.config/resume-mcp/profile.json`.

`config.py` default `profile_path` changes from `samples/profile.json` to this
resolution. `samples/profile.json` remains a worked example only. **Behavior
change:** the dev (Mughees) must set `RESUME_PROFILE_PATH` to keep using his
file as the live store.

### Empty skeleton
```json
{
  "schema_version": 1,
  "identity": {"first_name": null, "last_name": null},
  "contact": {"email": null},
  "experiences": [], "education": [], "certifications": [], "projects": [],
  "skills": {}, "skill_labels": {}, "publications": [], "awards": []
}
```

### Atomic save
Write to `path.with_suffix(".tmp")`, `os.replace(tmp, path)`. Create parent dir
with `mkdir(parents=True, exist_ok=True)`. Prevents corruption on partial write.

---

## Component 2: Schema + validation

### `schema/profile.schema.json` (canonical contract)
JSON Schema draft 2020-12. Encodes:
- `schema_version`: const 1.
- `identity`: object; **required** `first_name`, `last_name`; optional
  `preferred_name`, `headline`, `summary`, `years_experience`.
- `contact`: object; **required** `email`; optional `phone`, `phone_display`,
  `city`, `country`, `country_code`, `timezone`, `linkedin`, `github`,
  `website`.
- `experiences`: array of objects; each **required** `company`, `role`,
  `start`; optional `company_url`, `location`, `end` (nullable), `current`
  (bool), `tags` (string[]), `bullets` (string[]).
- `education`: array; each optional `institution`, `institution_url`, `degree`,
  `field`, `start`, `end`, `location`, `gpa`, `honors`.
- `certifications`: array; each `name`, `issuer`, `year`, `url`.
- `projects`: array; each `name`, `url`, `stack` (string[]), `summary`, `tags`.
- `skills`: object, additionalProperties = array of strings (arbitrary category
  keys allowed).
- `skill_labels`: object, additionalProperties = string (category_key → display).
- `publications`, `awards`: arrays (loose).
- `work_authorization`, `preferences`, `demographics`, `common_answers`:
  optional objects, loose (not resume-rendered; kept for autofill compatibility).
- Date strings: pattern `^\d{4}(-\d{2})?$` (YYYY or YYYY-MM) where applicable.
- Top-level `additionalProperties: true` (forward-compat); known objects typed.

Authors add `"$schema": "./profile.schema.json"` for IDE validation.

### `schema.py`
```python
def load_schema() -> dict
def validate_structure(profile: dict) -> list[dict]
    # Draft202012Validator, collect ALL errors as {"field": <json-path>, "message": ...}
```

### `validate.py` (extended)
`validate(profile) -> {"errors": [...], "warnings": [...]}` now merges:
- structural errors from `validate_structure` (schema violations), plus
- existing semantic checks (missing required mirrored, `start > end`, >1
  `current: true`, empty bullets, empty skills, missing summary).

Findings keep the `{field, message}` shape. Structural errors use the JSON path
as `field`. De-duplicate where a field fails both checks (prefer the more
specific message).

---

## Component 3: Mutations (`mutations.py`)

Pure typed operations: `(profile, *args) -> profile` (new dict), each validating
its own slice and raising `MutationError(field, message)` on invalid input. They
do NOT touch the store (server tools load/save around them). This keeps them
unit-testable without I/O.

```python
class MutationError(Exception):
    def __init__(self, field: str, message: str): ...

# identity / contact / summary / headline
set_identity(profile, first_name, last_name, *, preferred_name=None,
             headline=None, summary=None, years_experience=None) -> dict
set_contact(profile, *, email=None, phone=None, phone_display=None, city=None,
            country=None, country_code=None, timezone=None, linkedin=None,
            github=None, website=None) -> dict   # merges into existing contact
set_summary(profile, summary: str) -> dict
set_headline(profile, headline: str) -> dict

# experiences (addressed by index)
add_experience(profile, company, role, start, *, end=None, current=False,
               location=None, company_url=None, tags=None, bullets=None) -> dict
update_experience(profile, index, **fields) -> dict
remove_experience(profile, index) -> dict
add_bullet(profile, exp_index, text) -> dict
update_bullet(profile, exp_index, bullet_index, text) -> dict
remove_bullet(profile, exp_index, bullet_index) -> dict

# skills
set_skill_category(profile, category, values: list[str]) -> dict  # create/replace
remove_skill_category(profile, category) -> dict
set_skill_labels(profile, labels: dict[str, str]) -> dict   # merge

# projects / education / certifications
add_project(profile, name, *, url=None, stack=None, summary=None, tags=None) -> dict
update_project(profile, index, **fields) -> dict
remove_project(profile, index) -> dict
add_education(profile, institution, *, degree=None, field=None, start=None,
              end=None, location=None, institution_url=None, honors=None) -> dict
remove_education(profile, index) -> dict
add_certification(profile, name, issuer, *, year=None, url=None) -> dict
remove_certification(profile, index) -> dict

# lifecycle
init_profile() -> dict        # = store.empty_skeleton()
reset_profile() -> dict       # = empty skeleton (server saves it)
```

Validation rules per op enforce required args (e.g. `add_experience` needs
non-empty company/role/start; date args match `YYYY`/`YYYY-MM`; index in range
for update/remove). Out-of-range index → `MutationError`.

**Merge semantics:** `set_identity` / `set_contact` / `update_experience` /
`update_project` merge only non-`None` fields into the existing object (a `None`
kwarg leaves the current value untouched); required positional args are always
written. This lets the LLM patch one field without clobbering earlier answers.
`set_skill_labels` merges into existing labels. `set_skill_category` and
`set_summary` / `set_headline` replace their target outright.

---

## Component 4: Guidance (`interview.py`)

### `INTERVIEW_GUIDE` (static text)
A playbook the LLM reads once to drive the loop consistently:
- Section order to elicit: identity → contact → (for each role) company/role/
  dates/location → 3-6 impact bullets → skills (grouped) → summary/headline →
  education → certifications → projects.
- Strong question phrasings (e.g. "What did you build or own there, and what
  changed because of it — numbers if you have them?").
- Quantify-impact prompting (turn duties into outcomes with metrics).
- Do/don't (no first person, action verbs, ≤2 lines/bullet — ties to
  `get_resume_guidelines`).
- When to stop: once `profile_status.ready`, offer to generate; after generating,
  offer targeted improvements (weak bullets, thin sections).

### `profile_status(profile) -> dict`
```python
{
  "completeness": int,         # 0-100 weighted
  "ready": bool,               # minimum bar for a usable resume
  "sections": {                # per section: state
     "identity": "filled" | "missing" | "partial",
     "contact":  ...,
     "experience": ...,
     "skills": ..., "summary": ..., "education": ..., ...
  },
  "next_gaps": [               # prioritized, what to ask next
     {"field": "identity.last_name", "prompt": "What's your last name?"},
     {"field": "experiences[0].bullets", "prompt": "Add 2-3 impact bullets for <company>."}
  ]
}
```
`ready` = identity (first+last) AND contact.email AND ≥1 experience with ≥2
bullets AND non-empty skills AND a summary. `completeness` weights: identity 15,
contact 15, experience(≥1 w/ bullets) 30, skills 15, summary 10, education 5,
certs/projects 10. `next_gaps` ordered by weight of the missing piece.

---

## Component 5: Render generality (coupling fix in `render.py`)

- Default skills order = every category present in `profile.skills`, in insertion
  order (drop the hardcoded `_DEFAULT_SKILLS_ORDER` allowlist as the default).
  `spec.skills_order` still subsets/reorders.
- Label resolution per category key: `profile.skill_labels[key]` →
  built-in `_SKILL_LABELS[key]` → `humanize(key)` (snake_case → Title Case).
  Profile-supplied labels run through `_escape`; built-in labels stay
  pre-escaped (as today).
- `skill_labels` and the empty skeleton's empty `skills` render to nothing
  (section skipped when empty — already handled).
- **Behavior change:** for the existing sample profile, default assemble now
  includes `payments_integrations` + `leadership` (previously off by default).
  The master-CV build passes an explicit `skills_order`, so its output is
  unaffected.

---

## Component 6: Docs generation (`scripts/gen_schema_docs.py`)

Reads `schema/profile.schema.json`, emits `docs/PROFILE_SCHEMA.md`: a field
reference (name, type, required?, description) per top-level object + array item
shapes + the `skill_labels` mechanism + a minimal example. Run manually on schema
change; a test asserts every top-level schema property appears in the generated
doc (drift guard).

`samples/profile.template.json` — minimal valid skeleton with the `$schema` ref,
for a new author to copy.

---

## MCP tool surface (`server.py`)

Read/guidance: `get_profile`, `profile_status`, `get_interview_guide`,
`validate_profile` (structural+semantic), `get_resume_guidelines`.
Write (granular, each: load → mutate → validate → save → return
`{ok, warnings, status}`; on `MutationError` return `{ok: false, error, field}`,
no save): the full set from Component 3.
Output: `assemble_resume`, `tailor_resume` (unchanged).
Untouched: `list_templates`, `get_template`, `get_resume_sections`,
`match_field`, `get_past_answer`, `save_answer`, `save_application`,
`list_applications`.

---

## Data flow (the loop)

```
User: "make me a resume"
  → profile_status()                  # empty → low completeness, next_gaps
  → get_interview_guide()             # once
  → loop:
       ask question (from next_gaps + guide)
       → set_identity / add_experience / add_bullet / set_skill_category / ...
       → (periodically) profile_status(), validate_profile()
     until status.ready
  → assemble_resume(spec)  → tailor_resume(company, role, jd_text)  → PDF
  → user reviews → more mutations → rebuild → satisfied
```

---

## Error handling

- Invalid mutation arg → `MutationError(field, message)`; tool returns
  `{ok: false, error, field}`; store NOT written.
- Structural/semantic problems surfaced via `validate_profile` (advisory; does
  not block mutations, but `tailor_resume` still hard-blocks on lint errors).
- Missing profile file → `load()` returns empty skeleton (not an error).
- Malformed JSON on disk → `load()` raises a clear error (corrupt store).
- Atomic save (temp + `os.replace`) prevents partial-write corruption.
- Single-user assumption: no file locking / concurrency control.

---

## Testing strategy

- **store:** path resolution (env > XDG > default); missing file → skeleton;
  atomic save round-trip; mkdir of nested dir.
- **schema:** sample profile passes; profile missing `contact.email` fails at
  path `contact.email`; `skill_labels` accepted; arbitrary skill category
  accepted.
- **validate:** merged structural+semantic; existing semantic tests preserved.
- **mutations:** each op happy path + invalid (missing required, out-of-range
  index); purity (input dict not mutated in place — return new); date-format
  rejection.
- **profile_status:** empty → low completeness, gaps include identity/contact;
  full sample → `ready: true`; next_gaps ordered by weight.
- **interview guide:** non-empty; references the core sections + guidelines.
- **render generality:** profile with custom `robotics` category + `skill_labels`
  renders the label; without label → humanized; default order includes all
  categories; `_escape` applied to profile labels.
- **docs-gen:** generated doc contains every top-level schema property.
- **back-compat:** existing render/lint/compile/validate/guidelines tests stay
  green; existing read tools intact.
- **e2e:** empty skeleton → scripted mutations → `status.ready` → `assemble` →
  `lint` clean → `compile` → PDF exists.

## Dependencies

Add `jsonschema>=4` to `pyproject.toml` dependencies.

## Affected files

- New: `src/resume_mcp/store.py`, `src/resume_mcp/schema.py`,
  `src/resume_mcp/mutations.py`, `src/resume_mcp/interview.py`,
  `schema/profile.schema.json`, `scripts/gen_schema_docs.py`,
  `docs/PROFILE_SCHEMA.md`, `samples/profile.template.json`.
- Modify: `src/resume_mcp/config.py` (XDG path resolution),
  `src/resume_mcp/validate.py` (merge structural), `src/resume_mcp/render.py`
  (schema-agnostic skills + `skill_labels`), `src/resume_mcp/server.py` (new
  tools), `pyproject.toml` (jsonschema dep).
- Tests: `tests/test_store.py`, `tests/test_schema.py`,
  `tests/test_mutations.py`, `tests/test_interview.py` (new);
  `tests/test_validate.py`, `tests/test_render.py` (extend).

## Tradeoffs

- Granular tools = many MCP tools (~22) — more surface, but each is small,
  validated, and hard to corrupt; matches the typed-interface preference.
- XDG default path is a behavior change for the existing dev workflow (needs
  `RESUME_PROFILE_PATH`). Worth it for clean per-user installs.
- Default-all-skill-categories changes the sample's default assemble output;
  mitigated because real builds pass explicit `skills_order`.
- `jsonschema` dependency added; justified by the canonical machine-checkable
  contract that lets strangers author confidently.
- Two validation sources (schema structural + semantic) must stay coherent;
  mitigated by merging them behind one `validate()` and de-duplicating.
