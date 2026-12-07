"""Build the GitHub Pages write-up (docs/index.html) from results/summary.json
and results/e3/e3_results.json.  Charts are hand-built inline SVG (no deps).
Palette: validated reference categorical slots 1-3 (blue, orange, aqua)."""
import json, os, html, math

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
S = json.load(open(os.path.join(ROOT, 'results', 'summary.json')))
E3 = json.load(open(os.path.join(ROOT, 'results', 'e3', 'e3_results.json')))
SER = ['var(--s1)', 'var(--s2)', 'var(--s3)']

def line_chart(series, xs, title, ylab, xlab='cipher units in TRAIN block (log scale)', ymin=0, ymax=1, yfmt='{:.0%}', ref=None):
    """series: list of (label, [y per x]); xs: numeric x values (log scale)."""
    W, H, L, R, T, B = 640, 320, 56, 150, 40, 46
    lx = [math.log(x) for x in xs]
    X = lambda v: L + (math.log(v) - lx[0]) / (lx[-1] - lx[0]) * (W - L - R)
    Y = lambda v: T + (1 - (v - ymin) / (ymax - ymin)) * (H - T - B)
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(title)}" class="chart">']
    for i in range(6):
        v = ymin + i * (ymax - ymin) / 5
        o.append(f'<line x1="{L}" x2="{W-R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="grid"/>')
        o.append(f'<text x="{L-6}" y="{Y(v)+4:.1f}" class="tick" text-anchor="end">{yfmt.format(v)}</text>')
    for x in xs:
        o.append(f'<text x="{X(x):.1f}" y="{H-B+16}" class="tick" text-anchor="middle">{x:,}</text>')
    o.append(f'<text x="{(L+W-R)/2}" y="{H-8}" class="axl" text-anchor="middle">{xlab}</text>')
    o.append(f'<text x="14" y="{(T+H-B)/2}" class="axl" text-anchor="middle" transform="rotate(-90 14 {(T+H-B)/2})">{ylab}</text>')
    if ref is not None:
        o.append(f'<line x1="{L}" x2="{W-R}" y1="{Y(ref):.1f}" y2="{Y(ref):.1f}" class="ref"/>')
        o.append(f'<text x="{L+4}" y="{Y(ref)-5:.1f}" class="tick">{yfmt.format(ref)} power target</text>')
    # legend row (always present for >= 2 series)
    lx0 = L
    for si, (lab, ys) in enumerate(series):
        o.append(f'<rect x="{lx0}" y="10" width="12" height="12" rx="3" fill="{SER[si]}"/>')
        o.append(f'<text x="{lx0+17}" y="20" class="dlab">{html.escape(lab)}</text>')
        lx0 += 30 + 7 * len(lab)
    ends = []
    for si, (lab, ys) in enumerate(series):
        pts = [(X(x), Y(y)) for x, y in zip(xs, ys) if y is not None]
        o.append(f'<polyline fill="none" stroke="{SER[si]}" stroke-width="2" points="' + ' '.join(f'{a:.1f},{b:.1f}' for a, b in pts) + '"/>')
        for (a, b), x, y in zip(pts, xs, ys):
            o.append(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="4.5" fill="{SER[si]}" stroke="var(--surface)" stroke-width="2"><title>{html.escape(lab)} · {x:,} units: {yfmt.format(y)}</title></circle>')
        ends.append([pts[-1][1], pts[-1][0], lab])
    # de-collide end labels (min 15px apart)
    ends.sort()
    for i in range(1, len(ends)):
        if ends[i][0] - ends[i-1][0] < 15: ends[i][0] = ends[i-1][0] + 15
    for yy, xx, lab in ends:
        o.append(f'<text x="{xx+9:.1f}" y="{yy+4:.1f}" class="dlab">{html.escape(lab)}</text>')
    o.append('</svg>')
    # table view
    o.append('<details><summary class="small">Data table</summary>' + table(['series'] + [f'{x:,}' for x in xs],
             [[lab] + [yfmt.format(y) if y is not None else '–' for y in ys] for lab, ys in series]) + '</details>')
    return '\n'.join(o)

def table(head, rows):
    s = '<table><thead><tr>' + ''.join(f'<th>{html.escape(h)}</th>' for h in head) + '</tr></thead><tbody>'
    for r in rows:
        s += '<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>'
    return s + '</tbody></table>'

def pw(key, hom, n):
    v = S.get(key, {}).get(json.dumps([hom, n]))
    return v['power'] if v else None

LENS = [500, 1000, 2000, 4000, 8000]
HOMS = [('simple', 'simple substitution'), ('40', '40 homophones'), ('80', '80 homophones')]

def fig_power(key, title):
    return line_chart([(lab, [pw(key, h, n) for n in LENS]) for h, lab in HOMS], LENS, title, 'detection rate (power)', ref=0.8)

def fig_nullorder():
    rows = []
    for h, lab in HOMS:
        for n in (2000, 4000):
            rows.append([lab, f'{n:,}'] + [f'{pw(k, h, n):.0%}' if pw(k, h, n) is not None else '–'
                         for k in ('P1_power_by_hom_len_null1', 'P1_power_by_hom_len', 'P1_power_by_hom_len_null3')])
    return table(['cipher', 'TRAIN units', 'order-1 null', 'order-2 null (primary)', 'order-3 null'], rows)

def fig_p2():
    rows = []
    P = S.get('P2_power', {})
    for nt in (1, 2, 6):
        for tok, lab in (('oracle', 'oracle segmentation'), ('wh150', 'blind: top-150 words + halves'),
                         ('wh150p150', 'blind: top-150 + 150 prefixes'), ('glyph', 'blind: glyphs')):
            r = [str(nt), lab]
            for n in (2000, 8000, 20000):
                v = P.get(json.dumps([nt, tok, n]))
                r.append(f"{v['power']:.0%} (Δ {v['delta_median']:+.2f})" if v else '–')
            rows.append(r)
    return table(['tables', 'attack', '2,000 units', '8,000 units', '20,000 units'], rows)

def fig_p2s():
    P = S.get('P2S_power', {}); rows = []
    for nt in (1, 6):
        for tok, lab in (('oracle', 'oracle segmentation'), ('wh150p150', 'blind: top-150 + 150 prefixes')):
            r = [str(nt), lab]
            for n in (8000, 20000):
                v = P.get(json.dumps([nt, tok, n]))
                r.append(f"{v['power']:.0%} (Δ {v['delta_median']:+.2f})" if v else '–')
            rows.append(r)
    return table(['tables', 'attack', '8,000 units', '20,000 units'], rows)

def fig_p3():
    P = S.get('P3_power', {}); rows = []
    for tok, lab in (('oracle', 'oracle segmentation (published tables)'), ('wh150p150', 'blind: top-150 + 150 prefixes'),
                     ('wh200', 'blind: top-200 words + halves'), ('glyph', 'blind: glyphs')):
        r = [lab]
        for n in (8000, 20000):
            v = P.get(json.dumps([tok, n]))
            r.append(f"{v['power']*v['n']:.0f}/{v['n']} (Δ {v['delta_median']:+.2f})" if v else '–')
        rows.append(r)
    return table(['attack', '8,000 units', '20,000 units'], rows)

def fig_f1():
    import statistics as st_
    g = {}
    for f in S.get('F1', []):
        tgt = (f['tok'], f['lm']) in (('wh200', 'hun'), ('bpe40', 'grc'), ('glyph', 'hun'))
        k = (f['tok'], f['lm'] if tgt else 'controls (lat, ita, deu)')
        g.setdefault(k, []).extend(f['z'])
    rows = [[k[0], k[1], str(len(v)), f'{st_.mean(v):+.2f}', f'{min(v):+.1f} … {max(v):+.1f}'] for k, v in sorted(g.items())]
    return table(['tokenisation', 'LM', 'solves', 'mean z', 'range'], rows)

def e1_section(key):
    T = [t for t in S.get(key, []) if t['null'] == 'markov2']
    if not T:
        return '<p><em>pending</em></p>'
    T.sort(key=lambda t: -t['z'])
    n = len(T); sig = [t for t in T if t.get('p_holm', 1) < 0.05]
    top = T[:12]
    rows = [[t['stratum'], t['tok'], t['lm'], f"{t['S_real']:.3f}", f"{t['S_null_mean']:.3f}", f"{t['delta']:+.3f}",
             f"{t['z']:+.2f}", f"{t.get('p_holm', float('nan')):.3g}", f"{t.get('ceiling', float('nan')):.2f}"] for t in top]
    return (f'<p>{n} primary tests (stratum × tokenisation × language model, order-2 Markov null). '
            f'<strong>{len(sig)} survive{"s" if len(sig) == 1 else ""} Holm correction at α = 0.05.</strong> The 12 largest z-scores:</p>'
            + table(['stratum', 'tokenisation', 'LM', 'S real', 'S null (mean)', 'Δ', 'z', 'p (Holm)', 'genuine-plaintext S'], rows))

NICE = {'train_boot': 'real TRAIN text, paragraph bootstrap (reference)', 'selfcite': 'self-citation (Timm & Schinner style)',
        'rugg': 'table-and-grille (Rugg style)', 'naibbe_lat': 'Naibbe-class cipher, Latin plaintext',
        'naibbe_ita': 'Naibbe-class cipher, Italian plaintext', 'markov3': 'character order-3 Markov',
        'lat': 'Latin plaintext', 'ita': 'Italian plaintext', 'deu': 'German plaintext', 'heb': 'Hebrew plaintext',
        'lat_subst': 'Latin, monoalphabetic substitution'}

def e3_section():
    st = E3['strata']; rows = []
    for g in st['A']['generators']:
        r = [NICE.get(g, g)]
        for s_ in ('A', 'B'):
            G = st[s_]['generators'][g]
            r.append(f"{G['summary']['n_fail']}/17")
        for s_ in ('A', 'B'):
            r.append(f"{st[s_]['generators'][g]['signatures']['kl_line_init']['z']:+.1f}")
        rows.append(r)
    return table(['generator', 'fails (A)', 'fails (B)', 'z line-initial glyph KL (A)', 'z (B)'], rows)

TEMPLATE = open(os.path.join(ROOT, 'site', 'template.html')).read().replace('{{BODY}}', open(os.path.join(ROOT, 'site', 'body.html')).read())
page = (TEMPLATE
        .replace('{{FIG_POWER}}', fig_power('P1_power_by_hom_len', 'Power vs length, order-2 null'))
        .replace('{{TABLE_NULLORDER}}', fig_nullorder())
        .replace('{{TABLE_P2}}', fig_p2())
        .replace('{{TABLE_P2S}}', fig_p2s())
        .replace('{{TABLE_F1}}', fig_f1())
        .replace('{{TABLE_P3}}', fig_p3())
        .replace('{{E1}}', e1_section('E1'))
        .replace('{{E1H}}', e1_section('E1H'))
        .replace('{{E3}}', e3_section()))
os.makedirs(os.path.join(ROOT, 'docs'), exist_ok=True)
open(os.path.join(ROOT, 'docs', 'index.html'), 'w').write(page)
print('wrote docs/index.html', len(page))
