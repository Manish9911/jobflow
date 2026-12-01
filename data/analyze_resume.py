import docx, re, zipfile
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
f = r'C:/Users/badug/jobflow/data/exports/Manish_Badugu_SpaceX_8966452/Manish Badugu SpaceX Software Engineer, Network Software & Services.docx'
d = docx.Document(f)

body = d.element.body
print('tables:', len(body.findall(W + 'tbl')))
z = zipfile.ZipFile(f)
names = z.namelist()
print('header/footer parts:', [n for n in names if 'header' in n or 'footer' in n] or 'none')
print('images:', [n for n in names if n.startswith('word/media')] or 'none')

fonts, sizes = {}, {}
for p in d.paragraphs:
    for r in p.runs:
        if not r.text.strip():
            continue
        fn = r.font.name
        sz = r.font.size.pt if r.font.size else None
        fonts[fn] = fonts.get(fn, 0) + len(r.text)
        sizes[sz] = sizes.get(sz, 0) + len(r.text)
print('fonts (chars):', fonts)
print('sizes (chars):', sizes)

numpr = len(body.findall(W + 'numPr'))
text = '\n'.join(p.text for p in d.paragraphs)
special = re.findall(r'[•●▪►→←✅■□◆\u2013\u2014]', text)
print('numPr bullets:', numpr)
print('special chars:', sorted(set(special)) if special else 'none', '| em/en dashes:', text.count('\u2014') + text.count('\u2013'))

sec = d.sections[0]
print('margins in (L R T B):', round(sec.left_margin.inches, 2), round(sec.right_margin.inches, 2), round(sec.top_margin.inches, 2), round(sec.bottom_margin.inches, 2))

pipe_lines = [p.text for p in d.paragraphs if '|' in p.text]
print('lines with pipes:', len(pipe_lines))
for l in pipe_lines:
    print('  |', l[:105])

for p in d.paragraphs:
    t = p.text.strip()
    if t in ('Education', 'Work & Leadership Experience', 'Technical Skills'):
        bolds = all(r.font.bold for r in p.runs if r.text.strip())
        print('heading:', repr(t), '| style:', p.style.name, '| bold:', bolds)

# tab usage
tabs = sum(len(re.findall(W + 'tab', p._element.xml)) for p in d.paragraphs)
print('tab stops:', tabs)
print('total paragraphs:', len(d.paragraphs))
