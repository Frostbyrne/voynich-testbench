"""Blind two-morph segmentation for Naibbe-class verbose ciphers.

Each word type is either WHOLE (one unit) or PREFIX+SUFFIX (two units).
Hard-EM with an MDL-style cost: every distinct whole-word / prefix / suffix
type costs `lam` nats once, every token costs -log P(unit) (re-estimated each
iteration).  This favours a small reusable prefix/suffix inventory, which is
exactly the structure Naibbe imposes (138 prefixes x 138 suffixes + 138 unigram
words in Greshko's tables) and which no fixed-rule tokeniser recovers.

segment(words) -> dict word -> [unit] or [prefix-, -suffix]
"""
import collections, math

def segment(words, lam=12.0, iters=15, minlen=1, whole_bias=0.0):
    wc = collections.Counter(words)
    types = list(wc)
    # init: split at middle for long words, whole for short
    seg = {w: (None if len(w) <= 3 else len(w) // 2) for w in types}
    for it in range(iters):
        W, P, S = collections.Counter(), collections.Counter(), collections.Counter()
        for w, k in seg.items():
            c = wc[w]
            if k is None: W[w] += c
            else: P[w[:k]] += c; S[w[k:]] += c
        nW, nP, nS = sum(W.values()) + 1, sum(P.values()) + 1, sum(S.values()) + 1
        nsplit = sum(wc[w] for w, k in seg.items() if k is not None)
        ntot = sum(wc.values())
        lw = math.log(max(1e-9, (ntot - nsplit) / ntot)); ls = math.log(max(1e-9, nsplit / ntot))
        changed = 0
        for w in sorted(types, key=lambda x: -wc[x]):
            c = wc[w]; old = seg[w]
            # remove own contribution
            if old is None: W[w] -= c
            else: P[w[:old]] -= c; S[w[old:]] -= c
            best, bk = None, None
            # whole
            cost = -c * (lw + math.log((W[w] + c) / nW)) + (lam if W[w] == 0 else 0) + whole_bias * c
            best, bk = cost, None
            for k in range(minlen, len(w) - minlen + 1):
                p, s = w[:k], w[k:]
                if not p or not s: continue
                cst = -c * (ls + math.log((P[p] + c) / nP) + math.log((S[s] + c) / nS)) \
                      + (lam if P[p] == 0 else 0) + (lam if S[s] == 0 else 0)
                if cst < best: best, bk = cst, k
            seg[w] = bk
            if bk is None: W[w] += c
            else: P[w[:bk]] += c; S[w[bk:]] += c
            if bk != old: changed += 1
        if changed == 0: break
    return {w: ([w] if k is None else [w[:k] + '-', '-' + w[k:]]) for w, k in seg.items()}

def tokenise(words, lam=12.0, **kw):
    m = segment(words, lam, **kw)
    return [m[w] for w in words]
