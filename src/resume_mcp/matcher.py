from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from rapidfuzz import fuzz, process


@dataclass(frozen=True)
class FieldRule:
    aliases: tuple[str, ...]
    source: str  # dotted path within profile
    transform: str = "passthrough"


# Order doesn't matter — best alias wins by score.
RULES: tuple[FieldRule, ...] = (
    FieldRule(("first name", "given name", "legal first name", "fname"), "identity.first_name"),
    FieldRule(("last name", "surname", "family name", "legal last name", "lname"), "identity.last_name"),
    FieldRule(("full name", "name", "your name", "legal name"), "identity.full_name"),
    FieldRule(("preferred name", "nickname", "what should we call you"), "identity.preferred_name"),
    FieldRule(("headline", "current title", "job title", "professional title"), "identity.headline"),
    FieldRule(("summary", "professional summary", "about you", "bio"), "identity.summary"),
    FieldRule(("email", "email address", "work email", "personal email", "e-mail"), "contact.email"),
    FieldRule(("phone", "phone number", "mobile", "cell", "telephone", "contact number"), "contact.phone_display"),
    FieldRule(("city", "current city", "city of residence"), "contact.city"),
    FieldRule(("country", "country of residence", "current country"), "contact.country"),
    FieldRule(("linkedin", "linkedin url", "linkedin profile"), "contact.linkedin"),
    FieldRule(("github", "github url", "github profile"), "contact.github"),
    FieldRule(("website", "personal website", "portfolio", "portfolio url", "personal site"), "contact.website"),
    FieldRule(("years of experience", "total years of experience", "years professional experience", "yoe"), "identity.years_experience"),
    FieldRule(
        ("authorized to work in the us", "us work authorization", "are you authorized to work in the united states"),
        "work_authorization.US", transform="auth_yes_no",
    ),
    FieldRule(
        ("authorized to work in canada", "canada work authorization"),
        "work_authorization.CA", transform="auth_yes_no",
    ),
    FieldRule(
        ("authorized to work in the uk", "uk work authorization"),
        "work_authorization.UK", transform="auth_yes_no",
    ),
    FieldRule(
        ("authorized to work in the eu", "eu work authorization"),
        "work_authorization.EU", transform="auth_yes_no",
    ),
    FieldRule(
        ("require sponsorship", "will you require sponsorship", "now or in the future require sponsorship", "visa sponsorship"),
        "work_authorization.requires_sponsorship_default", transform="bool_yes_no",
    ),
    FieldRule(("willing to relocate", "open to relocation", "relocate"), "preferences.willing_to_relocate", transform="bool_yes_no"),
    FieldRule(("open to remote", "remote work", "are you open to remote"), "preferences.remote", transform="bool_yes_no"),
    FieldRule(("salary expectation", "expected salary", "compensation expectation", "desired salary", "salary requirements"), "preferences.salary", transform="salary_text"),
    FieldRule(("hourly rate", "expected hourly rate", "contract rate"), "preferences.salary", transform="salary_hourly"),
    FieldRule(("notice period", "current notice period", "how much notice"), "preferences.notice_period_text"),
    FieldRule(("earliest start", "start date", "when can you start", "available start date", "earliest start date"), "preferences.earliest_start"),
    FieldRule(("gender",), "demographics.gender"),
    FieldRule(("ethnicity", "race", "race/ethnicity"), "demographics.ethnicity"),
    FieldRule(("disability", "disability status"), "demographics.disability_status"),
    FieldRule(("veteran", "veteran status", "protected veteran"), "demographics.veteran_status"),
)


def get_dotted(profile: dict, path: str) -> Any:
    if path == "identity.full_name":
        ident = profile.get("identity") or {}
        first = (ident.get("first_name") or "").strip()
        last = (ident.get("last_name") or "").strip()
        full = f"{first} {last}".strip()
        return full or None
    cur: Any = profile
    for part in path.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
        if cur is None:
            return None
    return cur


def transform_value(value: Any, transform: str) -> Any:
    if value is None:
        return None
    if transform == "bool_yes_no":
        if isinstance(value, bool):
            return "Yes" if value else "No"
        return str(value)
    if transform == "auth_yes_no":
        if value in ("citizen", "permanent_resident", "visa"):
            return "Yes"
        if value in ("none", None, ""):
            return "No"
        return str(value)
    if transform == "salary_text":
        if isinstance(value, dict):
            cur = value.get("currency") or "USD"
            lo, hi = value.get("annual_min"), value.get("annual_max")
            if lo and hi:
                return f"{cur} {lo:,} - {hi:,}"
            if lo:
                return f"{cur} {lo:,}+"
        return str(value)
    if transform == "salary_hourly":
        if isinstance(value, dict):
            cur = value.get("currency") or "USD"
            lo, hi = value.get("hourly_min"), value.get("hourly_max")
            if lo and hi:
                return f"{cur} {lo} - {hi} / hour"
            if lo:
                return f"{cur} {lo}+ / hour"
        return str(value)
    return value


def match_field(
    profile: dict,
    field_label: str,
    field_type: str | None = None,
    options: list[str] | None = None,
    min_score: int = 78,
) -> dict | None:
    label = (field_label or "").strip().lower()
    if not label:
        return None

    candidates: list[tuple[str, FieldRule]] = []
    for rule in RULES:
        for alias in rule.aliases:
            candidates.append((alias, rule))
    aliases = [c[0] for c in candidates]

    best = process.extractOne(label, aliases, scorer=fuzz.token_set_ratio)
    if not best:
        return None
    matched_alias, score, idx = best
    if score < min_score:
        return None

    rule = candidates[idx][1]
    raw = get_dotted(profile, rule.source)
    value = transform_value(raw, rule.transform)
    if value is None:
        return None

    if options:
        proc = str.lower
        opt_best = process.extractOne(
            str(value), options, scorer=fuzz.token_set_ratio, processor=proc
        )
        if not opt_best or opt_best[1] < 60:
            opt_best = process.extractOne(
                matched_alias, options, scorer=fuzz.token_set_ratio, processor=proc
            )
        if not opt_best or opt_best[1] < 60:
            return None
        value = opt_best[0]

    confidence = "high" if score >= 92 else "medium"
    return {
        "value": value,
        "confidence": confidence,
        "source": rule.source,
        "matched_alias": matched_alias,
        "score": score,
    }
