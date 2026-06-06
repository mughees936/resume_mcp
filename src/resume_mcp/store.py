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
