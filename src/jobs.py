"""Experiment job definitions (pre-registered grids).

Each job is a dict; worker.py turns it into ciphertext (real / surrogate /
planted), runs hsolve, and records the result.  Job lists are deterministic.

E1  real Voynich strata x tokenisations x language models, with Markov
    surrogate nulls of orders 1..3 and a unit-shuffle null.
P1  power: planted homophonic ciphers of held-out plaintext, varying
    homophone count and ciphertext length, with the same surrogate nulls.
P2  power: planted Naibbe-class verbose ciphers, attacked with the same
    tokenisations used on the real manuscript.
"""
import json, sys, itertools

LMS_ALL = ['lat', 'lat_abj', 'ita', 'ita_abj', 'deu', 'deu_abj', 'ces', 'ces_abj',
           'heb', 'ara', 'grc', 'grc_abj', 'fra', 'fra_abj', 'spa', 'spa_abj',
           'pol', 'pol_abj', 'eng', 'eng_abj', 'tur', 'tur_abj', 'nah', 'nah_abj',
           'hun', 'hun_abj']
STRATA = ['A', 'B']                      # hands: see e1h()
TOKS_E1 = ['eva', 'glyph', 'bpe40', 'wh200']
SURR = [('markov', 1), ('markov', 2), ('markov', 3), ('shuffle', 0)]
NSURR = 5
# replicates per null kind: order-2 Markov is the primary null
NREP = {('markov', 1): 2, ('markov', 2): 5, ('markov', 3): 2, ('shuffle', 0): 1}
TRAIN, TEST = 4000, 2000

def e1():
    jobs = []
    for st, tok, lm in itertools.product(STRATA, TOKS_E1, LMS_ALL):
        base = dict(exp='E1', stratum=st, tok=tok, lm=lm, train=TRAIN, test=TEST)
        jobs.append(dict(base, kind='real', rep=0))
        for (sk, k) in SURR:
            for r in range(NREP[(sk, k)]):
                jobs.append(dict(base, kind=sk, order=k, rep=r))
    return jobs

def e1h():
    """Secondary: Davis hands 1-3 (hands 4,5 have <900 paragraph words), two attack tokenisations, all LMs, primary null only."""
    jobs = []
    for st, tok, lm in itertools.product(['H1', 'H2', 'H3'], ['glyph', 'wh200'], LMS_ALL):
        base = dict(exp='E1H', stratum=st, tok=tok, lm=lm, train=TRAIN, test=TEST)
        jobs.append(dict(base, kind='real', rep=0))
        for r in range(5):
            jobs.append(dict(base, kind='markov', order=2, rep=r))
    return jobs

def p1():
    jobs = []
    for lm in ['lat', 'ita', 'deu', 'heb', 'ara', 'lat_abj', 'ces', 'eng']:
        for hom in ['simple', 40, 80]:
            for n in [500, 1000, 2000, 4000, 8000]:
                for seed in range(2):
                    base = dict(exp='P1', lm=lm, hom=hom, train=n, test=TEST, seed=seed)
                    jobs.append(dict(base, kind='real', rep=0))
                    for r in range(5):
                        jobs.append(dict(base, kind='markov', order=2, rep=r))
                    for k in (1, 3):   # null-order sensitivity
                        for r in range(3):
                            jobs.append(dict(base, kind='markov', order=k, rep=r))
                    # wrong-language control: same ciphertext, different LM
                    wrong = 'ita' if lm != 'ita' else 'lat'
                    jobs.append(dict(base, kind='real', rep=0, lm_attack=wrong))
    return jobs

def p2():
    jobs = []
    for lm in ['lat', 'ita']:
        for nt in [1, 2, 6]:
            for tok in ['oracle', 'glyph', 'wh150', 'wh150p150']:
                for n in [2000, 8000, 20000]:
                    for seed in range(2):
                        base = dict(exp='P2', lm=lm, n_tables=nt, tok=tok, train=n, test=4000, seed=seed)
                        jobs.append(dict(base, kind='real', rep=0))
                        for r in range(5):
                            jobs.append(dict(base, kind='markov', order=2, rep=r))
    return jobs

def p3():
    """Amendment 4: Greshko's ACTUAL Naibbe ciphertext (Pliny NH XVI, 34,764 tokens,
    published tables) as the planted control.  Oracle segmentation (from the tables)
    vs blind tokenisations used on the manuscript; two disjoint blocks; search budget
    scaled to unit count; 5 order-2 surrogates per cell."""
    jobs = []
    for tok in ['oracle', 'wh150p150', 'wh200', 'glyph', 'seg2_50']:
        for n in [8000, 20000]:
            for seed in range(2):           # seed = block index (offset 0 / 26000 units)
                base = dict(exp='P3', lm='lat', tok=tok, train=n, test=4000, seed=seed, ipu=7500)
                jobs.append(dict(base, kind='real', rep=0))
                for r in range(5):
                    jobs.append(dict(base, kind='markov', order=2, rep=r))
    return jobs

def e1n():
    """Amendment 5: the blind MDL segmentation attack (seg2, lambda=50) on the manuscript.
    Currier B: 20,000 train + 4,000 test units; Currier A: 12,000 + 4,000 (all of A).
    3 real solves (solver seeds) per cell + 5 order-2 surrogates; iterations scaled to unit types."""
    jobs = []
    for st, ntr in (('B', 20000), ('A', 12000)):
        for lm in ['lat', 'ita', 'deu', 'ces', 'fra', 'spa', 'heb', 'lat_abj']:
            base = dict(exp='E1N', stratum=st, tok='seg2_50', lm=lm, train=ntr, test=4000, ipu=7500)
            for r in range(3):
                jobs.append(dict(base, kind='real', rep=r))
            for r in range(5):
                jobs.append(dict(base, kind='markov', order=2, rep=r))
    return jobs

def p2s():
    """Amendment 3: Naibbe-class power with iterations scaled to unit count
    (>= 7500 proposals per unit type), oracle vs best blind attack."""
    jobs = []
    for lm in ['lat', 'ita']:
        for nt in [1, 6]:
            for tok in ['oracle', 'wh150p150']:
                for n in [8000, 20000]:
                    for seed in range(2):
                        base = dict(exp='P2S', lm=lm, n_tables=nt, tok=tok, train=n, test=4000, seed=seed, ipu=7500)
                        jobs.append(dict(base, kind='real', rep=0))
                        for r in range(5):
                            jobs.append(dict(base, kind='markov', order=2, rep=r))
    return jobs

def f1():
    """Post-hoc follow-up (NOT pre-registered) of the three E1 cells that survived Holm:
    B/wh200/hun, B/bpe40/grc, B/glyph/hun.  Robustness to (i) solver seed (5 real solves),
    (ii) block position (offsets 0, 6000, 12000 units into the stratum stream),
    (iii) transcription (ZL vs Takahashi IT).  Controls: the same cells with 3 other LMs."""
    jobs = []
    cells = [('wh200', 'hun'), ('bpe40', 'grc'), ('glyph', 'hun')]
    ctrl = ['lat', 'ita', 'deu']
    for tok, lm0 in cells:
        for lm in [lm0] + ctrl:
            for tr in ('zl', 'it'):
                for off in (0, 6000, 12000):
                    base = dict(exp='F1', stratum='B', tok=tok, lm=lm, train=TRAIN, test=TEST, transcr=tr, offset=off)
                    for r in range(3 if lm == lm0 else 1):
                        jobs.append(dict(base, kind='real', rep=r))
                    for r in range(5):
                        jobs.append(dict(base, kind='markov', order=2, rep=r))
    return jobs

EXPS = {'E1N': e1n, 'P3': p3, 'F1': f1, 'P2S': p2s, 'E1': e1, 'E1H': e1h, 'P1': p1, 'P2': p2}

if __name__ == '__main__':
    for e in sys.argv[1:]:
        js = EXPS[e]()
        print(e, len(js))
