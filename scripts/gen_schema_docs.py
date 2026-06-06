"""Generate docs/PROFILE_SCHEMA.md from schema/profile.schema.json. Run after
editing the schema: `python scripts/gen_schema_docs.py`."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "schema" / "profile.schema.json"
DOC = ROOT / "docs" / "PROFILE_SCHEMA.md"


def _type_of(spec: dict) -> str:
    if "const" in spec:
        return f"const {spec['const']!r}"
    t = spec.get("type", "any")
    if isinstance(t, list):
        t = " | ".join(t)
    if t == "array":
        items = spec.get("items", {})
        it = items.get("type", "any") if isinstance(items, dict) else "any"
        return f"array<{it}>"
    return str(t)


def render_doc(schema: dict) -> str:
    lines = ["# Profile Schema", "",
             "Canonical contract: `schema/profile.schema.json`. Add",
             '`"$schema": "../schema/profile.schema.json"` to your profile for IDE',
             "validation. Set `RESUME_PROFILE_PATH` to your file, or let the MCP use",
             "`~/.config/resume-mcp/profile.json`.", "",
             "## Top-level fields", "",
             "| Field | Type | Required |", "|---|---|---|"]
    required = set(schema.get("required", []))
    for name, spec in schema["properties"].items():
        lines.append(f"| `{name}` | {_type_of(spec)} | {'yes' if name in required else 'no'} |")
    for name, spec in schema["properties"].items():
        if spec.get("type") == "object" and "properties" in spec:
            req = set(spec.get("required", []))
            lines += ["", f"### `{name}`", "", "| Field | Type | Required |",
                      "|---|---|---|"]
            for k, v in spec["properties"].items():
                lines.append(f"| `{k}` | {_type_of(v)} | {'yes' if k in req else 'no'} |")
        if spec.get("type") == "array" and isinstance(spec.get("items"), dict) \
                and "properties" in spec["items"]:
            item = spec["items"]
            req = set(item.get("required", []))
            lines += ["", f"### `{name}[]` (item)", "", "| Field | Type | Required |",
                      "|---|---|---|"]
            for k, v in item["properties"].items():
                lines.append(f"| `{k}` | {_type_of(v)} | {'yes' if k in req else 'no'} |")
    lines += ["", "## Skill labels", "",
              "`skills` maps any category key to a list of strings. `skill_labels`",
              "optionally maps a category key to a display name; otherwise the key is",
              "humanized (e.g. `data_engineering` -> `Data Engineering`).", ""]
    return "\n".join(lines) + "\n"


def main() -> None:
    schema = json.loads(SCHEMA.read_text())
    DOC.write_text(render_doc(schema))
    print(f"wrote {DOC}")


if __name__ == "__main__":
    main()
