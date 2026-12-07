#!/usr/bin/env bash
# Rebuild all derived data from public sources (deterministic).
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -I src/ivtff.py data/raw/ZL3b-n.txt data/zl_lines.jsonl
python3 -I src/ivtff.py data/raw/IT2a-n.txt data/it_lines.jsonl
mkdir -p data/lang_raw
for id in latVUC ita1885 deu1912 ces1613 hebwlc arb-vd grctr fraLSG spav1602p polubg enggnv turytc nchBl hun; do
  [ -d data/lang_raw/$id ] && continue
  curl -sfL --retry 3 -o data/lang_raw/$id.zip "https://ebible.org/Scriptures/${id}_readaloud.zip"
  mkdir -p data/lang_raw/$id && unzip -qo data/lang_raw/$id.zip -d data/lang_raw/$id
done
python3 -I src/langcorpus.py data/lang_raw data/lang
python3 -I src/lm.py data/lang data/lm 4
gcc -O3 -o src/hsolve src/hsolve.c -lm
