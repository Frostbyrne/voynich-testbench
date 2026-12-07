# E3: joint-signature benchmark of generation hypotheses (draft README section)

**Status:** quick local run, 10 replicates per generator and 2 fit replicates per grid point, seed 0
(`nice -n 19 python3 -I src/e3_signatures.py --reps 10`, about 8 min on one core, under 200 MB RSS).
Treat the numbers as preliminary until the heavy run (`--reps 30` or more) is done. Full tables are in
`E3_summary.md` and the raw values (every replicate) are in `e3_results.json`.

## Design

- **Strata.** Currier A and Currier B paragraph text (`unit_type == 'P'`, ZL v3b, words containing
  `?`/`*` dropped). Folios are numbered by their order of first appearance in `data/zl_lines.jsonl`.
  Odd positions go to TRAIN and even positions to TEST. A: 5,688 / 5,543 tokens. B: 11,856 / 11,222 tokens.
- **Generators** are fitted on TRAIN only. Each replicate has TEST's exact line structure: same number of
  lines, same words per line, same paragraph-start flags. `train_boot` is the exception (see below).
- **Signatures.** There are 17 (listed in `E3_summary.md`; code in `src/e3_sigs.py`). All are plug-in
  estimators, so they depend on sample size. That is why every comparison uses matched sizes, and TTR and
  hapax fraction are measured at exactly n = min(10,000, TEST tokens).
- **Test.** For each generator and signature: z = (TEST - replicate mean) / replicate sd. The reported p-values are:
  - an empirical rank p (it cannot go below 2/(R+1), so it can never reject at R = 10 or 30);
  - a Gaussian predictive p, t = |x - mean| / (sd * sqrt(1 + 1/R)) with R-1 df.

  Within each generator, a Holm correction is applied to the predictive p over the 17 signatures (alpha 0.05).
  A **failure** means Holm-adjusted p < 0.05. This assumes replicate values are roughly normal. With
  R = 10 that is only a rough check: a failure needs |z| of about 4-5 or more. The |z| values below are
  mostly much larger than that.
- **Parameter fitting** (self-citation and Rugg only) is a grid search on TRAIN. It minimises
  sum_k ((sig_k(gen) - sig_k(TRAIN)) / s_k)^2 over 9 "unigram/character-level" signatures (word-length mean/sd,
  TTR, hapax, Zipf, h1, h2, identical and Levenshtein-1 adjacent pairs). Here s_k is the sd of a TRAIN
  paragraph bootstrap. Line-position, edge-coupling and long-range signatures were **not** used in
  fitting, so they are out-of-sample in the strong sense.

## Results (quick run, R = 10)

Number of failed signatures out of 17 (Holm, alpha 0.05):

| generator | A | B | signatures it reproduces (both strata, \|z\| small) |
|---|---:|---:|---|
| train_boot (reference) | 3 | 2 | everything except TTR / hapax / JSD (artifact, see caveats) |
| selfcite (Timm & Schinner, reimpl.) | 13 | 14 | word-length mean/sd, edge MI across lines; identical-pair rate in A |
| rugg (table & grille) | 14 | 14 | word-length mean (sd in A), edge MI across lines |
| naibbe_lat (Naibbe-class) | 12 | 13 | Zipf slope, h2, word-length sd, edge MI across lines |
| naibbe_ita | 13 | 13 | as naibbe_lat |
| markov3 (char order-3) | 8 | 12 | h1, h2 (by construction), word MI, within-line edge MI, Zipf, word-length mean |
| lat / ita / deu / heb plaintext | 10-14 | 12-14 | vocabulary measures (TTR, hapax, Zipf, JSD) roughly |
| lat_subst (sanity) | 11 | 12 | identical to `lat` on all 16 label-free signatures. Only `gallows_pf` differs, as expected |

### What every generator fails

The **line-position signatures** fail for every generator, in both strata, with no exceptions. These are:
KL of the word-initial glyph for line-initial words, KL of the word-final glyph for line-final words,
first-word length excess, and the p/f-gallows excess in paragraph-first lines. The z-scores are mostly
+40 to +400. `train_boot` reproduces them easily (|z| < 3). Real Voynich lines carry strong positional
structure: line-initial KL is 0.60 bits (A) and 1.03 bits (B), against about 0.01-0.02 bits for every
generator. None of the generators as implemented produces this, because none of them models the line as
a unit. This is the clearest result of E3. Any generation hypothesis has to add an explicit line-level
mechanism to pass it.

### Per generator

- **Self-citation (Timm & Schinner 2020, our reimplementation).** It matches word length but fails on these:
  - Character entropy is too high (h1 2.42 vs 2.14 in A), because group substitutions create character
    contexts that do not occur in real text.
  - The Zipf slope is too shallow (-0.77 vs -0.97) and the hapax fraction too low (0.51 vs 0.71).
  - Adjacent-word coupling is too weak (within-line edge MI 0.03 vs 0.16).
  - Levenshtein-1 adjacent pairs are about **half** the real rate (0.022 vs 0.041). The generator is built
    around this feature, yet it falls short.

  The grid search went to the edge of its grid in both strata: largest window (80) and largest re-seed
  probability (0.35). The fit therefore prefers *less* local self-citation and more resampling of TRAIN
  words. This argues against our reimplementation, not necessarily against the original algorithm,
  whose exact modification rules and parameters we did not reproduce.
- **Rugg table & grille.** Word length is fine. The vocabulary distribution is wrong: the Zipf slope is far
  too shallow, there are too few hapaxes, and character entropy is too high. That is expected when the
  three components are drawn independently, because it breaks prefix-midfix-suffix dependencies. Word
  bigram MI is too high because the grille moves deterministically. The identical-pair rate is far too low.
- **Naibbe-class verbose cipher.** Character-level statistics (h2, Zipf) are close. However:
  - The vocabulary is far too small (TTR 0.18 vs 0.35 in A, 0.12 vs 0.27 in B).
  - Word bigram MI is too low.
  - Edge MI between adjacent words is far too low (0.02 vs 0.16 in A, 0.01 vs 0.26 in B). Real Voynich
    words "know" their neighbour's first and last glyph. The cipher's tables do not.
- **Character order-3 Markov.** It is the best non-reference generator, as expected for a model trained
  directly on the transliteration. It reproduces character entropy, word MI and within-line edge coupling.
  It fails on:
  - Word-length sd: too high, because it has no word-length control.
  - Repetition rates: too few identical and Levenshtein-1 neighbours.
  - Long-range JSD: real text is more heterogeneous between its halves than a stationary model.
  - Across-line edge MI: too high, because the Markov stream runs straight across line breaks while real
    lines are partly decoupled.
  - All line-position effects.
- **Natural languages** (Latin, Italian, German, Hebrew cut into Voynich line lengths) are roughly right on
  vocabulary richness. They fail badly on character conditional entropy, which is much higher than the VMS
  (the known low-h2 anomaly). They also fail on repetition rates, which are lower than the VMS, and on all
  line-position effects. **Latin under substitution** gives exactly the same replicates as Latin on all
  16 label-free signatures, which confirms that the pipeline is label-invariant where it should be.
  `gallows_pf` counts the literal glyphs p/f, so it is label-dependent by design.

## Caveats

1. **The Naibbe tables are synthetic Naibbe-class tables** (`units.naibbe_plant`). They are built from TRAIN
   word types and affixes using Greshko-style unigram/bigram chunking and table ratios. They are *not*
   Greshko's (2025) published tables. A faithful reproduction could do better, especially on TTR.
2. **Self-citation and Rugg are our own reimplementations** with small grids and simple rules. Self-citation
   uses glyph groups {o,a,y}, {e,ee}, {k,t,p,f}, {d,s,l,r}, {ch,sh}, the bench gallows, and the
   {in,iin,iiin} and {ir,iir} groups, plus prefix and suffix swaps. Rugg uses a learned affix
   decomposition and independent cell filling. Neither is the authors' code, and the self-citation fit
   sits at the edge of its grid. Read failures as "this implementation fails", not as a refutation of the
   hypothesis class.
3. **The `train_boot` failures on TTR, hapax and JSD are largely an artifact.** TRAIN is about the same
   size as TEST, so bootstrapping paragraphs *with replacement* duplicates paragraphs, which lowers TTR and
   the hapax fraction and changes JSD. Real TEST therefore looks "too rich" (z of +5 to +7). Part of it
   may also be genuine TRAIN/TEST heterogeneity between sections. Use these three signatures with caution.
   All other signatures pass for `train_boot` with |z| < 4.
4. **Predictive p-values assume normal replicates and use R = 10.** The empirical rank p cannot reach
   significance at this R, so failures rest on the Gaussian predictive p. Run with `--reps 30` or more
   for the record. The sd estimates still come from few replicates.
5. **Plug-in estimators** (entropies, MI, JSD) are biased. They are comparable only because sizes are
   matched. Do not compare these values across strata or with literature values.
6. The **p/f gallows signature** uses the literal letters p and f in natural-language controls, and
   the Hebrew corpus (Hebrew script) contains neither. It is meaningful only for EVA text.
7. The odd/even folio split interleaves sections, so TEST is drawn from the same mix of sections as
   TRAIN. A section-held-out split would be a harder test.
