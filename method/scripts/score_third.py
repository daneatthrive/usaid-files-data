#!/usr/bin/env python3
"""Score the third-reading lanes of wave r1 and collect what they propose.

Run:  python3 -I scripts/score_third.py

Reads every lane folder ./lanes_work/r1/r1_* (a lane counts as done when DONE exists and its CHECK.supervisor.txt
ends `CHECK PASS`), the key data/keys/r1_key.tsv (hidden rows) and data/keys/r1_recmap.tsv (the lanes' `k-NNN` ids).
Writes:
  data/rows/third_reading_proposed_all.jsonl  every proposed row with its uid (<lane>-<nnn>, by line of the lane's rows.jsonl),
                                              `refound_of` (the hidden row whose passage it is) and `same_activity_as` (uid)
  data/rows/third_reading_refound.jsonl       the proposed rows that are hidden rows found again (not new)
  data/rows/third_reading_rows.r1.jsonl       the proposed rows that are not; with data/rows/third_reading_rows.i1.jsonl (the
                                              image lane's, if scored) they make data/rows/third_reading_rows.jsonl
  data/rows/third_reading_docs.tsv            one line per document of usaid.gov's listing: doc_id, lane, pages, done, rows_written
  data/rows/third_reading_unsure.tsv          the lanes' doubts and "recorded row misses a test" lines (leads; nothing rests on them)
  data/keys/r1_score.tsv                      per lane: hidden rows, found again, passage found under another test only, rate
Hidden rows listed in data/keys/r1_key_weak.tsv (their words also stand in a shown row of a twin document) are scored but counted
apart: the rates are given with and without them.
A hidden row is found again when a proposed row of the same lane cites the same document, the same page or a neighbour, shares
at least half of the shorter quotation's words with it, and lists at least one of the hidden row's tests.
"""
import collections, csv, glob, json, os, re, runpy

P = '.'
R1 = './lanes_work/r1'
R = P + '/data/rows'
chk = runpy.run_path(P + '/scripts/check_third.py', run_name='lib')
norm, overlap, load_pages = chk['norm'], chk['overlap'], chk['load_pages']


def tsv(path):
    return list(csv.DictReader(open(path, newline='', encoding='utf-8'), delimiter='\t')) if os.path.exists(path) else []


def lane_done(F):
    c = F + '/CHECK.supervisor.txt'
    return os.path.exists(F + '/DONE') and os.path.exists(c) and open(c, encoding='utf-8').read().strip().endswith('CHECK PASS')


def main():
    key = collections.defaultdict(list)
    for k in tsv(P + '/data/keys/r1_key.tsv'):
        key[k['lane']].append(k)
    recmap = {(m['lane'], m['rec']): m['uid'] for m in tsv(P + '/data/keys/r1_recmap.tsv')}
    weak = {w['uid'] for w in tsv(P + '/data/keys/r1_key_weak.tsv')}
    strict = [0, 0]                                   # hidden rows that are not weak controls: [found again, all] in done lanes
    recorded = collections.defaultdict(list)
    for l in open(R + '/rows_v2.jsonl', encoding='utf-8'):
        r = json.loads(l)
        recorded[r['doc_id']].append(r)
    lanes = sorted(glob.glob(R1 + '/r1_[0-9][0-9]*'))
    allp, score, unsure, doc_lanes = [], [], [], collections.defaultdict(list)
    for F in lanes:
        name = os.path.basename(F)
        done = lane_done(F)
        index = tsv(F + '/given/docs_index.tsv')
        docs = {d['doc_id']: d for d in tsv(F + '/docs.tsv')} if done else {}
        for d in index:
            doc_lanes[d['doc_id']].append((name, done, int(docs.get(d['doc_id'], {}).get('pages_read') or 0)))
        if not done:
            score.append(dict(lane=name, done='no', hidden=len(key.get(name, [])), found='', other_test_only='', rate='', proposed='', new=''))
            continue
        prop = []
        for n, line in enumerate((l for l in open(F + '/rows.jsonl', encoding='utf-8') if l.strip()), 1):
            r = json.loads(line)
            r = dict(uid=f'{name}-{n:03d}', lane=name, **r)
            m = re.match(r'\s*same activity as (k-\d+)', str(r.get('note', '')))
            r['same_activity_as'] = recmap.get((name, m.group(1)), '') if m else ''
            r['note'] = re.sub(r'\bk-\d+\b', lambda mm: recmap.get((name, mm.group(0)), mm.group(0)), str(r.get('note', '')))
            r['refound_of'] = ''
            r['overlaps_recorded'] = ''
            prop.append(r)
        found = other = 0
        hidden_uids = {k['uid'] for k in key.get(name, [])}
        for k in key.get(name, []):
            cands = [r for r in prop if r['doc_id'] == k['doc_id'] and abs(r['page'] - int(k['page'])) <= 1 and overlap(r['quote'], k['quote']) >= 0.5]
            hit = [r for r in cands if set(r['tests']) & set(k['tests'].split())]
            for r in cands:
                r['refound_of'] = k['uid']
            if hit:
                found += 1
            elif cands:
                other += 1
            if k['uid'] not in weak:
                strict[1] += 1
                strict[0] += bool(hit)
        for r in prop:
            if r['refound_of']:
                continue
            for o in recorded.get(r['doc_id'], []):
                if o['uid'] not in hidden_uids and abs(o['page'] - r['page']) <= 1 and overlap(o['quote'], r['quote']) >= 0.8:
                    r['overlaps_recorded'] = o['uid']
                    break
        allp += prop
        nh = len(key.get(name, []))
        score.append(dict(lane=name, done='yes', hidden=nh, found=found, other_test_only=other, rate=f'{found / nh:.2f}' if nh else '',
                          proposed=len(prop), new=sum(1 for r in prop if not r['refound_of'])))
        for u in tsv(F + '/unsure.tsv'):
            unsure.append(dict(lane=name, kind=u.get('kind', ''), doc_id=u.get('doc_id', ''), page=u.get('page', ''), test=u.get('test', ''),
                               uid=recmap.get((name, (u.get('rec') or '').strip()), ''), words=u.get('words', ''), why=u.get('why', '')))
    new = [dict(r, origin='third reader', status='proposed by the third reader') for r in allp if not r['refound_of']]
    with open(R + '/third_reading_proposed_all.jsonl', 'w', encoding='utf-8') as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + '\n' for r in allp)
    with open(R + '/third_reading_refound.jsonl', 'w', encoding='utf-8') as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + '\n' for r in allp if r['refound_of'])
    with open(R + '/third_reading_rows.r1.jsonl', 'w', encoding='utf-8') as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + '\n' for r in new)
    i1 = [json.loads(l) for l in open(R + '/third_reading_rows.i1.jsonl', encoding='utf-8')] if os.path.exists(R + '/third_reading_rows.i1.jsonl') else []
    with open(R + '/third_reading_rows.jsonl', 'w', encoding='utf-8') as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + '\n' for r in new + i1)
    per_doc = collections.Counter(r['doc_id'] for r in new + i1)
    listing = tsv(P + '/data/record/official_listing.tsv')
    with open(R + '/third_reading_docs.tsv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['doc_id', 'lane', 'pages', 'done', 'rows_written'])
        for d in listing:
            ls = [x for x in doc_lanes.get(d['id'], []) if not x[0].endswith('b')]
            ok = bool(ls) and all(x[1] for x in ls)
            w.writerow([d['id'], '+'.join(x[0] for x in ls), sum(x[2] for x in ls), 'yes' if ok else 'no', per_doc.get(d['id'], 0)])
    with open(R + '/third_reading_unsure.tsv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['lane', 'kind', 'doc_id', 'page', 'test', 'uid', 'words', 'why'], delimiter='\t', lineterminator='\n')
        w.writeheader(); w.writerows(unsure)
    with open(P + '/data/keys/r1_score.tsv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['lane', 'done', 'hidden', 'found', 'other_test_only', 'rate', 'proposed', 'new'], delimiter='\t', lineterminator='\n')
        w.writeheader(); w.writerows(score)
    dn = [s for s in score if s['done'] == 'yes']
    H, Fd, O = sum(s['hidden'] for s in dn), sum(s['found'] for s in dn), sum(s['other_test_only'] for s in dn)
    print(f'lanes {len(score)}; done {len(dn)}; not done: {" ".join(s["lane"] for s in score if s["done"] != "yes") or "none"}')
    print(f'hidden rows in done lanes {H}; found again {Fd}' + (f' ({Fd / H:.2f})' if H else '') + f'; passage found under another test only {O}; '
          f'without the {len(weak)} weak controls: {strict[0]} of {strict[1]}' + (f' ({strict[0] / strict[1]:.2f})' if strict[1] else ''))
    low = [f'{s["lane"]} {s["found"]}/{s["hidden"]}' for s in dn if s['hidden'] and s['found'] / s['hidden'] < 0.6]
    print('lanes under 6 in 10:', ', '.join(low) or 'none')
    print(f'proposed rows {len(allp)}; hidden rows found again among them {sum(1 for r in allp if r["refound_of"])}; new {len(new)} '
          f'(by test: {dict(collections.Counter(t for r in new for t in r["tests"]))}; by grade: {dict(collections.Counter(r["grade"] for r in new))}; '
          f'same activity as a recorded row: {sum(1 for r in new if r["same_activity_as"])}; overlapping a recorded passage: {sum(1 for r in new if r["overlaps_recorded"])})')
    print(f'image-lane rows {len(i1)}; documents in the listing {len(listing)}; with a done third reading {sum(1 for d in listing if doc_lanes.get(d["id"]) and all(x[1] for x in doc_lanes[d["id"]] if not x[0].endswith("b")))}; unsure lines {len(unsure)}')


if __name__ == '__main__':
    main()
