#!/usr/bin/env bash
# Fetch the Internet Archive's record of what www.usaid.gov served: the capture index (CDX, with a SHA-1 of every
# captured body) for /files/ and /downloads/ and the front page. Everything goes through the machine's one door
# (wayback-get -> wayback-fetchd). Idempotent: an output that exists is not fetched again.
set -uo pipefail
OUT=./data/record/archive
mkdir -p "$OUT"
FL='timestamp,original,mimetype,statuscode,length,digest'
get() {  # get <name> <url>
  local name=$1 url=$2
  if [ -s "$OUT/$name" ]; then echo "have $name"; return 0; fi
  wayback-get "$url" -o "$OUT/$name.part" 2> "$OUT/$name.status"
  local rc=$?
  echo "$name rc=$rc $(cat "$OUT/$name.status" | tail -1)"
  if [ $rc -eq 0 ]; then mv "$OUT/$name.part" "$OUT/$name"; fi
  return $rc
}
rc_all=0
get cdx_files.json     "https://web.archive.org/cdx/search/cdx?url=usaid.gov/files/&matchType=prefix&from=20261120&output=json&fl=$FL" || rc_all=1
get cdx_downloads.json "https://web.archive.org/cdx/search/cdx?url=usaid.gov/downloads/&matchType=prefix&from=20261120&output=json&fl=$FL" || rc_all=1
get cdx_home.json      "https://web.archive.org/cdx/search/cdx?url=usaid.gov/&matchType=exact&from=20261120&output=json&fl=$FL" || rc_all=1
echo "ARCHIVE_RECORD_DONE rc_all=$rc_all $(date -u +%FT%TZ)"
exit $rc_all
