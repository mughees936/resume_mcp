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
