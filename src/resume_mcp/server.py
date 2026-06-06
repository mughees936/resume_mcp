from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from . import answers as answers_mod
from . import applications as apps_mod
from . import compile as compile_mod
from . import resume_tex as tex_mod
from .config import Config
from .guidelines import RESUME_GUIDELINES, lint
from .matcher import match_field as match_field_impl
from .profile import load_profile
from .render import render
from .validate import validate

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
    """Return the structured profile JSON (identity, contact, experiences, skills, prefs)."""
    return load_profile(get_config().profile_path)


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
    profile = load_profile(get_config().profile_path)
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
def assemble_resume(spec: dict | None = None) -> dict:
    """Assemble a full resume .tex from profile.json (the source of truth) plus an
    optional transient tailoring spec (not persisted). spec keys (all optional):
    headline, summary, skills_order, include, order, bullets, bullet_overrides,
    sections. Returns {"tex": "..."} — pass tex to tailor_resume to lint+compile."""
    return {"tex": render(load_profile(get_config().profile_path), spec)}


@mcp.tool()
def validate_profile() -> dict:
    """Schema + consistency check of profile.json. Advisory: returns
    {"errors": [...], "warnings": [...]} with {field, message} findings."""
    return validate(load_profile(get_config().profile_path))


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


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
