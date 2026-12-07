#!/usr/bin/env python3
"""Collect the hand-ins of wave x1 into one table, after re-running the supervisor's check on every lane.

Run:  python3 -I scripts/collect_x1.py

Reads ./lanes_work/x1/x1_NN (only lanes with DONE), runs scripts/check_rows.py on each, and writes
  data/rows/x1_rows.jsonl   every row, with `uid` (x1_NN-rrr), `lane`, `release`
  data/rows/x1_docs.tsv     one line per lane and document (pages read, rows, nature, none_reason)
  data/rows/x1_summary.txt  counts by grade, test, activity; documents covered and not covered; lanes not done
Nothing in a lane folder is changed. Rows of a lane whose check fails are left out and the lane is named.
"""
import collections, csv, glob, json, os, subprocess, sys

P = '.'
W = './lanes_work/x1'
OUT = P + '/data/rows'


def main():
    os.makedirs(OUT, exist_ok=True)
    listing = [r['id'] for r in csv.DictReader(open(P + '/data/record/official_listing.tsv', newline=''), delimiter='\t')]
    lanes_tsv = list(csv.DictReader(open(W + '/LANES.tsv', newline=''), delimiter='\t'))
    assigned = collections.defaultdict(list)
    for r in lanes_tsv:
        assigned[r['doc_id']].append(r['lane'])
    rows, docs, done, not_done, bad = [], [], [], [], []
    for F in sorted(glob.glob(W + '/x1_[0-9][0-9]')):
        lane = os.path.basename(F)
        if not os.path.exists(F + '/DONE'):
            not_done.append(lane)
            continue
        c = subprocess.run([sys.executable, '-I', P + '/scripts/check_rows.py', F], capture_output=True, text=True)
        if c.returncode != 0:
            bad.append((lane, c.stdout.strip().splitlines()[-1] if c.stdout.strip() else 'no output'))
            continue
        done.append(lane)
        release = open(F + '/given/RELEASE').read().strip() if os.path.exists(F + '/given/RELEASE') else 'extract-v1'
        n = 0
        for line in open(F + '/rows.jsonl', encoding='utf-8'):
            if line.strip():
                n += 1
                r = json.loads(line)
                rows.append(dict(uid=f'{lane}-{n:03d}', lane=lane, release=release, **r))
        for r in csv.DictReader(open(F + '/docs.tsv', newline='', encoding='utf-8'), delimiter='\t'):
            docs.append(dict(lane=lane, **{k: r.get(k, '') for k in ('doc_id', 'pages_read', 'rows', 'nature', 'none_reason')}))
    with open(OUT + '/x1_rows.jsonl.tmp', 'w', encoding='utf-8') as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + '\n' for r in rows)
    os.replace(OUT + '/x1_rows.jsonl.tmp', OUT + '/x1_rows.jsonl')
    with open(OUT + '/x1_docs.tsv.tmp', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['lane', 'doc_id', 'pages_read', 'rows', 'nature', 'none_reason'], delimiter='\t')
        w.writeheader(); w.writerows(docs)
    os.replace(OUT + '/x1_docs.tsv.tmp', OUT + '/x1_docs.tsv')
    covered = collections.Counter(d['doc_id'] for d in docs)
    full = [d for d in listing if covered[d] >= len(assigned[d]) and assigned[d]]
    partial = [d for d in listing if 0 < covered[d] < len(assigned[d])]
    none = [d for d in listing if covered[d] == 0]
    lines = [f'lanes: done and checked {len(done)}; not done {len(not_done)}; done but failing the check {len(bad)}',
             f'documents on the listing {len(listing)}: fully read {len(full)}; partly read (a part is in a lane not done) {len(partial)}; not read {len(none)}',
             f'rows {len(rows)}; documents with zero rows {sum(1 for d in docs if d["rows"] in ("0", 0))}']
    for label, key in (('grade', 'grade'), ('activity', 'activity'), ('actor', 'actor'), ('doc_status', 'doc_status'), ('confidence', 'confidence')):
        c = collections.Counter(r[key] for r in rows)
        lines.append(f'{label}: ' + ' · '.join(f'{k} {v}' for k, v in c.most_common()))
    t = collections.Counter(x for r in rows for x in r['tests'])
    tu = collections.Counter(x for r in rows for x in r['tests_unclear'])
    lines.append('tests listed: ' + ' · '.join(f'{k} {t[k]}' for k in sorted(t)) + f' | rows with any test {sum(1 for r in rows if r["tests"])}')
    lines.append('tests unclear: ' + ' · '.join(f'{k} {tu[k]}' for k in sorted(tu)))
    tg = collections.Counter((x, r['grade']) for r in rows for x in r['tests'])
    lines.append('tests by grade: ' + ' · '.join(f'{k[0]}/{k[1]} {v}' for k, v in sorted(tg.items())))
    lines.append(f'rows with an amount printed {sum(1 for r in rows if r["amount_printed"])}; with an award number {sum(1 for r in rows if r["award_printed"])}; '
                 f'distinct award numbers {len({r["award_printed"] for r in rows if r["award_printed"]})}')
    if not_done:
        lines.append('not done: ' + ' '.join(not_done))
    for lane, why in bad:
        lines.append(f'FAILING CHECK {lane}: {why}')
    if none:
        lines.append('not read: ' + ' '.join(none[:40]) + (' ...' if len(none) > 40 else ''))
    open(OUT + '/x1_summary.txt', 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
