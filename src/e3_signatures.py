"""E3: joint-signature benchmark of Voynich generation hypotheses.

Held-out posterior predictive check.  For each Currier language (A, B;
paragraph text, unit_type 'P') the folios are split by their order of first
appearance in data/zl_lines.jsonl: odd positions (1st, 3rd, ...) -> TRAIN,
even positions -> TEST.  Generators are fitted on TRAIN only, then each
produces ``--reps`` replicate texts with TEST's exact line structure (number
of lines, words per line, paragraph-start flags).  The signature battery
(src/e3_sigs.py) is computed on each replicate and on the real TEST text.

Per generator x signature we report
  z      = (TEST - mean_rep) / sd_rep
  p_emp  = two-sided empirical rank p, (1 + min(#rep>=x, #rep<=x)) * 2 / (R+1)
           (resolution-limited: >= 2/(R+1))
  p_pred = two-sided Gaussian predictive p, t = |x-mean| / (sd*sqrt(1+1/R)),
           Student t with R-1 df
and per generator a Holm correction of p_pred over the signature family
(alpha 0.05), the number of failed signatures, and sum z^2 (diagonal
Mahalanobis).  "train_boot" (paragraph bootstrap of real TRAIN) is the
reference: it shows how far TEST is from TRAIN on each signature.

Usage (from repo root):
    nice -n 19 python3 -I src/e3_signatures.py --reps 10
"""
import argparse
import itertools
import json
import os
import sys
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np                       # noqa: E402
from scipy import stats                  # noqa: E402

import e3_gens as G                      # noqa: E402
import e3_sigs as S                      # noqa: E402
from units import load_lines             # noqa: E402

ROOT = os.path.join(HERE, '..')

# Signatures used (with TRAIN-only data) to grid-fit generator parameters.
FIT_SIGS = ['wl_mean', 'wl_sd', 'ttr', 'hapax', 'zipf', 'h1', 'h2',
            'rep_identical', 'rep_lev1']

GRIDS = {
    'selfcite': dict(window=[10, 20, 40, 80], p_mod=[0.3, 0.5, 0.7, 0.9],
                     p_reseed=[0.05, 0.1, 0.2, 0.35]),
    'rugg': dict(rows=[100, 300, 1000, 3000], p_jump=[0.0, 0.3, 1.0],
                 n_grilles=[3, 10]),
}

# name -> (function, fixed kwargs, grid key or None)
GENERATORS = {
    'train_boot':  (G.gen_train_boot, {}, None),
    'selfcite':    (G.gen_selfcite, {}, 'selfcite'),
    'rugg':        (G.gen_rugg, {}, 'rugg'),
    'naibbe_lat':  (G.gen_naibbe, dict(plain_lang='lat'), None),
    'naibbe_ita':  (G.gen_naibbe, dict(plain_lang='ita'), None),
    'markov3':     (G.gen_markov, dict(k=3), None),
    'lat':         (G.gen_natlang, dict(lang='lat'), None),
    'ita':         (G.gen_natlang, dict(lang='ita'), None),
    'deu':         (G.gen_natlang, dict(lang='deu'), None),
    'heb':         (G.gen_natlang, dict(lang='heb'), None),
    'lat_subst':   (G.gen_natlang, dict(lang='lat', substitute=True), None),
}


# Generators sharing replicate seeds (paired comparison): lat_subst enciphers
# exactly the passages used by lat, so all label-free signatures must agree.
SEED_ALIAS = {'lat_subst': 'lat'}


def folio_split():
    """Folio -> 'train'/'test' by order of first appearance in the file."""
    order = []
    with open(os.path.join(ROOT, 'data', 'zl_lines.jsonl')) as f:
        for line in f:
            fo = json.loads(line)['folio']
            if not order or order[-1] != fo:
                if fo not in order:
                    order.append(fo)
    return {fo: ('train' if i % 2 == 0 else 'test') for i, fo in enumerate(order)}


def structure_of(lines):
    return [(len(l['words']), bool(l['para_start'])) for l in lines]


def seed_for(*parts):
    return zlib.crc32('|'.join(map(str, parts)).encode()) & 0x7fffffff


def fit_params(name, train, scales, train_sig, n_match, fit_reps, base_seed):
    """Grid search on TRAIN: minimise mean over fit_reps of
    sum_k ((sig_k(gen) - sig_k(TRAIN)) / scale_k)^2 over FIT_SIGS, where
    generated texts have TRAIN's own line structure."""
    fn, fixed, gkey = GENERATORS[name]
    grid = GRIDS[gkey]
    struct = structure_of(train)
    best, log = None, []
    for combo in itertools.product(*grid.values()):
        params = dict(zip(grid, combo))
        d = []
        for r in range(fit_reps):
            sig = S.compute(fn(train, struct, seed_for(base_seed, 'fit', name, combo, r),
                               **fixed, **params), n_match)
            d.append(sum(((sig[k] - train_sig[k]) / scales[k]) ** 2 for k in FIT_SIGS))
        log.append(dict(params=params, dist=float(np.mean(d))))
        if best is None or log[-1]['dist'] < best[1]:
            best = (params, log[-1]['dist'])
    return best[0], log


def holm(pvals, alpha=0.05):
    """Holm step-down; returns (adjusted p list, reject list)."""
    m = len(pvals)
    order = np.argsort(pvals)
    adj = np.empty(m)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvals[i]))
        adj[i] = running
    return adj.tolist(), [a < alpha for a in adj]


def compare(real, reps):
    """Per-signature z, empirical and predictive p for one generator."""
    R = len(reps)
    out = {}
    for k in S.SIG_NAMES:
        v = np.array([r[k] for r in reps])
        x = real[k]
        m, sd = float(v.mean()), float(v.std(ddof=1))
        if sd > 0:
            z = (x - m) / sd
            p_pred = float(2 * stats.t.sf(abs(x - m) / (sd * np.sqrt(1 + 1 / R)), R - 1))
        else:
            z = 0.0 if x == m else float(np.sign(x - m) * np.inf)
            p_pred = 1.0 if x == m else 0.0
        ge, le = int((v >= x).sum()), int((v <= x).sum())
        p_emp = min(1.0, 2 * (1 + min(ge, le)) / (R + 1))
        out[k] = dict(mean=m, sd=sd, z=z, p_emp=p_emp, p_pred=p_pred)
    adj, rej = holm([out[k]['p_pred'] for k in S.SIG_NAMES])
    for k, a, r in zip(S.SIG_NAMES, adj, rej):
        out[k].update(p_holm=a, fail=bool(r))
    zs = np.array([out[k]['z'] for k in S.SIG_NAMES])
    summary = dict(n_fail=int(sum(rej)), n_sigs=len(S.SIG_NAMES),
                   failed=[k for k, r in zip(S.SIG_NAMES, rej) if r],
                   sum_z2=float(np.sum(zs ** 2)),        # inf if any sd_rep == 0
                   median_abs_z=float(np.median(np.abs(zs))))
    return out, summary


def run_stratum(lang, split, args, log):
    lines = load_lines(lang=lang)
    train = [l for l in lines if split[l['folio']] == 'train']
    test = [l for l in lines if split[l['folio']] == 'test']
    n_test = sum(len(l['words']) for l in test)
    n_train = sum(len(l['words']) for l in train)
    n_match = min(10000, n_test)
    struct = structure_of(test)
    log(f'[{lang}] train {len(train)} lines / {n_train} tok; '
        f'test {len(test)} lines / {n_test} tok; n_match {n_match}')

    real = S.compute(test, n_match)
    train_sig = S.compute(train, min(10000, n_train))

    # scale for the fitting objective: spread of TRAIN paragraph bootstrap at TRAIN size
    t0 = time.time()
    boot = [S.compute(G.gen_train_boot(train, structure_of(train),
                                       seed_for(args.seed, lang, 'scale', r)),
                      min(10000, n_train)) for r in range(8)]
    scales = {k: max(float(np.std([b[k] for b in boot], ddof=1)), 1e-6) for k in S.SIG_NAMES}

    fitted, fit_logs = {}, {}
    for name in args.gens:
        if GENERATORS[name][2]:
            fitted[name], fit_logs[name] = fit_params(
                name, train, scales, train_sig, min(10000, n_train), args.fit_reps,
                f'{args.seed}{lang}')
            log(f'[{lang}] fitted {name}: {fitted[name]}  ({time.time() - t0:.0f}s)')

    res = {}
    for name in args.gens:
        fn, fixed, _ = GENERATORS[name]
        t1 = time.time()
        skey = SEED_ALIAS.get(name, name)      # lat_subst reuses lat's passages
        reps = [S.compute(fn(train, struct, seed_for(args.seed, lang, skey, r),
                             **fixed, **fitted.get(name, {})), n_match)
                for r in range(args.reps)]
        per_sig, summ = compare(real, reps)
        res[name] = dict(params={**fixed, **fitted.get(name, {})}, signatures=per_sig,
                         summary=summ, replicates=reps)
        log(f'[{lang}] {name:11s} fails {summ["n_fail"]:2d}/{summ["n_sigs"]}  '
            f'sum z^2 {summ["sum_z2"]:10.1f}  ({time.time() - t1:.1f}s)')
    return dict(n_train_lines=len(train), n_test_lines=len(test), n_train_tokens=n_train,
                n_test_tokens=n_test, n_match=n_match, test=real, train=train_sig,
                fit_scales=scales, fit_logs=fit_logs, generators=res)


def fmt_z(sig):
    z = sig['z']
    s = ('+inf' if z > 0 else '-inf') if np.isinf(z) else f'{z:+.1f}'
    return f'**{s}**' if sig['fail'] else s


def write_markdown(results, args, path):
    L = ['# E3 joint-signature benchmark: summary', '',
         f'Replicates per generator: {args.reps}; fit replicates per grid point: '
         f'{args.fit_reps}; base seed {args.seed}.', '',
         'Cells: z = (real TEST - replicate mean) / replicate sd. **Bold** = failure '
         '(Holm-adjusted Gaussian predictive p < 0.05 within that generator\'s '
         f'{len(S.SIG_NAMES)}-signature family). `train_boot` = paragraph bootstrap of '
         'real TRAIN (reference for TRAIN/TEST heterogeneity).', '']
    for lang, r in results['strata'].items():
        gens = list(r['generators'])
        L += [f'## Currier {lang} (TRAIN {r["n_train_tokens"]} tok, TEST '
              f'{r["n_test_tokens"]} tok / {r["n_test_lines"]} lines)', '',
              '| signature | TEST | ' + ' | '.join(gens) + ' |',
              '|---|---:|' + '---:|' * len(gens)]
        for k in S.SIG_NAMES:
            L.append(f'| {k} | {r["test"][k]:.3f} | ' + ' | '.join(
                fmt_z(r['generators'][g]['signatures'][k]) for g in gens) + ' |')
        L.append('| **# failures** | | ' + ' | '.join(
            str(r['generators'][g]['summary']['n_fail']) for g in gens) + ' |')
        L.append('| sum z^2 | | ' + ' | '.join(
            f'{r["generators"][g]["summary"]["sum_z2"]:.4g}' for g in gens) + ' |')
        L.append('')
        fp = {g: r['generators'][g]['params'] for g in gens if g in GRIDS}
        if fp:
            L += ['Fitted parameters (TRAIN-only grid search): ' + '; '.join(
                f'{g}: {json.dumps(p)}' for g, p in fp.items()), '']
    L += ['## Signatures', ''] + [f'- `{k}`: {d}' for k, d in S.SIGNATURES]
    L += ['', f'Runtime: {results["runtime_s"]:.0f} s.', '']
    with open(path, 'w') as f:
        f.write('\n'.join(L))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--reps', type=int, default=30, help='replicates per generator')
    ap.add_argument('--fit-reps', type=int, default=2, help='replicates per grid point')
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--strata', nargs='+', default=['A', 'B'])
    ap.add_argument('--gens', nargs='+', default=list(GENERATORS), choices=list(GENERATORS))
    ap.add_argument('--out', default=os.path.join(ROOT, 'results', 'e3'))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    t0 = time.time()

    def log(msg):
        print(f'{time.time() - t0:7.1f}s  {msg}', flush=True)

    split = folio_split()
    results = dict(experiment='E3', args=vars(args), signatures=dict(S.SIGNATURES),
                   fit_signatures=FIT_SIGS, grids=GRIDS,
                   split='folios by order of first appearance: odd -> TRAIN, even -> TEST',
                   strata={})
    for lang in args.strata:
        results['strata'][lang] = run_stratum(lang, split, args, log)
    results['runtime_s'] = time.time() - t0
    with open(os.path.join(args.out, 'e3_results.json'), 'w') as f:
        json.dump(results, f, indent=1, default=float)
    write_markdown(results, args, os.path.join(args.out, 'E3_summary.md'))
    log(f'wrote {args.out}/e3_results.json and E3_summary.md')


if __name__ == '__main__':
    main()
