---
title: "What can substitution solvers tell us about the Voynich manuscript? Calibrated power, null order, and the invisibility of Naibbe-class verbose ciphers"
author: "voynich-testbench contributors (https://github.com/Frostbyrne/voynich-testbench)"
date: "7 December 2026 — preprint, v1.1"
---

# Abstract

Recent studies test cipher hypotheses for the Voynich manuscript (Beinecke MS 408) by comparing a substitution solver's fit on the real text with its fit on surrogate texts, and they report null results. We ask how much such nulls are worth.

**Design.** We run a pre-registered, fully reproducible pipeline on the ZL v3b transliteration:

- a homophonic solver whose key is fitted on one block and scored on a held-out block;
- Markov surrogate nulls of order 1–3;
- 26 plaintext language models;
- planted-cipher power analyses.

**Findings.**

1. *The order of the null decides the answer.*
   - Planted homophonic ciphers in five European languages (at least 1,000 units) are detected 50–100% of the time against order-2 surrogates.
   - Against order-3 surrogates detection falls to about 6%, which is chance, when the plaintext model has order 4.
2. *Naibbe-class verbose ciphers are invisible to blind attacks.*
   - We used Greshko's own published Naibbe ciphertext (34,764 tokens) as the planted control.
   - It is detected at 20,000 units when the true segmentation is supplied, and never (0 of 6) by segmentations one can actually apply to the manuscript.
3. *The manuscript shows no language signal.*
   - Three of 208 primary tests pass Holm correction. None replicates across scribal hands or under re-solving, and the "decryptions" are non-linguistic.
   - Where power is at least 0.8, glyph-level homophonic substitution of Latin, Italian, German, Czech or English is disfavoured.
4. *Line structure is unexplained.* No implemented generator reproduces the manuscript's line-position signatures on held-out folios: self-citation, table-and-grille, Naibbe-class, Markov, and natural-language plaintext. The misses run at z = +50 to +150.

# 1. Introduction

The manuscript's text has defeated a century of decipherment attempts. In 2025–2026 three things happened:

- Greshko (2025) showed that a verbose homophonic cipher, the Naibbe cipher, produces text with Voynich-like statistics from Latin or Italian.
- Two preprints ran substitution solvers with controls and reported nulls: Rozanova & Temerev (2026), using an order-3 glyph surrogate, and Zhang & Sheng (2026).

A null result is informative only relative to the test's power against the hypothesised cipher, at the manuscript's length and under the same null. We measure that power directly and then apply the calibrated test to the manuscript. Decision rules, the multiple-testing correction and the power requirements were committed to the repository before any manuscript sweep. All amendments are logged.

# 2. Data and methods

**Corpus.**

- ZL v3b (Zandbergen & Landini, 2025; CC0), parsed into a machine-readable corpus with Currier language, Davis (2020) hand, quire and illustration type for every line.
- Paragraph text only: Currier A has 11,231 clean words and Currier B 23,078; hands 1–3 have 10.5k–11.7k each.
- Plaintext models: order-4 character models, interpolated absolute discounting, spaces removed. They are trained on 80% of public-domain Bibles in 14 languages, plus vowelless variants. The remaining 20% supplies planted plaintext.

**Solver.**

- Simulated annealing over a many-to-one key (cipher unit → letter), followed by a greedy polish.
- The objective is LM log-likelihood minus *n*·KL(plaintext letter frequencies ‖ language unigram distribution). The KL term prevents degenerate low-entropy keys.
- The key is fitted on 4,000 units and applied unchanged to the next 2,000.
- The statistic *S* is held-out mean log *P* per character.

**Cipher classes (tokenisations).**

- `eva`: raw EVA characters.
- `glyph`: ch, sh, benched gallows and i-runs merged.
- `bpe40`: 40 BPE merges, giving multi-glyph verbose units.
- `wh200`: the 200 most frequent word types kept whole, other words split at a learned prefix boundary (a Naibbe-class attack).

**Nulls.** Every null is tokenised and solved exactly like the real text:

- Markov chains of order 1, 2 or 3 over the unit stream, with word boundary as a symbol;
- a unit shuffle.

**Power experiments.**

- **P1:** planted homophonic ciphers of held-out text; 8 languages; simple, 40 or 80 homophones; 500–8,000 units; nulls of order 1–3.
- **P2 and P2S:** Naibbe-class ciphers with synthetic tables (1, 2 or 6 tables), under oracle and blind segmentation.
- **P3:** Greshko's published Naibbe ciphertext. The oracle segmentation is rebuilt from his tables, with 0 misaligned tokens.
- **Detection criterion:** the real score exceeds all five order-2 surrogates, and the margin exceeds the 95th percentile of surrogate-versus-surrogate margins.

# 3. Results

**Power and null order (P1).**

| cipher | units | order-1 null | order-2 null | order-3 null |
|---|---|---|---|---|
| simple | 2,000 | 88% | 69% | 0% |
| simple | 4,000 | 88% | 69% | 12% |
| 40 homophones | 4,000 | 81% | 75% | 6% |
| 80 homophones | 4,000 | 81% | 69% | 6% |

These rates are pooled over 8 languages. At 2,000 units or more with up to 40 homophones, power against the order-2 null is:

- 0.83–1.0 for Latin, Italian, German, Czech and English;
- 0.58–0.75 for Hebrew, Arabic and vowelless Latin.

The mechanism: an order-*k* surrogate of a substitution cipher is itself a substitution of a text that preserves (*k*+1)-grams. An order-(*k*+1) model therefore cannot tell it from the real text.

**Naibbe (P2, P2S, P3).** Greshko's published ciphertext, with the search budget scaled to the unit count (up to 14M proposals):

| attack | 8,000 units | 20,000 units |
|---|---|---|
| oracle segmentation | 0/2 | 2/2 |
| blind: top-150 words + 150 prefixes | 0/2 | 0/2 |
| blind: top-200 words + halves | 0/2 | 0/2 |
| blind: glyphs | 0/2 | 0/2 |

Even when detected, the oracle decryption reaches only *S* ≈ −2.48, against −1.89 for genuine Latin. Synthetic Naibbe-class tables behave the same way.

We also tried a smarter blind attack: an unsupervised MDL two-morph segmentation that reproduces 84.7% of the true segmentation. It still fails to detect the cipher (0 of 2 blocks at 20,000 units), so its pre-registered application to the manuscript is uninformative by rule.

**The manuscript (E1, E1H, F1).**

- Three of the 208 primary tests pass Holm: Currier B with Hungarian under word/half tokenisation (z = 5.9), Greek under BPE (4.3), and Hungarian under glyphs (3.5).
- **No replication.** None replicates in the Currier-B scribal hands: Hungarian gives z from −0.3 to −7.3.
- **Re-solving.** Re-solving the identical setting with fresh solver seeds gives z = −1.1, −0.4 and −2.0 for the top cell.
- **Not a decipherment.** The decryptions are low-entropy letter loops ("telo s teks ttes ttte le tetes…"). They score 0.4–1.8 nats per character below genuine plaintext.
- **Overdispersion.** The surrogate-based z is overdispersed: sd 1.40 across tests, with symmetric tails reaching −5.2. Single real solves carry variance that the surrogate spread omits.
- **Residual.** One weak residual remains: Greek with BPE chunks, mean z +1.2 over 18 re-solves, against +0.2 for control languages. It is reported, not claimed.

**Generation hypotheses (E3).** Fitted on odd folios and tested on even folios, with 30 replicates and Holm correction within each generator, every implemented generator fails all four line-position signatures in both Currier languages:

- self-citation, table-and-grille and Naibbe-class fail 13–15 of the 17 signatures;
- the line-initial glyph KL is 0.60 bits in A and 1.03 in B, against about 0.02 for the generators;
- a paragraph bootstrap of the real text passes them (|z| < 1).

# 4. Discussion and limitations

**What the evidence supports.** Calibrated solver-versus-surrogate tests are informative only for simple to moderately homophonic glyph-level substitution of well-modelled alphabetic languages. Within that domain, the manuscript shows no signal.

**What it does not cover:**

- Hebrew, Arabic and vowelless plaintexts, which are underpowered;
- verbose ciphers of the Naibbe class, which are invisible without the segmentation;
- transposition, nulls, abbreviation and keys that change along the text.

**Recommendations for future work:**

- report power at the null order actually used;
- run several real solves per cell;
- test verbose hypotheses with segmentation-aware attacks.

**Limitations of this study:**

- our generators are reimplementations;
- the plaintext models are Bible-trained;
- the power estimates use small numbers of seeds per cell (2–4).

**Reproducibility.** Code, raw per-solve JSONL and the pre-registration are at https://github.com/Frostbyrne/voynich-testbench.

# References

- Bowern, C. & Lindemann, L. (2021). The linguistics of the Voynich Manuscript. *Annual Review of Linguistics* 7.
- Davis, L. F. (2020). How many glyphs and how many scribes? *Manuscript Studies* 5(1).
- Greshko, M. A. (2025). The Naibbe cipher. *Cryptologia*. doi:10.1080/01611194.2025.2566408
- Rozanova, L. & Temerev, A. (2026). A Glyph Is Not a Letter, a Token Is Not a Word, a Space Is Not a Space. arXiv:2608.17096
- Rugg, G. (2004). An elegant hoax? *Cryptologia* 28(1).
- Timm, T. & Schinner, A. (2020). A possible generating algorithm of the Voynich manuscript. *Cryptologia* 44(1).
- Zandbergen, R. & Landini, G. ZL transliteration v3b. voynich.nu
- Zhang, X. & Sheng, V. S. (2026). Can Statistics Tell Whether an Undeciphered Text Is Language? arXiv:2610.34499
