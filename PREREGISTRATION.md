# Pre-registration: calibrated decipherability tests on the Voynich manuscript

Committed **before** any real-manuscript (E1) sweep was run. Git history is the timestamp.
After this commit, changes to the decision rules are allowed only as a logged amendment at the end of this file.

## Question
For each cipher class C (a tokenisation of the EVA stream into cipher units, plus a many-to-one substitution of units into plaintext letters) and each candidate plaintext language L, does the Voynich text contain L-like structure that a fitted key **transfers to held-out text** better than surrogate texts do? The surrogates preserve the manuscript's own local statistics.

## Data
- ZL transliteration v3b (Zandbergen & Landini, 13 May 2025, CC0).
- Paragraph text only (`unit_type P`).
- Words containing `?` or rare glyphs are dropped. Uncertain spaces (`,`) count as word breaks.
- Strata:
  - Currier A and Currier B;
  - Davis hands 1–4.

## Method
- **Solver:** `src/hsolve.c`. Simulated annealing, 4 restarts × 1,000,000 proposals, then a greedy polish.
- **Plaintext model:** an order-4 character LM with interpolated absolute discounting. It is trained on 80% of a Bible text in L; spaces are removed, and abjad variants have vowels removed.
- **Blocks:** the key is fitted on the first 4,000 cipher units of the stream (TRAIN) and applied unchanged to the next 2,000 units (TEST).
- **Statistic:** `S = mean log P(char)` of the TEST decryption.
- **Tokenisations:**
  - `eva`: raw EVA characters;
  - `glyph`: EVA characters with ch/sh/cth/ckh/cph/cfh/ee/i-runs merged;
  - `bpe40`: 40 BPE merges over glyphs, i.e. multi-glyph chunks as verbose-cipher units;
  - `wh200`: the 200 most frequent word types kept whole, other words split into prefix and suffix (a Naibbe-class attack).
- **Nulls:** five surrogates each of the following kinds, built from the same stratum and tokenisation and solved identically:
  - order-1 Markov chain over units (word boundary included as a symbol);
  - order-2 Markov chain, the **primary null**;
  - order-3 Markov chain;
  - unit shuffle.

## Decision rules
1. **Effect.** `Δ_k = S_real − mean(S_surrogate,k)`. The z-score is computed against the surrogate standard deviation, pooled across LMs within each (stratum, tokenisation, k) cell, because five replicates per cell are too few for a stable standard deviation.
2. **Positive finding** for (C, L), requiring all of the following:
   - (a) `Δ_2 > 0` with one-sided p < 0.05 after Holm correction over all 624 (stratum × tokenisation × LM) tests, against the pooled surrogate distribution;
   - (b) `Δ_2` at least the 5th percentile of `Δ_2` for correctly keyed planted ciphers of the same class and length (P1/P2);
   - (c) it **replicates** in at least one other stratum written in the same Currier language;
   - (d) `Δ_2` for L exceeds the median `Δ_2` over all other LMs by more than the wrong-language margin seen in P1.
3. **Negative finding** ("class C with language L is disfavoured at the tested length"): (2a) fails **and** the P1/P2 power at the same class and length is at least 0.8. If power is below 0.8, the class is reported as **untestable at this length**, not as ruled out.
4. **Power** (P1/P2): the detection rate of planted ciphers. A plant counts as detected when its `S_real` exceeds all five order-2 surrogates and `Δ_2` is above the 95th percentile of `Δ_2` among surrogate-vs-surrogate comparisons.

## Not claimed in advance
No decipherment is expected. The deliverable is calibrated power curves plus whichever positive or negative findings the rules produce, all reported.

## Amendment 1 (before any E1 result existed; the sweeps queued earlier were cancelled before running)
The shared CI budget was cut to 3 concurrent jobs, so the compute was reduced:
- **Solver:** 3 restarts × 300,000 proposals. The temperature default is 0.1·N·n/units. At this setting, 80-homophone Latin is recovered at 4,000 units.
- **Primary analysis:** Currier A and B only.
- **Davis hands 1–4:** moved to a secondary experiment (E1H) with tokenisations glyph and wh200 and the order-2 null only.
- **Replicates per cell:** order-2 Markov × 5 (primary), order-1 × 2, order-3 × 2, shuffle × 1.
- **Decision rule 2(c):** "replicates in another stratum" now means the corresponding E1H hands.

## Amendment 2 (before any E1 result existed)
Pilot planted-cipher runs (P1 v0, kept in `results/raw/P1_v0/` for transparency) exposed two solver defects:
- **Degenerate keys.** A many-to-one key can collapse to a low-entropy plaintext that the 4-gram LM rates highly. This happened for every abjad-Latin case, real and surrogate alike.
- **Search failures** on 69–80-homophone ciphers at 2,000–4,000 units.

Fixes:
- **Frequency term (hsolve):** the fitted objective now adds −KLW · n · KL(plaintext letter frequencies ‖ language unigram distribution), with KLW = 1. The reported statistic S is unchanged: the pure LM mean log-probability on held-out text.
- **Iterations:** raised to 600,000.
- **Null-order sensitivity:** P1 now also includes order-1 and order-3 Markov nulls (3 replicates each).
- **E1H:** restricted to hands 1–3. Hands 4 and 5 have only 540 and 873 clean paragraph words, too few for a 4,000 + 2,000-unit block.

## Amendment 3 (power experiments only; no effect on E1 decision rules)
A 3M-iteration check showed that the 6-table Naibbe-class cipher with **oracle** segmentation is detectable at 20,000 units. At 600k iterations it is mostly missed, so that case is limited by search budget. Blind attacks stay undetected at 3M iterations.

New experiment P2S re-measures Naibbe-class power with the search budget scaled to the number of unit types: iterations = max(600,000, 7,500 × unit types in TRAIN). It covers oracle segmentation and the wh150p150 blind attack, 1 and 6 tables, 8,000 and 20,000 units, and 5 order-2 surrogates per cell.

E1 used a fixed 600k iterations. Its multi-unit tokenisations (bpe40, wh200) may therefore be under-searched, and they are reported with that caveat.

---
## Outcome (written after all sweeps; applies the rules above as written)

- **Rule 2 (positive finding).** Three E1 tests pass 2(a): B/wh200/hun, B/bpe40/grc and B/glyph/hun.
  - All three pass 2(b), because the 5th-percentile planted margin is negative.
  - All three fail 2(c), replication in hands 2 and 3 (E1H). Hungarian gives z = −0.9, −3.6, −0.3 and −7.3. Greek BPE was not testable in E1H, and Greek glyphs in hand 3 give z = 3.2 with Holm p = 0.096.
  - **No positive finding.**
  - E1H's single Holm survivor, H3/glyph/pol, also does not replicate: z = −0.57 in B and −1.11 in hand 2.
- **Rule 3 (negative findings).** For the glyph and EVA tokenisations at 4,000 + 2,000 units, P1 power (≥ 2,000 units, ≤ 40 homophones, order-2 null) is 0.83–1.0 for lat, ita, deu, ces and eng. These classes are **disfavoured**.
  - Power is 0.58–0.75 for heb, ara and lat_abj, so those are **untestable at this length**.
  - P1 did not measure power for the other 18 language models, so they are not classified.
  - bpe40 and wh200, the verbose classes, are **untestable**: P2 and P2S give blind-attack power ≤ 0.25.
- **Post-hoc, not pre-registered:**
  - the F1 re-solves, which show that the survivors came from single-solve luck;
  - the plaintext-ceiling diagnostic;
  - the finding that z computed from surrogate spread alone is overdispersed (sd 1.40 across 208 tests).

## Amendment 4 (power experiment; added after the outcome above, does not change it)
**P3** uses Greshko's own published Naibbe ciphertext as the planted control: Pliny, *Naturalis Historia* XVI, 34,764 tokens. The source is github.com/greshko/naibbe-cipher at commit b17f1ce, under an MIT-style licence; the Cryptologia paper is cited.
- **Oracle segmentation** comes from the published tables. 52,641 units, 396 unit types, 0 misaligned tokens.
- **Blind tokenisations:** wh150p150, wh200 and glyph, as used on the manuscript.
- **Design:** 8,000 and 20,000 TRAIN units; 2 disjoint blocks; search budget scaled to unit types (7,500 per type); 5 order-2 surrogates per cell.

## Amendment 5 (before any E1N result existed): a blind segmentation attack on Naibbe-class ciphers
**`seg2`** (`src/seg2.py`) is an unsupervised two-morph segmentation. Each word type is either kept whole or split into prefix + suffix, by hard-EM with an MDL cost of λ = 50 nats per new unit type.
- On Greshko's ciphertext it reproduces the true (oracle) segmentation for 84.7% of tokens. The fixed-rule tokenisers wh150p150 and wh200 manage 70% and 60%.
- λ was chosen on this Naibbe sample, so the P3 power estimate for seg2 is optimistic. The manuscript sample was not used for tuning.

**P3 extension:** tokenisation `seg2_50` is added to P3 (Greshko's ciphertext; 8,000 and 20,000 units; 2 blocks).

**E1N:** the `seg2_50` attack on the manuscript.
- **Strata:** Currier B (20,000 + 4,000 units) and Currier A (12,000 + 4,000).
- **Language models:** lat, ita, deu, ces, fra, spa, heb, lat_abj.
- **Per cell:** 3 real solves and 5 order-2 surrogates.

**E1N decision rules (fixed now):**
- **(i) Relevance.** E1N is interpreted only if seg2 detects Greshko's ciphertext at 20,000 units in at least one of 2 P3 blocks. Otherwise it is reported as uninformative.
- **(ii) Signal.** A cell signals when the *mean* z of its 3 real solves exceeds the Holm-corrected one-sided threshold over 16 cells (α = 0.05), using the cell's own surrogate standard deviation.
- **(iii) Decipherment-level fit.** A signalling cell additionally needs the mean held-out S of its real solves to reach the 5th percentile of genuine plaintext for that language (`results/lm_ceilings.json`).
- **Claims.** Only (ii) and (iii) together would be claimed as evidence for a Naibbe-class cipher in that language.

### Outcome of Amendment 5
- **P3, seg2_50:** Greshko's ciphertext is detected in 0 of 2 blocks at 20,000 units (real −2.831 and −2.777; surrogate maxima −2.690 and −2.699) and in 0 of 2 at 8,000.
- **Rule (i) fails**, so **E1N is uninformative** and is not interpreted.
- **For the record:** all 16 E1N cells have negative mean z (−0.8 to −13.1), and no cell approaches the plaintext ceiling.
