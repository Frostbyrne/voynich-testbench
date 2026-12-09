# voynich-testbench

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25011774.svg)](https://doi.org/10.5281/zenodo.25011774)

**Calibrated, pre-registered decipherability tests on the Voynich manuscript (Beinecke MS 408).**
Write-up: https://frostbyrne.github.io/voynich-testbench/ · Preprint (PDF): https://frostbyrne.github.io/voynich-testbench/voynich-testbench-preprint.pdf

## Headline results

1. **The order of the null decides the answer.**
   - The test compares a substitution solver's held-out score on the real text against Markov surrogates of the cipher stream.
   - Planted ciphers in five European languages, from simple substitution up to 80 homophones, at 1,000 or more units are detected 56–94% of the time against an order-1 null and 50–100% against order-2.
   - Against an **order-3** null, detection falls to about 6%, which is chance, even for simple substitution, when the scoring model is an order-4 character LM.
   - Surrogate-null studies must therefore report planted-cipher power at their own null order.
2. **Naibbe-class verbose ciphers can't be found by blind solver attacks.**
   - This class follows Greshko 2025: each letter becomes a whole word or half of a prefix+suffix pair, with six homophone tables.
   - With six tables, no blind segmentation of planted ciphertext detected anything at any length up to 20,000 units, even with a 3M-iteration search.
   - Even when the true segmentation is supplied and the search budget is scaled to the unit count, detection is only about 50% at 20,000 units.
   - **Greshko's own published Naibbe ciphertext** (Pliny, 34,764 tokens) behaves the same way. Oracle segmentation detects it at 20,000 units in 2 of 2 blocks; every blind attack fails (0 of 6 at that length) despite up to 14M proposals.
   - An unsupervised MDL segmentation (`src/seg2.py`) that recovers 85% of Naibbe's true segmentation **still** fails to detect it (0 of 2 blocks), so the matching pre-registered manuscript test (E1N) is uninformative by rule.
   - So the main obstacle is segmentation, not the homophones.
3. **The manuscript itself shows no language-specific signal.**
   - Three of the 208 pre-registered primary tests (2 strata × 4 tokenisations × 26 language models) pass Holm correction.
   - All three fail the other pre-registered criteria. They do not replicate across scribal hands, and the "decryptions" are non-linguistic letter loops scoring far below genuine plaintext.
   - The test statistic is overdispersed (sd 1.40), with a negative tail as extreme as the positive one.
   - Re-solving the identical settings (post-hoc F1) turns the top result (z = +5.9) into z = −1.1, −0.4 and −2.0. One weak residual (Greek, BPE chunks, mean z +1.2) is flagged for others to check.
   - Where power is at least 0.8, glyph- and EVA-level homophonic substitution of Latin, Italian, German, Czech and English Bible-like text is disfavoured.
   - Hebrew, Arabic and vowelless plaintexts (power 0.58–0.75), and verbose ciphers, are **not testable** with this method.
4. **Line structure is unexplained.**
   - None of the following reproduces the manuscript's line-position effects on held-out folios (z = +50 to +150): self-citation, table-and-grille, Naibbe-class cipher, character Markov chains, or Latin, Italian, German and Hebrew plaintext.
   - Bootstrapped real text does reproduce them (|z| < 1).

No decipherment is claimed. Every negative result comes with the power that makes it meaningful, or the lack of power that makes it uninformative.

## What's here

| path | content |
|---|---|
| `data/zl_lines.jsonl` | Clean machine-readable corpus from the ZL v3b transliteration (CC0), one record per line with Currier language, Davis hand, quire and illustration type. See `data/README.md` |
| `src/hsolve.c` | Fast homophonic / many-to-one substitution solver (simulated annealing plus greedy polish), with held-out scoring and an optional null letter |
| `src/units.py` | Tokenisations (EVA, glyph, BPE chunks, word/half), Markov and shuffle surrogates, planted homophonic and Naibbe-class ciphers |
| `src/jobs.py`, `src/worker.py` | Experiment grids and the resumable sharded runner (GitHub Actions: `.github/workflows/sweep.yml`) |
| `src/analyze.py` | Power curves, E1 tests, Holm correction, plaintext-ceiling diagnostic |
| `src/e3_*.py` | Joint-signature benchmark (17 signatures) of generation hypotheses, odd/even folio held-out split |
| `PREREGISTRATION.md` | Decision rules committed before the real-manuscript sweep, plus three logged amendments |
| `results/` | Raw JSONL for every solve, summaries, E3 tables. `results/raw/archive_buggy_cache/` keeps an invalidated run for transparency |

## Experiments

| id | what | jobs |
|---|---|---|
| P1 | Power: planted homophonic ciphers (8 languages, simple/40/80 homophones, 500–8,000 units), order-1/2/3 nulls, wrong-language control | 3,120 |
| P2 / P2S | Power: planted Naibbe-class ciphers (1/2/6 tables), oracle vs blind segmentation; P2S scales the search budget | 864 + 192 |
| P3 | Power: Greshko's actual Naibbe ciphertext, oracle vs blind segmentation (incl. seg2) | 120 |
| E1N | Manuscript: blind MDL segmentation attack (Amendment 5); uninformative by rule (i) | 128 |
| E1 | Manuscript: Currier A/B × {eva, glyph, bpe40, wh200} × 26 LMs, Markov order-1/2/3 and shuffle nulls | 2,288 |
| E1H | Manuscript: Davis hands 1–3 × {glyph, wh200} × 26 LMs | 936 |
| F1 | Post-hoc robustness of the three Holm survivors (solver seed, block position, ZL vs Takahashi) | 468 |
| E3 | Generation hypotheses vs 17 held-out signatures, 30 replicates | — |

## Reproduce

```bash
scripts/build_data.sh                          # parse ZL, fetch Bible corpora (eBible.org), build LMs, compile solver
python3 -I src/worker.py P1 0 1 4 out.jsonl    # any of E1, E1H, P1, P2, P2S, F1; shard i of n with k processes
python3 -I src/analyze.py results/raw results
python3 -I src/e3_signatures.py --reps 30
python3 -I src/build_site.py                   # regenerate docs/index.html
```

## Prior art this builds on

- Greshko 2025 (*Cryptologia*), the Naibbe cipher.
- Rozanova & Temerev 2026 (arXiv:2608.17096), solver vs order-3 Markov surrogate.
- Zhang & Sheng 2026 (arXiv:2610.34499), calibrated solver tests.
- Timm & Schinner 2020, self-citation.
- Rugg 2004, table and grille.
- Bowern & Lindemann 2021.
- Davis 2020, scribal hands.

This project adds what those studies did not report: power as a function of length and null order, Naibbe-class planted controls with oracle vs blind segmentation, stratification by hand, and a cross-generator held-out signature benchmark.

## Licence

Code: MIT. ZL transliteration: CC0 (R. Zandbergen, G. Landini). Bible corpora are not redistributed; `build_data.sh` fetches them from eBible.org.
