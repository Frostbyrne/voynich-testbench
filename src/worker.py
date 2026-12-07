"""Run shard i/M of an experiment's job list with P parallel processes.
usage: python -I src/worker.py EXP SHARD NSHARDS PROCS OUTFILE [ITERS RESTARTS]
"""
import sys, os, json, time, hashlib
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import units as U
import jobs as J
from run1 import solve, split_words

ITERS, RESTARTS = 600000, 3
_cache = {}

def jseed(job):
    h = hashlib.sha256(json.dumps(job, sort_keys=True).encode()).hexdigest()
    return int(h[:8], 16)

def stratum_lines(st, transcr='zl'):
    path = os.path.join(U.DATA, 'it_lines.jsonl') if transcr == 'it' else None
    if st in ('A', 'B'): return U.load_lines(path, lang=st)
    if st.startswith('H'): return U.load_lines(hand=st[1:])
    raise ValueError(st)

def real_words(job):
    """Return the token stream (list of words=list of units) for the 'real'
    text of this job: a Voynich stratum (E1) or planted ciphertext (P1/P2)."""
    # NB: planted streams depend on train/test length (plaintext window size), so they are in the key
    key = (job['exp'], job.get('stratum'), job.get('tok'), job['lm'], job.get('hom'),
           job.get('n_tables'), job.get('seed'), job['train'], job['test'], job.get('transcr'), job.get('offset'))
    if key in _cache: return _cache[key]
    if job['exp'] in ('E1', 'E1H', 'F1', 'E1N'):
        L = stratum_lines(job['stratum'], job.get('transcr', 'zl'))
        ws = U.tokenise_lines(L, job['tok'], U.fit_model(L, job['tok']))
        off = job.get('offset', 0)
        if off:   # start the train/test block `off` units into the stream
            c, i = 0, 0
            while i < len(ws) and c < off: c += len(ws[i]); i += 1
            ws = ws[i:]
    elif job['exp'] == 'P1':
        plain = open(os.path.join(U.DATA, 'lm', job['lm'] + '.heldout.txt')).read()
        # take a random contiguous window of the held-out plaintext
        need = (job['train'] + job['test']) * 3
        start = (job['seed'] * 7919 * 13) % max(1, len(plain) - need)
        start = plain.find(' ', start) + 1
        p = plain[start:start + need]
        alpha = len(set(p) - {' '})
        nu = alpha if job['hom'] == 'simple' else int(job['hom'])
        ws, _ = U.homophonic_plant(p, nu, 1000 + job['seed'])
    elif job['exp'] in ('P2', 'P2S'):
        plain = open(os.path.join(U.DATA, 'lm', job['lm'] + '.heldout.txt')).read()
        need = (job['train'] + job['test']) * 3
        start = plain.find(' ', (job['seed'] * 104729) % max(1, len(plain) - need)) + 1
        L = U.load_lines(lang='B')
        cw, otok = U.naibbe_plant(plain[start:start + need], L, 2000 + job['seed'],
                                  n_tables=job['n_tables'], oracle=True)
        if job['tok'] == 'oracle':
            ws = otok   # attacker knows the exact segmentation (upper bound on power)
        else:
            lines = [dict(words=cw)]
            ws = U.tokenise_lines(lines, job['tok'], U.fit_model(lines, job['tok']))
    elif job['exp'] == 'P3':
        cw, otok, _ = U.greshko_naibbe()
        ws = otok if job['tok'] == 'oracle' else U.tokenise_lines([dict(words=cw)], job['tok'],
                                                                    U.fit_model([dict(words=cw)], job['tok']))
        off = 26000 * job['seed']
        c, i = 0, 0
        while i < len(ws) and c < off: c += len(ws[i]); i += 1
        ws = ws[i:]
    _cache[key] = ws
    return ws

def run_job(job):
    t = time.time()
    try:
        ws = real_words(job)
        need = job['train'] + job['test']
        s = jseed(job)
        if job['kind'] == 'real':
            src = ws
        elif job['kind'] == 'markov':
            src = U.markov_surrogate(ws, job['order'], need + 10, s)
        elif job['kind'] == 'shuffle':
            src = U.shuffle_surrogate(ws, s)
        tr, te = split_words(src, job['train'], job['test'])
        ntr, nte = sum(map(len, tr)), sum(map(len, te))
        if ntr < job['train'] or nte < 0.98 * job['test']:
            raise RuntimeError(f'stream too short: train {ntr}/{job["train"]} test {nte}/{job["test"]}')
        lm = job.get('lm_attack', job['lm'])
        iters = ITERS
        if job.get('ipu'):   # scale search budget with number of distinct units
            iters = max(ITERS, job['ipu'] * len(set(u for w in tr for u in w)))
        r = solve(tr, te, lm, RESTARTS, iters, s % 100000)
        out = dict(job, S_train=r['train'], S_test=r['test'], iters=iters,
                   **{k: r[k] for k in ('units', 'test_unseen', 'n_train', 'n_test', 'restarts')})
    except Exception as e:
        out = dict(job, error=repr(e))
    out['sec'] = round(time.time() - t, 1)
    return out

if __name__ == '__main__':
    exp, shard, nsh, procs, outf = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    if len(sys.argv) > 6: ITERS = int(sys.argv[6])
    if len(sys.argv) > 7: RESTARTS = int(sys.argv[7])
    alljobs = [j for e in exp.split('+') for j in J.EXPS[e]()]
    # resume: skip jobs already present in any results/raw/<EXP>/*.jsonl (committed or local)
    import glob
    def jkey(d): return json.dumps({k: d[k] for k in alljobs_keys(d)}, sort_keys=True)
    def alljobs_keys(d):
        return [k for k in ('exp', 'stratum', 'tok', 'lm', 'lm_attack', 'hom', 'n_tables', 'seed', 'kind', 'order', 'rep', 'ipu', 'transcr', 'offset') if k in d] + \
               (['train'] if isinstance(d.get('train'), int) else [])
    done = set()
    for e in exp.split('+'):
        for fn in glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'results', 'raw', e, '*.jsonl')):
            for l in open(fn):
                try:
                    d = json.loads(l)
                except Exception:
                    continue
                if 'error' not in d: done.add(jkey(d))
    todo = [j for j in alljobs if jkey(j) not in done]
    mine = [j for i, j in enumerate(todo) if i % nsh == shard]
    print(f'{len(alljobs)} jobs, {len(done)} done, {len(todo)} todo', flush=True)
    print(f'{exp} shard {shard}/{nsh}: {len(mine)} jobs', flush=True)
    with Pool(procs) as pool, open(outf, 'a') as f:
        for i, r in enumerate(pool.imap_unordered(run_job, mine, chunksize=4)):
            f.write(json.dumps(r) + '\n'); f.flush()
            if i % 20 == 0: print(i, r.get('sec'), r.get('error', ''), flush=True)
