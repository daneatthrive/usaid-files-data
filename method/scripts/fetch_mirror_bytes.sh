#!/usr/bin/env bash
# Fetch candidate copies of the "USAID Files" from two third-party GitHub mirrors into data/quarantine/.
# Nothing here is trusted: scripts/verify_originals.py accepts a file only when its bytes match the official record.
# Mirrors are pinned to the commits recorded in data/record/mirror_lists/HEADS.tsv. Idempotent: finished parts are skipped.
set -euo pipefail
P=.
Q=$P/data/quarantine
FE_SHA=49c76d4d298e4ee4f1b883582941987215cd4555   # FreestyleEngineer/usaid-files: originals/ (456 PDFs and spreadsheets)
FB_SHA=21bf9395b1dc95b7f73b6a866ddb5f2ec3039041   # flybfree/usaid-docs: docs/*.mp4 (3 webinar videos, git-lfs)
UA="usaid-files-research/1.0"

if [ ! -e "$Q/fe_tarball/DONE" ]; then
  curl -sS -L --fail --retry 3 -A "$UA" -o "$Q/fe_tarball/repo.tar.gz.part" \
    "https://codeload.github.com/FreestyleEngineer/usaid-files/tar.gz/$FE_SHA"
  mv "$Q/fe_tarball/repo.tar.gz.part" "$Q/fe_tarball/repo.tar.gz"
  mkdir -p "$Q/fe_tarball/originals"
  # only the originals/ folder; no scripts from the mirror are unpacked
  tar -xzf "$Q/fe_tarball/repo.tar.gz" -C "$Q/fe_tarball/originals" --strip-components=2 \
    --no-same-owner --no-same-permissions --wildcards '*/originals/*'
  date -u +%FT%TZ > "$Q/fe_tarball/DONE"
fi
echo "fe_tarball: $(find "$Q/fe_tarball/originals" -type f | wc -l) files"

for f in \
  information-disorder-and-its-threat-to-democracy-2022-01-05-at-10-00-gmt-8-87b4a4fb90f9.mp4 \
  usaid-only-the-other-epidemic-disinformation-webinar-session-1-79a6af8d07be.mp4 \
  the-other-epidemic-disinformation-webinar-session-2-sanitized-8a13349effc2.mp4
do
  if [ ! -e "$Q/flybfree_lfs/$f" ]; then
    curl -sS -L --fail --retry 3 -A "$UA" -o "$Q/flybfree_lfs/$f.part" \
      "https://media.githubusercontent.com/media/flybfree/usaid-docs/$FB_SHA/docs/$f"
    mv "$Q/flybfree_lfs/$f.part" "$Q/flybfree_lfs/$f"
  fi
  echo "flybfree_lfs: $f $(stat -c %s "$Q/flybfree_lfs/$f") bytes"
done
date -u +%FT%TZ > "$Q/flybfree_lfs/DONE"
echo ALL_DONE
