#!/usr/bin/env python3
"""Score the page-image check lane of wave v3 (second quotations that no earlier page-image check took; supervisor, 2026-12-08).
Made from scripts/score_pagecheck_additions.py (wave v2) with the wave's names changed; its docstring follows, read v3 for v2 and
ocr_quote_checks_quote2.tsv for ocr_quote_checks_additions.tsv.

Run:  python3 -I scripts/score_pagecheck_additions.py

For every lane ./lanes_work/v2/v2_NN with DONE (scripts/check_pagecheck.py re-run here): altered items
(data/keys/pagecheck_plants_v2.jsonl) are scored (caught = any verdict but `exact`), and each checked quotation gets a line in
data/rows/ocr_quote_checks_additions.tsv (uid, field, text_sha16, doc_id, page, tests, grade, verdict, what_differs, as_printed,
lane), with the rules of scripts/score_pagecheck.py (wave v1): an altered item passed as exact leaves the true words `unchecked`;
an altered item called `differs` counts as `exact` when the lane's own reading equals the true words (the OCR's strike-through
marks `~~` are ignored in that comparison, and a hyphen inside a compound counts as a space: the words are what is compared). Wave v1's table
(ocr_quote_checks.tsv) is not touched. Writes data/keys/pagecheck_score_v2.tsv and prints a summary.
"""
import collections, csv, glob, json, os, re, runpy, subprocess, sys

P = '.'
V2 = './lanes_work/v3'


def main():
    norm1 = runpy.run_path(P + '/scripts/score_pagecheck.py', run_name='lib')['norm']
    # `~~` marks text the OCR saw struck through (formatting, not words); a hyphen inside a compound ("real-world") that the OCR
    # read as a space is the same words (added 17:51Z after v2_01's reading of publication-015 p9; recorded in docs/waves/integration.md)
    norm = lambda t: norm1(re.sub(r'(?<=[A-Za-z])-(?=[A-Za-z])', ' ', (t or '').replace('~', '')))
    rows = {}
    for l in open(P + '/data/rows/rows_v2.jsonl', encoding='utf-8'):
        r = json.loads(l); rows[r['uid']] = r
    plants = {}
    kp = P + '/data/keys/pagecheck_plants_v3.jsonl'
    if os.path.exists(kp):
        for l in open(kp):
            k = json.loads(l); plants[(k['lane'], k['item'])] = k
    out, score, notdone = [], [], []
    for F in sorted(glob.glob(V2 + '/v3_[0-9][0-9]')):
        lane = os.path.basename(F)
        if not os.path.exists(F + '/DONE'):
            notdone.append(lane); continue
        c = subprocess.run([sys.executable, '-I', P + '/scripts/check_pagecheck.py', F], capture_output=True, text=True)
        if c.returncode != 0:
            notdone.append(lane + '(check fails)'); continue
        meta = {json.loads(l)['item']: json.loads(l) for l in open(f'{P}/data/keys/pagecheck_items_{lane}.jsonl')}
        s = collections.Counter()
        for l in open(F + '/verdicts.jsonl', encoding='utf-8'):
            if not l.strip():
                continue
            v = json.loads(l)
            m = meta[v['item']]
            r = rows[m['uid']]
            true = r[m['field']] if m['field'] in r else ''
            k = plants.get((lane, v['item']))
            verdict, as_printed, what = v['verdict'], v.get('as_printed', ''), v.get('what_differs', '')
            if k:
                s['planted'] += 1
                if v['verdict'] == 'exact':
                    s['missed'] += 1
                    verdict, as_printed, what = 'unchecked', '', 'the lane passed an altered copy as exact'
                else:
                    s['caught'] += 1
                    if v['verdict'] == 'differs':
                        same = norm(as_printed) == norm(true) or norm(true) in norm(as_printed) or norm(as_printed) in norm(true)
                        verdict = 'exact' if same else 'differs'
                        what = "(altered item) the lane's own reading of the page equals the true quotation" if same else what
                        as_printed = '' if same else as_printed
            out.append(dict(uid=m['uid'], field=m['field'], text_sha16=m['text_sha16'], doc_id=r['doc_id'],
                            page=(r.get('quote2_page') or r['page']) if m['field'] == 'quote2' else r['page'], tests=' '.join(r['tests']), grade=r['grade'],
                            verdict=verdict, what_differs=what, as_printed=as_printed, lane=lane))
        score.append(dict(lane=lane, planted=s['planted'], caught=s['caught'], missed=s['missed']))
    with open(P + '/data/rows/ocr_quote_checks_quote2.tsv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['uid', 'field', 'text_sha16', 'doc_id', 'page', 'tests', 'grade', 'verdict', 'what_differs', 'as_printed', 'lane'],
                           delimiter='\t', lineterminator='\n')
        w.writeheader(); w.writerows(out)
    with open(P + '/data/keys/pagecheck_score_v3.tsv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['lane', 'planted', 'caught', 'missed'], delimiter='\t', lineterminator='\n')
        w.writeheader(); w.writerows(score)
    vc = collections.Counter(o['verdict'] for o in out)
    print(f'v3 lanes scored {len(score)}; not done {notdone}; altered quotations {sum(s["planted"] for s in score)}: caught '
          f'{sum(s["caught"] for s in score)}, MISSED {sum(s["missed"] for s in score)}'
          + ''.join(f' ({s["lane"]} missed {s["missed"]})' for s in score if s['missed']))
    print(f'quotations compared with their page image {len(out)}: ' + ' · '.join(f'{k} {v}' for k, v in vc.most_common()))
    for o in out:
        if o['verdict'] != 'exact':
            print(f"  {o['verdict']:<10} {o['uid']} {o['field']} {o['doc_id']} p{o['page']} [{o['tests']} {o['grade']}] {o['what_differs'][:150]}")


if __name__ == '__main__':
    main()
