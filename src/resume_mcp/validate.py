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
