from __future__ import annotations

import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _slugify(text: str) -> str:
    return _SLUG_RE.sub("-", text.lower()).strip("-") or "untitled"


def compile_resume(
    tex_content: str,
    company: str,
    role: str,
    output_dir: Path,
    template_name: str | None = None,
    timeout_seconds: int = 60,
    keep_history: bool = False,
) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    base = f"{_slugify(company)}_{_slugify(role)}"
    if keep_history:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        base = f"{base}_{ts}"
    tex_path = output_dir / f"{base}.tex"
    pdf_path = output_dir / f"{base}.pdf"
    log_path = output_dir / f"{base}.log"
    tex_path.write_text(tex_content)

    if shutil.which("pdflatex") is None:
        return {
            "error": (
                "pdflatex not found on PATH. Install texlive (e.g. "
                "`sudo apt install texlive-latex-base texlive-fonts-recommended "
                "texlive-latex-extra`)."
            ),
            "tex_path": str(tex_path),
            "log_tail": "",
        }

    cmd = [
        "pdflatex",
        "-interaction=nonstopmode",
        "-output-directory", str(output_dir),
        str(tex_path),
    ]
    result = None
    try:
        for _ in range(2):  # second pass settles cross-refs / layout
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=timeout_seconds
            )
    except subprocess.TimeoutExpired:
        return {
            "error": f"pdflatex timed out after {timeout_seconds}s",
            "tex_path": str(tex_path),
            "log_tail": "",
        }

    log_tail = ""
    if log_path.exists():
        log_text = log_path.read_text(errors="replace")
        log_tail = "\n".join(log_text.splitlines()[-50:])
    elif result is not None and result.stdout:
        log_tail = "\n".join(result.stdout.splitlines()[-50:])

    if not pdf_path.exists():
        return {
            "error": "pdflatex produced no PDF",
            "returncode": result.returncode if result else None,
            "tex_path": str(tex_path),
            "log_tail": log_tail,
        }

    return {
        "pdf_path": str(pdf_path),
        "tex_path": str(tex_path),
        "log_tail": log_tail,
        "template_name": template_name,
        "returncode": result.returncode if result else None,
    }
