#!/usr/bin/env python3
"""Check the lake's USAspending totals for the awards the USAID Files print against USAspending.gov itself.

Run:  python3 -I scripts/award_verify.py

1. For the award ids in data/awards/usaspending_hits.tsv (direct matches, not orders under a vehicle), asks the lake for each
   award's unique key (assistance_award_unique_key / contract_award_unique_key), one query per table that had hits.
2. Fetches https://api.usaspending.gov/api/v2/awards/<unique key>/ once per award (2 s apart), saving the body as fetched
   under data/awards/usaspending_api/<key>.json with <key>.meta.json (address, fetch time UTC, HTTP status, sha256). A saved
   body is not fetched again.
3. Writes data/awards/awards_verified.tsv: award id, recipient, period, total obligation from the regulator's record, the
   lake's total field, and whether they agree to the dollar; and data/awards/VERIFY_SUMMARY.txt.
Only public award identifiers are sent. The regulator's record is the saved original; the lake stays a finding aid.
"""
import collections, csv, hashlib, json, os, subprocess, sys, time, urllib.error, urllib.parse, urllib.request

P = '.'
OUT = P + '/data/awards'
API = OUT + '/usaspending_api'


def psql(sql):
    r = subprocess.run(['lake-psql', '-At', '-F', '\t', '-c', sql], capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        raise SystemExit('lake query failed: ' + r.stderr.strip()[-300:])
    return [l.split('\t') for l in r.stdout.splitlines() if l.strip()]


def main():
    os.makedirs(API, exist_ok=True)
    hits = [h for h in csv.DictReader(open(OUT + '/usaspending_hits.tsv', newline='', encoding='utf-8'), delimiter='\t')
            if h['matched_on'] != 'parent_award_id_piid']
    by_table = collections.defaultdict(set)
    lake_total = collections.defaultdict(float)
    for h in hits:
        by_table[h['table']].add(h['award_id'])
        lake_total[h['award_id']] = max(lake_total[h['award_id']], float(h['award_total_field'] or 0))
    keys_path = OUT + '/award_unique_keys.tsv'
    keys = {}
    if os.path.exists(keys_path):
        keys = {r['award_id']: r['unique_key'] for r in csv.DictReader(open(keys_path, newline=''), delimiter='\t')}
    need = {a for ids in by_table.values() for a in ids} - set(keys)
    if need:
        for t, ids in sorted(by_table.items()):
            ids = sorted(ids & need)
            if not ids:
                continue
            assert all(x.replace('-', '').isalnum() for x in ids)
            inlist = ','.join(f"'{x}'" for x in ids)
            col, kcol = ('award_id_piid', 'contract_award_unique_key') if t.startswith('usaspending_contracts') else ('award_id_fain', 'assistance_award_unique_key')
            for a, k in psql(f'select distinct {col}, {kcol} from lake.{t} where {col} in ({inlist})'):
                if k and (a not in keys or '7200' in k):   # prefer the USAID-awarded record where an id repeats across agencies
                    keys[a] = k
                need.discard(a)
        with open(keys_path, 'w', newline='') as f:
            w = csv.writer(f, delimiter='\t')
            w.writerow(['award_id', 'unique_key'])
            w.writerows(sorted(keys.items()))
    rows = []
    for a, k in sorted(keys.items()):
        body_path = f'{API}/{k}.json'
        if not os.path.exists(body_path):
            url = 'https://api.usaspending.gov/api/v2/awards/' + urllib.parse.quote(k, safe='') + '/'
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'research-client/1.0'}), timeout=60) as r:
                    body, status = r.read(), r.status
            except urllib.error.HTTPError as e:
                body, status = e.read(), e.code
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                rows.append(dict(award_id=a, unique_key=k, status=f'route failure: {type(e).__name__}'))
                continue
            meta = dict(address=url, fetched_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), http_status=status,
                        sha256=hashlib.sha256(body).hexdigest())
            if status == 200:
                open(body_path, 'wb').write(body)
                json.dump(meta, open(f'{API}/{k}.meta.json', 'w'))
            else:
                json.dump(meta, open(f'{API}/{k}.failed.meta.json', 'w'))
                rows.append(dict(award_id=a, unique_key=k, status=f'route failure: HTTP {status}'))
                time.sleep(2)
                continue
            time.sleep(2)
        d = json.load(open(body_path))
        rec = (d.get('recipient') or {}).get('recipient_name', '')
        pop = d.get('period_of_performance') or {}
        tot = d.get('total_obligation')
        lt = lake_total.get(a, 0.0)
        rows.append(dict(award_id=a, unique_key=k, status='saved', recipient=rec, type=d.get('type_description', ''),
                         start=pop.get('start_date', ''), end=pop.get('end_date', ''), total_obligation=tot,
                         total_outlay=d.get('total_outlay'), lake_total_field=lt,
                         agrees=('yes' if tot is not None and abs(float(tot) - lt) < 1 else 'NO'),
                         description=(d.get('description') or '')[:200], saved=os.path.relpath(body_path, P)))
    cols = ['award_id', 'unique_key', 'status', 'recipient', 'type', 'start', 'end', 'total_obligation', 'total_outlay', 'lake_total_field',
            'agrees', 'description', 'saved']
    with open(OUT + '/awards_verified.tsv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter='\t')
        w.writeheader()
        w.writerows({c: r.get(c, '') for c in cols} for r in rows)
    saved = [r for r in rows if r['status'] == 'saved']
    line = (f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} awards with a lake key {len(keys)}; regulator records saved {len(saved)}; "
            f"route failures {len(rows) - len(saved)}; lake total agrees {sum(1 for r in saved if r['agrees'] == 'yes')}; differs "
            f"{sum(1 for r in saved if r['agrees'] == 'NO')}")
    open(OUT + '/VERIFY_SUMMARY.txt', 'a').write(line + '\n')
    print(line)


if __name__ == '__main__':
    main()
