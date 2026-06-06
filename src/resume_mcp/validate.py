# src/resume_mcp/validate.py
from __future__ import annotations


def validate(profile: dict) -> dict:
    errors: list[dict] = []
    warnings: list[dict] = []

    ident = profile.get("identity", {})
    if not ident.get("first_name"):
        errors.append({"field": "identity.first_name", "message": "Missing first name."})
    if not ident.get("last_name"):
        errors.append({"field": "identity.last_name", "message": "Missing last name."})
    if not ident.get("summary"):
        warnings.append({"field": "identity.summary", "message": "No summary set."})

    if not profile.get("contact", {}).get("email"):
        errors.append({"field": "contact.email", "message": "Missing contact email."})

    if not profile.get("skills"):
        warnings.append({"field": "skills", "message": "No skills listed."})

    exps = profile.get("experiences", [])
    current_count = 0
    for i, e in enumerate(exps):
        for req in ("company", "role", "start"):
            if not e.get(req):
                errors.append({"field": f"experiences[{i}].{req}",
                               "message": f"Missing {req}."})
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
                                    "— may read as concurrent full-time jobs."})

    return {"errors": errors, "warnings": warnings}
