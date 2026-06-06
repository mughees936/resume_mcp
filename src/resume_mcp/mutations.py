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
