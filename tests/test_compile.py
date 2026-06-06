from __future__ import annotations

import shutil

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
    from pathlib import Path
    assert Path(result["pdf_path"]).exists()
