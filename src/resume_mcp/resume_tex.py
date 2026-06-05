from __future__ import annotations

import re
from pathlib import Path

_BEGIN_RE = re.compile(r"^[ \t]*%\s*BEGIN:([\w.\-]+)\s*$")
_END_RE = re.compile(r"^[ \t]*%\s*END:([\w.\-]+)\s*$")
_PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Z_][A-Z0-9_]*)\s*\}\}")


def extract_sections(tex: str) -> dict[str, str]:
    """Map section name -> raw body between markers (markers excluded).

    Supports nested sections: each opened section captures everything between
    its BEGIN and matching END, including any inner BEGIN/END markers.
    """
    lines = tex.splitlines(keepends=True)
    # Stack of open sections: (name, start_line_index_after_begin)
    stack: list[tuple[str, int]] = []
    sections: dict[str, str] = {}

    for i, line in enumerate(lines):
        bm = _BEGIN_RE.match(line)
        if bm:
            stack.append((bm.group(1), i + 1))
            continue
        em = _END_RE.match(line)
        if em:
            name = em.group(1)
            # close the matching open section (closest one with same name)
            for j in range(len(stack) - 1, -1, -1):
                if stack[j][0] == name:
                    open_name, start = stack.pop(j)
                    body = "".join(lines[start:i])
                    sections[open_name] = body
                    break
    return sections


def find_placeholders(tex: str) -> list[str]:
    return sorted(set(_PLACEHOLDER_RE.findall(tex)))


def list_templates(templates_dir: Path) -> list[dict]:
    if not templates_dir.exists():
        return []
    out = []
    for p in sorted(templates_dir.glob("*.tex")):
        try:
            tex = p.read_text(errors="replace")
            sections = list(extract_sections(tex).keys())
            placeholders = find_placeholders(tex)
        except Exception as exc:  # pragma: no cover - filesystem oddities
            sections, placeholders = [], []
            tex = f"% read error: {exc}"
        out.append({
            "name": p.stem,
            "path": str(p),
            "sections": sections,
            "placeholders": placeholders,
        })
    return out
