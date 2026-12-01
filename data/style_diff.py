import docx
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'

def profile(path, label):
    d = docx.Document(path)
    print(f'=== {label} ===')
    n = 0
    for p in d.paragraphs:
        if not p.text.strip():
            continue
        runs = [(r.text[:40], r.font.bold, r.font.size.pt if r.font.size else None) for r in p.runs if r.text.strip()]
        ppr = p._element.find(W + 'pPr')
        tabs = []
        if ppr is not None:
            te = ppr.find(W + 'tabs')
            if te is not None:
                tabs = [t.get(W + 'val') + '@' + str(t.get(W + 'pos')) for t in te.findall(W + 'tab')]
        print(repr(p.text[:72]), '| tabs:', tabs or '-', '|', [(b, s) for _, b, s in runs][:3])
        n += 1
        if n >= 16:
            break
    sec = d.sections[0]
    print('margins L/R/T/B:', round(sec.left_margin.inches, 2), round(sec.right_margin.inches, 2), round(sec.top_margin.inches, 2), round(sec.bottom_margin.inches, 2))
    print()

profile(r'C:/Users/badug/Downloads/Manish_Badugu_Resume.docx', 'MASTER')
import glob
sp = glob.glob(r'C:/Users/badug/jobflow/data/exports/Manish_Badugu_SpaceX_8966452/*SpaceX*.docx')
sp = [x for x in sp if 'preview' not in x][0]
profile(sp, 'SPACEX (new)')
