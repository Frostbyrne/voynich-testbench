# Outreach log

The rule for this log: only verified results are shared, with one post per venue and no hype.

## Done (by the agent)
| date | what | where | status |
|---|---|---|---|
| 2026-12-07 | Public repo with description, topics, README headline, CITATION.cff, MIT licence | https://github.com/Frostbyrne/voynich-testbench | done |
| 2026-12-07 | Question issue on prior-work repo (order-3 null power) | https://github.com/lrozanova/voynich-units/issues/1 | open |
| 2026-12-07 | Correction issue: the "word = letter" control is not Naibbe; real Naibbe output evades blind attacks (P3 evidence) | https://github.com/Tessio22/voynich-statistical-tests/issues/1 | open |
| 2026-12-07 | FYI to the Naibbe cipher author: his ciphertext used as a planted control (cited per licence); solver nulls do not rule Naibbe out | https://github.com/greshko/naibbe-cipher/issues/1 | open |
| 2026-12-07 | Software Heritage "save code now" request (anonymous API) | https://archive.softwareheritage.org/ | HTTP 400 (the API appears to need auth now); not retried |
| 2026-12-07 | GitHub Pages write-up | https://frostbyrne.github.io/voynich-testbench/ | done |
| 2026-12-07 | Tagged release v1.0.0, then v1.1.0 (adds P3, Greshko's actual Naibbe ciphertext) | https://github.com/Frostbyrne/voynich-testbench/releases | done |

## Drafted (needs a human account; not filed)

### 1. voynich.ninja forum, "Analysis of the text" board
- **URL:** https://www.voynich.ninja/forum-58.html (posting needs a registered account)
- **Title:** Calibrated power of solver-vs-surrogate tests (incl. Naibbe-class plants), pre-registered, all code/raw data public
- **Body:**
  > I ran a pre-registered, fully reproducible study measuring how much "substitution solver vs surrogate" tests can actually tell us about the VMS. Short version:
  > 1. Power depends on null order. Planted ciphers are detected 50–100% of the time against order-2 Markov surrogates, but only about 6% against order-3 surrogates with an order-4 LM. That is chance level, even for simple substitution.
  > 2. Naibbe verbose ciphers can't be detected by blind solver attacks. That holds for Greshko's own published Pliny ciphertext: oracle segmentation detects it at 20k units (2/2 blocks), while blind segmentations go 0/6, even with up to 14M proposals. So solver nulls on the VMS say nothing about the Naibbe class.
  > 3. On ZL v3b (Currier A/B × 4 tokenisations × 26 LMs), 3/208 tests pass Holm. None replicates across hands or re-solves, and the "decryptions" are letter loops. Glyph-level homophonic substitution of Latin, Italian, German, Czech and English is disfavoured where power ≥ 0.8. Hebrew, Arabic and vowelless plaintexts are underpowered.
  > 4. No generator I implemented reproduces the line-position effects on held-out folios. That covers self-citation, table-and-grille, Naibbe-class and Markov.
  >
  > Write-up: https://frostbyrne.github.io/voynich-testbench/ · Code and raw JSONL: https://github.com/Frostbyrne/voynich-testbench
  >
  > Criticism welcome, especially of my self-citation and Naibbe re-implementations. The signature benchmark (src/e3_*.py) accepts any generator that outputs lines of EVA words.

### 2. Question to the authors of arXiv:2608.17096 (lrozanova/voynich-units) [FILED]
- **URL:** https://github.com/lrozanova/voynich-units/issues (an issue is appropriate only as a question, not a bug report)
- **Title:** Question: power of the order-3 Markov null at your LM order?
- **Body:**
  > Thanks for releasing your code. In an independent pre-registered study (https://github.com/Frostbyrne/voynich-testbench), I found that the real-vs-surrogate statistic loses almost all power once the surrogate preserves (LM order − 1)-grams. With an order-4 character LM, planted ciphers were detected about 6% of the time against an order-3 surrogate, against 50–100% for order 2. Your setup differs (BPE classes, trigram LMs, near-bijective mapping), so this may not carry over. I'd be curious whether your planted-cipher differentials hold up when the surrogate order is matched to the LM order. Data and code are in the repo above.
- **Status:** FILED 2026-12-07 as a question, after verifying from their code that the null is an order-3 generator: https://github.com/lrozanova/voynich-units/issues/1 (open)

### 3. Voynich Conference 2026 (Univ. of Malta, 9 Dec 2026)
- **URL:** https://www.um.edu.mt/events/voynich2026/
- **Action:** the submission deadline has passed. Suggest e-mailing organisers the write-up link for the discussion session or proceedings follow-up.
- **Status:** not sent (needs a human e-mail).
