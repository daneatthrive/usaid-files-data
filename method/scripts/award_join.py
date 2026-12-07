#!/usr/bin/env python3
"""Look up, in the lake's USAspending tables, the award numbers the USAID Files print (lake first; read-only, lake-psql).

Run:  python3 -I scripts/award_join.py

Award strings come from data/rows/x1_rows.jsonl (`award_printed`). Each string is cut into award ids (72xxxxxxxxxxxxx,
AID-...-NN-NNNNN, GS-...), looked up both as printed and without dashes, in:
  assistance: lake.usaspending_grants_<year> and lake.usaspending_other_assistance_<year> (award_id_fain)
  contracts : lake.usaspending_contracts_<year> (award_id_piid, and parent_award_id_piid for orders under a vehicle)
One query per table, one at a time (no index on award ids: each is a scan). A table already queried is skipped
(data/awards/done/<table>). Writes data/awards/usaspending_hits.tsv (one line per table and award id: transactions, summed
obligations, the award's own total field, recipient, period, description) and data/awards/award_ids.tsv (each printed string
and the ids cut from it). An id with no hit in any table is listed by the final summary: no hit is not proof of no award
(tables for some years are absent from the lake).
"""
import collections, csv, json, os, re, subprocess, sys, time

P = '.'
OUT = P + '/data/awards'
ID = re.compile(r'\b(72[0-9A-Z]{4}\d{2}[A-Z]{1,2}\d{5}|AID-[A-Z0-9]{3}-[A-Z]{1,2}-\d{2}-\d{5,6}|AID-OAA-TO-\d{2}-\d{5}|GS-\d{2}F-\d{3,4}[A-Z]{1,2})\b')


def psql(sql):
    r = subprocess.run(['lake-psql', '-At', '-F', '\t', '-c', sql], capture_output=True, text=True, timeout=900)
    return r.returncode, r.stdout, r.stderr.strip()[-300:]


def main():
    os.makedirs(OUT + '/done', exist_ok=True)
    rows = [json.loads(l) for l in open(P + '/data/rows/x1_rows.jsonl', encoding='utf-8')]
    printed = collections.Counter(r['award_printed'].strip() for r in rows if r['award_printed'].strip())
    ids = {}
    with open(OUT + '/award_ids.tsv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['award_printed', 'rows', 'ids_cut'])
        for s, n in sorted(printed.items()):
            cut = [m.group(1) for m in ID.finditer(s.replace('AID- ', 'AID-'))]
            w.writerow([s, n, ' '.join(cut)])
            for c in cut:
                ids[c] = None
    forms = sorted({i for i in ids} | {i.replace('-', '') for i in ids})
    assert all(re.fullmatch(r'[A-Z0-9-]+', x) for x in forms)
    inlist = ','.join(f"'{x}'" for x in forms)
    rc, out, err = psql("select table_name from infra.lake_inventory where dropped_at is null and table_name ~ "
                        "'^usaspending_(grants|other_assistance|contracts)_(201[4-9]|202[0-6])$' order by 1")
    if rc != 0:
        sys.exit('cannot list tables: ' + err)
    tables = out.split()
    hits_path = OUT + '/usaspending_hits.tsv'
    if not os.path.exists(hits_path):
        open(hits_path, 'w').write('table\tmatched_on\taward_id\tparent_award_id\ttransactions\tsum_federal_action_obligation\t'
                                   'award_total_field\trecipient\tperiod_start\tperiod_end\tlast_action\tcountry\tdescription\n')
    for t in tables:
        mark = f'{OUT}/done/{t}'
        if os.path.exists(mark):
            continue
        if t.startswith('usaspending_contracts'):
            sql = (f"select '{t}', case when award_id_piid in ({inlist}) then 'award_id_piid' else 'parent_award_id_piid' end, award_id_piid, "
                   f"coalesce(parent_award_id_piid,''), count(*), sum(federal_action_obligation::numeric), max(total_dollars_obligated::numeric), "
                   f"min(recipient_name), min(period_of_performance_start_date::text), max(period_of_performance_current_end_date::text), "
                   f"max(action_date::text), min(primary_place_of_performance_country_name), left(min(prime_award_base_transaction_description),300) "
                   f"from lake.{t} where award_id_piid in ({inlist}) or parent_award_id_piid in ({inlist}) group by 1,2,3,4")
        else:
            sql = (f"select '{t}', 'award_id_fain', award_id_fain, '', count(*), sum(federal_action_obligation::numeric), "
                   f"max(total_obligated_amount::numeric), min(recipient_name), min(period_of_performance_start_date::text), "
                   f"max(period_of_performance_current_end_date::text), max(action_date::text), min(primary_place_of_performance_country_name), "
                   f"left(min(prime_award_base_transaction_description),300) from lake.{t} where award_id_fain in ({inlist}) group by 1,2,3,4")
        t0 = time.time()
        rc, out, err = psql(sql)
        if rc != 0:
            print(f'{t}: FAILED {err}')
            continue
        lines = [l for l in out.splitlines() if l.strip()]
        with open(hits_path, 'a', encoding='utf-8') as f:
            f.writelines(l.replace('\r', ' ') + '\n' for l in lines)
        open(mark, 'w').write(f'{len(lines)} hit lines {time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}\n')
        print(f'{t}: {len(lines)} hit lines in {time.time() - t0:.0f}s', flush=True)
    found = set()
    for r in csv.DictReader(open(hits_path, newline='', encoding='utf-8'), delimiter='\t'):
        found.add(r['award_id']); found.add(r['parent_award_id'])
    missing = [i for i in sorted(ids) if i not in found and i.replace('-', '') not in found]
    line = (f'award strings {len(printed)}; ids cut {len(ids)}; tables {len(tables)}; ids with a hit {len(ids) - len(missing)}; '
            f'without {len(missing)}: {" ".join(missing)}')
    open(OUT + '/SUMMARY.txt', 'w').write(line + '\n')
    print(line)


if __name__ == '__main__':
    main()
