# Naibbe-class (6 tables), 20,000 TRAIN units, Latin plaintext: effect of search budget

Values are held-out S (mean log P per character). For reference, real Latin plaintext scores about −1.8 and order-2 surrogates about −2.6.

| attack | iterations | seed 0 real | seed 1 real | order-2 surrogates |
|---|---|---|---|---|
| oracle segmentation | 600k | −2.235 | −2.600 | −2.55 to −2.68 (10 runs) |
| oracle segmentation | 3M | −2.241 | **−1.770 (solved)** | −2.577, −2.589 |
| blind wh150 | 3M | −2.987 | −2.852 | −2.955, −2.890 |
| blind wh150p150 | 3M | −2.765 | −2.767 | −2.731, −2.771 |
| blind glyph | 3M | −2.725 | (see log) | −2.627 |

**Conclusions:**
- **Oracle segmentation** is limited by search budget. With enough iterations, a 6-table Naibbe-class cipher of manuscript size is detectable.
- **Blind segmentation** is the real obstacle. Attacks that do not know which words are unigram words and where the prefix|suffix boundary falls show no signal at all.

Script: `/tmp/t10.py` and `/tmp/t11.py` equivalents are reproduced by experiment P2S (`src/jobs.py`).
