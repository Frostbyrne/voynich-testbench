"""Tokenisations of Voynich text into cipher units, surrogate generators and
planted-cipher generators.  All randomness is seeded for reproducibility."""
import json, random, re, collections, os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, '..', 'data')

# ---------------------------------------------------------------- corpus
def load_lines(path=None, unit_types=('P',), lang=None, hand=None, illus=None, clean=True):
    path = path or os.path.join(DATA, 'zl_lines.jsonl')
    out = []
    for l in map(json.loads, open(path)):
        if unit_types and l['unit_type'] not in unit_types: continue
        if lang and l['lang'] != lang: continue
        if hand and l['hand'] != hand: continue
        if illus and l['illus'] not in illus: continue
        ws = l['words']
        if clean: ws = [w for w in ws if '?' not in w and '*' not in w]
        if ws: out.append(dict(l, words=ws))
    return out

# ---------------------------------------------------------------- tokenisers
GLYPHS = ['cth', 'ckh', 'cph', 'cfh', 'iiin', 'iin', 'in', 'iir', 'ir', 'ch', 'sh', 'ee']
_glyph_re = re.compile('|'.join(GLYPHS) + '|.')

def tok_eva(w):   return list(w)
def tok_glyph(w): return _glyph_re.findall(w)

def learn_bpe(words, merges):
    """BPE over glyph tokens (word-internal) -> list of merges."""
    seqs = collections.Counter(tuple(tok_glyph(w)) for w in words)
    rules = []
    for _ in range(merges):
        pc = collections.Counter()
        for s, c in seqs.items():
            for a, b in zip(s, s[1:]): pc[(a, b)] += c
        if not pc: break
        (a, b), _ = pc.most_common(1)[0]
        rules.append((a, b))
        new = collections.Counter()
        for s, c in seqs.items():
            o, i = [], 0
            while i < len(s):
                if i + 1 < len(s) and s[i] == a and s[i + 1] == b: o.append(a + b); i += 2
                else: o.append(s[i]); i += 1
            new[tuple(o)] += c
        seqs = new
    return rules

def apply_bpe(w, rules):
    s = tok_glyph(w)
    for a, b in rules:
        o, i = [], 0
        while i < len(s):
            if i + 1 < len(s) and s[i] == a and s[i + 1] == b: o.append(a + b); i += 2
            else: o.append(s[i]); i += 1
        s = o
    return s

def halves(w, prefixes):
    """Split a word into (prefix, suffix) at the longest known prefix that
    leaves a non-empty remainder; prefix inventory learned from data."""
    for k in range(min(len(w) - 1, 6), 0, -1):
        if w[:k] in prefixes: return [w[:k] + '-', '-' + w[k:]]
    return [w]

def learn_prefixes(words, top=40):
    """Prefix inventory: word-initial glyph strings maximising branching."""
    c = collections.Counter()
    for w in words:
        for k in range(1, min(len(w), 6)): c[w[:k]] += 1
    return set(p for p, _ in c.most_common(top))

def tokenise_lines(lines, scheme, model=None):
    """Return list of words, each word = list of unit strings."""
    words = [w for l in lines for w in l['words']]
    if scheme == 'eva': return [tok_eva(w) for w in words]
    if scheme == 'glyph': return [tok_glyph(w) for w in words]
    if scheme.startswith('bpe'):
        return [apply_bpe(w, model) for w in words]
    if scheme == 'half': return [halves(w, model) for w in words]
    if scheme.startswith('seg2'):  # blind MDL two-morph segmentation (src/seg2.py)
        return [model[w] for w in words]
    if scheme.startswith('wh'):   # top-K word types whole, the rest split ('whKpM': M prefixes)
        keep, pre = model
        return [[w] if w in keep else halves(w, pre) for w in words]
    if scheme == 'word': return [[w] for w in words]
    raise ValueError(scheme)

def fit_model(lines, scheme):
    words = [w for l in lines for w in l['words']]
    if scheme.startswith('bpe'): return learn_bpe(words, int(scheme[3:]))
    if scheme == 'half': return learn_prefixes(words)
    if scheme.startswith('seg2'):
        import seg2
        lam = float(scheme[5:] or 50)
        return seg2.segment(words, lam=lam)
    if scheme.startswith('wh'):
        K, _, M = scheme[2:].partition('p')
        return (set(w for w, _ in collections.Counter(words).most_common(int(K))),
                learn_prefixes(words, int(M) if M else 40))
    return None

# ---------------------------------------------------------------- surrogates
def markov_surrogate(wordseq, k, n_units, seed):
    """Order-k Markov chain over the unit stream INCLUDING a word-boundary
    symbol '#', so word-length and within-word statistics up to order k are
    preserved.  Returns list of words (lists of units)."""
    rng = random.Random(seed)
    stream = ['#']
    for w in wordseq: stream += w + ['#']
    trans = collections.defaultdict(list)
    for i in range(k, len(stream)):
        trans[tuple(stream[i - k:i])].append(stream[i])
    out, cur, ctx = [], [], tuple(stream[:k])
    n = 0
    while n < n_units:
        nxt = trans.get(ctx)
        if not nxt:
            ctx = tuple(stream[:k]); continue
        s = rng.choice(nxt)
        if s == '#':
            if cur: out.append(cur); cur = []
        else:
            cur.append(s); n += 1
        ctx = (ctx + (s,))[1:] if k else ()
    if cur: out.append(cur)
    return out

def shuffle_surrogate(wordseq, seed):
    """Unit-level shuffle within the whole stream (destroys all order)."""
    rng = random.Random(seed)
    units = [u for w in wordseq for u in w]
    rng.shuffle(units)
    out, i = [], 0
    for w in wordseq:
        out.append(units[i:i + len(w)]); i += len(w)
    return out

# ---------------------------------------------------------------- planted ciphers
def homophonic_plant(plain, n_units, seed, alloc='freq'):
    """Encrypt plaintext letters (spaces dropped) with a random homophonic key
    of n_units symbols; homophones allocated ~ proportional to letter freq
    (min 1).  Returns unit stream as one 'word' per 1..9 units (random spacing)."""
    rng = random.Random(seed)
    letters = [c for c in plain if c != ' ']
    f = collections.Counter(letters)
    alpha = sorted(f)
    if n_units < len(alpha): raise ValueError('n_units < alphabet')
    hom = {a: 1 for a in alpha}
    extra = n_units - len(alpha)
    tot = sum(f.values())
    for _ in range(extra):  # D'Hondt allocation
        a = max(alpha, key=lambda a: f[a] / tot / (hom[a] + 1) if alloc == 'freq' else rng.random())
        hom[a] += 1
    ids = list(range(n_units)); rng.shuffle(ids)
    table, j = {}, 0
    for a in alpha:
        table[a] = ids[j:j + hom[a]]; j += hom[a]
    units = [str(rng.choice(table[c])) for c in letters]
    out, i = [], 0
    for w in plain.split():
        out.append(units[i:i + len(w)]); i += len(w)
    return out, {a: table[a] for a in alpha}

# ---------------------------------------------------------------- Naibbe-class verbose cipher
def vms_affix_inventory(lines):
    """Distinct VMS-derived material for Naibbe-class tables (after Greshko
    2025): frequent whole word types, frequent word-initial strings (len 1-3)
    as bigram prefixes, frequent word-final strings (len 1-4) as suffixes.
    Ordered by frequency."""
    words = [w for l in lines for w in l['words']]
    wc = collections.Counter(words)
    pc, sc = collections.Counter(), collections.Counter()
    for w, c in wc.items():
        for k in range(1, min(3, len(w) - 1) + 1): pc[w[:k]] += c
        for k in range(1, min(4, len(w) - 1) + 1): sc[w[-k:]] += c
    return [w for w, _ in wc.most_common()], [p for p, _ in pc.most_common()], [x for x, _ in sc.most_common()]

def naibbe_plant(plain, lines, seed, n_tables=6, ratios=(5, 2, 2, 2, 1, 1), p_uni=0.47, oracle=False):
    """Naibbe-class verbose homophonic cipher (after Greshko 2025).
    Plaintext (spaces removed) is re-chunked into unigrams (prob p_uni) and
    bigrams; each chunk is enciphered with one of n_tables tables chosen with
    the given ratios: unigram -> a whole word type; bigram -> prefix(l1) +
    suffix(l2).  All unigram words, prefixes and suffixes are distinct across
    tables (so the cipher is decipherable given the tables); bigram outputs
    that collide with a unigram word are re-drawn.
    Returns words (strings); with oracle=True also the true unit tokenisation
    (unigram word -> [word], bigram -> [prefix-, -suffix])."""
    rng = random.Random(seed)
    letters = [c for c in plain if c != ' ']
    alpha = sorted(set(letters))
    W, P, S = vms_affix_inventory(lines)
    need = n_tables * len(alpha)
    W, P, S = W[:2 * need], P[:need + 10], S[:2 * need]
    if len(P) < need: raise ValueError('not enough distinct prefixes')
    rng.shuffle(W); rng.shuffle(P); rng.shuffle(S)
    ratios = list(ratios[:n_tables])
    tables = []
    for t in range(n_tables):
        uni = {a: W[t * len(alpha) + i] for i, a in enumerate(alpha)}
        pre = {a: P[t * len(alpha) + i] for i, a in enumerate(alpha)}
        suf = {a: S[t * len(alpha) + i] for i, a in enumerate(alpha)}
        tables.append((uni, pre, suf))
    uniset = set(w for tb in tables for w in tb[0].values())
    out, otok, i = [], [], 0
    while i < len(letters):
        if rng.random() < p_uni or i == len(letters) - 1:
            t = rng.choices(range(n_tables), ratios)[0]
            w = tables[t][0][letters[i]]; out.append(w); otok.append([w]); i += 1
        else:
            for _ in range(50):
                t = rng.choices(range(n_tables), ratios)[0]
                p, x = tables[t][1][letters[i]], tables[t][2][letters[i + 1]]
                if p + x not in uniset: break
            out.append(p + x); otok.append([p + '-', '-' + x]); i += 2
    if oracle: return out, otok
    return out, dict(n_tables=n_tables, alpha=''.join(alpha))

# ---------------------------------------------------------------- Greshko's actual Naibbe ciphertext
def greshko_naibbe():
    """Greshko (2025) Naibbe encryption of Pliny, Naturalis Historia XVI, with
    the aligned respaced plaintext (github.com/greshko/naibbe-cipher, commit
    b17f1ce; MIT-style licence, cite the Cryptologia paper).
    Returns (cipher_words, oracle_tokens, n_misaligned): oracle tokens split
    bigram words into prefix|suffix using the published tables."""
    d = os.path.join(DATA, 'raw', 'naibbe')
    import csv
    T = collections.defaultdict(set)
    for row in csv.DictReader(open(os.path.join(d, 'naibbe_tables.csv'), encoding='utf-8-sig')):
        state, table, letter = row['code'].split('_')
        T[(state, letter)].add(row['glyphs'])
    C = open(os.path.join(d, 'nathist_output_ciphertext.txt')).read().split('\n')
    P = open(os.path.join(d, 'nathist_pre_encryption_respaced_plaintext.txt')).read().split('\n')
    words, otok, bad = [], [], 0
    for cl, pl in zip(C, P):
        cw, pw = cl.split(), pl.split()
        if len(cw) != len(pw):
            bad += 1; continue
        for w, p in zip(cw, pw):
            words.append(w)
            if len(p) == 1:
                otok.append([w])
            else:
                split = None
                for k in range(1, len(w)):
                    if w[:k] in T[('prefix', p[0])] and w[k:] in T[('suffix', p[1])]:
                        split = k; break
                if split is None:
                    bad += 1; otok.append([w])
                else:
                    otok.append([w[:split] + '-', '-' + w[split:]])
    return words, otok, bad
