"""Parse IVTFF (Intermediate Voynich Transliteration File Format) files into a
clean, machine-readable corpus.

Normalisation policy (documented, deterministic):
  * '.'  = certain word space, ',' = uncertain space -> both become word breaks
    (option: uncertain_space='join' keeps ',' as no-break).
  * [a:b:...] alternative readings -> first reading.
  * {xyz} ligature/clarification braces -> braces dropped, content kept.
  * @NNN; rare-glyph codes -> '*' (rare glyph placeholder).
  * '?' illegible glyph -> kept as '?'; words containing '?' or '*' are flagged
    'unclear' and excluded from statistics by default.
  * <...> inline comments / markers removed; '<->' (drawing interruption) -> space.
  * "'" (EVA apostrophe, used in {c'y}) dropped.
"""
import re, json, sys

HDR = re.compile(r'^<(f\w+)>\s+<!\s*(.*?)>')
LOC = re.compile(r'^<(f\w+)\.(\d+[a-z]?),([@+*=&~\-/!])?([A-Za-z])(\w*)>\s*(.*)$')

def clean_text(t, uncertain_space='break'):
    t = t.replace('<->', '.')
    t = re.sub(r'<![^>]*>', '', t)      # comments
    t = re.sub(r'<[^>]*>', '', t)       # markers <%> <$> etc
    t = re.sub(r'\[([^\]:]*)(:[^\]]*)?\]', r'\1', t)  # alternatives -> first
    t = t.replace('{', '').replace('}', '')
    t = re.sub(r'@\d+;', '*', t)
    t = t.replace("'", '')
    if uncertain_space == 'break':
        t = t.replace(',', '.')
    else:
        t = t.replace(',', '')
    t = re.sub(r'\s+', '', t)
    return [w for w in t.split('.') if w]

def parse(path, uncertain_space='break'):
    pages, lines = {}, []
    cur = None
    for raw in open(path, encoding='latin-1'):
        raw = raw.rstrip('\n')
        if not raw or raw.startswith('#'):
            continue
        m = HDR.match(raw)
        if m:
            cur = m.group(1)
            vars_ = dict(re.findall(r'\$(\w)=(\w+)', m.group(2)))
            pages[cur] = vars_
            continue
        m = LOC.match(raw)
        if not m:
            continue
        folio, lno, pos, ltype, lsub, text = m.groups()
        words = clean_text(text, uncertain_space)
        pv = pages.get(folio, {})
        lines.append(dict(
            folio=folio, line=lno, pos=pos or '', unit=ltype + lsub,
            unit_type=ltype,  # P=paragraph text, L=label, C=circular, R=radial
            quire=pv.get('Q'), illus=pv.get('I'), lang=pv.get('L'),
            hand=pv.get('H'), words=words,
            para_start=(pos in ('@', '*')), para_end=('<$>' in text),
        ))
    return pages, lines

def is_clean(w):
    return '?' not in w and '*' not in w

if __name__ == '__main__':
    src, out = sys.argv[1], sys.argv[2]
    pages, lines = parse(src)
    with open(out, 'w') as f:
        for l in lines:
            f.write(json.dumps(l) + '\n')
    nw = sum(len(l['words']) for l in lines)
    print(f'{len(pages)} pages, {len(lines)} lines, {nw} words -> {out}')
