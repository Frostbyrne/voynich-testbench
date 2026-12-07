"""Normalise eBible 'readaloud' plaintexts into lowercase letter-only word
streams, one file per language, plus abjad (vowel-stripped) variants.

Usage: python -I langcorpus.py <lang_raw_dir> <out_dir>
"""
import os, sys, re, glob, unicodedata, json

LANGS = {  # id -> (code, script)
    'latVUC': ('lat', 'latin'), 'ita1885': ('ita', 'latin'),
    'deu1912': ('deu', 'latin'), 'ces1613': ('ces', 'latin'),
    'hebwlc': ('heb', 'hebrew'), 'arb-vd': ('ara', 'arabic'),
    'grctr': ('grc', 'greek'), 'fraLSG': ('fra', 'latin'),
    'spav1602p': ('spa', 'latin'), 'polubg': ('pol', 'latin'),
    'enggnv': ('eng', 'latin'), 'turytc': ('tur', 'latin'),
    'nchBl': ('nah', 'latin'), 'hun': ('hun', 'latin'),
}
VOWELS = {'latin': set('aeiouy'), 'greek': set('αεηιουω')}
MAXCH = 1_500_000

def strip_marks(s):
    s = unicodedata.normalize('NFD', s)
    return ''.join(c for c in s if not unicodedata.combining(c))

def norm_word(w, script, code):
    w = w.lower()
    if script == 'latin':
        w = w.replace('æ', 'ae').replace('œ', 'oe').replace('ß', 'ss')
        w = strip_marks(w)
        w = re.sub(r'[^a-z]', '', w)
        if code == 'lat':
            w = w.replace('j', 'i').replace('v', 'u')
    elif script == 'greek':
        w = strip_marks(w).replace('ς', 'σ')
        w = re.sub(r'[^α-ω]', '', w)
    elif script == 'hebrew':
        w = strip_marks(w)
        w = ''.join(c for c in w if 'א' <= c <= 'ת')
        w = w.translate(str.maketrans('ךםןףץ', 'כמנפצ'))  # final forms
    elif script == 'arabic':
        w = strip_marks(w)
        w = ''.join(c for c in w if 'ء' <= c <= 'ي')
    return w

def main(src, out):
    os.makedirs(out, exist_ok=True)
    meta = {}
    for tid, (code, script) in LANGS.items():
        files = sorted(glob.glob(os.path.join(src, tid, f'{tid}_*_read.txt')))
        files = [f for f in files if '_000_000_000_' not in f]
        words = []
        n = 0
        for fn in files:
            for line in open(fn, encoding='utf-8-sig'):
                line = line.strip()
                if not line or re.fullmatch(r'[\d.]+', line):
                    continue
                for tok in re.split(r'[\s\-־]+', line):
                    w = norm_word(tok, script, code)
                    if w:
                        words.append(w); n += len(w) + 1
            if n > MAXCH:
                break
        txt = ' '.join(words)
        open(os.path.join(out, f'{code}.txt'), 'w').write(txt)
        meta[code] = dict(source=tid, script=script, chars=len(txt),
                          words=len(words), alphabet=''.join(sorted(set(txt) - {' '})))
        if script in VOWELS:
            V = VOWELS[script]
            ab = [''.join(c for c in w if c not in V) for w in words]
            ab = [w for w in ab if w]
            t2 = ' '.join(ab)
            open(os.path.join(out, f'{code}_abj.txt'), 'w').write(t2)
            meta[code + '_abj'] = dict(source=tid, script=script + '-abjad',
                                       chars=len(t2), words=len(ab),
                                       alphabet=''.join(sorted(set(t2) - {' '})))
        print(code, meta[code]['chars'], len(meta[code]['alphabet']), meta[code]['alphabet'])
    json.dump(meta, open(os.path.join(out, 'meta.json'), 'w'), indent=1, ensure_ascii=False)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
