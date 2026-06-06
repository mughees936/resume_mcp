from __future__ import annotations

from resume_mcp.guidelines import _content_regions, _bullets, _role_blocks, _plain


SAMPLE = r"""
\name{A}{B}
\begin{center}\faMobile +92 contact me@x.com\end{center}
\section{SUMMARY}
Security engineer.
\section{PROFESSIONAL EXPERIENCE}
\customcventry{2024}{}{Senior Engineer,}{Remote}{}{
\begin{itemize}
\item \textbf{Architected} a KMS-backed PKI securing 20K+ devices.
\item Reduced telemetry 99.6\%.
\end{itemize}}
\customcventry{2016-2020}{}{BS CS}{Uni}{}{}
"""


def test_content_regions_drops_header():
    content = _content_regions(SAMPLE)
    assert "SUMMARY" in content
    assert "contact" not in content  # header before first \section excluded


def test_bullets_extracted():
    bullets = _bullets(_content_regions(SAMPLE))
    assert len(bullets) == 2
    assert "Architected" in bullets[0]


def test_plain_strips_latex():
    assert _plain(r"\textbf{Architected} a PKI \& mTLS") == "Architected a PKI & mTLS"


def test_role_blocks_only_with_bullets():
    roles = _role_blocks(_content_regions(SAMPLE))
    # the education customcventry has no \item, so only 1 role block with bullets
    assert len(roles) == 1
