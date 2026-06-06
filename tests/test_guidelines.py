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


# ---------- Task 2: weak-verb check ----------
from resume_mcp.guidelines import _check_weak_verbs


def test_weak_verb_fires_on_responsible_for():
    findings = _check_weak_verbs([r"\item Responsible for managing servers."])
    assert findings and findings[0]["rule"] == "weak_verb"
    assert "Responsible for" in findings[0]["evidence"]


def test_weak_verb_passes_strong_opener():
    findings = _check_weak_verbs([r"\item \textbf{Architected} a PKI."])
    assert findings == []


# ---------- Task 3: quantification check ----------
from resume_mcp.guidelines import _check_quantification


def test_quantification_fails_role_without_numbers():
    role = r"\customcventry{}{}{Eng,}{X}{}{\item Built things. \item Did work.}"
    findings = _check_quantification([role])
    assert findings and findings[0]["rule"] == "quantification"


def test_quantification_passes_role_with_metric():
    role = r"\customcventry{}{}{Eng,}{X}{}{\item Cut latency 40\%. \item Shipped.}"
    findings = _check_quantification([role])
    assert findings == []


# ---------- Task 4: first-person check ----------
from resume_mcp.guidelines import _check_first_person


def test_first_person_fires():
    findings = _check_first_person("I built our platform for my team.")
    assert findings and findings[0]["rule"] == "first_person"


def test_first_person_ignores_us_market_acronyms():
    findings = _check_first_person("Delivered systems across US, EU, MENA markets.")
    assert findings == []


# ---------- Task 5: ATS-safety check ----------
from resume_mcp.guidelines import _check_ats_safe


def test_ats_unsafe_non_ascii_in_content():
    findings = _check_ats_safe(r"\section{X} Built a piñata pipeline.")
    rules = {f["rule"] for f in findings}
    assert "ats_unsafe" in rules


def test_ats_unsafe_tabular_in_content():
    findings = _check_ats_safe(r"\section{X}\begin{tabular}{cc}a&b\end{tabular}")
    rules = {f["rule"] for f in findings}
    assert "ats_unsafe" in rules


def test_ats_safe_clean_content_passes():
    findings = _check_ats_safe(r"\section{X} Cut latency 40\% via mTLS.")
    assert findings == []


# ---------- Task 6: length checks ----------
from resume_mcp.guidelines import _check_length


def test_length_blocks_overlong_bullet():
    long_bullet = r"\item " + ("word " * 60)  # ~300 chars plain
    errors, warnings = _check_length([long_bullet], total_chars=500)
    assert any(f["rule"] == "length" for f in errors)


def test_length_warns_on_big_total_only():
    short = r"\item Cut latency 40\%."
    errors, warnings = _check_length([short], total_chars=9000)
    assert errors == []
    assert any(f["rule"] == "length_total" for f in warnings)


# ---------- Task 7: buzzword check ----------
from resume_mcp.guidelines import _check_buzzwords


def test_buzzword_fires():
    findings = _check_buzzwords("A rockstar ninja who loves synergy.")
    rules = {f["rule"] for f in findings}
    assert rules == {"buzzword"}
    assert len(findings) == 3


def test_buzzword_clean_passes():
    findings = _check_buzzwords("Architected a KMS-backed PKI.")
    assert findings == []


# ---------- Task 8: JD coverage ----------
from resume_mcp.guidelines import _jd_coverage


def test_jd_coverage_matched_and_missing():
    resume = "Built Kubernetes and Terraform pipelines on AWS."
    jd = "We need Kubernetes, Terraform, and Datadog experience on AWS."
    cov = _jd_coverage(resume, jd)
    assert "kubernetes" in cov["matched"]
    assert "terraform" in cov["matched"]
    assert "datadog" in cov["missing"]


def test_jd_coverage_none_without_jd():
    assert _jd_coverage("anything", None) is None


# ---------- Task 9: score ----------
from resume_mcp.guidelines import _score


def test_score_fewer_errors_scores_higher():
    one_err = _score([{"rule": "weak_verb"}], [], None)
    no_err = _score([], [], None)
    assert no_err > one_err


def test_score_higher_coverage_scores_higher():
    low = _score([], [], {"matched": ["a"], "missing": ["b", "c", "d"]})
    high = _score([], [], {"matched": ["a", "b", "c"], "missing": ["d"]})
    assert high > low


def test_score_clamped_0_100():
    assert _score([{"rule": "x"}] * 20, [], None) == 0
    assert _score([], [], None) == 100
