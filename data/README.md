# Data

## `zl_lines.jsonl`: machine-readable Voynich corpus (from ZL v3b)
- **Source:** the ZL transliteration by René Zandbergen and Gabriel Landini, version 3b (13 May 2025), https://www.voynich.nu/data/ZL3b-n.txt. The authors place the transliteration in the public domain (CC0) and request attribution.
- **Format:** one JSON object per locus (line).
- **Size:** 5,385 loci in total, of which 4,130 are paragraph lines.
- **Rebuild:** `python3 -I src/ivtff.py data/raw/ZL3b-n.txt data/zl_lines.jsonl`

| field | meaning |
|---|---|
| `folio`, `line` | locus id, e.g. `f1r`, `3` |
| `unit` / `unit_type` | IVTFF locus type: `P` paragraph, `L` label, `C` circular, `R` radial |
| `pos` | IVTFF position marker: `@` / `*` start a paragraph, `+` continues, `=` ends |
| `quire`, `illus`, `lang`, `hand` | page variables `$Q`, `$I`, `$L` (Currier A/B) and `$H` (Davis 2020 scribe) |
| `words` | list of EVA words after normalisation (rules below) |
| `para_start`, `para_end` | paragraph boundary flags |

**Normalisation** (implemented in `src/ivtff.py`):
- `.` and `,` both count as word breaks (`,` is an uncertain space).
- For alternative readings `[a:b]`, the first reading is kept.
- Ligature braces `{}` are removed.
- Rare glyphs `@NNN;` become `*`.
- Illegible glyphs `?` are kept in the corpus. Words containing `?` or `*` are dropped from the analyses.
- Inline comments and markers are removed.

**Clean paragraph-word counts** (the analysis strata):

| stratum | words |
|---|---|
| Currier A | 11,231 |
| Currier B | 23,078 |
| hand 1 | 10,481 |
| hand 2 | 10,800 |
| hand 3 | 11,703 |
| hand 4 | 540 |
| hand 5 | 873 |

`it_lines.jsonl` is the same format built from the Takahashi transliteration (`IT2a-n.txt`), for robustness checks.

## Language corpora (not redistributed; rebuilt by `scripts/build_data.sh`)
Bible texts from eBible.org, restricted to translations flagged redistributable:
- Latin Vulgate (Clementine)
- Italian Diodati (1885)
- German Luther (1912)
- Czech Kralice (1613)
- Hebrew Westminster Leningrad Codex
- Arabic Van Dyck
- Greek Textus Receptus
- French Segond (1910)
- Spanish Valera (1602)
- Polish Gdańsk (UBG)
- English Geneva (1599)
- Turkish (YTC)
- Nahuatl (Huasteca, nch)
- Hungarian (Biblica open NT)

Normalisation: text is lowercased and diacritics stripped, Latin i/j and u/v are merged, Hebrew final letter forms are folded, and Arabic and Hebrew vowel points are removed. The `_abj` variants also have vowels removed.

LMs are order-4 character models trained on the first 80% of each text. The last 20% (`*.heldout.txt`) supplies the plaintext for planted ciphers, so no planted plaintext was seen during LM training.
