# Conversational Resume Builder Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the static personal `profile.json` into a writable, schema-validated, per-user data layer the LLM fills through an interview loop over MCP, so any installed user can go from empty → satisfying resume PDF.

**Architecture:** Four cooperating concerns inside `resume_mcp` — a per-user JSON `store`, a canonical JSON `schema` + structural validation, pure typed `mutations`, and `interview` guidance (`get_interview_guide` + `profile_status`) — consumed by the existing generation layer (`render`/`guidelines`/`compile`) and wired into `server.py` as MCP tools. Render is made schema-agnostic so arbitrary skill categories work.

**Tech Stack:** Python 3.10+, FastMCP, `jsonschema` (new), pytest, stdlib `json`/`os`/`pathlib`/`copy`/`re`. Run tests: `cd /home/mughis/resume_mcp && .venv/bin/pytest`.

---

## File Structure

- `src/resume_mcp/store.py` (new) — path resolution, `empty_skeleton`, `load`, atomic `save`.
- `schema/profile.schema.json` (new) — canonical JSON Schema 2020-12 contract.
- `src/resume_mcp/schema.py` (new) — `load_schema`, `validate_structure`.
- `src/resume_mcp/validate.py` (modify) — merge structural (schema) + semantic findings.
- `src/resume_mcp/mutations.py` (new) — `MutationError` + pure typed ops.
- `src/resume_mcp/interview.py` (new) — `INTERVIEW_GUIDE`, `profile_status`.
- `src/resume_mcp/render.py` (modify) — schema-agnostic skills + `skill_labels`.
- `src/resume_mcp/config.py` (modify) — profile path via `store`.
- `src/resume_mcp/server.py` (modify) — new read/write/guidance tools.
- `scripts/gen_schema_docs.py` (new) + `docs/PROFILE_SCHEMA.md` (generated) + `samples/profile.template.json` (new).
- `pyproject.toml` (modify) — add `jsonschema`.
- Tests: `tests/test_store.py`, `tests/test_schema.py`, `tests/test_mutations.py`, `tests/test_interview.py` (new); `tests/test_validate.py`, `tests/test_render.py` (extend).

### Shared shapes
- finding: `{"field": str, "message": str}`.
- `profile_status` → `{"completeness": int, "ready": bool, "sections": {name: "filled"|"partial"|"missing"}, "next_gaps": [{"field": str, "prompt": str}]}`.
- mutation op: `(profile: dict, *args) -> dict` (new dict), raises `MutationError(field, message)`.

---

## Task 0: Add `jsonschema` dependency

**Files:** Modify `pyproject.toml`

- [ ] **Step 1: Add the dependency**

In `pyproject.toml`, change the `dependencies` list to include `jsonschema`:
```toml
dependencies = [
    "mcp>=1.2.0",
    "rapidfuzz>=3.9",
    "jsonschema>=4.0",
]
```

- [ ] **Step 2: Install into the venv**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pip install "jsonschema>=4.0"`
Expected: installs jsonschema + deps; `.venv/bin/python -c "import jsonschema; print(jsonschema.__version__)"` prints a 4.x version.

- [ ] **Step 3: Commit**

```bash
cd /home/mughis/resume_mcp
git add pyproject.toml
git commit -m "build: add jsonschema dependency"
```

---

## Task 1: `store.py` — per-user profile store

**Files:** Create `src/resume_mcp/store.py`, `tests/test_store.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_store.py
from __future__ import annotations

import json
from pathlib import Path

import pytest

from resume_mcp import store


def test_profile_path_env_override(monkeypatch, tmp_path):
    target = tmp_path / "custom" / "p.json"
    monkeypatch.setenv("RESUME_PROFILE_PATH", str(target))
    assert store.profile_path() == target


def test_profile_path_xdg(monkeypatch, tmp_path):
    monkeypatch.delenv("RESUME_PROFILE_PATH", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert store.profile_path() == tmp_path / "resume-mcp" / "profile.json"


def test_profile_path_default_home(monkeypatch):
    monkeypatch.delenv("RESUME_PROFILE_PATH", raising=False)
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    assert store.profile_path() == Path.home() / ".config" / "resume-mcp" / "profile.json"


def test_load_missing_returns_skeleton(tmp_path):
    p = tmp_path / "nope.json"
    data = store.load(p)
    assert data["schema_version"] == 1
    assert data["experiences"] == []
    assert data["skills"] == {}


def test_save_then_load_roundtrip_atomic(tmp_path):
    p = tmp_path / "nested" / "dir" / "profile.json"
    prof = store.empty_skeleton()
    prof["identity"]["first_name"] = "Ada"
    store.save(prof, p)
    assert p.exists()
    assert not p.with_suffix(p.suffix + ".tmp").exists()  # temp cleaned up
    assert store.load(p)["identity"]["first_name"] == "Ada"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_store.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'resume_mcp.store'`.

- [ ] **Step 3: Write minimal implementation**

```python
# src/resume_mcp/store.py
from __future__ import annotations

import json
import os
from pathlib import Path


def profile_path() -> Path:
    env = os.environ.get("RESUME_PROFILE_PATH")
    if env:
        return Path(env).expanduser()
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "resume-mcp" / "profile.json"


def empty_skeleton() -> dict:
    return {
        "schema_version": 1,
        "identity": {"first_name": None, "last_name": None},
        "contact": {"email": None},
        "experiences": [],
        "education": [],
        "certifications": [],
        "projects": [],
        "skills": {},
        "skill_labels": {},
        "publications": [],
        "awards": [],
    }


def load(path: Path | None = None) -> dict:
    p = path or profile_path()
    if not p.exists():
        return empty_skeleton()
    return json.loads(p.read_text())


def save(profile: dict, path: Path | None = None) -> None:
    p = path or profile_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(profile, indent=2, ensure_ascii=False) + "\n")
    os.replace(tmp, p)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_store.py -v`
Expected: PASS (5 tests).

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/store.py tests/test_store.py
git commit -m "feat(store): per-user profile store with atomic save"
```

---

## Task 2: JSON Schema + `schema.py`

**Files:** Create `schema/profile.schema.json`, `src/resume_mcp/schema.py`, `tests/test_schema.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_schema.py
from __future__ import annotations

import json
from pathlib import Path

from resume_mcp.schema import load_schema, validate_structure

SAMPLE = Path(__file__).resolve().parents[1] / "samples" / "profile.json"


def _good():
    return {
        "schema_version": 1,
        "identity": {"first_name": "A", "last_name": "B"},
        "contact": {"email": "a@b.com"},
        "experiences": [{"company": "Acme", "role": "Eng", "start": "2024-01"}],
        "skills": {"languages": ["Python"]},
    }


def test_schema_loads():
    assert load_schema()["$schema"].startswith("https://json-schema.org/")


def test_real_sample_passes():
    profile = json.loads(SAMPLE.read_text())
    assert validate_structure(profile) == []


def test_missing_email_reports_contact_email_path():
    p = _good(); p["contact"] = {}
    findings = validate_structure(p)
    assert any(f["field"] == "contact.email" for f in findings), findings


def test_missing_experience_role_reports_indexed_path():
    p = _good(); del p["experiences"][0]["role"]
    findings = validate_structure(p)
    assert any(f["field"] == "experiences[0].role" for f in findings), findings


def test_skill_labels_and_custom_category_accepted():
    p = _good()
    p["skills"]["robotics"] = ["ROS"]
    p["skill_labels"] = {"robotics": "Robotics & Control"}
    assert validate_structure(p) == []


def test_bad_date_format_rejected():
    p = _good(); p["experiences"][0]["start"] = "Jan 2024"
    findings = validate_structure(p)
    assert any("start" in f["field"] for f in findings), findings
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_schema.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'resume_mcp.schema'`.

- [ ] **Step 3a: Write the schema file**

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Resume Profile",
  "type": "object",
  "required": ["identity", "contact"],
  "additionalProperties": true,
  "properties": {
    "schema_version": {"const": 1},
    "identity": {
      "type": "object",
      "required": ["first_name", "last_name"],
      "additionalProperties": true,
      "properties": {
        "first_name": {"type": "string", "minLength": 1},
        "last_name": {"type": "string", "minLength": 1},
        "preferred_name": {"type": ["string", "null"]},
        "headline": {"type": ["string", "null"]},
        "summary": {"type": ["string", "null"]},
        "years_experience": {"type": ["integer", "null"]}
      }
    },
    "contact": {
      "type": "object",
      "required": ["email"],
      "additionalProperties": true,
      "properties": {
        "email": {"type": "string", "minLength": 1},
        "phone": {"type": ["string", "null"]},
        "phone_display": {"type": ["string", "null"]},
        "city": {"type": ["string", "null"]},
        "country": {"type": ["string", "null"]},
        "country_code": {"type": ["string", "null"]},
        "timezone": {"type": ["string", "null"]},
        "linkedin": {"type": ["string", "null"]},
        "github": {"type": ["string", "null"]},
        "website": {"type": ["string", "null"]}
      }
    },
    "experiences": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["company", "role", "start"],
        "additionalProperties": true,
        "properties": {
          "company": {"type": "string", "minLength": 1},
          "role": {"type": "string", "minLength": 1},
          "start": {"type": "string", "pattern": "^\\d{4}(-\\d{2})?$"},
          "end": {"type": ["string", "null"], "pattern": "^\\d{4}(-\\d{2})?$"},
          "current": {"type": "boolean"},
          "location": {"type": ["string", "null"]},
          "company_url": {"type": ["string", "null"]},
          "tags": {"type": "array", "items": {"type": "string"}},
          "bullets": {"type": "array", "items": {"type": "string"}}
        }
      }
    },
    "education": {
      "type": "array",
      "items": {"type": "object", "additionalProperties": true}
    },
    "certifications": {
      "type": "array",
      "items": {"type": "object", "additionalProperties": true}
    },
    "projects": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": true,
        "properties": {
          "name": {"type": "string"},
          "url": {"type": ["string", "null"]},
          "stack": {"type": "array", "items": {"type": "string"}},
          "summary": {"type": ["string", "null"]},
          "tags": {"type": "array", "items": {"type": "string"}}
        }
      }
    },
    "skills": {
      "type": "object",
      "additionalProperties": {"type": "array", "items": {"type": "string"}}
    },
    "skill_labels": {
      "type": "object",
      "additionalProperties": {"type": "string"}
    },
    "publications": {"type": "array"},
    "awards": {"type": "array"}
  }
}
```
Save as `schema/profile.schema.json`.

- [ ] **Step 3b: Write `schema.py`**

```python
# src/resume_mcp/schema.py
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator

_SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schema" / "profile.schema.json"
_REQUIRED_PROP = re.compile(r"'([^']+)' is a required property")


@lru_cache(maxsize=1)
def load_schema() -> dict:
    return json.loads(_SCHEMA_PATH.read_text())


def _fmt_path(path) -> str:
    out = ""
    for p in path:
        if isinstance(p, int):
            out += f"[{p}]"
        else:
            out += f".{p}" if out else str(p)
    return out or "(root)"


def validate_structure(profile: dict) -> list[dict]:
    validator = Draft202012Validator(load_schema())
    findings: list[dict] = []
    for err in sorted(validator.iter_errors(profile), key=lambda e: list(e.absolute_path)):
        field = _fmt_path(err.absolute_path)
        if err.validator == "required":
            m = _REQUIRED_PROP.search(err.message)
            if m:
                field = f"{field}.{m.group(1)}" if field != "(root)" else m.group(1)
        findings.append({"field": field, "message": err.message})
    return findings
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_schema.py -v`
Expected: PASS (6 tests). If `test_real_sample_passes` fails, the schema is over-constraining a field the real sample uses — relax that property (most objects are `additionalProperties: true`).

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add schema/profile.schema.json src/resume_mcp/schema.py tests/test_schema.py
git commit -m "feat(schema): canonical JSON Schema + structural validation"
```

---

## Task 3: Merge structural + semantic in `validate.py`

**Files:** Modify `src/resume_mcp/validate.py`, `tests/test_validate.py`

- [ ] **Step 1: Add the failing test**

```python
# append to tests/test_validate.py
def test_structural_error_surfaced_via_validate():
    p = _good(); p["contact"] = {}
    r = validate(p)
    assert any(e["field"] == "contact.email" for e in r["errors"]), r["errors"]


def test_semantic_and_structural_both_present():
    p = _good()
    p["experiences"][0]["end"] = "2020-01"   # start 2024-01 > end -> semantic
    p["experiences"][0]["current"] = False
    del p["contact"]["email"]                # structural
    r = validate(p)
    assert any("start" in e["message"].lower() for e in r["errors"])
    assert any(e["field"] == "contact.email" for e in r["errors"])
```

(Note: `tests/test_validate.py` already defines `_good()`, `validate`, and the original error/warning tests. Keep them.)

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_validate.py -v`
Expected: FAIL — `test_structural_error_surfaced_via_validate` asserts `field == "contact.email"` but the current semantic check emits `"contact.email"` already? It does — but `test_semantic_and_structural_both_present` needs both. Run to confirm which fail; at minimum the merge below is required so structural paths (e.g. missing `role` → `experiences[0].role`) match.

- [ ] **Step 3: Rewrite `validate.py`**

Replace the entire file with:
```python
# src/resume_mcp/validate.py
from __future__ import annotations

from .schema import validate_structure


def validate(profile: dict) -> dict:
    errors: list[dict] = list(validate_structure(profile))
    warnings: list[dict] = []

    ident = profile.get("identity", {})
    if not ident.get("summary"):
        warnings.append({"field": "identity.summary", "message": "No summary set."})

    if not profile.get("skills"):
        warnings.append({"field": "skills", "message": "No skills listed."})

    current_count = 0
    for i, e in enumerate(profile.get("experiences", [])):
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
                                    "- may read as concurrent full-time jobs."})

    return {"errors": errors, "warnings": warnings}
```

(Structural required-field checks now come from the schema; the old hand-rolled
required checks are removed to avoid duplicates. The existing tests
`test_missing_email_is_error` and `test_experience_missing_role_is_error` still
pass because `validate_structure` emits `contact.email` / `experiences[0].role`.)

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_validate.py -v`
Expected: PASS (all original + 2 new). If `test_clean_profile_no_errors` fails,
`_good()` is missing a schema-required field — it has identity first/last,
contact.email, and one experience with company/role/start, so it should pass.

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/validate.py tests/test_validate.py
git commit -m "feat(validate): merge structural schema + semantic findings"
```

---

## Task 4: `mutations.py` — identity / contact / summary / headline

**Files:** Create `src/resume_mcp/mutations.py`, `tests/test_mutations.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_mutations.py
from __future__ import annotations

import pytest

from resume_mcp import mutations as m
from resume_mcp.mutations import MutationError


def _empty():
    return {"identity": {}, "contact": {}, "experiences": [], "skills": {},
            "skill_labels": {}, "projects": [], "education": [], "certifications": []}


def test_set_identity_sets_required_and_optional():
    p = m.set_identity(_empty(), "Ada", "Lovelace", headline="Engineer")
    assert p["identity"]["first_name"] == "Ada"
    assert p["identity"]["last_name"] == "Lovelace"
    assert p["identity"]["headline"] == "Engineer"


def test_set_identity_does_not_mutate_input():
    src = _empty()
    m.set_identity(src, "Ada", "Lovelace")
    assert src["identity"] == {}  # original untouched


def test_set_identity_requires_names():
    with pytest.raises(MutationError):
        m.set_identity(_empty(), "", "Lovelace")


def test_set_contact_merges_non_none():
    p = m.set_contact(_empty(), email="a@b.com")
    p = m.set_contact(p, city="London")
    assert p["contact"]["email"] == "a@b.com"  # preserved
    assert p["contact"]["city"] == "London"


def test_set_summary_and_headline():
    p = m.set_summary(_empty(), "Seven years backend.")
    p = m.set_headline(p, "Backend Engineer")
    assert p["identity"]["summary"] == "Seven years backend."
    assert p["identity"]["headline"] == "Backend Engineer"


def test_set_summary_rejects_empty():
    with pytest.raises(MutationError):
        m.set_summary(_empty(), "  ")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_mutations.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'resume_mcp.mutations'`.

- [ ] **Step 3: Write minimal implementation**

```python
# src/resume_mcp/mutations.py
from __future__ import annotations

import copy
import re

_DATE = re.compile(r"^\d{4}(-\d{2})?$")


class MutationError(Exception):
    def __init__(self, field: str, message: str):
        super().__init__(f"{field}: {message}")
        self.field = field
        self.message = message


def _require(cond, field: str, msg: str) -> None:
    if not cond:
        raise MutationError(field, msg)


def _check_date(value, field: str) -> None:
    if value is not None and not _DATE.match(str(value)):
        raise MutationError(field, "must be YYYY or YYYY-MM")


def set_identity(profile, first_name, last_name, *, preferred_name=None,
                 headline=None, summary=None, years_experience=None) -> dict:
    _require(first_name and str(first_name).strip(), "identity.first_name", "required")
    _require(last_name and str(last_name).strip(), "identity.last_name", "required")
    p = copy.deepcopy(profile)
    ident = p.setdefault("identity", {})
    ident["first_name"] = first_name
    ident["last_name"] = last_name
    for k, v in (("preferred_name", preferred_name), ("headline", headline),
                 ("summary", summary), ("years_experience", years_experience)):
        if v is not None:
            ident[k] = v
    return p


def set_contact(profile, *, email=None, phone=None, phone_display=None, city=None,
                country=None, country_code=None, timezone=None, linkedin=None,
                github=None, website=None) -> dict:
    p = copy.deepcopy(profile)
    c = p.setdefault("contact", {})
    for k, v in (("email", email), ("phone", phone), ("phone_display", phone_display),
                 ("city", city), ("country", country), ("country_code", country_code),
                 ("timezone", timezone), ("linkedin", linkedin), ("github", github),
                 ("website", website)):
        if v is not None:
            c[k] = v
    return p


def set_summary(profile, summary) -> dict:
    _require(summary and str(summary).strip(), "identity.summary", "required")
    p = copy.deepcopy(profile)
    p.setdefault("identity", {})["summary"] = summary
    return p


def set_headline(profile, headline) -> dict:
    _require(headline and str(headline).strip(), "identity.headline", "required")
    p = copy.deepcopy(profile)
    p.setdefault("identity", {})["headline"] = headline
    return p
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_mutations.py -v`
Expected: PASS (6 tests).

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/mutations.py tests/test_mutations.py
git commit -m "feat(mutations): identity/contact/summary/headline ops"
```

---

## Task 5: `mutations.py` — experiences + bullets

**Files:** Modify `src/resume_mcp/mutations.py`, `tests/test_mutations.py`

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_mutations.py
def test_add_experience_and_required():
    p = m.add_experience(_empty(), "Acme", "Eng", "2024-01")
    assert p["experiences"][0]["company"] == "Acme"
    assert p["experiences"][0]["bullets"] == []
    with pytest.raises(MutationError):
        m.add_experience(_empty(), "Acme", "Eng", "Jan 2024")  # bad date


def test_update_and_remove_experience_index_guard():
    p = m.add_experience(_empty(), "Acme", "Eng", "2024-01")
    p = m.update_experience(p, 0, end="2025-01", current=False)
    assert p["experiences"][0]["end"] == "2025-01"
    with pytest.raises(MutationError):
        m.update_experience(p, 5, end="2025-01")
    p = m.remove_experience(p, 0)
    assert p["experiences"] == []


def test_bullets_add_update_remove():
    p = m.add_experience(_empty(), "Acme", "Eng", "2024-01")
    p = m.add_bullet(p, 0, "Built A.")
    p = m.add_bullet(p, 0, "Built B.")
    p = m.update_bullet(p, 0, 1, "Built B better.")
    assert p["experiences"][0]["bullets"] == ["Built A.", "Built B better."]
    p = m.remove_bullet(p, 0, 0)
    assert p["experiences"][0]["bullets"] == ["Built B better."]
    with pytest.raises(MutationError):
        m.remove_bullet(p, 0, 9)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_mutations.py::test_add_experience_and_required -v`
Expected: FAIL — `AttributeError: module 'resume_mcp.mutations' has no attribute 'add_experience'`.

- [ ] **Step 3: Append implementation to `mutations.py`**

```python
# append to src/resume_mcp/mutations.py
def _exp(p, index):
    exps = p.get("experiences", [])
    _require(0 <= index < len(exps), f"experiences[{index}]", "index out of range")
    return exps[index]


def add_experience(profile, company, role, start, *, end=None, current=False,
                   location=None, company_url=None, tags=None, bullets=None) -> dict:
    _require(company and str(company).strip(), "company", "required")
    _require(role and str(role).strip(), "role", "required")
    _require(start and str(start).strip(), "start", "required")
    _check_date(start, "start")
    _check_date(end, "end")
    p = copy.deepcopy(profile)
    p.setdefault("experiences", []).append({
        "company": company, "role": role, "start": start, "end": end,
        "current": bool(current), "location": location, "company_url": company_url,
        "tags": tags or [], "bullets": bullets or [],
    })
    return p


def update_experience(profile, index, *, company=None, role=None, start=None,
                      end=None, current=None, location=None, company_url=None,
                      tags=None, bullets=None) -> dict:
    p = copy.deepcopy(profile)
    e = _exp(p, index)
    _check_date(start, "start")
    _check_date(end, "end")
    for k, v in (("company", company), ("role", role), ("start", start), ("end", end),
                 ("current", current), ("location", location),
                 ("company_url", company_url), ("tags", tags), ("bullets", bullets)):
        if v is not None:
            e[k] = v
    return p


def remove_experience(profile, index) -> dict:
    p = copy.deepcopy(profile)
    _exp(p, index)
    p["experiences"].pop(index)
    return p


def add_bullet(profile, exp_index, text) -> dict:
    _require(text and str(text).strip(), "bullet", "required")
    p = copy.deepcopy(profile)
    _exp(p, exp_index).setdefault("bullets", []).append(text)
    return p


def update_bullet(profile, exp_index, bullet_index, text) -> dict:
    _require(text and str(text).strip(), "bullet", "required")
    p = copy.deepcopy(profile)
    bl = _exp(p, exp_index).setdefault("bullets", [])
    _require(0 <= bullet_index < len(bl),
             f"experiences[{exp_index}].bullets[{bullet_index}]", "index out of range")
    bl[bullet_index] = text
    return p


def remove_bullet(profile, exp_index, bullet_index) -> dict:
    p = copy.deepcopy(profile)
    bl = _exp(p, exp_index).setdefault("bullets", [])
    _require(0 <= bullet_index < len(bl),
             f"experiences[{exp_index}].bullets[{bullet_index}]", "index out of range")
    bl.pop(bullet_index)
    return p
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_mutations.py -v`
Expected: PASS (9 tests).

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/mutations.py tests/test_mutations.py
git commit -m "feat(mutations): experience + bullet ops"
```

---

## Task 6: `mutations.py` — skills, projects, education, certifications

**Files:** Modify `src/resume_mcp/mutations.py`, `tests/test_mutations.py`

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_mutations.py
def test_skill_category_set_remove_and_labels():
    p = m.set_skill_category(_empty(), "languages", ["Python", "Elixir"])
    assert p["skills"]["languages"] == ["Python", "Elixir"]
    p = m.set_skill_labels(p, {"languages": "Programming Languages"})
    assert p["skill_labels"]["languages"] == "Programming Languages"
    p = m.remove_skill_category(p, "languages")
    assert "languages" not in p["skills"]
    with pytest.raises(MutationError):
        m.remove_skill_category(p, "nope")
    with pytest.raises(MutationError):
        m.set_skill_category(_empty(), "x", "not-a-list")


def test_project_add_update_remove():
    p = m.add_project(_empty(), "Site", url="https://x.dev", stack=["Next.js"])
    assert p["projects"][0]["name"] == "Site"
    p = m.update_project(p, 0, summary="A site.")
    assert p["projects"][0]["summary"] == "A site."
    p = m.remove_project(p, 0)
    assert p["projects"] == []


def test_education_and_certification():
    p = m.add_education(_empty(), "MIT", degree="BS", field="CS", start="2016", end="2020")
    assert p["education"][0]["institution"] == "MIT"
    p = m.add_certification(p, "AWS SAA", "Amazon", year="2023")
    assert p["certifications"][0]["issuer"] == "Amazon"
    p = m.remove_education(p, 0)
    p = m.remove_certification(p, 0)
    assert p["education"] == [] and p["certifications"] == []
    with pytest.raises(MutationError):
        m.add_certification(_empty(), "X", "")  # missing issuer
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_mutations.py::test_skill_category_set_remove_and_labels -v`
Expected: FAIL — `AttributeError: ... has no attribute 'set_skill_category'`.

- [ ] **Step 3: Append implementation to `mutations.py`**

```python
# append to src/resume_mcp/mutations.py
def set_skill_category(profile, category, values) -> dict:
    _require(category and str(category).strip(), "category", "required")
    _require(isinstance(values, list) and all(isinstance(v, str) for v in values),
             f"skills.{category}", "must be a list of strings")
    p = copy.deepcopy(profile)
    p.setdefault("skills", {})[category] = values
    return p


def remove_skill_category(profile, category) -> dict:
    p = copy.deepcopy(profile)
    _require(category in p.get("skills", {}), f"skills.{category}", "not found")
    del p["skills"][category]
    return p


def set_skill_labels(profile, labels) -> dict:
    _require(isinstance(labels, dict) and all(isinstance(v, str) for v in labels.values()),
             "skill_labels", "must be a map of strings")
    p = copy.deepcopy(profile)
    p.setdefault("skill_labels", {}).update(labels)
    return p


def add_project(profile, name, *, url=None, stack=None, summary=None, tags=None) -> dict:
    _require(name and str(name).strip(), "name", "required")
    p = copy.deepcopy(profile)
    p.setdefault("projects", []).append({
        "name": name, "url": url, "stack": stack or [], "summary": summary,
        "tags": tags or [],
    })
    return p


def _proj(p, index):
    projs = p.get("projects", [])
    _require(0 <= index < len(projs), f"projects[{index}]", "index out of range")
    return projs[index]


def update_project(profile, index, *, name=None, url=None, stack=None,
                   summary=None, tags=None) -> dict:
    p = copy.deepcopy(profile)
    pr = _proj(p, index)
    for k, v in (("name", name), ("url", url), ("stack", stack),
                 ("summary", summary), ("tags", tags)):
        if v is not None:
            pr[k] = v
    return p


def remove_project(profile, index) -> dict:
    p = copy.deepcopy(profile)
    _proj(p, index)
    p["projects"].pop(index)
    return p


def add_education(profile, institution, *, degree=None, field=None, start=None,
                  end=None, location=None, institution_url=None, honors=None) -> dict:
    _require(institution and str(institution).strip(), "institution", "required")
    _check_date(start, "start")
    _check_date(end, "end")
    p = copy.deepcopy(profile)
    p.setdefault("education", []).append({
        "institution": institution, "degree": degree, "field": field,
        "start": start, "end": end, "location": location,
        "institution_url": institution_url, "honors": honors,
    })
    return p


def remove_education(profile, index) -> dict:
    p = copy.deepcopy(profile)
    eds = p.get("education", [])
    _require(0 <= index < len(eds), f"education[{index}]", "index out of range")
    eds.pop(index)
    return p


def add_certification(profile, name, issuer, *, year=None, url=None) -> dict:
    _require(name and str(name).strip(), "name", "required")
    _require(issuer and str(issuer).strip(), "issuer", "required")
    p = copy.deepcopy(profile)
    p.setdefault("certifications", []).append({
        "name": name, "issuer": issuer, "year": year, "url": url,
    })
    return p


def remove_certification(profile, index) -> dict:
    p = copy.deepcopy(profile)
    cs = p.get("certifications", [])
    _require(0 <= index < len(cs), f"certifications[{index}]", "index out of range")
    cs.pop(index)
    return p
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_mutations.py -v`
Expected: PASS (12 tests).

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/mutations.py tests/test_mutations.py
git commit -m "feat(mutations): skills/projects/education/certifications ops"
```

---

## Task 7: Render generality (`skill_labels` + profile-order categories)

**Files:** Modify `src/resume_mcp/render.py`, `tests/test_render.py`

- [ ] **Step 1: Write the failing test + fix the now-stale default-order test**

In `tests/test_render.py`, the existing `test_render_skills_default_order_and_labels`
asserts `"Mentorship" not in tex` because leadership was excluded by default.
That assumption changes (default = all categories in profile order). Replace that
single assertion line:
```python
    # leadership not in default order -> omitted
    assert "Mentorship" not in tex
```
with:
```python
    # default order now = all categories present in the profile
    assert "Mentorship" in tex
```

Then append new tests:
```python
# append to tests/test_render.py
from resume_mcp.render import _skill_label


def test_skill_label_resolution_order():
    profile = {"skill_labels": {"robotics": "Robotics & Control"}}
    # profile-supplied label wins, and is escaped
    assert _skill_label(profile, "robotics") == r"Robotics \& Control"
    # built-in known key keeps its pre-escaped label
    assert _skill_label({}, "cloud_devops") == "Cloud \\& DevOps"
    # unknown key with no label -> humanized
    assert _skill_label({}, "data_engineering") == "Data Engineering"


def test_render_skills_uses_profile_order_and_custom_label():
    profile = {"skills": {"robotics": ["ROS", "Gazebo"], "languages": ["Python"]},
               "skill_labels": {"robotics": "Robotics"}}
    tex = _render_skills(profile, None)
    assert "Robotics:" in tex
    assert "ROS, Gazebo" in tex
    assert tex.index("Robotics:") < tex.index("Languages:")  # profile order preserved
```

(`_render_skills` and `_escape` are already imported earlier in the test file.)

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_render.py -k "skill" -v`
Expected: FAIL — `cannot import name '_skill_label'` and the profile-order test fails.

- [ ] **Step 3: Update `render.py`**

In `src/resume_mcp/render.py`, find the existing `_DEFAULT_SKILLS_ORDER` and
`_render_skills`. Remove `_DEFAULT_SKILLS_ORDER` entirely and replace
`_render_skills` with the version below; add `_humanize` and `_skill_label`:

```python
def _humanize(key: str) -> str:
    return key.replace("_", " ").title()


def _skill_label(profile: dict, key: str) -> str:
    custom = profile.get("skill_labels", {}).get(key)
    if custom:
        return _escape(custom)
    if key in _SKILL_LABELS:
        return _SKILL_LABELS[key]
    return _escape(_humanize(key))


def _render_skills(profile: dict, spec: dict | None) -> str:
    spec = spec or {}
    skills = profile.get("skills", {})
    order = spec.get("skills_order") or list(skills.keys())
    lines = []
    for key in order:
        vals = skills.get(key)
        if not vals:
            continue
        label = _skill_label(profile, key)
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

Keep `_SKILL_LABELS` as the built-in known-key map (still used as a fallback).

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_render.py -v`
Expected: PASS (all). The integration test `test_rendered_real_profile_passes_linter`
still passes (length errors on the 2 long bullets are filtered as before).

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/render.py tests/test_render.py
git commit -m "feat(render): schema-agnostic skills via skill_labels + profile order"
```

---

## Task 8: `interview.py` — guide + `profile_status`

**Files:** Create `src/resume_mcp/interview.py`, `tests/test_interview.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_interview.py
from __future__ import annotations

from resume_mcp.interview import INTERVIEW_GUIDE, profile_status


def _full():
    return {
        "identity": {"first_name": "A", "last_name": "B", "summary": "x"},
        "contact": {"email": "a@b.com"},
        "experiences": [{"company": "Acme", "role": "Eng", "start": "2024-01",
                         "bullets": ["Did X.", "Did Y."]}],
        "skills": {"languages": ["Python"]},
        "education": [{"institution": "MIT"}],
        "projects": [{"name": "Site"}],
    }


def test_guide_nonempty_and_mentions_sections():
    assert isinstance(INTERVIEW_GUIDE, str) and len(INTERVIEW_GUIDE) > 100
    low = INTERVIEW_GUIDE.lower()
    for token in ("experience", "skills", "summary"):
        assert token in low


def test_empty_profile_low_and_not_ready():
    s = profile_status({})
    assert s["ready"] is False
    assert s["completeness"] < 30
    gap_fields = [g["field"] for g in s["next_gaps"]]
    assert any("identity" in f for f in gap_fields)
    assert any("contact" in f for f in gap_fields)


def test_full_profile_ready_and_complete():
    s = profile_status(_full())
    assert s["ready"] is True
    assert s["completeness"] == 100
    assert s["sections"]["experience"] == "filled"


def test_next_gaps_ordered_by_weight():
    # profile missing only experience (weight 30) and summary (weight 10)
    p = {"identity": {"first_name": "A", "last_name": "B", "summary": None},
         "contact": {"email": "a@b.com"}, "skills": {"x": ["y"]},
         "experiences": [], "education": [{"institution": "X"}],
         "projects": [{"name": "P"}]}
    s = profile_status(p)
    fields = [g["field"] for g in s["next_gaps"]]
    assert fields[0].startswith("experiences")  # highest weight gap first
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_interview.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'resume_mcp.interview'`.

- [ ] **Step 3: Write `interview.py`**

```python
# src/resume_mcp/interview.py
from __future__ import annotations

INTERVIEW_GUIDE = """\
You are helping the user build a resume from scratch through conversation. Drive
a friendly interview loop. Call profile_status() to see what is missing, ask for
the highest-priority gap, write each answer with the matching typed tool, then
re-check status. Stop asking once status.ready is true and offer to generate.

Order to elicit:
1. Identity: full name (set_identity). Optional headline.
2. Contact: email (required), plus city, linkedin, github, website (set_contact).
3. Experience (most recent first): company, role, start/end dates (YYYY-MM),
   location -> add_experience. Then 3-6 impact bullets per role -> add_bullet.
4. Skills: grouped categories (languages, frameworks, cloud, ...) ->
   set_skill_category. Optional display names -> set_skill_labels.
5. Summary: a 2-3 sentence professional summary -> set_summary. Offer to draft it
   from what they have told you.
6. Education -> add_education. Certifications -> add_certification.
7. Projects -> add_project.

Writing good bullets (see get_resume_guidelines for hard rules):
- Start with a strong past-tense action verb (Architected, Built, Led, Cut).
- One outcome per bullet, quantified where possible (%, count, $, time).
- No first person; keep each bullet to one or two lines.
- Turn duties ("responsible for X") into results ("did X, which changed Y").

When status.ready: confirm the target role/company, then call assemble_resume and
tailor_resume to produce the PDF. After generating, offer targeted improvements
(weak bullets, thin sections) and iterate until the user is satisfied.
"""

_WEIGHTS = {"identity": 15, "contact": 15, "experience": 30, "skills": 15,
            "summary": 10, "education": 5, "extras": 10}


def _exp_with_bullets(profile: dict) -> bool:
    return any(len(e.get("bullets") or []) >= 2 for e in profile.get("experiences", []))


def profile_status(profile: dict) -> dict:
    ident = profile.get("identity") or {}
    contact = profile.get("contact") or {}
    exps = profile.get("experiences") or []
    skills = profile.get("skills") or {}

    sections: dict[str, str] = {}
    weighted_gaps: list[tuple[int, dict]] = []
    score = 0

    # identity
    if ident.get("first_name") and ident.get("last_name"):
        sections["identity"] = "filled"; score += _WEIGHTS["identity"]
    elif ident.get("first_name") or ident.get("last_name"):
        sections["identity"] = "partial"
        weighted_gaps.append((_WEIGHTS["identity"],
                              {"field": "identity.last_name", "prompt": "What's your full name?"}))
    else:
        sections["identity"] = "missing"
        weighted_gaps.append((_WEIGHTS["identity"],
                              {"field": "identity", "prompt": "What's your full name?"}))

    # contact
    if contact.get("email"):
        sections["contact"] = "filled"; score += _WEIGHTS["contact"]
    else:
        sections["contact"] = "missing"
        weighted_gaps.append((_WEIGHTS["contact"],
                              {"field": "contact.email", "prompt": "What's your email address?"}))

    # experience
    if _exp_with_bullets(profile):
        sections["experience"] = "filled"; score += _WEIGHTS["experience"]
    elif exps:
        sections["experience"] = "partial"
        idx = next((i for i, e in enumerate(exps) if len(e.get("bullets") or []) < 2), 0)
        company = exps[idx].get("company", "this role")
        weighted_gaps.append((_WEIGHTS["experience"],
                              {"field": f"experiences[{idx}].bullets",
                               "prompt": f"Add 2-3 impact bullets for {company}."}))
    else:
        sections["experience"] = "missing"
        weighted_gaps.append((_WEIGHTS["experience"],
                              {"field": "experiences",
                               "prompt": "Tell me about your most recent job: company, role, dates."}))

    # skills
    if skills:
        sections["skills"] = "filled"; score += _WEIGHTS["skills"]
    else:
        sections["skills"] = "missing"
        weighted_gaps.append((_WEIGHTS["skills"],
                              {"field": "skills",
                               "prompt": "What are your main skills, grouped (languages, tools, ...)?"}))

    # summary
    if ident.get("summary"):
        sections["summary"] = "filled"; score += _WEIGHTS["summary"]
    else:
        sections["summary"] = "missing"
        weighted_gaps.append((_WEIGHTS["summary"],
                              {"field": "identity.summary",
                               "prompt": "Want a 2-3 sentence professional summary? I can draft one."}))

    # education
    if profile.get("education"):
        sections["education"] = "filled"; score += _WEIGHTS["education"]
    else:
        sections["education"] = "missing"
        weighted_gaps.append((_WEIGHTS["education"],
                              {"field": "education", "prompt": "Any degrees or education to include?"}))

    # extras (projects or certifications)
    if profile.get("projects") or profile.get("certifications"):
        sections["extras"] = "filled"; score += _WEIGHTS["extras"]
    else:
        sections["extras"] = "missing"
        weighted_gaps.append((_WEIGHTS["extras"],
                              {"field": "projects", "prompt": "Any notable projects or certifications?"}))

    weighted_gaps.sort(key=lambda wg: -wg[0])
    next_gaps = [g for _, g in weighted_gaps]
    ready = all(sections[s] == "filled" for s in ("identity", "contact", "experience", "skills", "summary"))
    return {"completeness": score, "ready": ready, "sections": sections, "next_gaps": next_gaps}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_interview.py -v`
Expected: PASS (4 tests).

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/interview.py tests/test_interview.py
git commit -m "feat(interview): guide + profile_status completeness/gaps"
```

---

## Task 9: `config.py` — profile path via store

**Files:** Modify `src/resume_mcp/config.py`, `tests/test_config.py` (new)

- [ ] **Step 1: Write the failing test**

```python
# tests/test_config.py
from __future__ import annotations

from pathlib import Path

from resume_mcp.config import Config


def test_profile_path_follows_store_env(monkeypatch, tmp_path):
    target = tmp_path / "me.json"
    monkeypatch.setenv("RESUME_PROFILE_PATH", str(target))
    cfg = Config.load()
    assert cfg.profile_path == target


def test_profile_path_defaults_to_xdg(monkeypatch, tmp_path):
    monkeypatch.delenv("RESUME_PROFILE_PATH", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    cfg = Config.load()
    assert cfg.profile_path == tmp_path / "resume-mcp" / "profile.json"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_config.py -v`
Expected: FAIL — current default is `samples/profile.json`, and `RESUME_PROFILE_PATH`
is `.resolve()`d so it won't equal a non-existent `tmp_path/me.json` exactly.

- [ ] **Step 3: Update `config.py`**

Add the import and set `profile_path` from `store.profile_path()` instead of the
`resolve(...)` call. In `src/resume_mcp/config.py`:

Add near the top imports:
```python
from . import store
```
In `Config.load`, replace the `profile_path=resolve(...)` argument with:
```python
            profile_path=store.profile_path(),
```
Leave the other fields (`resume_tex_path`, `templates_dir`, `data_dir`,
`output_dir`) using `resolve(...)` unchanged.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_config.py -v`
Expected: PASS (2 tests).

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/config.py tests/test_config.py
git commit -m "feat(config): resolve profile path via store (XDG default)"
```

---

## Task 10: Wire MCP tools in `server.py`

**Files:** Modify `src/resume_mcp/server.py`

- [ ] **Step 1: Update imports and read/guidance tools**

In `src/resume_mcp/server.py`, update the `from .` imports to add:
```python
from . import store
from . import mutations
from . import interview
```
(Keep existing imports. `load_profile` is no longer needed for the profile store
but leave it imported only if still used; the edits below remove its uses.)

Change `get_profile`, `assemble_resume`, `validate_profile`, and `match_field` to
read from the store:
```python
@mcp.tool()
def get_profile() -> dict:
    """Return the structured profile JSON (identity, contact, experiences, skills)."""
    return store.load()
```
```python
@mcp.tool()
def assemble_resume(spec: dict | None = None) -> dict:
    """Assemble a full resume .tex from the user's profile (source of truth) plus an
    optional transient tailoring spec. Returns {"tex": "..."}."""
    return {"tex": render(store.load(), spec)}
```
```python
@mcp.tool()
def validate_profile() -> dict:
    """Schema + consistency check of the profile. Advisory: {"errors": [...],
    "warnings": [...]} with {field, message} findings."""
    return validate(store.load())
```
In `match_field`, replace `profile = load_profile(get_config().profile_path)` with
`profile = store.load()`.

- [ ] **Step 2: Add guidance tools**

Add after `get_resume_guidelines`:
```python
@mcp.tool()
def get_interview_guide() -> str:
    """Playbook for running the resume-building interview loop: what to ask, in
    what order, how to write strong bullets, and when the profile is ready."""
    return interview.INTERVIEW_GUIDE


@mcp.tool()
def profile_status() -> dict:
    """Completeness of the current profile: {completeness 0-100, ready, sections,
    next_gaps}. Use next_gaps to decide what to ask the user next."""
    return interview.profile_status(store.load())
```

- [ ] **Step 3: Add the write helper + lifecycle tools**

Add a private helper and the lifecycle tools:
```python
def _apply(result_profile: dict) -> dict:
    store.save(result_profile)
    return {
        "ok": True,
        "warnings": validate(result_profile)["warnings"],
        "status": interview.profile_status(result_profile),
    }


@mcp.tool()
def init_profile() -> dict:
    """Create a fresh empty profile (overwrites any existing). Returns status."""
    return _apply(store.empty_skeleton())


@mcp.tool()
def reset_profile() -> dict:
    """Reset the profile to an empty skeleton (destructive). Returns status."""
    return _apply(store.empty_skeleton())
```

- [ ] **Step 4: Add the typed write tools**

Each loads the store, applies one mutation, and saves; on `MutationError` it
returns `{"ok": False, "error", "field"}` and does NOT save. Add all of these:

```python
@mcp.tool()
def set_identity(first_name: str, last_name: str, preferred_name: str | None = None,
                 headline: str | None = None, summary: str | None = None,
                 years_experience: int | None = None) -> dict:
    """Set the user's name and optional headline/summary/years."""
    try:
        p = mutations.set_identity(store.load(), first_name, last_name,
                                   preferred_name=preferred_name, headline=headline,
                                   summary=summary, years_experience=years_experience)
    except mutations.MutationError as e:
        return {"ok": False, "error": e.message, "field": e.field}
    return _apply(p)


@mcp.tool()
def set_contact(email: str | None = None, phone: str | None = None,
                phone_display: str | None = None, city: str | None = None,
                country: str | None = None, country_code: str | None = None,
                timezone: str | None = None, linkedin: str | None = None,
                github: str | None = None, website: str | None = None) -> dict:
    """Merge contact fields into the profile (only non-null values are written)."""
    p = mutations.set_contact(store.load(), email=email, phone=phone,
                              phone_display=phone_display, city=city, country=country,
                              country_code=country_code, timezone=timezone,
                              linkedin=linkedin, github=github, website=website)
    return _apply(p)


@mcp.tool()
def set_summary(summary: str) -> dict:
    """Set the professional summary."""
    try:
        p = mutations.set_summary(store.load(), summary)
    except mutations.MutationError as e:
        return {"ok": False, "error": e.message, "field": e.field}
    return _apply(p)


@mcp.tool()
def set_headline(headline: str) -> dict:
    """Set the headline / title line."""
    try:
        p = mutations.set_headline(store.load(), headline)
    except mutations.MutationError as e:
        return {"ok": False, "error": e.message, "field": e.field}
    return _apply(p)


@mcp.tool()
def add_experience(company: str, role: str, start: str, end: str | None = None,
                   current: bool = False, location: str | None = None,
                   company_url: str | None = None, tags: list[str] | None = None,
                   bullets: list[str] | None = None) -> dict:
    """Append a work experience. Dates are YYYY or YYYY-MM."""
    try:
        p = mutations.add_experience(store.load(), company, role, start, end=end,
                                     current=current, location=location,
                                     company_url=company_url, tags=tags, bullets=bullets)
    except mutations.MutationError as e:
        return {"ok": False, "error": e.message, "field": e.field}
    return _apply(p)


@mcp.tool()
def update_experience(index: int, company: str | None = None, role: str | None = None,
                      start: str | None = None, end: str | None = None,
                      current: bool | None = None, location: str | None = None,
                      company_url: str | None = None, tags: list[str] | None = None,
                      bullets: list[str] | None = None) -> dict:
    """Update fields of experience at `index` (non-null fields only)."""
    try:
        p = mutations.update_experience(store.load(), index, company=company, role=role,
                                        start=start, end=end, current=current,
                                        location=location, company_url=company_url,
                                        tags=tags, bullets=bullets)
    except mutations.MutationError as e:
        return {"ok": False, "error": e.message, "field": e.field}
    return _apply(p)


@mcp.tool()
def remove_experience(index: int) -> dict:
    """Remove the experience at `index`."""
    try:
        p = mutations.remove_experience(store.load(), index)
    except mutations.MutationError as e:
        return {"ok": False, "error": e.message, "field": e.field}
    return _apply(p)


@mcp.tool()
def add_bullet(exp_index: int, text: str) -> dict:
    """Append a bullet to experience `exp_index`."""
    try:
        p = mutations.add_bullet(store.load(), exp_index, text)
    except mutations.MutationError as e:
        return {"ok": False, "error": e.message, "field": e.field}
    return _apply(p)


@mcp.tool()
def update_bullet(exp_index: int, bullet_index: int, text: str) -> dict:
    """Replace a bullet's text."""
    try:
        p = mutations.update_bullet(store.load(), exp_index, bullet_index, text)
    except mutations.MutationError as e:
        return {"ok": False, "error": e.message, "field": e.field}
    return _apply(p)


@mcp.tool()
def remove_bullet(exp_index: int, bullet_index: int) -> dict:
    """Remove a bullet."""
    try:
        p = mutations.remove_bullet(store.load(), exp_index, bullet_index)
    except mutations.MutationError as e:
        return {"ok": False, "error": e.message, "field": e.field}
    return _apply(p)


@mcp.tool()
def set_skill_category(category: str, values: list[str]) -> dict:
    """Create or replace a skills category (e.g. 'languages')."""
    try:
        p = mutations.set_skill_category(store.load(), category, values)
    except mutations.MutationError as e:
        return {"ok": False, "error": e.message, "field": e.field}
    return _apply(p)


@mcp.tool()
def remove_skill_category(category: str) -> dict:
    """Remove a skills category."""
    try:
        p = mutations.remove_skill_category(store.load(), category)
    except mutations.MutationError as e:
        return {"ok": False, "error": e.message, "field": e.field}
    return _apply(p)


@mcp.tool()
def set_skill_labels(labels: dict) -> dict:
    """Merge display labels for skill categories (category_key -> display name)."""
    try:
        p = mutations.set_skill_labels(store.load(), labels)
    except mutations.MutationError as e:
        return {"ok": False, "error": e.message, "field": e.field}
    return _apply(p)


@mcp.tool()
def add_project(name: str, url: str | None = None, stack: list[str] | None = None,
                summary: str | None = None, tags: list[str] | None = None) -> dict:
    """Append a project."""
    try:
        p = mutations.add_project(store.load(), name, url=url, stack=stack,
                                  summary=summary, tags=tags)
    except mutations.MutationError as e:
        return {"ok": False, "error": e.message, "field": e.field}
    return _apply(p)


@mcp.tool()
def update_project(index: int, name: str | None = None, url: str | None = None,
                   stack: list[str] | None = None, summary: str | None = None,
                   tags: list[str] | None = None) -> dict:
    """Update fields of project at `index`."""
    try:
        p = mutations.update_project(store.load(), index, name=name, url=url,
                                     stack=stack, summary=summary, tags=tags)
    except mutations.MutationError as e:
        return {"ok": False, "error": e.message, "field": e.field}
    return _apply(p)


@mcp.tool()
def remove_project(index: int) -> dict:
    """Remove the project at `index`."""
    try:
        p = mutations.remove_project(store.load(), index)
    except mutations.MutationError as e:
        return {"ok": False, "error": e.message, "field": e.field}
    return _apply(p)


@mcp.tool()
def add_education(institution: str, degree: str | None = None, field: str | None = None,
                 start: str | None = None, end: str | None = None,
                 location: str | None = None, institution_url: str | None = None,
                 honors: bool | None = None) -> dict:
    """Append an education entry."""
    try:
        p = mutations.add_education(store.load(), institution, degree=degree, field=field,
                                    start=start, end=end, location=location,
                                    institution_url=institution_url, honors=honors)
    except mutations.MutationError as e:
        return {"ok": False, "error": e.message, "field": e.field}
    return _apply(p)


@mcp.tool()
def remove_education(index: int) -> dict:
    """Remove the education entry at `index`."""
    try:
        p = mutations.remove_education(store.load(), index)
    except mutations.MutationError as e:
        return {"ok": False, "error": e.message, "field": e.field}
    return _apply(p)


@mcp.tool()
def add_certification(name: str, issuer: str, year: str | None = None,
                      url: str | None = None) -> dict:
    """Append a certification."""
    try:
        p = mutations.add_certification(store.load(), name, issuer, year=year, url=url)
    except mutations.MutationError as e:
        return {"ok": False, "error": e.message, "field": e.field}
    return _apply(p)


@mcp.tool()
def remove_certification(index: int) -> dict:
    """Remove the certification at `index`."""
    try:
        p = mutations.remove_certification(store.load(), index)
    except mutations.MutationError as e:
        return {"ok": False, "error": e.message, "field": e.field}
    return _apply(p)
```

- [ ] **Step 2/verify: imports + tools load + a write round-trips through a temp store**

Run:
```bash
cd /home/mughis/resume_mcp && RESUME_PROFILE_PATH=/tmp/rmcp_test_profile.json .venv/bin/python -c "
import os
from pathlib import Path
Path('/tmp/rmcp_test_profile.json').unlink(missing_ok=True)
from resume_mcp import server
for t in ('get_profile','profile_status','get_interview_guide','init_profile',
          'set_identity','set_contact','add_experience','add_bullet',
          'set_skill_category','set_summary','assemble_resume','validate_profile'):
    assert t in dir(server), t
print(server.init_profile()['status']['completeness'])
print(server.set_identity('Ada','Lovelace')['ok'])
print(server.set_contact(email='a@b.com')['ok'])
r = server.add_experience('Acme','Eng','2024-01'); print('add_exp', r['ok'])
print(server.add_bullet(0,'Built A.')['ok'], server.add_bullet(0,'Built B.')['ok'])
print(server.set_skill_category('languages',['Python'])['ok'])
print(server.set_summary('Seven years backend.')['ok'])
st = server.profile_status(); print('ready', st['ready'], 'completeness', st['completeness'])
print('bad index', server.remove_experience(9))
Path('/tmp/rmcp_test_profile.json').unlink(missing_ok=True)
"
```
Expected: prints `0`, several `True`, `ready True completeness ...`, and the bad
index line shows `{'ok': False, 'error': ..., 'field': 'experiences[9]'}`.

- [ ] **Step 5: Full suite + commit**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest -q`
Expected: all green.
```bash
cd /home/mughis/resume_mcp
git add src/resume_mcp/server.py
git commit -m "feat(server): writable profile tools + interview guidance via store"
```

---

## Task 11: Schema docs generator + starter template

**Files:** Create `scripts/gen_schema_docs.py`, `docs/PROFILE_SCHEMA.md` (generated),
`samples/profile.template.json`, `tests/test_schema_docs.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_schema_docs.py
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "schema" / "profile.schema.json"
DOC = ROOT / "docs" / "PROFILE_SCHEMA.md"
TEMPLATE = ROOT / "samples" / "profile.template.json"


def test_generated_doc_covers_every_top_level_property():
    schema = json.loads(SCHEMA.read_text())
    doc = DOC.read_text()
    for prop in schema["properties"]:
        assert prop in doc, f"{prop} missing from PROFILE_SCHEMA.md (regen needed)"


def test_template_is_schema_valid():
    from resume_mcp.schema import validate_structure
    assert validate_structure(json.loads(TEMPLATE.read_text())) == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_schema_docs.py -v`
Expected: FAIL — `docs/PROFILE_SCHEMA.md` and `samples/profile.template.json` don't exist.

- [ ] **Step 3a: Write the generator**

```python
# scripts/gen_schema_docs.py
"""Generate docs/PROFILE_SCHEMA.md from schema/profile.schema.json. Run after
editing the schema: `python scripts/gen_schema_docs.py`."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "schema" / "profile.schema.json"
DOC = ROOT / "docs" / "PROFILE_SCHEMA.md"


def _type_of(spec: dict) -> str:
    if "const" in spec:
        return f"const {spec['const']!r}"
    t = spec.get("type", "any")
    if isinstance(t, list):
        t = " | ".join(t)
    if t == "array":
        items = spec.get("items", {})
        it = items.get("type", "any") if isinstance(items, dict) else "any"
        return f"array<{it}>"
    return str(t)


def render_doc(schema: dict) -> str:
    lines = ["# Profile Schema", "",
             "Canonical contract: `schema/profile.schema.json`. Add",
             '`"$schema": "../schema/profile.schema.json"` to your profile for IDE',
             "validation. Set `RESUME_PROFILE_PATH` to your file, or let the MCP use",
             "`~/.config/resume-mcp/profile.json`.", "",
             "## Top-level fields", "",
             "| Field | Type | Required |", "|---|---|---|"]
    required = set(schema.get("required", []))
    for name, spec in schema["properties"].items():
        lines.append(f"| `{name}` | {_type_of(spec)} | {'yes' if name in required else 'no'} |")
    for name, spec in schema["properties"].items():
        if spec.get("type") == "object" and "properties" in spec:
            req = set(spec.get("required", []))
            lines += ["", f"### `{name}`", "", "| Field | Type | Required |",
                      "|---|---|---|"]
            for k, v in spec["properties"].items():
                lines.append(f"| `{k}` | {_type_of(v)} | {'yes' if k in req else 'no'} |")
        if spec.get("type") == "array" and isinstance(spec.get("items"), dict) \
                and "properties" in spec["items"]:
            item = spec["items"]
            req = set(item.get("required", []))
            lines += ["", f"### `{name}[]` (item)", "", "| Field | Type | Required |",
                      "|---|---|---|"]
            for k, v in item["properties"].items():
                lines.append(f"| `{k}` | {_type_of(v)} | {'yes' if k in req else 'no'} |")
    lines += ["", "## Skill labels", "",
              "`skills` maps any category key to a list of strings. `skill_labels`",
              "optionally maps a category key to a display name; otherwise the key is",
              "humanized (e.g. `data_engineering` -> `Data Engineering`).", ""]
    return "\n".join(lines) + "\n"


def main() -> None:
    schema = json.loads(SCHEMA.read_text())
    DOC.write_text(render_doc(schema))
    print(f"wrote {DOC}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 3b: Generate the doc and write the template**

Run: `cd /home/mughis/resume_mcp && .venv/bin/python scripts/gen_schema_docs.py`
Expected: writes `docs/PROFILE_SCHEMA.md`.

Create `samples/profile.template.json`:
```json
{
  "$schema": "../schema/profile.schema.json",
  "schema_version": 1,
  "identity": {"first_name": "Your", "last_name": "Name", "headline": "", "summary": ""},
  "contact": {"email": "you@example.com", "city": "", "linkedin": "", "github": "", "website": ""},
  "experiences": [
    {"company": "Company", "role": "Your Role", "start": "2023-01", "end": null,
     "current": true, "location": "", "bullets": ["Built X, achieving Y."]}
  ],
  "education": [],
  "certifications": [],
  "projects": [],
  "skills": {"languages": [], "frameworks": []},
  "skill_labels": {}
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest tests/test_schema_docs.py -v`
Expected: PASS (2 tests). If `test_template_is_schema_valid` fails, fix the
template to satisfy required fields (identity first/last, contact.email, each
experience company/role/start).

- [ ] **Step 5: Commit**

```bash
cd /home/mughis/resume_mcp
git add scripts/gen_schema_docs.py docs/PROFILE_SCHEMA.md samples/profile.template.json tests/test_schema_docs.py
git commit -m "docs: schema doc generator + starter profile template"
```

---

## Task 12: Full verification + end-to-end

**Files:** none (verification only)

- [ ] **Step 1: Full suite**

Run: `cd /home/mughis/resume_mcp && .venv/bin/pytest -q`
Expected: all green (store, schema, validate, mutations, interview, config,
render, guidelines, compile, schema_docs + existing).

- [ ] **Step 2: End-to-end empty → interview mutations → ready → assemble → lint → compile**

Run:
```bash
cd /home/mughis/resume_mcp && RESUME_PROFILE_PATH=/tmp/rmcp_e2e.json .venv/bin/python -c "
from pathlib import Path
Path('/tmp/rmcp_e2e.json').unlink(missing_ok=True)
from resume_mcp import store, interview
from resume_mcp.render import render
from resume_mcp.guidelines import lint
from resume_mcp.compile import compile_resume
from resume_mcp import mutations as mut

p = store.empty_skeleton()
p = mut.set_identity(p, 'Ada', 'Lovelace', headline='Backend Engineer')
p = mut.set_contact(p, email='ada@example.com', city='London')
p = mut.add_experience(p, 'Analytical Engines', 'Engineer', '2023-01', current=True)
p = mut.add_bullet(p, 0, 'Built the first published algorithm, cutting compute time 40%.')
p = mut.add_bullet(p, 0, 'Designed looping control structures adopted across the program.')
p = mut.set_skill_category(p, 'languages', ['Assembly', 'Mathematics'])
p = mut.set_summary(p, 'Pioneering engineer with a focus on computation and rigor.')
store.save(p)

st = interview.profile_status(store.load())
print('ready', st['ready'], 'completeness', st['completeness'])
tex = render(store.load())
r = lint(tex)
print('lint score', r['score'], 'errors', [e.get('rule') for e in r['errors']])
if not r['errors']:
    res = compile_resume(tex, 'Demo', 'Engineer', Path('output'))
    print('pdf', res['pdf_path'], Path(res['pdf_path']).exists())
Path('/tmp/rmcp_e2e.json').unlink(missing_ok=True)
"
```
Expected: `ready True completeness 100`, lint score high with no errors, PDF
produced. (A brand-new user goes empty → conversation → PDF entirely through the
data layer.)

- [ ] **Step 3: Final status**

Run: `cd /home/mughis/resume_mcp && git status && git log --oneline -15 | cat`

---

## Self-Review Notes

- **Spec coverage:** store (T1), schema+structural (T2), validate merge (T3),
  mutations identity/contact (T4) + experience/bullets (T5) +
  skills/projects/edu/cert (T6), render generality + skill_labels (T7), interview
  guide + status (T8), config XDG (T9), server tools incl. init/reset + all
  granular writes + guidance (T10), schema docs generator + template (T11),
  jsonschema dep (T0), e2e + verify (T12). All spec components mapped.
- **Type consistency:** mutation ops uniformly `(profile, *args) -> dict` raising
  `MutationError(field, message)`; server write tools uniformly try/except →
  `{ok, warnings, status}` or `{ok: False, error, field}`; `profile_status`
  shape identical across interview impl, tests, and server tool; `validate`
  returns `{errors, warnings}` of `{field, message}` (structural ⊕ semantic);
  `store.load/save` accept an optional path for test isolation.
- **Behavior changes flagged in spec:** profile path now XDG (set
  `RESUME_PROFILE_PATH` for the dev's own file); default skills order = all
  categories (master-CV build passes explicit `skills_order`, unaffected).
- **Known acceptable:** ~22 MCP write tools (granular by decision); schema is
  permissive (`additionalProperties: true`) so the real sample and autofill-only
  blocks (work_authorization/preferences/demographics/common_answers) pass;
  `_SKILL_LABELS` retained as built-in fallback for nice known-key labels.
