from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

VALID_STATUS = frozenset({
    "draft", "applied", "interview", "rejected", "offer", "withdrawn",
})


def _path(data_dir: Path) -> Path:
    return data_dir / "applications.json"


def _load(data_dir: Path) -> list[dict]:
    p = _path(data_dir)
    if not p.exists():
        return []
    try:
        return json.loads(p.read_text())
    except json.JSONDecodeError:
        return []


def _save(data_dir: Path, items: list[dict]) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    _path(data_dir).write_text(json.dumps(items, indent=2))


def save_application(
    data_dir: Path,
    company: str,
    role: str,
    url: str,
    status: str,
    resume_path: str | None = None,
    notes: str | None = None,
) -> dict:
    if status not in VALID_STATUS:
        raise ValueError(
            f"invalid status {status!r}; must be one of {sorted(VALID_STATUS)}"
        )
    items = _load(data_dir)
    now = datetime.now(timezone.utc).isoformat()
    new_id = str(uuid.uuid4())
    items.append({
        "id": new_id,
        "company": company,
        "role": role,
        "url": url,
        "status": status,
        "resume_path": resume_path,
        "notes": notes,
        "created_at": now,
        "updated_at": now,
    })
    _save(data_dir, items)
    return {"id": new_id, "created_at": now}


def list_applications(
    data_dir: Path,
    status: str | None = None,
    company: str | None = None,
    since: str | None = None,
) -> list[dict]:
    items = _load(data_dir)
    out = items
    if status:
        out = [it for it in out if it.get("status") == status]
    if company:
        cl = company.lower()
        out = [it for it in out if cl in (it.get("company") or "").lower()]
    if since:
        out = [it for it in out if (it.get("created_at") or "") >= since]
    return out
