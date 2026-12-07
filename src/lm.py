"""Build dense order-N character LMs (no spaces) with interpolated absolute
discounting, written as binary for hsolve:  int32 A, int32 N, float32[A^N]
where entry index = base-A encoding of window (c1..cN), value = log P(cN|c1..cN-1).
"""
import numpy as np, sys, json, os

def build(text, N=4, D=0.75):
    alpha = sorted(set(text) - {' '})
    A = len(alpha)
    idx = {c: i for i, c in enumerate(alpha)}
    s = np.array([idx[c] for c in text if c != ' '], dtype=np.int64)
    # unigram
    p = np.bincount(s, minlength=A).astype(np.float64) + 0.5
    p /= p.sum()
    P = p  # shape (A,)
    for k in range(2, N + 1):
        code = np.zeros(len(s) - k + 1, dtype=np.int64)
        for j in range(k):
            code = code * A + s[j:len(s) - k + 1 + j]
        cnt = np.bincount(code, minlength=A ** k).astype(np.float64).reshape(-1, A)
        ctx = cnt.sum(1, keepdims=True)
        types = (cnt > 0).sum(1, keepdims=True)
        lower = P.reshape(-1, A)  # P for context minus first char
        lower = np.tile(lower, (A, 1)) if lower.shape[0] * A == cnt.shape[0] else lower
        with np.errstate(divide='ignore', invalid='ignore'):
            lam = np.where(ctx > 0, D * types / np.maximum(ctx, 1), 1.0)
            Pk = np.where(ctx > 0, np.maximum(cnt - D, 0) / np.maximum(ctx, 1), 0.0) + lam * lower
        P = Pk.reshape(-1)
    uni = np.bincount(s, minlength=A).astype(np.float64) + 0.5
    return alpha, np.log(P).astype(np.float32), np.log(uni / uni.sum()).astype(np.float32)

def write(path, A, N, logp, loguni):
    with open(path, 'wb') as f:
        np.array([A, N], dtype=np.int32).tofile(f)
        logp.astype(np.float32).tofile(f)
        loguni.astype(np.float32).tofile(f)   # trailing unigram log-probs

if __name__ == '__main__':
    src, out, N = sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 4
    os.makedirs(out, exist_ok=True)
    meta = {}
    for fn in sorted(os.listdir(src)):
        if not fn.endswith('.txt'):
            continue
        name = fn[:-4]
        text = open(os.path.join(src, fn)).read()
        # hold out the last 20% of each corpus for planted-plaintext controls
        cut = int(len(text) * 0.8)
        cut = text.rfind(' ', 0, cut)
        alpha, lp, lu = build(text[:cut], N)
        write(os.path.join(out, name + '.bin'), len(alpha), N, lp, lu)
        open(os.path.join(out, name + '.heldout.txt'), 'w').write(text[cut + 1:])
        meta[name] = dict(alphabet=''.join(alpha), A=len(alpha), N=N)
        print(name, len(alpha), flush=True)
    json.dump(meta, open(os.path.join(out, 'lm_meta.json'), 'w'), ensure_ascii=False, indent=1)
