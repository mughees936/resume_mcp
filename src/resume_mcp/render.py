# src/resume_mcp/render.py
from __future__ import annotations

_NON_ASCII_MAP = {
    "—": "-", "–": "-",
    "‘": "'", "’": "'", "“": '"', "”": '"',
    "…": "...",
    "→": "->", "←": "<-", "↔": "<->", "⇒": "=>",
}
_ESC = {
    "\\": "\\textbackslash{}",
    "&": "\\&", "%": "\\%", "$": "\\$", "#": "\\#",
    "_": "\\_", "{": "\\{", "}": "\\}",
    "~": "\\textasciitilde{}", "^": "\\textasciicircum{}",
}


def _escape(text: str | None) -> str:
    """Make profile text safe + ATS-clean LaTeX. Char-by-char so introduced
    backslashes/braces are not re-processed."""
    if text is None:
        return ""
    for uni, rep in _NON_ASCII_MAP.items():
        text = text.replace(uni, rep)
    out = []
    for c in text:
        if c in _ESC:
            out.append(_ESC[c])
        elif ord(c) < 128:
            out.append(c)
        # other non-ASCII dropped
    return "".join(out)


_URL_ESC = {"\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "%": r"\%", "#": r"\#"}


def _escape_url(url: str) -> str:
    if not url:
        return ""
    return "".join(_URL_ESC.get(c, c) for c in url if ord(c) < 128)


def _link_cell(url: str, label: str) -> str:
    """label must already be escaped by the caller."""
    if not url:
        return f"{{{label}}}"
    return f"{{\\color{{blue}}\\href{{{_escape_url(url)}}}{{{label}}}}}"


_MONTHS = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
           "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _fmt_month(ym: str) -> str:
    parts = (ym or "").split("-")
    if len(parts) == 2 and parts[1].isdigit() and 1 <= int(parts[1]) <= 12:
        return f"{_MONTHS[int(parts[1])]} {parts[0]}"
    return ym or ""


def _fmt_date_range(start: str | None, end: str | None, current: bool | None) -> str:
    s = _fmt_month(start) if start else ""
    if current or not end:
        return f"{s} - Present" if s else "Present"
    return f"{s} - {_fmt_month(end)}"


_SKILL_LABELS = {
    "security": "Security Engineering",
    "distributed_systems": "Distributed Systems \\& Architecture",
    "cloud_devops": "Cloud \\& DevOps",
    "observability": "Observability",
    "databases": "Databases",
    "ai_ml": "AI / ML Integration",
    "languages": "Languages",
    "frameworks": "Frameworks",
    "payments_integrations": "Payments \\& Integrations",
    "leadership": "Leadership",
}
def _humanize(key: str) -> str:
    return key.replace("_", " ").title()


def _skill_label(profile: dict, key: str) -> str:
    custom = profile.get("skill_labels", {}).get(key)
    if custom:
        return _escape(custom)
    if key in _SKILL_LABELS:
        return _SKILL_LABELS[key]
    return _escape(_humanize(key))


def _render_skills(profile: dict, spec: dict | None) -> str:
    spec = spec or {}
    skills = profile.get("skills", {})
    order = spec.get("skills_order") or list(skills.keys())
    lines = []
    for key in order:
        vals = skills.get(key)
        if not vals:
            continue
        label = _skill_label(profile, key)
        joined = _escape(", ".join(vals))
        lines.append(
            f"\\textbf{{\\normalsize{{{label}:}}}}{{\\normalsize{{ {joined}}}}}"
        )
    if not lines:
        return ""
    body = "\n\n".join(lines)
    return (
        "\\section{CORE SKILLS}\n"
        "\\begin{itemize}[leftmargin=0in, label={}]\n"
        "\\small{\\item{\n" + body + "\n}}\n\\end{itemize}\n"
    )


def _display_url(url: str) -> str:
    return url.split("://", 1)[-1].rstrip("/") if url else ""


def _render_header(profile: dict, headline: str | None) -> str:
    ident = profile.get("identity", {})
    c = profile.get("contact", {})
    first = _escape(ident.get("first_name", ""))
    last = _escape(ident.get("last_name", ""))
    hl = _escape(headline or ident.get("headline", ""))
    phone = _escape(c.get("phone_display") or c.get("phone", ""))
    email = _escape(c.get("email", ""))
    city = _escape(c.get("city", ""))
    li, gh, web = c.get("linkedin", ""), c.get("github", ""), c.get("website", "")
    li_d, gh_d, web_d = _escape(_display_url(li)), _escape(_display_url(gh)), _escape(_display_url(web))
    return (
        f"\\name{{{first}}}{{{last}}}\n"
        "\\begin{document}\n"
        "\\makecvtitle\n"
        "\\vspace*{-8mm}\n"
        f"\\begin{{center}}\\textbf{{ {hl} }}\\end{{center}}\n"
        "\\begin{center}\n\\begin{tabular}{ c c c }\n"
        f"\\faMobile\\enspace {phone} & \\enspace {email} & \\faHome\\enspace {city} \\\\\n"
        f"\\faLinkedin\\enspace \\color{{blue}} \\href{{{_escape_url(li)}}}{{{li_d}}} &\n"
        f"\\faGithub\\enspace \\color{{blue}} \\href{{{_escape_url(gh)}}}{{{gh_d}}}\n"
        f"& \\faLink\\enspace \\color{{blue}} \\href{{{_escape_url(web)}}}{{{web_d}}}\n"
        "\\end{tabular}\n\\end{center}\n"
    )


def _render_summary(profile: dict, spec: dict | None) -> str:
    spec = spec or {}
    text = _escape(spec.get("summary") or profile.get("identity", {}).get("summary", ""))
    if not text:
        return ""
    return (
        "\\section{SUMMARY}\n"
        "\\begin{itemize}[leftmargin=0in, label={}]\n"
        "\\small{\\item{\n"
        f"{{\\normalsize{{{text}}}}}\n"
        "}}\n\\end{itemize}\n"
    )


def _experience_selected(profile: dict, spec: dict) -> list[dict]:
    exps = profile.get("experiences", [])
    by_name = {e.get("company"): e for e in exps}
    order = spec.get("order")
    include = spec.get("include")
    if order:
        return [by_name[n] for n in order if n in by_name]
    if include:
        return [e for e in exps if e.get("company") in include]
    return list(exps)


def _render_one_experience(exp: dict, spec: dict) -> str:
    company = exp.get("company", "")
    dates = _escape(_fmt_date_range(exp.get("start"), exp.get("end"), exp.get("current")))
    role = _escape(exp.get("role", ""))
    loc = _escape(exp.get("location", ""))
    url = exp.get("company_url")
    company_cell = (
        _link_cell(url, f"({_escape(company)})") if url
        else f"({_escape(company)})"
    )
    all_b = exp.get("bullets", [])
    idxs = spec.get("bullets", {}).get(company)
    if idxs is None:
        idxs = list(range(len(all_b)))
    raw_over = spec.get("bullet_overrides", {}).get(company, {})
    overrides = {int(k): v for k, v in raw_over.items()}
    items = []
    for i in idxs:
        text = overrides.get(i)
        if text is None and 0 <= i < len(all_b):
            text = all_b[i]
        if text is None:
            continue
        items.append(f"\\item {_escape(text)}")
    bullets_tex = "\n".join(items)
    return (
        f"\\customcventry{{{dates}}}{{{company_cell}}}{{{role},}}{{{loc}}}{{}}{{\n"
        "{\\begin{itemize}[leftmargin=0.6cm, label={\\textbullet}]\n"
        f"{bullets_tex}\n\\end{{itemize}}}}}}"
    )


def _render_experience(profile: dict, spec: dict | None) -> str:
    spec = spec or {}
    blocks = [_render_one_experience(e, spec) for e in _experience_selected(profile, spec)]
    if not blocks:
        return ""
    sep = "\n\\vspace{\\rolesep}\n\n"
    return "\\section{PROFESSIONAL EXPERIENCE}\n\n" + sep.join(blocks) + "\n"


def _render_projects(profile: dict, spec: dict | None = None) -> str:
    projs = profile.get("projects", [])
    if not projs:
        return ""
    rows = []
    for p in projs:
        url = p.get("url", "")
        name = _escape(p.get("name", ""))
        stack = _escape(", ".join(p.get("stack", [])))
        summ = _escape(p.get("summary", ""))
        cell = _link_cell(url, _escape(_display_url(url))) if url else "{}"
        rows.append(f"\\customcventry{{}}{{{cell}}}{{{name}}}{{{stack}}}{{}}{{{summ}}}")
    return "\\section{SELECTED PROJECTS}\n" + "\n".join(rows) + "\n"


def _render_education(profile: dict, spec: dict | None = None) -> str:
    eds = profile.get("education", [])
    if not eds:
        return ""
    rows = []
    for e in eds:
        inst = _escape(e.get("institution", ""))
        url = e.get("institution_url", "")
        deg = _escape(" in ".join(p for p in (e.get("degree"), e.get("field")) if p))
        loc = _escape(e.get("location", ""))
        s, en = e.get("start"), e.get("end")
        yrs = _escape(f"{s}-{en}" if s and en else (s or en or ""))
        cell = _link_cell(url, inst)
        rows.append(f"\\customcventry{{{yrs}}}{{{cell}}}{{{deg}}}{{{loc}}}{{}}{{}}")
    return "\\section{EDUCATION}\n" + "\n".join(rows) + "\n"


def _render_certifications(profile: dict, spec: dict | None = None) -> str:
    certs = profile.get("certifications", [])
    if not certs:
        return ""
    rows = []
    for c in certs:
        name = _escape(c.get("name", ""))
        issuer = _escape(c.get("issuer", ""))
        year = _escape(str(c.get("year") or ""))
        url = c.get("url", "")
        cell = _link_cell(url, issuer)
        rows.append(f"\\customcventry{{{year}}}{{{cell}}}{{{name}}}{{}}{{}}{{}}")
    return "\\section{CERTIFICATIONS}\n" + "\n".join(rows) + "\n"


PREAMBLE = r"""\documentclass[11pt,a4paper,sans]{moderncv}
\moderncvstyle{banking}
\moderncvcolor{black}
\nopagenumbers{}
\usepackage[utf8]{inputenc}
\usepackage{ragged2e}
\usepackage[a4paper,top=1.2cm,bottom=1.2cm,left=1.4cm,right=1.4cm]{geometry}
\usepackage{import}
\usepackage{multicol}
\usepackage{enumitem}
\usepackage{amssymb}
\let\fax\relax
\usepackage{marvosym}
\newlength{\rolesep}
\setlength{\rolesep}{8pt}
\setlength{\parskip}{0pt}

\newcommand*{\customcventry}[7][.13em]{%
\begin{tabular}{@{}l}
{\bfseries #4} \\
{\itshape #3}
\end{tabular}
\hfill
\begin{tabular}{l@{}}
{\bfseries #5} \\
{\itshape #2}
\end{tabular}%
\ifx&#7&%
\else{\par\nopagebreak%
{\small #7}%
}\fi%
\par\addvspace{#1}}
"""

DOC_END = "\n\\end{document}\n"

_RENDERERS = {
    "summary": _render_summary,
    "skills": _render_skills,
    "experience": _render_experience,
    "projects": _render_projects,
    "education": _render_education,
    "certifications": _render_certifications,
}
_DEFAULT_SECTIONS = ["summary", "skills", "experience",
                     "projects", "education", "certifications"]


def render(profile: dict, spec: dict | None = None) -> str:
    spec = spec or {}
    sections = spec.get("sections") or _DEFAULT_SECTIONS
    parts = [PREAMBLE, _render_header(profile, spec.get("headline"))]
    for s in sections:
        fn = _RENDERERS.get(s)
        if fn:
            parts.append(fn(profile, spec))
    parts.append(DOC_END)
    return "\n".join(p for p in parts if p)
