"""E3 text-signature battery.

Every signature is a deterministic function of a *line-structured* text:
a list of dicts ``{'words': [str, ...], 'para_start': bool}`` in reading
order.  Many estimators here (plug-in entropies, mutual informations, TTR,
JSD) are strongly sample-size dependent; E3 therefore always compares texts
of matched size (same lines / same line lengths as the target stratum), and
the vocabulary-richness measures are computed on exactly ``n_match`` tokens.

All entropies / MIs / divergences are in bits.
"""
import collections
import math

import numpy as np

BOUND = '_'          # word-boundary symbol for character statistics
GALLOWS_PF = set('pf')

# Signature names in report order, with a one-line description.
SIGNATURES = [
    ('wl_mean',        'mean word length (chars)'),
    ('wl_sd',          'sd of word length'),
    ('ttr',            'type/token ratio at n_match tokens'),
    ('hapax',          'hapax fraction of types at n_match tokens'),
    ('zipf',           'Zipf slope, log f vs log r, ranks 1-1000'),
    ('h1',             'H(c_n | c_n-1), chars incl. word boundary'),
    ('h2',             'H(c_n | c_n-2, c_n-1)'),
    ('word_mi',        'MI of adjacent words within line'),
    ('rep_identical',  'frac. adjacent word pairs identical'),
    ('rep_lev1',       'frac. adjacent word pairs at Levenshtein 1'),
    ('kl_line_init',   'KL(first glyph | line-initial word || other words)'),
    ('kl_line_final',  'KL(last glyph | line-final word || other words)'),
    ('len_first_diff', 'mean len(line-first word) - mean len(other words)'),
    ('gallows_pf',     'log rate ratio of p/f glyphs, para-first lines vs others'),
    ('edge_mi_within', 'MI(last char w_i, first char w_i+1), within line'),
    ('edge_mi_across', 'MI(last char line end, first char next line)'),
    ('jsd_halves',     'JSD of word distributions, 1st vs 2nd half of text'),
]
SIG_NAMES = [s for s, _ in SIGNATURES]


# ------------------------------------------------------------------ helpers
def _entropy(counter):
    n = sum(counter.values())
    if n == 0:
        return 0.0
    p = np.fromiter(counter.values(), float) / n
    return float(-(p * np.log2(p)).sum())


def _mutual_info(pairs):
    """Plug-in MI (bits) of a list of (x, y) pairs."""
    if not pairs:
        return 0.0
    return (_entropy(collections.Counter(x for x, _ in pairs))
            + _entropy(collections.Counter(y for _, y in pairs))
            - _entropy(collections.Counter(pairs)))


def _kl(p_counts, q_counts, alpha=0.5):
    """KL(P||Q) in bits with additive smoothing over the union support."""
    keys = set(p_counts) | set(q_counts)
    if not keys:
        return 0.0
    np_ = sum(p_counts.values()) + alpha * len(keys)
    nq = sum(q_counts.values()) + alpha * len(keys)
    kl = 0.0
    for k in keys:
        p = (p_counts.get(k, 0) + alpha) / np_
        q = (q_counts.get(k, 0) + alpha) / nq
        kl += p * math.log2(p / q)
    return kl


def _jsd(a, b):
    na, nb = sum(a.values()), sum(b.values())
    m = collections.Counter()
    for k, v in a.items():
        m[k] += 0.5 * v / na
    for k, v in b.items():
        m[k] += 0.5 * v / nb
    pa = {k: v / na for k, v in a.items()}
    pb = {k: v / nb for k, v in b.items()}
    return (0.5 * sum(p * math.log2(p / m[k]) for k, p in pa.items())
            + 0.5 * sum(p * math.log2(p / m[k]) for k, p in pb.items()))


def lev_le1(a, b):
    """True iff Levenshtein(a, b) == 1 (a != b assumed or checked)."""
    la, lb = len(a), len(b)
    if a == b or abs(la - lb) > 1:
        return False
    if la == lb:
        return sum(x != y for x, y in zip(a, b)) == 1
    if la > lb:
        a, b, la, lb = b, a, lb, la
    i = 0
    while i < la and a[i] == b[i]:
        i += 1
    return a[i:] == b[i + 1:]


# ------------------------------------------------------------------ battery
def compute(lines, n_match):
    """Compute all signatures for ``lines``; returns dict name -> float.

    ``n_match``: token count at which TTR and hapax fraction are measured
    (first n_match tokens in reading order).
    """
    words = [w for l in lines for w in l['words']]
    out = {}

    lens = np.array([len(w) for w in words], float)
    out['wl_mean'] = float(lens.mean())
    out['wl_sd'] = float(lens.std())

    head = words[:n_match]
    hc = collections.Counter(head)
    out['ttr'] = len(hc) / len(head)
    out['hapax'] = sum(1 for v in hc.values() if v == 1) / len(hc)

    freqs = np.array(sorted(collections.Counter(words).values(), reverse=True)[:1000], float)
    r = np.log10(np.arange(1, len(freqs) + 1))
    out['zipf'] = float(np.polyfit(r, np.log10(freqs), 1)[0])

    # character stream: words separated by BOUND, line breaks are boundaries too
    stream = BOUND + BOUND.join(BOUND.join(l['words']) for l in lines) + BOUND
    c1 = collections.Counter(stream)
    c2 = collections.Counter(zip(stream, stream[1:]))
    c3 = collections.Counter(zip(stream, stream[1:], stream[2:]))
    out['h1'] = _entropy(c2) - _entropy(c1)
    out['h2'] = _entropy(c3) - _entropy(c2)

    adj = [(l['words'][i], l['words'][i + 1])
           for l in lines for i in range(len(l['words']) - 1)]
    out['word_mi'] = _mutual_info(adj)
    n_adj = max(len(adj), 1)
    out['rep_identical'] = sum(a == b for a, b in adj) / n_adj
    out['rep_lev1'] = sum(lev_le1(a, b) for a, b in adj) / n_adj

    init_first, other_first = collections.Counter(), collections.Counter()
    fin_last, other_last = collections.Counter(), collections.Counter()
    len_first, len_other = [], []
    for l in lines:
        ws = l['words']
        for i, w in enumerate(ws):
            (init_first if i == 0 else other_first)[w[0]] += 1
            (fin_last if i == len(ws) - 1 else other_last)[w[-1]] += 1
            (len_first if i == 0 else len_other).append(len(w))
    out['kl_line_init'] = _kl(init_first, other_first)
    out['kl_line_final'] = _kl(fin_last, other_last)
    out['len_first_diff'] = (float(np.mean(len_first)) - float(np.mean(len_other))
                             if len_other else 0.0)

    pf = {True: [0, 0], False: [0, 0]}      # [p/f count, char count]
    for l in lines:
        s = ''.join(l['words'])
        acc = pf[bool(l['para_start'])]
        acc[0] += sum(ch in GALLOWS_PF for ch in s)
        acc[1] += len(s)
    out['gallows_pf'] = (math.log((pf[True][0] + 0.5) / (pf[True][1] + 1))
                         - math.log((pf[False][0] + 0.5) / (pf[False][1] + 1)))

    out['edge_mi_within'] = _mutual_info([(a[-1], b[0]) for a, b in adj])
    out['edge_mi_across'] = _mutual_info(
        [(lines[i]['words'][-1][-1], lines[i + 1]['words'][0][0])
         for i in range(len(lines) - 1)])

    half = len(words) // 2
    out['jsd_halves'] = _jsd(collections.Counter(words[:half]),
                             collections.Counter(words[half:]))
    return out
