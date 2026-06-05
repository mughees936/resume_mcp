from __future__ import annotations

from pathlib import Path

from resume_mcp.resume_tex import extract_sections, find_placeholders, list_templates


SAMPLES_DIR = Path(__file__).resolve().parents[1] / "samples" / "templates"


def test_extract_simple_section():
    tex = """
% BEGIN:summary
hello world
% END:summary
"""
    secs = extract_sections(tex)
    assert "summary" in secs
    assert "hello world" in secs["summary"]


def test_extract_nested_named_sections():
    tex = """
% BEGIN:experience
some intro
% BEGIN:experience.acme
acme bullet
% END:experience.acme
% BEGIN:experience.beta
beta bullet
% END:experience.beta
% END:experience
"""
    secs = extract_sections(tex)
    assert "experience" in secs
    assert "experience.acme" in secs
    assert "experience.beta" in secs
    assert "acme bullet" in secs["experience.acme"]
    assert "beta bullet" in secs["experience.beta"]
    assert "acme bullet" in secs["experience"]


def test_find_placeholders():
    tex = "Hello {{NAME}} welcome to {{ COMPANY }}. {{NAME}} again."
    assert find_placeholders(tex) == ["COMPANY", "NAME"]


def test_master_tex_has_expected_sections():
    master = SAMPLES_DIR / "master.tex"
    if not master.exists():
        return  # samples not present in some envs
    secs = extract_sections(master.read_text())
    expected = {
        "summary", "skills", "skills.distributed", "skills.security",
        "skills.cloud", "skills.languages", "experience",
        "experience.skyelectric", "experience.gospeed", "experience.softteams",
        "experience.invozone", "experience.eastwest", "experience.freelance",
        "projects", "education", "certifications",
    }
    missing = expected - set(secs.keys())
    assert not missing, f"missing sections: {missing}"


def test_list_templates_finds_master():
    if not SAMPLES_DIR.exists():
        return
    items = list_templates(SAMPLES_DIR)
    names = [it["name"] for it in items]
    assert "master" in names
