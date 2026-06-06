from __future__ import annotations

from resume_mcp.guidelines import (
    _content_regions,
    _bullets,
    _role_blocks,
    _experience_bullets,
    _plain,
    _check_weak_verbs,
    _check_quantification,
    _check_first_person,
    _check_ats_safe,
    _check_length,
    _check_buzzwords,
    _jd_coverage,
    _score,
    lint,
    RESUME_GUIDELINES,
)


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
def test_weak_verb_fires_on_responsible_for():
    findings = _check_weak_verbs([r"\item Responsible for managing servers."])
    assert findings and findings[0]["rule"] == "weak_verb"
    assert "Responsible for" in findings[0]["evidence"]


def test_weak_verb_passes_strong_opener():
    findings = _check_weak_verbs([r"\item \textbf{Architected} a PKI."])
    assert findings == []


# ---------- Task 3: quantification check ----------
def test_quantification_fails_role_without_numbers():
    role = r"\customcventry{}{}{Eng,}{X}{}{\item Built things. \item Did work.}"
    findings = _check_quantification([role])
    assert findings and findings[0]["rule"] == "quantification"


def test_quantification_passes_role_with_metric():
    role = r"\customcventry{}{}{Eng,}{X}{}{\item Cut latency 40\%. \item Shipped.}"
    findings = _check_quantification([role])
    assert findings == []


# ---------- Task 4: first-person check ----------
def test_first_person_fires():
    findings = _check_first_person("I built our platform for my team.")
    assert findings and findings[0]["rule"] == "first_person"


def test_first_person_ignores_us_market_acronyms():
    findings = _check_first_person("Delivered systems across US, EU, MENA markets.")
    assert findings == []


# ---------- Task 5: ATS-safety check ----------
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
def test_buzzword_fires():
    findings = _check_buzzwords("A rockstar ninja who loves synergy.")
    rules = {f["rule"] for f in findings}
    assert rules == {"buzzword"}
    assert len(findings) == 3


def test_buzzword_clean_passes():
    findings = _check_buzzwords("Architected a KMS-backed PKI.")
    assert findings == []


# ---------- Task 8: JD coverage ----------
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


# ---------- Task 10: lint() orchestrator + RESUME_GUIDELINES ----------
GOOD = r"""
\section{SUMMARY}
Security engineer with 7+ years.
\section{EXPERIENCE}
\customcventry{2024}{}{Senior Engineer,}{Remote}{}{
\begin{itemize}
\item \textbf{Architected} a KMS-backed PKI securing 20K+ devices.
\item Cut telemetry 99.6\% via custom compression.
\end{itemize}}
"""

BAD = r"""
\section{EXPERIENCE}
\customcventry{2024}{}{Engineer,}{Remote}{}{
\begin{itemize}
\item Responsible for various tasks; I am a rockstar.
\end{itemize}}
"""


def test_lint_good_resume_no_errors():
    result = lint(GOOD)
    assert result["errors"] == []
    assert result["score"] >= 90
    assert result["jd_coverage"] is None


def test_lint_bad_resume_collects_errors():
    result = lint(BAD)
    rules = {f["rule"] for f in result["errors"]}
    assert {"weak_verb", "first_person", "buzzword", "quantification"} <= rules
    assert result["score"] < 60


def test_lint_with_jd_populates_coverage():
    result = lint(GOOD, jd_text="Need Kubernetes and PKI experience.")
    assert result["jd_coverage"] is not None
    assert "kubernetes" in result["jd_coverage"]["missing"]


def test_lint_never_raises_on_garbage():
    result = lint("\\section{} not really latex {{{")
    assert "errors" in result and "score" in result


def test_guidelines_text_mentions_no_fabrication():
    assert "fabricat" in RESUME_GUIDELINES.lower()


# ---------- Fix 1: JD token normalization (trailing punctuation) ----------
def test_jd_coverage_trailing_punctuation_normalized():
    cov = _jd_coverage("Used Jenkins, Terraform.", "Need Jenkins. And Terraform.")
    assert "jenkins" in cov["matched"]
    assert "terraform" in cov["matched"]
    assert "jenkins" not in cov["missing"]
    assert "terraform" not in cov["missing"]


# ---------- Task 16: scope length+weak_verb to experience bullets only ----------

# A tex with only a SUMMARY itemize item and a SKILLS itemize item each > 240 chars,
# but no experience (customcventry) section at all.
_SUMMARY_SKILLS_ONLY = (
    r"\section{SUMMARY}"
    r"\begin{itemize}\item "
    + ("word " * 60)  # ~300 chars — exceeds _MAX_BULLET_CHARS
    + r"\end{itemize}"
    r"\section{CORE SKILLS}"
    r"\begin{itemize}\item Security Engineering: "
    + ("PKI mTLS TLS SIEM SOAR " * 15)  # another long item
    + r"\end{itemize}"
)


def test_summary_and_skills_long_item_not_flagged_as_length():
    result = lint(_SUMMARY_SKILLS_ONLY)
    length_errors = [e for e in result["errors"] if e["rule"] == "length"]
    assert length_errors == [], f"Unexpected length errors: {length_errors}"


def test_long_experience_bullet_still_flagged():
    long_bullet = "Architected and deployed " + ("a very important secure system " * 10)
    tex = (
        r"\section{EXPERIENCE}"
        r"\customcventry{}{}{Eng,}{R}{}{"
        r"\begin{itemize}\item "
        + long_bullet  # >240 chars, has a 40% metric embedded
        + r" achieving 40\% improvement\end{itemize}}"
    )
    result = lint(tex)
    length_errors = [e for e in result["errors"] if e["rule"] == "length"]
    assert length_errors, "Expected a length error for a long experience bullet"


def test_weak_verb_only_in_experience():
    # SUMMARY itemize with a weak opener — must NOT fire weak_verb
    summary_only = (
        r"\section{SUMMARY}"
        r"\begin{itemize}\item Responsible for overseeing security strategy.\end{itemize}"
    )
    result_summary = lint(summary_only)
    weak_errors_summary = [e for e in result_summary["errors"] if e["rule"] == "weak_verb"]
    assert weak_errors_summary == [], (
        f"weak_verb should not fire on summary itemize: {weak_errors_summary}"
    )

    # Same phrase inside an experience role — MUST fire weak_verb
    experience = (
        r"\section{EXPERIENCE}"
        r"\customcventry{2024}{}{Eng,}{Remote}{}{"
        r"\begin{itemize}\item Responsible for overseeing security strategy.\end{itemize}}"
    )
    result_exp = lint(experience)
    weak_errors_exp = [e for e in result_exp["errors"] if e["rule"] == "weak_verb"]
    assert weak_errors_exp, "weak_verb should fire when the phrase is inside an experience role"


# ---------- Fix: first_person ignores I/O, richer evidence ----------
def test_first_person_ignores_io():
    findings = _check_first_person("Reduced I/O latency 40%.")
    assert findings == [], f"Expected no findings for I/O, got: {findings}"


def test_first_person_fires_on_real_i():
    findings = _check_first_person("I built the platform.")
    assert findings and findings[0]["rule"] == "first_person"


def test_first_person_evidence_includes_context():
    findings = _check_first_person("Reduced latency. I led the team on migration.")
    assert findings
    evidence = findings[0]["evidence"]
    # Evidence should include surrounding context, not just the bare token
    assert "I" in evidence
    assert len(evidence) > 1  # more than just the bare pronoun


def test_experience_bullets_returns_only_role_block_bullets():
    tex = (
        r"\section{SUMMARY}"
        r"\begin{itemize}\item Summary bullet one.\end{itemize}"
        r"\section{EXPERIENCE}"
        r"\customcventry{2024}{}{Eng,}{Remote}{}{"
        r"\begin{itemize}"
        r"\item \textbf{Architected} a PKI securing 20K+ devices."
        r"\item Cut latency 40\%."
        r"\end{itemize}}"
    )
    content = _content_regions(tex)
    bullets = _experience_bullets(content)
    # Only the 2 experience bullets — the summary bullet is excluded
    assert len(bullets) == 2
    assert all("Architected" in b or "Cut latency" in b for b in bullets)
