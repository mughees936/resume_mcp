from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from resume_mcp.compile import compile_resume

pytestmark = pytest.mark.skipif(
    shutil.which("pdflatex") is None, reason="pdflatex not installed"
)

# moderncv banking style is what triggers the microtype warning in production;
# a minimal article doc still exercises the no-halt-on-error + PDF-existence path.
MINIMAL_TEX = r"""
\documentclass{article}
\usepackage{microtype}
\begin{document}
\section{Experience}
\textbf{Architected} a KMS-backed PKI securing 20K+ devices.
\end{document}
"""


def test_compile_returns_pdf_path(tmp_path):
    result = compile_resume(MINIMAL_TEX, "Acme", "Engineer", tmp_path)
    assert "pdf_path" in result, result
    assert result["pdf_path"].endswith(".pdf")
    assert Path(result["pdf_path"]).exists()


def test_stable_name_default_no_timestamp(tmp_path):
    result = compile_resume(MINIMAL_TEX, "Acme Corp", "Senior Engineer", tmp_path)
    assert Path(result["pdf_path"]).name == "acme-corp_senior-engineer.pdf"


def test_keep_history_adds_timestamp(tmp_path):
    result = compile_resume(MINIMAL_TEX, "Acme", "Eng", tmp_path, keep_history=True)
    name = Path(result["pdf_path"]).name
    assert name.startswith("acme_eng_") and name.endswith(".pdf")
    assert len(name) > len("acme_eng_.pdf")  # timestamp present
