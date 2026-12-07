"""Run hsolve on (train, test) unit sequences; return parsed JSON."""
import subprocess, tempfile, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
HSOLVE = os.path.join(HERE, 'hsolve')
LMDIR = os.path.join(HERE, '..', 'data', 'lm')

def encode(train_words, test_words):
    vocab = {}
    def ids(ws):
        return [vocab.setdefault(u, len(vocab)) for w in ws for u in w]
    a = ids(train_words); b = ids(test_words)
    return a, b, vocab

def solve(train_words, test_words, lm, restarts=4, iters=200000, seed=1, keyout=None):
    a, b, vocab = encode(train_words, test_words)
    with tempfile.TemporaryDirectory() as d:
        fa, fb = os.path.join(d, 'a'), os.path.join(d, 'b')
        open(fa, 'w').write(' '.join(map(str, a)))
        open(fb, 'w').write(' '.join(map(str, b)))
        args = [HSOLVE, os.path.join(LMDIR, lm + '.bin'), fa, fb, str(restarts), str(iters), str(seed)]
        if keyout: args.append(keyout)
        r = subprocess.run(args, capture_output=True, text=True, check=True)
    res = json.loads(r.stdout.replace('-nan', 'NaN').replace('nan', 'NaN').replace('inf', 'Infinity'))
    res['vocab'] = len(vocab)
    return res

def split_words(words, n_train, n_test):
    """Take consecutive units: first n_train units train, next n_test test."""
    tr, te, c = [], [], 0
    for w in words:
        if c < n_train: tr.append(w)
        elif c < n_train + n_test: te.append(w)
        else: break
        c += len(w)
    return tr, te
