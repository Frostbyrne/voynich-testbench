"""E3 generators of line-structured text.

Every generator has the signature

    gen(train, structure, seed, **params) -> list of {'words', 'para_start'}

where ``train`` is the list of TRAIN line dicts (from units.load_lines),
``structure`` is the target line structure, a list of
``(n_words, para_start)`` tuples (taken from the held-out TEST stratum), and
``seed`` an int.  Output has exactly the target's number of lines and line
lengths (except the TRAIN paragraph bootstrap, which keeps real train lines).
All randomness goes through a local ``random.Random(seed)``.
"""
import bisect
import collections
import os
import random

from units import naibbe_plant, tok_glyph

HERE = os.path.dirname(os.path.abspath(__file__))
LANG_DIR = os.path.join(HERE, '..', 'data', 'lang')


def _cut(words, structure):
    """Cut a flat word list into lines following ``structure``."""
    out, i = [], 0
    for n, ps in structure:
        out.append({'words': words[i:i + n], 'para_start': ps})
        i += n
    assert i <= len(words), 'not enough words'
    return out


def n_tokens(structure):
    return sum(n for n, _ in structure)


def _train_words(train):
    return [w for l in train for w in l['words']]


# ------------------------------------------------------------ reference: TRAIN
def gen_train_boot(train, structure, seed):
    """Paragraph block bootstrap of the real TRAIN text: whole paragraphs
    (runs of lines starting at para_start) are drawn with replacement until
    the target token count is reached.  Keeps real line structure, so line
    count / lengths only approximately match the target."""
    rng = random.Random(seed)
    paras = []
    for l in train:
        if l['para_start'] or not paras:
            paras.append([])
        paras[-1].append({'words': list(l['words']), 'para_start': l['para_start']})
    out, need = [], n_tokens(structure)
    while sum(len(l['words']) for l in out) < need:
        out.extend(rng.choice(paras))
    return out


# ------------------------------------------------------------ (a) Timm & Schinner
# Glyph substitution groups (on glyph tokens from units.tok_glyph).
SUB_GROUPS = [['o', 'a', 'y'], ['e', 'ee'], ['k', 't', 'p', 'f'],
              ['d', 's', 'l', 'r'], ['ch', 'sh'], ['ckh', 'cth', 'cph', 'cfh'],
              ['in', 'iin', 'iiin'], ['ir', 'iir']]
SUB_MAP = {g: grp for grp in SUB_GROUPS for g in grp}
PREFIXES = ['qo', 'q', 'o', 'y', 'ch', 'sh', 'd', 's']
SUFFIXES = ['eedy', 'edy', 'dy', 'ey', 'y', 'aiin', 'ain', 'iin', 'in',
            'ol', 'or', 'al', 'ar', 'am', 'an', 'l', 'r', 's', 'm']


def _affix_weights(words, affixes, at_start):
    """Token frequency with which each affix is the longest matching one."""
    c = collections.Counter({a: 1 for a in affixes})
    for w in words:
        for a in sorted(affixes, key=len, reverse=True):
            if len(w) > len(a) and (w.startswith(a) if at_start else w.endswith(a)):
                c[a] += 1
                break
    return list(c), [c[a] for a in c]


def _mutate(w, rng, pre_w, suf_w):
    """One random Timm-style modification of word w."""
    op = rng.random()
    if op < 0.5:                                  # glyph substitution in group
        gl = tok_glyph(w)
        idx = [i for i, g in enumerate(gl) if g in SUB_MAP]
        if idx:
            i = rng.choice(idx)
            gl[i] = rng.choice([g for g in SUB_MAP[gl[i]] if g != gl[i]])
            return ''.join(gl)
        return w
    if op < 0.75:                                 # prefix add / remove / swap
        for p in sorted(PREFIXES, key=len, reverse=True):
            if w.startswith(p) and len(w) > len(p):
                if rng.random() < 0.5:
                    return w[len(p):]
                return rng.choices(*pre_w)[0] + w[len(p):]
        return rng.choices(*pre_w)[0] + w if rng.random() < 0.5 else w
    for s in sorted(SUFFIXES, key=len, reverse=True):  # suffix swap
        if w.endswith(s) and len(w) > len(s):
            return w[:-len(s)] + rng.choices(*suf_w)[0]
    return w                                      # no known suffix: unchanged


def gen_selfcite(train, structure, seed, window=10, p_mod=0.8, p_reseed=0.03,
                 p_vert=0.3, p_extra=0.3):
    """Reimplementation of the Timm & Schinner (2020) self-citation method.

    First line: a contiguous run of TRAIN words.  Each later word is a copy
    of a source word -- with prob ``p_vert`` the word at about the same
    position on one of the previous 1-3 lines, otherwise a uniform pick from
    the last ``window`` generated words -- then modified with prob ``p_mod``
    (one modification, plus further ones each with prob ``p_extra``).  With
    prob ``p_reseed`` a fresh TRAIN token is drawn instead (re-seeding)."""
    rng = random.Random(seed)
    tw = _train_words(train)
    pre_w = _affix_weights(tw, PREFIXES, True)
    suf_w = _affix_weights(tw, SUFFIXES, False)
    lines, hist = [], []
    for li, (n, ps) in enumerate(structure):
        cur = []
        for j in range(n):
            if li == 0:
                if not cur:
                    start = rng.randrange(len(tw) - n)
                w = tw[start + j]
            elif rng.random() < p_reseed:
                w = rng.choice(tw)
            else:
                if rng.random() < p_vert:
                    k = min(li, 1 + int(rng.random() < 0.4) + int(rng.random() < 0.2))
                    src = lines[li - k]['words']
                    pos = max(0, min(len(src) - 1, j + rng.choice((-1, 0, 0, 1))))
                    w = src[pos]
                else:
                    w = rng.choice(hist[-window:])
                if rng.random() < p_mod:
                    w2 = _mutate(w, rng, pre_w, suf_w)
                    while rng.random() < p_extra:
                        w2 = _mutate(w2, rng, pre_w, suf_w)
                    w = w2 or w
            cur.append(w)
            hist.append(w)
        lines.append({'words': cur, 'para_start': ps})
    return lines


# ------------------------------------------------------------ (b) Rugg table & grille
def _learn_affixes(words, at_start, top=30, maxlen=4):
    """Affix inventory: substrings (len 1..maxlen) at word start/end ranked by
    (#types carrying it) * length; only affixes leaving a non-empty rest."""
    c = collections.Counter()
    for w in set(words):
        for k in range(1, min(maxlen, len(w) - 1) + 1):
            c[w[:k] if at_start else w[-k:]] += k
    return [a for a, _ in c.most_common(top)]


def rugg_decompose(words):
    """Split each word into (prefix, midfix, suffix): longest learned suffix,
    then longest learned prefix of the rest, midfix = remainder (may be '')."""
    pre = sorted(_learn_affixes(words, True), key=len, reverse=True)
    suf = sorted(_learn_affixes(words, False), key=len, reverse=True)
    parts = []
    for w in words:
        s = next((x for x in suf if len(w) > len(x) and w.endswith(x)), '')
        rest = w[:len(w) - len(s)]
        p = next((x for x in pre if len(rest) > len(x) and rest.startswith(x)), '')
        parts.append((p, rest[len(p):], s))
    return parts


def gen_rugg(train, structure, seed, rows=40, p_jump=0.3, n_grilles=3):
    """Rugg (2004) table-and-grille.  A 3-column table (prefix / midfix /
    suffix) of ``rows`` rows is filled by drawing each cell independently
    from the TRAIN marginal distribution of that word component.  A grille
    with 3 holes at row offsets (0, d1, d2) is slid down the table one row
    per word; at each line start it jumps to a random row with prob
    ``p_jump`` and a random one of ``n_grilles`` grilles is chosen."""
    rng = random.Random(seed)
    parts = rugg_decompose(_train_words(train))
    cols = [[p[k] for p in parts] for k in range(3)]
    table = [[rng.choice(cols[k]) for k in range(3)] for _ in range(rows)]
    grilles = [(0, rng.randrange(rows), rng.randrange(rows)) for _ in range(n_grilles)]
    pos, g = rng.randrange(rows), rng.choice(grilles)
    out = []
    for n, ps in structure:
        if rng.random() < p_jump:
            pos, g = rng.randrange(rows), rng.choice(grilles)
        cur = []
        while len(cur) < n:
            w = ''.join(table[(pos + g[k]) % rows][k] for k in range(3))
            pos = (pos + 1) % rows
            if w:
                cur.append(w)
        out.append({'words': cur, 'para_start': ps})
    return out


# ------------------------------------------------------------ (c) Naibbe-class cipher
_LANG_CACHE = {}


def lang_words(code):
    if code not in _LANG_CACHE:
        with open(os.path.join(LANG_DIR, code + '.txt'), encoding='utf-8') as f:
            _LANG_CACHE[code] = f.read().split()
    return _LANG_CACHE[code]


def _chunk(code, n, rng):
    ws = lang_words(code)
    start = rng.randrange(len(ws))
    return [ws[(start + i) % len(ws)] for i in range(n)]


def gen_naibbe(train, structure, seed, plain_lang='lat'):
    """Encrypt a random contiguous plaintext passage with units.naibbe_plant
    (synthetic Naibbe-class tables built from TRAIN affixes), then cut the
    ciphertext into the target lines."""
    rng = random.Random(seed)
    need = n_tokens(structure)
    plain = ' '.join(_chunk(plain_lang, need, rng))     # ~4-5x more letters than needed
    words, _ = naibbe_plant(plain, train, seed)
    assert len(words) >= need
    return _cut(words, structure)


# ------------------------------------------------------------ (d) char Markov
class CharMarkov:
    """Order-k character model over the TRAIN word stream with BOUND as word
    separator; backs off to shorter contexts when a context is unseen."""

    def __init__(self, train, k=3, bound='_'):
        self.k, self.b = k, bound
        s = bound + bound.join(_train_words(train)) + bound
        self.tab = []
        for order in range(k + 1):
            c = collections.defaultdict(collections.Counter)
            for i in range(order, len(s)):
                c[s[i - order:i]][s[i]] += 1
            tab = {}
            for ctx, cnt in c.items():
                chars = list(cnt)
                cum, t = [], 0
                for ch in chars:
                    t += cnt[ch]
                    cum.append(t)
                tab[ctx] = (chars, cum)
            self.tab.append(tab)

    def _next(self, hist, rng):
        for order in range(self.k, -1, -1):
            ctx = hist[len(hist) - order:] if order else ''
            if len(ctx) == order and ctx in self.tab[order]:
                chars, cum = self.tab[order][ctx]
                return chars[bisect.bisect_right(cum, rng.random() * cum[-1])]
        raise RuntimeError('empty model')

    def words(self, n, rng):
        out, hist, cur = [], self.b * self.k, []
        while len(out) < n:
            ch = self._next(hist, rng)
            hist = (hist + ch)[-self.k:]
            if ch == self.b:
                if cur:
                    out.append(''.join(cur))
                cur = []
            else:
                cur.append(ch)
        return out


_MARKOV_CACHE = {}


def gen_markov(train, structure, seed, k=3):
    key = (id(train), k)
    if key not in _MARKOV_CACHE:
        _MARKOV_CACHE[key] = CharMarkov(train, k)
    rng = random.Random(seed)
    return _cut(_MARKOV_CACHE[key].words(n_tokens(structure), rng), structure)


# ------------------------------------------------------------ (e) natural language
def gen_natlang(train, structure, seed, lang='lat', substitute=False):
    """A random contiguous passage of a plaintext corpus cut into the target
    lines.  ``substitute``: apply a random monoalphabetic substitution
    (per seed) -- a sanity check: only label-dependent signatures (here the
    p/f gallows rate) may change."""
    rng = random.Random(seed)
    ws = _chunk(lang, n_tokens(structure), rng)   # same passage as substitute=False
    if substitute:
        alpha = sorted(set(''.join(lang_words(lang))))
        perm = alpha[:]
        rng.shuffle(perm)
        tr = str.maketrans(''.join(alpha), ''.join(perm))
        ws = [w.translate(tr) for w in ws]
    return _cut(ws, structure)
