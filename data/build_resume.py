"""Canonical ATS resume builder — user template (2026-11-18).

Format spec (canonical for ALL tailored/master resumes):
  * single column, ATS-friendly: plain paragraphs + real bullets;
    NO tables, NO columns, NO icons, NO header/footer
  * Arial 10.5pt (name line 14pt bold), 2 pages max
  * Section order: Professional Summary, Technical Skills (~7 grouped lines),
    Professional Experience (Job Title / "Company, City | Mon YYYY - Mon YYYY" / bullets),
    Education
  * Truth contract: never change facts or invent metrics; bullets come from
    the master resume verbatim (keyword matching may REORDER bullets only).
    Missing numbers are never invented ("[add metric]" rule — this builder
    adds no numbers at all).

Deliverables per run: .docx + text-based PDF (Arial TTF embedded) +
automated extraction-order verification (docx readback + pdfplumber).

Usage (repo venv):
  .venv/Scripts/python.exe data/build_resume.py --company accesSOS --role "Full Stack Engineer"
  .venv/Scripts/python.exe data/build_resume.py --keywords "react,java,postgresql"
Outputs: data/exports/Manish Badugu <Company> <Role>.docx / .pdf
"""
import argparse
import json
import os
import re
import sys

from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

MASTER = r"C:\Users\badug\Downloads\Manish_Badugu_Resume.docx"
EXPORTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "exports")
FONT_DIR = r"C:\Windows\Fonts"
CANONICAL_LINKEDIN = "linkedin.com/in/mani-k-b-63b343350"
POLARIS_TITLE = "Software Developer"  # not on master; used on Duke application (flagged to user)

MONTHS = {
    "January": "Jan", "February": "Feb", "March": "Mar", "April": "Apr",
    "May": "May", "June": "Jun", "July": "Jul", "August": "Aug",
    "September": "Sep", "October": "Oct", "November": "Nov", "December": "Dec",
}
DATE_RE = re.compile(r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4}|Present|20\d\d", re.I)

# Master skill category -> output group (5 grouped lines, master 2026-11-23).
# Legacy (2026-11-08 master) category names map into the same groups.
SKILL_GROUPS = [
    ("Languages", ["Languages", "Programming Languages"]),
    ("Frameworks & Architecture", ["Frameworks & Architecture", "Backend Technologies",
                                   "Frontend Technologies", "Database Technologies"]),
    ("Cloud & Data", ["Cloud & Data", "Cloud Platforms"]),
    ("AI Integration", ["AI Integration", "AI Frameworks"]),
    ("Tools & Practices", ["Tools & Practices", "Testing Frameworks",
                           "Build and Dependency Management", "API Development and Testing",
                           "Version Control", "Development Practices", "Application Development"]),
]
# semantic de-dup (same thing, different wording) — dedupe key only, output keeps first spelling
DEDUPE_KEY = {"rest apis": "restful apis", "relational database management systems (rdbms)": "rdbms"}
TRASH_ITEMS = {"only where used"}


def norm_month(s):
    for full, short in MONTHS.items():
        s = re.sub(rf"\b{full}\b", short, s)
    return s


def norm_dates(s):
    s = norm_month(s)
    s = re.sub(r"\s*[-\u2013\u2014]\s*", " \u2013 ", s)
    s = re.sub(r"\s{2,}", " ", s).strip()
    return s


# USER RULE 2026-11-18: stack mismatch is no longer a gate — apply anyway and
# ADD the skills the JD asks for that the resume doesn't list. Group routing
# for injected skills (first keyword match wins); default: Tools & Practices.
_ADD_SKILL_GROUPS = [
    ("Languages", ("python", "golang", "go", "rust", "c++", "c#", "typescript", "scala",
                   "kotlin", "php", "ruby", "swift", "java", "javascript", "sql")),
    ("Frameworks & Architecture", ("django", "flask", "fastapi", "node", "express", "graphql",
                                   "kafka", "rabbitmq", "grpc", "celery", "microservice", "rest",
                                   "spring", "rails", "vue", "angular", "svelte", "tailwind",
                                   "bootstrap", "jquery", "webpack", "next.js", "nextjs", "react")),
    ("Cloud & Data", ("azure", "gcp", "google cloud", "terraform", "docker", "kubernetes",
                      "mongodb", "mysql", "oracle", "cassandra", "dynamodb", "elasticsearch",
                      "redis", "firebase", "snowflake", "sql server", "postgres", "rds",
                      " lambda", "s3", "ec2")),
    ("AI Integration", ("tensorflow", "pytorch", "machine learning", "llm", "nlp", "gpt",
                        "langchain", "spring ai", "openai", "bedrock", "prompt", " ai")),
    ("Tools & Practices", ("cypress", "selenium", "jest", "playwright", "jmeter", "junit",
                           "mockito", "git", "maven", "gradle", "postman", "swagger")),
]
_ADD_SKILL_DEFAULT = "Tools & Practices"


def inject_jd_skills(skills, add_list):
    """Append JD-asked skills to the best-fit group line (user rule 2026-11-18).

    `skills` is a list of "Group: item, item" strings, mutated in place.
    Returns the skills actually injected (ones already listed are skipped).
    """
    injected = []
    for sk in add_list:
        sk = sk.strip()
        if not sk:
            continue
        low = sk.lower()
        # word-boundary match: bare "go" must not match "Algorithms"
        if any(re.search(rf"\b{re.escape(low)}\b", l.lower()) for l in skills):
            continue  # already on the resume
        group = _ADD_SKILL_DEFAULT
        for gname, kws in _ADD_SKILL_GROUPS:
            if any(k in low for k in kws):
                group = gname
                break
        for i, line in enumerate(skills):
            if line.split(":", 1)[0].strip() == group:
                skills[i] = line.rstrip() + ", " + sk
                break
        else:
            skills.append(f"{group}: {sk}")
        injected.append(sk)
    return injected


def parse_master(path=MASTER):
    """Parse the master docx (layout-tolerant).

    Supports both master generations:
      * 2026-11-23 master: EDUCATION / WORK & LEADERSHIP EXPERIENCE / TECHNICAL
        SKILLS; job header = bold "Company <TAB> City" line followed by an
        UNBOLD "Title | Project <TAB> Dates" line; education = bold
        "School <TAB> City" + unbold "Degree <TAB> Dates"; header has a
        location line and the contact line carries LinkedIn/GitHub.
      * legacy master: bold "Company ... Dates" line + bold title line;
        single-line education entries.
    """
    doc = Document(path)
    paras = [p.text for p in doc.paragraphs]
    bolds = [all(r.bold for r in p.runs if r.text.strip()) if any(r.text.strip() for r in p.runs) else False
             for p in doc.paragraphs]
    data = {"name": None, "contact": None, "location": None, "title": None, "summary": [],
            "skills": [], "jobs": [], "education": [], "order_issues": []}
    section = None
    pending_edu = None
    for text, bold in zip(paras, bolds):
        t = text.strip()
        if not t:
            continue
        low = t.lower().rstrip(":").strip()
        if low in ("professional summary", "summary", "profile", "objective"):
            section = "professional summary"
            continue
        if low in ("technical skills", "core skills", "skills", "technologies", "tech stack"):
            section = "technical skills"
            continue
        if low in ("professional experience", "work experience", "experience",
                   "work & leadership experience", "work and leadership experience",
                   "work & leadership", "work experience & leadership"):
            section = "professional experience"
            continue
        if low in ("education", "education & qualifications", "academic qualifications"):
            section = "education"
            continue
        if data["name"] is None and bold:
            data["name"] = t
            continue
        if section is None:
            if "@" in t:
                data["contact"] = t
            elif data["location"] is None and not bold:
                data["location"] = t
            continue
        if section == "professional summary":
            data["summary"].append(t)
        elif section == "technical skills":
            data["skills"].append(t)
        elif section == "education":
            parts = [x.strip() for x in t.split("\t") if x.strip()]
            if bold and not DATE_RE.search(t):
                pending_edu = ", ".join(parts)  # new format: "School <TAB> City"
            elif DATE_RE.search(t) and pending_edu:
                degree, dates = parts[0], norm_dates(parts[-1])
                start, end = (dates.split(" - ", 1) + [""])[:2] if " - " in dates else ("", "")
                data["education"].append({"school": pending_edu, "degree": degree,
                                          "dates": dates, "start": start, "end": end})
                pending_edu = None
            elif DATE_RE.search(t):
                data["education"].append(t)  # legacy single-line entry
            elif pending_edu:
                data["education"].append({"school": pending_edu, "degree": t,
                                          "dates": "", "start": "", "end": ""})
                pending_edu = None
            else:
                data["education"].append(t)
        elif section == "professional experience":
            job = data["jobs"][-1] if data["jobs"] else None
            if bold:
                tabs = [x.strip() for x in t.split("\t") if x.strip()]
                if DATE_RE.search(t):
                    # legacy: "Company ... Dates" (4+ spaces) on one line
                    parts4 = [x.strip() for x in re.split(r"\s{4,}", t) if x.strip()]
                    data["jobs"].append({"company": parts4[0], "dates": norm_dates(parts4[-1]),
                                         "title": None, "project": None, "bullets": []})
                elif len(tabs) >= 2:
                    # new format: "Company <TAB> City"
                    data["jobs"].append({"company": f"{tabs[0]}, {tabs[-1]}", "dates": None,
                                         "title": None, "project": None, "bullets": []})
                elif job is not None and job["title"] is None:
                    job["title"] = t  # legacy bold title line
                else:
                    data["jobs"].append({"company": t, "dates": None,
                                         "title": None, "project": None, "bullets": []})
                continue
            if job is None:
                continue
            if job["title"] is None and job["dates"] is None and DATE_RE.search(t):
                # new format: unbold "Title | Project <TAB> Dates"
                tabs = [x.strip() for x in t.split("\t") if x.strip()]
                dates = norm_dates(tabs[-1]) if len(tabs) > 1 else None
                left = tabs[0] if len(tabs) > 1 else t
                if dates is None and " | " in t:
                    left, d = t.rsplit(" | ", 1)
                    dates = norm_dates(d)
                if " | " in left:
                    title, _, project = left.partition(" | ")
                    job["title"], job["project"] = title.strip(), project.strip()
                else:
                    job["title"] = left
                job["dates"] = dates or ""
                continue
            if t.lower().startswith("project name:"):
                job["project"] = t.split(":", 1)[1].strip()
                continue
            if t.lower() == "responsibilities:":
                continue
            job["bullets"].append(t)
    for job in data["jobs"]:
        if not job["title"]:
            job["title"] = POLARIS_TITLE
        if not job["dates"]:
            job["dates"] = ""
    return data


def _split_items(rest):
    """Comma-split that respects parentheses (keeps 'AWS (EC2, S3)' intact)."""
    items, depth, cur = [], 0, ""
    for ch in rest:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            items.append(cur)
            cur = ""
        else:
            cur += ch
    items.append(cur)
    return [i.strip() for i in items if i.strip()]


def group_skills(raw_lines):
    """Collapse the master's category lines into the 5 grouped output lines (facts preserved)."""
    items_by_cat = {}
    for line in raw_lines:
        cat, _, rest = line.partition(":")
        cat = cat.strip()
        items = _split_items(rest)
        cleaned = []
        for it in items:
            if it in TRASH_ITEMS:
                continue
            if it.lower().startswith("or "):
                it = it[3:].strip()
            cleaned.append(it)
        items_by_cat.setdefault(cat, []).extend(cleaned)
    out = []
    for group, cats in SKILL_GROUPS:
        seen, merged = set(), []
        for cat in cats:
            for it in items_by_cat.get(cat, []):
                key = DEDUPE_KEY.get(it.lower(), it.lower())
                if key in seen:
                    continue
                seen.add(key)
                merged.append(it)
        if merged:
            out.append(f"{group}: {', '.join(merged)}")
    return out


def reorder_by_keywords(jobs, keywords):
    """Deterministic JD match: move keyword-hitting bullets to the top (stable). Truth: reorder only."""
    kws = [k.strip().lower() for k in keywords if k.strip()]
    for job in jobs:
        def hits(b):
            bl = b.lower()
            return sum(1 for k in kws if k in bl)
        job["bullets"] = sorted(job["bullets"], key=lambda b: -hits(b))  # sorted() is stable
    return jobs


def build_docx(data, skills, path):
    from docx.shared import Inches
    from docx.enum.text import WD_TAB_ALIGNMENT
    from docx.oxml.ns import qn
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Arial"
    st.font.size = Pt(10.5)
    st.paragraph_format.space_after = Pt(0)
    st.paragraph_format.line_spacing = 1.0

    # master-file geometry (2026-12-01): 0.5in L/R, 0.45in T/B; right tab stop at the
    # right margin (7.5in text width) for company/city, title/date, school/city, degree/date
    for sec in doc.sections:
        sec.left_margin = Inches(0.5)
        sec.right_margin = Inches(0.5)
        sec.top_margin = Inches(0.45)
        sec.bottom_margin = Inches(0.45)
        if data.get("page_box"):
            # thin outline box hugging the text block (0.75pt, 4pt outside the margins)
            sectPr = sec._sectPr
            pgMar = sectPr.find(qn("w:pgMar"))
            pgb = sectPr.makeelement(qn("w:pgBorders"), {qn("w:offsetFrom"): "margin"})
            for side in ("w:top", "w:left", "w:bottom", "w:right"):
                el = sectPr.makeelement(qn(side), {
                    qn("w:val"): "single", qn("w:sz"): "6",
                    qn("w:space"): "4", qn("w:color"): "000000",
                })
                pgb.append(el)
            pgMar.addnext(pgb)

    def para(text, bold=False, size=10.5, bullet=False, before=0, after=0, tab=False, rule=False):
        p = doc.add_paragraph(style="List Bullet" if bullet else "Normal")
        if before:
            p.paragraph_format.space_before = Pt(before)
        p.paragraph_format.space_after = Pt(after)
        p.paragraph_format.line_spacing = 1.0
        if tab and "\t" in text:
            p.paragraph_format.tab_stops.add_tab_stop(Inches(7.5), WD_TAB_ALIGNMENT.RIGHT)
        if rule:
            _bottom_border(p)
        r = p.add_run(text)
        r.bold = bold
        r.font.name = "Arial"
        r.font.size = Pt(size)
        return p

    def _bottom_border(p, sz="6", space="2", color="000000"):
        # thin horizontal rule under section headings (0.75pt, 2pt gap)
        pPr = p._element.get_or_add_pPr()
        pBdr = pPr.find(qn("w:pBdr"))
        if pBdr is None:
            pBdr = pPr.makeelement(qn("w:pBdr"), {})
            pPr.append(pBdr)
        bottom = pPr.makeelement(qn("w:bottom"), {
            qn("w:val"): "single", qn("w:sz"): sz,
            qn("w:space"): space, qn("w:color"): color,
        })
        pBdr.append(bottom)

    # header block (name/location/contact/title) — no Word header/footer used
    para(data["name"], bold=True, size=18, after=2)
    if data.get("location"):
        para(data["location"], after=1)
    contact = re.sub(r"\s*\|\s*$", "", (data["contact"] or "").strip())
    if "linkedin" not in contact.lower():
        contact = f"{contact} | {CANONICAL_LINKEDIN}"
    para(contact, after=4)
    if data.get("title"):
        para(data["title"], bold=True, after=6)

    if data.get("summary"):
        para("PROFESSIONAL SUMMARY", bold=True, size=11, before=6, rule=True)
        for s in data["summary"]:
            para(s, after=2)

    para("EDUCATION", bold=True, size=11, before=6, rule=True)
    for e in data["education"]:
        if isinstance(e, dict):
            sch = "\t".join(x.strip() for x in (e.get("school") or "").split(",", 1) if x.strip())
            para(sch, bold=True, before=4, tab=True)
            line2 = e.get("degree", "")
            if e.get("dates"):
                line2 = f"{line2}\t{e['dates']}" if line2 else e["dates"]
            para(norm_dates(line2), after=1, tab="\t" in line2)
        else:
            para(norm_dates(e), after=1)

    para("WORK & LEADERSHIP EXPERIENCE", bold=True, size=11, before=6, rule=True)
    for job in data["jobs"]:
        comp = "\t".join(x.strip() for x in (job["company"] or "").split(",", 1) if x.strip())
        para(comp, bold=True, before=4, tab=True)
        tl = job["title"]
        if job.get("project"):
            tl = f"{tl} | {job['project']}"
        if job.get("dates"):
            tl = f"{tl}\t{norm_dates(job['dates'])}"
        para(tl, after=1, tab="\t" in tl)
        for b in job["bullets"]:
            para(b, bullet=True)

    para("TECHNICAL SKILLS", bold=True, size=11, before=6, rule=True)
    for s in skills:
        para(s, after=1)

    # guarantee empty header/footer (fresh template is already empty — assert just in case)
    for sec in doc.sections:
        assert not "".join(p.text for p in sec.header.paragraphs).strip()
        assert not "".join(p.text for p in sec.footer.paragraphs).strip()
    doc.save(path)


def _wrap(pdf, text, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if pdf.get_string_width(trial) <= width:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or [""]


def build_pdf(data, skills, path):
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos

    class _BoxedFPDF(FPDF):
        """Draws the thin outline box on every page (vector drawing — ATS text layer
        is untouched)."""
        _box = False

        def footer(self):
            if not self._box:
                return
            self.set_draw_color(0)
            self.set_line_width(0.75)
            self.rect(self.l_margin - 4, self.t_margin - 4,
                      self.epw + 8, self.h - self.t_margin - self.b_margin + 8)

    pdf = _BoxedFPDF(unit="pt", format="LETTER")
    pdf._box = bool(data.get("page_box"))
    pdf.add_font("Arial", "", os.path.join(FONT_DIR, "arial.ttf"))
    pdf.add_font("Arial", "B", os.path.join(FONT_DIR, "arialbd.ttf"))
    pdf.add_font("Arial", "I", os.path.join(FONT_DIR, "ariali.ttf"))
    pdf.add_font("Arial", "BI", os.path.join(FONT_DIR, "arialbi.ttf"))
    pdf.set_margins(36, 32, 36)
    pdf.set_auto_page_break(True, 32)
    pdf.add_page()
    LH = 11.6  # line height for 10.5pt Arial (~1.1)

    def line(text, style="", size=10.5, before=0, after=0, lh=LH):
        if before and pdf.get_y() + before + lh > pdf.h - pdf.b_margin:
            pdf.add_page()
        if before:
            pdf.ln(before)
        pdf.set_font("Arial", style, size)
        pdf.multi_cell(0, lh, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        if after:
            pdf.ln(after)

    def line_tab(left, right, style="", size=10.5, before=0, after=0, lh=LH):
        # master style: right part right-aligned at the right margin (Word does this via
        # a right tab stop; fpdf2 has no tab stops, so position with measured widths)
        if before and pdf.get_y() + before + lh > pdf.h - pdf.b_margin:
            pdf.add_page()
        if before:
            pdf.ln(before)
        pdf.set_font("Arial", style, size)
        wl = pdf.get_string_width(left)
        wr = pdf.get_string_width(right)
        if wl + wr + 10 <= pdf.epw:
            pdf.cell(wl, lh, left, new_x=XPos.RIGHT, new_y=YPos.TOP)
            pdf.set_x(pdf.l_margin + pdf.epw - wr)
            pdf.cell(wr, lh, right, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        else:
            pdf.multi_cell(0, lh, left, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.set_x(pdf.l_margin + pdf.epw - wr)
            pdf.cell(wr, lh, right, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        if after:
            pdf.ln(after)

    def bullet(text, lh=LH):
        pdf.set_font("Arial", "", 10.5)
        lines = _wrap(pdf, text, pdf.epw - 12)
        x0 = pdf.l_margin
        for i, cont in enumerate(lines):
            if pdf.get_y() + lh > pdf.h - pdf.b_margin:
                pdf.add_page()
            pdf.set_x(x0 + 12)
            if i == 0:
                pdf.cell(6, lh, "\u2022", new_x=XPos.RIGHT, new_y=YPos.NEXT)
                pdf.set_x(x0 + 12)
            pdf.cell(0, lh, cont, new_x=XPos.RIGHT, new_y=YPos.NEXT)

    def hrule(y_pad=1.5):
        # thin full-width rule under a section heading (with page-break guard)
        if pdf.get_y() + 6 > pdf.h - pdf.b_margin:
            pdf.add_page()
        y = pdf.get_y() + y_pad
        pdf.set_draw_color(0)
        pdf.set_line_width(0.5)
        pdf.line(pdf.l_margin, y, pdf.l_margin + pdf.epw, y)
        pdf.ln(y + 4 - pdf.get_y() + 2)

    line(data["name"], "B", 18, after=2, lh=21)
    if data.get("location"):
        line(data["location"], after=1)
    contact = re.sub(r"\s*\|\s*$", "", (data["contact"] or "").strip())
    if "linkedin" not in contact.lower():
        contact = f"{contact} | {CANONICAL_LINKEDIN}"
    line(contact, after=4)
    if data.get("title"):
        line(data["title"], "B", after=6)

    if data.get("summary"):
        line("PROFESSIONAL SUMMARY", "B", 11, before=6)
        hrule()
        for s in data["summary"]:
            line(s, after=2)
    line("EDUCATION", "B", 11, before=6)
    hrule()
    for e in data["education"]:
        if isinstance(e, dict):
            parts = [x.strip() for x in (e.get("school") or "").split(",", 1) if x.strip()]
            if len(parts) == 2:
                line_tab(parts[0], parts[1], "B", before=4)
            else:
                line(norm_dates(parts[0] if parts else ""), "B", before=4)
            line2 = e.get("degree", "")
            if e.get("dates") and line2:
                line_tab(norm_dates(line2), norm_dates(e["dates"]), after=1)
            elif e.get("dates"):
                line(norm_dates(e["dates"]), after=1)
            else:
                line(norm_dates(line2), after=1)
        else:
            line(norm_dates(e), after=1)
    line("WORK & LEADERSHIP EXPERIENCE", "B", 11, before=6)
    hrule()
    for job in data["jobs"]:
        parts = [x.strip() for x in (job["company"] or "").split(",", 1) if x.strip()]
        if len(parts) == 2:
            line_tab(parts[0], parts[1], "B", before=4)
        else:
            line(job["company"] or "", "B", before=4)
        tl = job["title"]
        if job.get("project"):
            tl = f"{tl} | {job['project']}"
        if job.get("dates"):
            line_tab(tl, norm_dates(job["dates"]), after=1)
        else:
            line(tl, after=1)
        for b in job["bullets"]:
            bullet(b)
    line("TECHNICAL SKILLS", "B", 11, before=6)
    hrule()
    for s in skills:
        line(s, after=1)

    pdf.output(path)
    return pdf.page_no()


def verify(docx_path, pdf_path, data, skills):
    import pdfplumber
    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("  PASS  " if cond else "  FAIL  ") + msg)
        if not cond:
            ok = False

    # docx readback
    ddoc = Document(docx_path)
    dlines = [p.text.strip() for p in ddoc.paragraphs if p.text.strip()]
    # pdf readback
    with pdfplumber.open(pdf_path) as pdf:
        pages = [p.extract_text() or "" for p in pdf.pages]
        fonts = set()
        for p in pdf.pages:
            fonts |= {c["fontname"].split("+")[-1].split("-")[0] for c in p.chars if c.get("fontname")}
    plines = [l.strip() for page in pages for l in page.splitlines() if l.strip()]
    dtext, ptext = "\n".join(dlines), "\n".join(plines)

    print(f"[verify] docx lines={len(dlines)}  pdf pages={len(pages)}  fonts={sorted(fonts)}")

    for label, lines, text in (("docx", dlines, dtext), ("pdf", plines, ptext)):
        print(f"[verify] --- {label} order ---")
        check(lines[0] == data["name"], f"{label}: first line is name")
        expected = ["EDUCATION", "WORK & LEADERSHIP EXPERIENCE", "TECHNICAL SKILLS"]
        if data.get("summary"):
            expected.insert(0, "PROFESSIONAL SUMMARY")
        present = [s for s in expected if s in text]
        order = [s for s, _ in sorted(((s, text.find(s)) for s in present), key=lambda kv: kv[1])]
        check(order == present, f"{label}: section order {order} == master order {present}")
        for company in (j["company"].split(",")[0].strip() for j in data["jobs"]):
            check(company in text, f"{label}: contains '{company}'")
        pos = [text.find(j["company"].split(",")[0].strip()) for j in data["jobs"]]
        check(pos == sorted(pos) and -1 not in pos, f"{label}: jobs in master order")
        check("[add metric]" not in text, f"{label}: no invented-metric placeholders")
        gset = {g for g, _ in SKILL_GROUPS}
        n_skills = sum(1 for l in lines if l.split(":")[0].strip() in gset)
        check(n_skills == len(skills) and len(skills) <= 8, f"{label}: technical skills = {n_skills} grouped lines")
    check(len(pages) <= 2, "pdf: 2 pages max")
    check(any(f == "Arial" for f in fonts), "pdf: Arial font embedded (text-based)")
    # every master bullet present verbatim (truth contract) — whitespace-normalized
    # (PDF extraction inserts line breaks where bullets wrap)
    ptext_norm = re.sub(r"\s+", " ", ptext)
    master_bullets = [b for j in data["jobs"] for b in j["bullets"]]
    missing = [b for b in master_bullets if re.sub(r"\s+", " ", b) not in ptext_norm]
    check(not missing, f"pdf: all {len(master_bullets)} master bullets present verbatim ({len(missing)} missing)")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--company", default=None)
    ap.add_argument("--role", default=None)
    ap.add_argument("--keywords", default=None, help="comma list or path to JD text")
    ap.add_argument("--add-skills", default=None,
                    help="comma list of JD-asked skills to add to the skill lines (user rule 2026-11-18)")
    ap.add_argument("--master", default=MASTER)
    ap.add_argument("--content", default=None,
                    help="path to a verified content JSON (LLM rewrite) — bypasses master parse")
    ap.add_argument("--out", default=EXPORTS)
    ap.add_argument("--no-page-box", action="store_true",
                    help="suppress the outline box (style default ON since 2026-12-01: "
                         "boxed + ruled + 18pt name)")
    args = ap.parse_args()

    if args.content:
        with open(args.content, encoding="utf-8") as f:
            data = json.load(f)
        skills = data["skills"]  # already grouped
        # summary may arrive as a single string — the renderers iterate over it
        if isinstance(data.get("summary"), str):
            data["summary"] = [data["summary"]]
        for j in data.get("jobs", []):
            j.setdefault("project", None)
    else:
        data = parse_master(args.master)
        skills = group_skills(data["skills"])
    data["page_box"] = not args.no_page_box  # boxed style is the default (user pick 2026-12-01)
    if args.add_skills:
        add_list = [s.strip() for s in args.add_skills.split(",") if s.strip()]
        injected = inject_jd_skills(skills, add_list)
        if injected:
            print(f"[add-skills] JD skills added to resume: {', '.join(injected)}")
    if args.keywords:
        kw = args.keywords
        if os.path.isfile(kw):
            kw = open(kw, encoding="utf-8").read()
        data["jobs"] = reorder_by_keywords(data["jobs"], kw.split(","))

    company = args.company or ""
    role = args.role or (data["title"] or "Software Developer")
    base = " ".join(p for p in [data["name"]] + ([company] if company else []) + [role] if p)
    base = base.replace("_", " ")
    os.makedirs(args.out, exist_ok=True)
    docx_path = os.path.join(args.out, base + ".docx")
    pdf_path = os.path.join(args.out, base + ".pdf")

    build_docx(data, skills, docx_path)
    pages = build_pdf(data, skills, pdf_path)
    print(f"built: {docx_path}")
    print(f"built: {pdf_path}  ({pages} page(s))")
    ok = verify(docx_path, pdf_path, data, skills)
    print("VERIFY:", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
