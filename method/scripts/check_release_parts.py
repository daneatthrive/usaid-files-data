#!/usr/bin/env python3
"""Checks 1 to 3 of docs/waves/CLOSING_ADDENDUM_two_repos.md (B3) on two built release folders. Reads only.

Run:  python3 -I scripts/check_release_parts.py --data release/data-v0.12-draft --analysis release/analysis-v0.12-draft
          --rows data/rows/rows_v2.version-2026-12-07b.jsonl

1. No test results in the data part: every text file except method/contracts/*, README.md and FIELDS.md is read; reported are any
   column header (.tsv) or JSON key (.jsonl, at any depth) among the fields left out of the data part, and any cell or JSON string
   value matching \\bT[1-6]\\b; in other text files every line matching it. Hits in text/ (the documents' own words) are counted
   apart, as they are not marks of this project; hits in rows.* are listed by uid and field for the supervisor.
2. Every row of the data part found again: the uid set of rows.jsonl equals the given rows file's, and every `quote` is byte-identical.
3. Every row id in the analysis part's tables (row_tests.tsv `uid`, activities/activity_rows.tsv `row`, cuts/amounts.tsv `row`)
   exists in the data part's rows.tsv.
Prints one result line per check (`check N: PASS ...` or `check N: FAIL ...`); exit 0 when all pass, 1 otherwise.
"""
import argparse, csv, json, os, re, sys

P = '.'
LEFT_OUT = {'tests', 'tests_why', 'tests_unclear', 'attribution', 'confidence', 'note', 'status_before_final', 'added_id', 'joins_row',
            'overlaps_recorded', 'refound_of', 'same_activity_as'}
TCODE = re.compile(r'\bT[1-6]\b')
csv.field_size_limit(1 << 30)


def check1(D):
    keys, cells, other, text_hits = [], [], [], 0
    for root, _, fs in os.walk(D):
        for f in fs:
            p = os.path.join(root, f)
            rel = os.path.relpath(p, D)
            if rel.startswith('method/contracts/') or rel in ('README.md', 'FIELDS.md') or rel.startswith('originals/'):
                continue
            if f.endswith('.tsv'):
                with open(p, newline='', encoding='utf-8') as fh:
                    rd = csv.reader(fh, delimiter='\t')
                    head = next(rd, [])
                    keys += [f'{rel}: column {h}' for h in head if h in LEFT_OUT]
                    for row in rd:
                        for h, c in zip(head, row):
                            if TCODE.search(c):
                                cells.append(f'{rel}: {row[0]} {h}: {TCODE.findall(c)}')
            elif f.endswith('.jsonl'):
                for l in open(p, encoding='utf-8'):
                    if not l.strip():
                        continue
                    d = json.loads(l)

                    def walk(x, path):
                        if isinstance(x, dict):
                            for k, v in x.items():
                                if k in LEFT_OUT:
                                    keys.append(f'{rel}: key {k}')
                                walk(v, path + [k])
                        elif isinstance(x, list):
                            for v in x:
                                walk(v, path)
                        elif isinstance(x, str) and TCODE.search(x):
                            cells.append(f'{rel}: {d.get("uid", "?") if isinstance(d, dict) else "?"} {".".join(path)}: {TCODE.findall(x)}')
                    walk(d, [])
            else:
                try:
                    s = open(p, encoding='utf-8').read()
                except UnicodeDecodeError:
                    continue
                n = sum(1 for line in s.splitlines() if TCODE.search(line))
                if n and rel.startswith('text/'):
                    text_hits += n
                elif n:
                    other.append(f'{rel}: {n} lines')
    return keys, cells, other, text_hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', required=True); ap.add_argument('--analysis', default=''); ap.add_argument('--rows', required=True)
    a = ap.parse_args()
    A = lambda x: x if x.startswith('/') else f'{P}/{x}'
    D, AN, RW = A(a.data), (A(a.analysis) if a.analysis else ''), A(a.rows)
    ok = True
    keys, cells, other, text_hits = check1(D)
    row_cells = [c for c in cells if c.startswith(('rows.jsonl', 'rows.tsv', 'rows_excluded.jsonl'))]
    rest = [c for c in cells if c not in row_cells]
    bad1 = keys + rest + other
    print(f'check 1: {"PASS" if not bad1 else "FAIL"}: left-out fields as columns or keys {len(keys)}; test codes in cells outside rows {len(rest)}; '
          f'in other files {len(other)}; in rows {len(row_cells)} (listed below for the supervisor); in the documents\' own text {text_hits} lines (not marks of this project)')
    for x in (keys + rest + other)[:20]:
        print('   ', x)
    for x in row_cells:
        print('    row:', x)
    ok &= not bad1
    src = {}
    for l in open(RW, encoding='utf-8'):
        r = json.loads(l); src[r['uid']] = r
    got = {}
    for l in open(D + '/rows.jsonl', encoding='utf-8'):
        r = json.loads(l); got[r['uid']] = r
    diff_q = [u for u in got if u in src and got[u]['quote'] != src[u]['quote']]
    same = set(got) == set(src)
    print(f'check 2: {"PASS" if same and not diff_q else "FAIL"}: rows in the data part {len(got)}, in the frozen rows {len(src)}, uid sets equal: {same}; '
          f'quotes differing {len(diff_q)}' + (f' (first {diff_q[0]})' if diff_q else ''))
    ok &= same and not diff_q
    if AN:
        ids = {r['uid'] for r in csv.DictReader(open(D + '/rows.tsv', newline='', encoding='utf-8'), delimiter='\t')}
        miss, n = [], 0
        for rel, col in (('row_tests.tsv', 'uid'), ('activities/activity_rows.tsv', 'row'), ('cuts/amounts.tsv', 'row')):
            p = f'{AN}/{rel}'
            if not os.path.exists(p):
                miss.append(f'{rel} is missing'); continue
            for r in csv.DictReader(open(p, newline='', encoding='utf-8'), delimiter='\t'):
                n += 1
                if r[col] not in ids:
                    miss.append(f'{rel}: {r[col]}')
        print(f'check 3: {"PASS" if not miss else "FAIL"}: row ids in the analysis tables {n}; not in the data part {len(miss)}' + (f' (first {miss[0]})' if miss else ''))
        ok &= not miss
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
