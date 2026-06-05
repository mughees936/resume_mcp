"""Simulate the Phase-1 walkthrough by invoking each MCP tool through FastMCP's
call_tool() (the same path the MCP server uses for client requests).

Run: uv run python scripts/walkthrough.py
"""
from __future__ import annotations

import asyncio
import json
import shutil
from pathlib import Path
from typing import Any

from resume_mcp.server import mcp


def banner(title: str) -> None:
    print("\n" + "=" * 78)
    print(title)
    print("=" * 78)


def parse(result: Any) -> Any:
    """FastMCP call_tool returns either:

      - list[TextContent]: single content block, JSON-encoded.
      - (content_list, structured_dict): structured may be {"result": <x>}.

    Normalize both to the underlying value.
    """
    if isinstance(result, tuple) and len(result) == 2:
        _, structured = result
        if isinstance(structured, dict) and set(structured.keys()) == {"result"}:
            return structured["result"]
        return structured
    content_list = result
    if not content_list:
        return None
    text = getattr(content_list[0], "text", None)
    if text is None:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def show(value: Any, max_chars: int = 1500) -> None:
    s = json.dumps(value, indent=2, default=str) if not isinstance(value, str) else value
    if len(s) > max_chars:
        s = s[:max_chars] + f"\n... (truncated, total {len(s)} chars)"
    print(s)


async def call(tool_name: str, **params) -> Any:
    return parse(await mcp.call_tool(tool_name, params))


async def main() -> None:
    banner("1. get_profile — years_experience + salary expectations")
    profile = await call("get_profile")
    print(f"  years_experience: {profile['identity']['years_experience']}")
    print(f"  salary:           {profile['preferences']['salary']}")
    print(f"  city/country:     {profile['contact']['city']}, {profile['contact']['country']}")
    print(f"  experience count: {len(profile['experiences'])}")

    banner("2. match_field — US work authorization")
    show(await call("match_field", field_label="Are you authorized to work in the United States?"))

    banner("3. match_field — Gender with options (case-insensitive option pick)")
    show(await call(
        "match_field",
        field_label="Gender",
        options=["Male", "Female", "Non-binary", "Prefer not to say"],
    ))

    banner("4. match_field — sponsorship + salary + notice + linkedin")
    for label in (
        "Will you now or in the future require sponsorship?",
        "Expected Salary",
        "Notice Period",
        "LinkedIn URL",
    ):
        print(f"\n  > {label!r}")
        show(await call("match_field", field_label=label))

    banner("5. list_templates")
    show(await call("list_templates"))

    banner("6. get_template('master') — sections + placeholders")
    tpl = await call("get_template", name="master")
    print(f"  name:         {tpl['name']}")
    print(f"  path:         {tpl['path']}")
    print(f"  sections:     {tpl['sections']}")
    print(f"  placeholders: {tpl['placeholders']}")
    print(f"  tex_length:   {len(tpl['template_tex'])} chars")

    banner("7. get_resume_sections('experience.skyelectric')")
    secs = await call("get_resume_sections", section="experience.skyelectric")
    body = secs.get("experience.skyelectric", "")
    print(body[:600] + ("..." if len(body) > 600 else ""))

    banner("8. save_application + list_applications")
    show(await call(
        "save_application",
        company="Acme",
        role="Senior Backend Engineer",
        url="https://example.com/acme/job/1",
        status="draft",
    ))
    apps = await call("list_applications")
    print(f"\n  total applications: {len(apps)}")
    show(apps[-1])

    banner("9. save_answer + get_past_answer (paraphrase test)")
    await call(
        "save_answer",
        question="Why do you want to work at Acme?",
        answer="Because Acme builds payments infrastructure aligned with my distributed-systems and security background.",
        company="Acme",
    )
    show(await call("get_past_answer", question="Why are you interested in joining Acme?"))

    banner("10. tailor_resume — end-to-end")
    if shutil.which("pdflatex") is None:
        print("  pdflatex NOT on PATH — calling tool to verify graceful error path")
    res = await call(
        "tailor_resume",
        tex_content=tpl["template_tex"],
        company="Acme",
        role="Senior Backend Engineer",
        template_name="master",
    )
    if "pdf_path" in res:
        pdf = Path(res["pdf_path"])
        print(f"  pdf_path:  {pdf}")
        print(f"  exists:    {pdf.exists()}")
        print(f"  size:      {pdf.stat().st_size if pdf.exists() else 0} bytes")
        print(f"  log_tail:  ...{res['log_tail'][-200:]}")
    else:
        print(f"  error:     {res.get('error')}")
        print(f"  tex_path:  {res.get('tex_path')}")
        print(f"  log_tail:  ...{(res.get('log_tail') or '')[-400:]}")


if __name__ == "__main__":
    asyncio.run(main())
