"""ATS-simulation: parse the resume the way an ATS text-layer parser would
(heading detection, contact regexes, tab-column splitting, date validation),
then print the outline the ATS would build + what it fails to recover."""
import docx, re, sys

f = sys.argv[1] if len(sys.argv) > 1 else r'C:/Users/badug/jobflow/data/exports/Manish_Badugu_SpaceX_8966452/Manish Badugu SpaceX Software Engineer, Network Software & Services.docx'
d = docx.Document(f)
lines = []
for p in d.paragraphs:
    t = p.text
    if t.strip():
        bold = all(r.font.bold for r in p.runs if r.text.strip()) if p.runs else False
        lines.append((t, bold))

MONTHS = r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*'
DATE_RE = re.compile(rf'{MONTHS}\s+\d{{4}}')
H1 = lines[0][0]

# ---- 1. contact extraction (typical ATS regexes) ----
contact_blob = ' | '.join(t for t, _ in lines[:4])
phone = re.search(r'\+?1?[\s\-.]?\(?\d{3}\)?[\s\-.]?\d{3}[\s\-.]?\d{4}', contact_blob)
email = re.search(r'[\w.+-]+@[\w-]+\.[\w.]+', contact_blob)
li = re.search(r'(?:https?://)?(?:www\.)?linkedin\.com/in/[\w\-]+', contact_blob)
gh = re.search(r'(?:https?://)?(?:www\.)?github\.com/[\w\-]+', contact_blob)
print('=== 1. CONTACT (what the ATS captures) ===')
print('name     :', H1)
print('phone    :', phone.group(0) if phone else 'MISSING')
print('email    :', email.group(0) if email else 'MISSING')
print('linkedin :', li.group(0) if li else 'MISSING')
print('github   :', gh.group(0) if gh else 'MISSING')
print('location :', lines[1][0] if len(lines) > 1 and not DATE_RE.search(lines[1][0]) else 'MISSING')

# ---- 2. section detection (ALL-CAPS lines) ----
sections = [(i, t) for i, (t, b) in enumerate(lines) if t.isupper() and len(t) > 4]
print('\n=== 2. SECTIONS (heading detection) ===')
for i, t in sections:
    print(f'  line {i+1:2d}: {t}')

def section_body(name):
    start = next(i for i, t in sections if t == name)
    end = next((i for i, t in sections if i > start), len(lines))
    return [t for t, _ in lines[start + 1:end]]

# ---- 3. experience extraction (tab-column split + date validation) ----
print('\n=== 3. EXPERIENCE (company / title / dates / location) ===')
jobs = []
body = section_body('WORK & LEADERSHIP EXPERIENCE')
i = 0
while i < len(body):
    t = body[i]
    left, _, right = t.partition('\t')
    if right and (DATE_RE.search(right) or re.search(r',\s*[A-Z][a-z]+\s*$', right) or re.search(r',\s*[A-Z]{2}$', right)):
        # company line: right tab column = location
        dates = ''
        if i + 1 < len(body):
            tl, _, tr = body[i + 1].partition('\t')
            if DATE_RE.search(tr):
                dates = tr
        jobs.append((left.strip(), right.strip(), tl if tl else '?', dates, bool(dates)))
        i += 2
        continue
    i += 1
for co, city, title, dates, ok in jobs:
    print(f'  {co:24s} | {city:16s} | {title[:52]:52s} | {dates:22s} | dates_valid={ok}')
print('  jobs found:', len(jobs), '(resume has 3)')

# ---- 4. education extraction ----
print('\n=== 4. EDUCATION (school / degree / dates) ===')
body = section_body('EDUCATION')
i = 0
while i < len(body):
    t = body[i]
    left, _, right = t.partition('\t')
    if right and not DATE_RE.search(right):
        if i + 1 < len(body):
            dl, _, dr = body[i + 1].partition('\t')
            print(f'  {left:38s} | {right:18s} | {dl[:52]:52s} | {dr}')
            i += 2
            continue
    i += 1

# ---- 5. skills extraction ----
print('\n=== 5. SKILLS (grouped keyword lines) ===')
skills = [t for t in section_body('TECHNICAL SKILLS')]
n_kw = 0
for s in skills:
    grp, _, items = s.partition(':')
    n_kw += len([x for x in items.split(',') if x.strip()])
    print(f'  {grp:28s} {len([x for x in items.split(",") if x.strip()])} items')
print('  total keyword tokens:', n_kw)

# ---- 6. parse-risk scan ----
print('\n=== 6. PARSE-RISK SCAN ===')
issues = 0
for i, (t, b) in enumerate(lines):
    if t.count('\t') > 1:
        print(f'  RISK line {i+1}: {t.count(chr(9))} tab columns: {t[:70]!r}')
        issues += 1
    if '|' in t and not (i < 4 or ' | ' in t and '\t' in t):
        print(f'  RISK line {i+1}: stray pipe outside contact/title-project: {t[:70]!r}')
        issues += 1
    for chunk in t.split('\t'):
        if re.search(r'\d{4}', chunk) and not DATE_RE.search(chunk) and 'Present' not in chunk:
            print(f'  RISK line {i+1}: year without month: {chunk[:60]!r}')
            issues += 1
            break
print('  issues:', issues)
print('\n=== ATS OUTLINE RECONSTRUCTION SCORE ===')
score = 10
score += (3 if len(jobs) == 3 else 0)
score += (3 if all(j[4] for j in jobs) else 0)
score += (4 if all([phone, email, li, gh]) else 0)
print(f'  contact complete (4/4): {bool(all([phone, email, li, gh]))}')
print(f'  experience rows recovered: {len(jobs)}/3, dates valid: {sum(j[4] for j in jobs)}/3')
print(f'  sections detected: {len(sections)}/3 in master order: {[t for _, t in sections] == ["EDUCATION","WORK & LEADERSHIP EXPERIENCE","TECHNICAL SKILLS"]}')
