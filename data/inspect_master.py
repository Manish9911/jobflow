import docx, re
f = r'C:/Users/badug/Downloads/Manish_Badugu_Resume.docx'
d = docx.Document(f)
print('=== master file exact repr (first 22 non-empty lines) ===')
n = 0
for p in d.paragraphs:
    if not p.text.strip():
        continue
    print(repr(p.text))
    n += 1
    if n >= 22:
        break
print()
print('=== tab stops on key paragraphs ===')
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
for p in d.paragraphs:
    t = p.text
    if not t.strip():
        continue
    if any(k in t for k in ('Verizon', 'Equifax', 'Polaris', 'Christian', 'Anurag', 'Master of Science', 'Bachelor')):
        ppr = p._element.find(W + 'pPr')
        tabs = []
        if ppr is not None:
            tabs_el = ppr.find(W + 'tabs')
            if tabs_el is not None:
                for ts in tabs_el.findall(W + 'tab'):
                    tabs.append((ts.get(W + 'val'), ts.get(W + 'pos')))
        tabs_in_text = t.count('\t')
        has_pipe = '|' in t
        print(f'{t[:70]!r}: tabstops={tabs} tabs_in_text={tabs_in_text} pipe={has_pipe}')
print()
print('=== contact line + header ===')
for p in d.paragraphs[:5]:
    if p.text.strip():
        print(repr(p.text))
sec = d.sections[0]
print('page width (in):', round(sec.page_width.inches, 2), 'margins L/R:', round(sec.left_margin.inches, 2), round(sec.right_margin.inches, 2))
print('right margin pos (twips):', int((sec.page_width - sec.right_margin).twips / 635 * 10) / 10)
