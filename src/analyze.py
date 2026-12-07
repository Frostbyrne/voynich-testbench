"""Analyse sweep outputs according to PREREGISTRATION.md.
usage: python -I src/analyze.py results/raw  -> results/summary.json + results/*.md
"""
import sys, os, json, glob, math, statistics as st, collections

JOBKEYS = ('exp', 'stratum', 'tok', 'lm', 'lm_attack', 'hom', 'n_tables', 'seed', 'kind', 'order', 'rep', 'ipu', 'transcr', 'offset', 'train')

def load(rawdir, exp):
    rows, seen = [], set()
    for fn in glob.glob(os.path.join(rawdir, exp, '*.jsonl')):
        for l in open(fn):
            d = json.loads(l)
            if 'error' in d: continue
            if 'S_test' not in d:   # legacy rows: scores were written over train/test lengths
                d['S_test'], d['S_train'] = d['test'], d['train']
                d['train'] = min([500, 1000, 2000, 4000, 8000, 12000, 20000], key=lambda g: abs(g - d['n_train']))
            d['test'] = d['S_test']
            k = json.dumps({x: d.get(x) for x in JOBKEYS}, sort_keys=True)
            if k in seen: continue      # dedupe rows produced both locally and on CI
            seen.add(k)
            if d['test'] is not None and math.isfinite(d['test']): rows.append(d)
    return rows

def norm_sf(z): return 0.5 * math.erfc(z / math.sqrt(2))

def holm(ps):
    idx = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, m, run = [0] * len(ps), len(ps), 0
    for r, i in enumerate(idx):
        run = max(run, min(1, (m - r) * ps[i])); adj[i] = run
    return adj

def cells(rows, keyf):
    C = collections.defaultdict(lambda: collections.defaultdict(list))
    for d in rows:
        C[keyf(d)][(d['kind'], d.get('order', 0), d.get('lm_attack'))].append(d['test'])
    return C

# ------------------------------------------------------------------ P1 / P2 power
def power(rows, keyf, groupf, order=2):
    C = cells(rows, keyf)
    # null distribution of Delta for surrogate-vs-surrogate (leave one out), pooled per group
    null = collections.defaultdict(list)
    for k, c in C.items():
        s = c.get(('markov', order, None), [])
        for i in range(len(s)):
            others = s[:i] + s[i + 1:]
            if others: null[groupf(k)].append(s[i] - st.mean(others))
    out = collections.defaultdict(lambda: dict(n=0, det=0, deltas=[], wrong=[]))
    for k, c in C.items():
        real = c.get(('real', 0, None)); s = c.get(('markov', order, None), [])
        if not real or len(s) < 3: continue
        nl = sorted(null[groupf(k)]); q95 = nl[int(0.95 * (len(nl) - 1))] if nl else 0
        delta = real[0] - st.mean(s)
        det = real[0] > max(s) and delta > q95
        g = out[groupf(k)]; g['n'] += 1; g['det'] += det; g['deltas'].append(delta)
        w = [v for (kind, o, la), vals in c.items() if la for v in vals]
        if w: g['wrong'].append(w[0] - st.mean(s))
    res = {}
    for g, v in out.items():
        res[json.dumps(g)] = dict(n=v['n'], power=v['det'] / v['n'],
                                  delta_median=st.median(v['deltas']),
                                  delta_p05=sorted(v['deltas'])[int(0.05 * (len(v['deltas']) - 1))],
                                  wrong_delta_median=st.median(v['wrong']) if v['wrong'] else None)
    return res

# ------------------------------------------------------------------ E1
def e1(rows, strat_key='stratum'):
    C = cells(rows, lambda d: (d[strat_key], d['tok'], d['lm']))
    nullkinds = sorted({k for c in C.values() for k in c if k[0] != 'real'})
    tests = []
    for nk in nullkinds:
        # pooled residual sd per (stratum,tok)
        resid = collections.defaultdict(list)
        for (s_, t_, lm), c in C.items():
            v = c.get(nk, [])
            if len(v) >= 2:
                m = st.mean(v); resid[(s_, t_)] += [x - m for x in v]
        for (s_, t_, lm), c in C.items():
            v = c.get(nk, []); real = c.get(('real', 0, None))
            if not real or len(v) < 1 or len(resid[(s_, t_)]) < 4: continue
            sd = st.pstdev(resid[(s_, t_)]) * math.sqrt(len(v) / max(1, len(v) - 1)) or 1e-9
            delta = real[0] - st.mean(v)
            z = delta / (sd * math.sqrt(1 + 1 / len(v)))
            tests.append(dict(stratum=s_, tok=t_, lm=lm, null=f'{nk[0]}{nk[1]}', S_real=real[0],
                              S_null_mean=st.mean(v), delta=delta, z=z, p=norm_sf(z), n_null=len(v)))
    prim = [t for t in tests if t['null'] == 'markov2']
    for t, a in zip(prim, holm([t['p'] for t in prim])): t['p_holm'] = a
    # post-hoc diagnostic: distance of the held-out decryption from genuine plaintext of that language
    cf = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'results', 'lm_ceilings.json')
    if os.path.exists(cf):
        C = json.load(open(cf))
        for t in tests:
            if t['lm'] in C:
                t['ceiling'] = C[t['lm']]['mean']; t['ceiling_p05'] = C[t['lm']]['p05']
                t['gap_to_ceiling'] = t['S_real'] - C[t['lm']]['mean']
    return tests

def md_table(rows, cols):
    s = '| ' + ' | '.join(cols) + ' |\n|' + '---|' * len(cols) + '\n'
    for r in rows:
        s += '| ' + ' | '.join(f'{r[c]:.3f}' if isinstance(r[c], float) else str(r[c]) for c in cols) + ' |\n'
    return s

if __name__ == '__main__':
    raw = sys.argv[1]; out = sys.argv[2] if len(sys.argv) > 2 else 'results'
    summary = {}
    p1 = load(raw, 'P1')
    if p1:
        summary['P1_power_by_hom_len'] = power(p1, lambda d: (d['lm'], str(d['hom']), d['train'], d['seed']),
                                               lambda k: (k[1], k[2]))
        summary['P1_power_by_lm_hom_len'] = power(p1, lambda d: (d['lm'], str(d['hom']), d['train'], d['seed']),
                                                  lambda k: (k[0], k[1], k[2]))
        for k in (1, 3):
            summary[f'P1_power_by_hom_len_null{k}'] = power(p1, lambda d: (d['lm'], str(d['hom']), d['train'], d['seed']),
                                                            lambda k_: (k_[1], k_[2]), order=k)
    p2 = load(raw, 'P2')
    if p2:
        summary['P2_power'] = power(p2, lambda d: (d['lm'], d['n_tables'], d['tok'], d['train'], d['seed']),
                                    lambda k: (k[1], k[2], k[3]))
    p2s = load(raw, 'P2S')
    if p2s:
        summary['P2S_power'] = power(p2s, lambda d: (d['lm'], d['n_tables'], d['tok'], d['train'], d['seed']),
                                     lambda k: (k[1], k[2], k[3]))
    p3 = load(raw, 'P3')
    if p3:
        summary['P3_power'] = power(p3, lambda d: (d['lm'], d['tok'], d['train'], d['seed']),
                                    lambda k: (k[1], k[2]))
    f1 = load(raw, 'F1')
    if f1:
        C = collections.defaultdict(lambda: collections.defaultdict(list))
        for d in f1: C[(d['tok'], d['transcr'], d['offset'], d['lm'])][d['kind']].append(d['test'])
        lines = ['| tok | transcr | offset | LM | real solves | surrogate mean ± sd | z per real solve |', '|---|---|---|---|---|---|---|']
        F = []
        for k in sorted(C):
            r, sv = C[k].get('real', []), C[k].get('markov', [])
            if not r or len(sv) < 2: continue
            m, sd = st.mean(sv), st.stdev(sv)
            zs = [(x - m) / sd for x in r]
            F.append(dict(tok=k[0], transcr=k[1], offset=k[2], lm=k[3], real=r, null_mean=m, null_sd=sd, z=zs))
            lines.append(f"| {k[0]} | {k[1]} | {k[2]} | {k[3]} | {', '.join(f'{x:.3f}' for x in r)} | {m:.3f} ± {sd:.3f} | {', '.join(f'{z:+.1f}' for z in zs)} |")
        summary['F1'] = F
        open(os.path.join(out, 'F1.md'), 'w').write('# F1: post-hoc robustness of the three E1 Holm survivors\n\n' + '\n'.join(lines) + '\n')
    for e in ('E1', 'E1H'):
        r = load(raw, e)
        if r:
            t = e1(r)
            summary[e] = t
            prim = sorted([x for x in t if x['null'] == 'markov2'], key=lambda x: -x['z'])
            open(os.path.join(out, f'{e}_top.md'), 'w').write(md_table(prim[:40],
                ['stratum', 'tok', 'lm', 'S_real', 'S_null_mean', 'delta', 'z', 'p', 'p_holm', 'ceiling', 'gap_to_ceiling']))
    json.dump(summary, open(os.path.join(out, 'summary.json'), 'w'), indent=1)
    for k, v in summary.items():
        if k == 'F1': continue
        if k.startswith('P'):
            print(k)
            for g, x in sorted(v.items()): print(' ', g, x)
        else:
            prim = [x for x in v if x['null'] == 'markov2']
            print(k, len(v), 'tests; primary', len(prim), 'min p_holm', min(x['p_holm'] for x in prim),
                  'max z', max(x['z'] for x in prim))
