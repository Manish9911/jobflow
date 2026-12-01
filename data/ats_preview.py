import docx, copy, re
import docx.shared
src = r'C:/Users/badug/jobflow/data/exports/Manish_Badugu_SpaceX_8966452/Manish Badugu SpaceX Software Engineer, Network Software & Services.docx'
out = r'C:/Users/badug/jobflow/data/exports/Manish_Badugu_SpaceX_8966452/Manish Badugu SpaceX ATS preview.docx'
d = docx.Document(src)

def replace_text(p, new):
    """Keep first run's formatting, put all text there, clear the rest."""
    if not p.runs:
        return
    p.runs[0].text = new
    for r in p.runs[1:]:
        r.text = ''

def split_replace(p, bold_prefix, rest):
    """Bold prefix in run 0 (bold kept), rest in run 1 (non-bold kept) or appended."""
    runs = p.runs
    if not runs:
        return
    runs[0].text = bold_prefix
    runs[0].font.bold = True
    if len(runs) > 1:
        runs[1].text = rest
        runs[1].font.bold = False
        for r in runs[2:]:
            r.text = ''
    else:
        nr = p.add_run(rest)
        nr.font.bold = False
        nr.font.name = 'Arial'
        nr.font.size = docx.shared.Pt(10.5)

date_re = re.compile(r'\|\s*([A-Z][a-z]{2} \d{4} - (?:Present|[A-Z][a-z]{2} \d{4}))\s*$')
changed = []
for i, p in enumerate(d.paragraphs):
    t = p.text
    if not t.strip():
        continue
    # 1) company line: "Co  |  City, ST"  (next non-empty para is the title line carrying the date)
    m = re.fullmatch(r'(.+?)\s*\|\s*([A-Z][A-Za-z .]+,\s*[A-Z][A-Za-z]{1,9})', t)
    if m and i + 1 < len(d.paragraphs):
        nxt = d.paragraphs[i + 1].text
        tm = re.fullmatch(r'.+?\s*\|\s*.+?\s*\|\s*[A-Z][a-z]{2} \d{4} - (?:Present|[A-Z][a-z]{2} \d{4})', nxt)
        dm = date_re.search(nxt)
        if tm and dm:
            co, city = m.group(1), m.group(2)
            date = dm.group(1)
            split_replace(p, co, f', {city}        {date}')
            changed.append(('company', t, p.text))
            continue
    # 2) title line: "Title | Project  |  Date" -> "Title, Project"
    m2 = re.fullmatch(r'(.+?)\s*\|\s*(.+?)\s*\|\s*[A-Z][a-z]{2} \d{4} - (?:Present|[A-Z][a-z]{2} \d{4})', t)
    if m2:
        replace_text(p, f'{m2.group(1)}, {m2.group(2)}')
        changed.append(('title', t, p.text))
        continue
    # 3) school line: "School  |  City, ST"
    m3 = re.fullmatch(r'(.+?)\s*\|\s*([A-Z][A-Za-z .]+,\s*[A-Z][A-Za-z]{1,9})', t)
    if m3 and 'University' in t or (m3 and 'Institutions' in t):
        split_replace(p, m3.group(1), f', {m3.group(2)}')
        changed.append(('school', t, p.text))
        continue
    # 4) degree line: "Degree | Dates" -> "Degree (Dates)"
    m4 = re.fullmatch(r'(.+?)\s*\|\s*([A-Z][a-z]{2} \d{4} - [A-Z][a-z]{2} \d{4})', t)
    if m4:
        replace_text(p, f'{m4.group(1)} ({m4.group(2)})')
        changed.append(('degree', t, p.text))
        continue

d.save(out)
print('CHANGED LINES (old -> new):')
for kind, old, new in changed:
    print(f'[{kind}]')
    print('  -', old)
    print('  +', new)
print('saved:', out)
