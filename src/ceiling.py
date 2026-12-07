"""Held-out score of genuine plaintext under each LM (the level a correct
decipherment reaches): mean log P per char on 2,000-char windows of the
held-out 20% of each corpus."""
import json, os, sys, numpy as np
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'lm')
meta = json.load(open(os.path.join(D, 'lm_meta.json')))
out = {}
for lm, m in sorted(meta.items()):
    al, A, N = m['alphabet'], m['A'], m['N']
    f = open(os.path.join(D, lm + '.bin'), 'rb'); np.fromfile(f, np.int32, 2); P = np.fromfile(f, np.float32, A ** N)
    s = np.array([al.index(c) for c in open(os.path.join(D, lm + '.heldout.txt')).read() if c in al])
    idx = np.zeros(len(s) - N + 1, dtype=np.int64)
    for j in range(N): idx = idx * A + s[j:len(s) - N + 1 + j]
    lp = P[idx]
    w = [lp[i:i + 2000].mean() for i in range(0, len(lp) - 2000, 2000)]
    out[lm] = dict(mean=float(np.mean(w)), p05=float(np.percentile(w, 5)), p95=float(np.percentile(w, 95)))
json.dump(out, open(os.path.join(D, '..', '..', 'results', 'lm_ceilings.json'), 'w'), indent=1)
for k, v in out.items(): print(f"{k:9s} {v['mean']:+.3f} [{v['p05']:+.3f},{v['p95']:+.3f}]")
