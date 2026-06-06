from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from . import answers as answers_mod
from . import applications as apps_mod
from . import compile as compile_mod
from . import resume_tex as tex_mod
from .config import Config
from .guidelines import RESUME_GUIDELINES, lint
from .matcher import match_field as match_field_impl
from .render import render
from .validate import validate
from . import store
from . import mutations
from . import interview

mcp = FastMCP("resume-mcp")
_config: Config | None = None


def get_config() -> Config:
    global _config
    if _config is None:
        _config = Config.load()
        _config.ensure_dirs()
    return _config


@mcp.tool()
def get_profile() -> dict:
    """Return the structured profile JSON (identity, contact, experiences, skills)."""
    return store.load()


@mcp.tool()
def get_resume_sections(section: str | None = None) -> dict:
    """Extract `% BEGIN:<name>` / `% END:<name>` sections from the master resume.tex.

    section: if given, return only that named section. Otherwise all sections.
    """
    cfg = get_config()
    tex = cfg.resume_tex_path.read_text(errors="replace")
    secs = tex_mod.extract_sections(tex)
    if section:
        return {section: secs[section]} if section in secs else {}
    return secs


@mcp.tool()
def list_templates() -> list[dict]:
    """List available resume templates in the templates dir."""
    return tex_mod.list_templates(get_config().templates_dir)


@mcp.tool()
def get_template(name: str) -> dict:
    """Return raw tex of a template plus detected sections + placeholders."""
    cfg = get_config()
    p = cfg.templates_dir / f"{name}.tex"
    if not p.exists():
        return {"error": f"template {name!r} not found at {p}"}
    tex = p.read_text(errors="replace")
    return {
        "name": name,
        "template_tex": tex,
        "path": str(p),
        "sections": list(tex_mod.extract_sections(tex).keys()),
        "placeholders": tex_mod.find_placeholders(tex),
    }


@mcp.tool()
def match_field(
    field_label: str,
    field_type: str | None = None,
    options: list[str] | None = None,
) -> dict | None:
    """Match a form-field label to a profile value. Deterministic — None if no confident match."""
    profile = store.load()
    return match_field_impl(profile, field_label, field_type, options)


@mcp.tool()
def get_past_answer(question: str, min_similarity: float = 0.75) -> dict | None:
    """Look up a previously-saved answer to a similar question."""
    return answers_mod.get_past_answer(get_config().data_dir, question, min_similarity)


@mcp.tool()
def save_answer(question: str, answer: str, company: str | None = None) -> dict:
    """Persist a drafted answer for future reuse."""
    return answers_mod.save_answer(get_config().data_dir, question, answer, company)


@mcp.tool()
def get_resume_guidelines() -> str:
    """Strict rules for drafting high-performing, ATS-safe resume tex_content.

    Read this BEFORE drafting tex_content for tailor_resume. tailor_resume
    enforces the forbidden/format rules as hard blocks.
    """
    return RESUME_GUIDELINES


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


@mcp.tool()
def assemble_resume(spec: dict | None = None) -> dict:
    """Assemble a full resume .tex from the user's profile (source of truth) plus an
    optional transient tailoring spec. Returns {"tex": "..."}."""
    return {"tex": render(store.load(), spec)}


@mcp.tool()
def validate_profile() -> dict:
    """Schema + consistency check of the profile. Advisory: {"errors": [...],
    "warnings": [...]} with {field, message} findings."""
    return validate(store.load())


@mcp.tool()
def tailor_resume(
    tex_content: str,
    company: str,
    role: str,
    template_name: str | None = None,
    jd_text: str | None = None,
    keep_history: bool = False,
) -> dict:
    """Lint tex_content against resume guidelines, then compile to PDF.

    Blocking lint errors short-circuit (no compile). Pass jd_text for advisory
    keyword-coverage scoring. keep_history=True keeps timestamped PDFs instead of
    overwriting. The agent drafts tex_content using get_resume_guidelines +
    assemble_resume (or get_template + get_profile) + JD context."""
    report = lint(tex_content, jd_text)
    if report["errors"]:
        return {
            "rejected": True,
            "errors": report["errors"],
            "warnings": report["warnings"],
            "score": report["score"],
            "jd_coverage": report["jd_coverage"],
            "message": "Resume rejected by guideline linter. Fix errors and retry.",
        }
    result = compile_mod.compile_resume(
        tex_content, company, role, get_config().output_dir,
        template_name, keep_history=keep_history,
    )
    result["warnings"] = report["warnings"]
    result["score"] = report["score"]
    result["jd_coverage"] = report["jd_coverage"]
    return result


@mcp.tool()
def save_application(
    company: str,
    role: str,
    url: str,
    status: str,
    resume_path: str | None = None,
    notes: str | None = None,
) -> dict:
    """Log application to local tracker. status: draft|applied|interview|rejected|offer|withdrawn."""
    return apps_mod.save_application(
        get_config().data_dir, company, role, url, status, resume_path, notes
    )


@mcp.tool()
def list_applications(
    status: str | None = None,
    company: str | None = None,
    since: str | None = None,
) -> list[dict]:
    """Filter past applications by status, company substring, or ISO start date."""
    return apps_mod.list_applications(get_config().data_dir, status, company, since)


def _apply(result_profile: dict) -> dict:
    store.save(result_profile)
    report = validate(result_profile)
    return {
        "ok": True,
        "errors": report["errors"],
        "warnings": report["warnings"],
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


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
