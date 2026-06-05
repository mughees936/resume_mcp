from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from rapidfuzz import fuzz, process

_NORMALIZE_RE = re.compile(r"[^a-z0-9 ]+")
_WS_RE = re.compile(r"\s+")


def _normalize(q: str) -> str:
    return _WS_RE.sub(" ", _NORMALIZE_RE.sub(" ", q.lower())).strip()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _path(data_dir: Path) -> Path:
    return data_dir / "answers.json"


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


def get_past_answer(
    data_dir: Path, question: str, min_similarity: float = 0.75
) -> dict | None:
    items = _load(data_dir)
    if not items:
        return None
    norm_q = _normalize(question)
    if not norm_q:
        return None
    norms = [_normalize(it.get("question", "")) for it in items]
    best = process.extractOne(norm_q, norms, scorer=fuzz.partial_token_set_ratio)
    if not best:
        return None
    _, score, idx = best
    similarity = score / 100.0
    if similarity < min_similarity:
        return None
    item = dict(items[idx])
    item["similarity"] = similarity
    return item


def save_answer(
    data_dir: Path, question: str, answer: str, company: str | None = None
) -> dict:
    items = _load(data_dir)
    norm_q = _normalize(question)
    now = _now_iso()
    for it in items:
        if _normalize(it.get("question", "")) == norm_q:
            it["answer"] = answer
            it.setdefault("used_at", []).append(now)
            if company:
                it.setdefault("companies", []).append(company)
            _save(data_dir, items)
            return {"id": it["id"], "updated": True}
    new_id = str(uuid.uuid4())
    items.append({
        "id": new_id,
        "question": question,
        "answer": answer,
        "used_at": [now],
        "companies": [company] if company else [],
    })
    _save(data_dir, items)
    return {"id": new_id, "updated": False}
