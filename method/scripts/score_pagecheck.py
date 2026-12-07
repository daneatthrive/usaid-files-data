#!/usr/bin/env python3
"""Score the page-image check lanes (v1) and write what they found about each OCR-based quotation.

Run:  python3 -I scripts/score_pagecheck.py

For every lane under ./lanes_work/v1 with DONE (its check re-run here): the altered quotations
(data/keys/pagecheck_plants.jsonl) are scored (caught = any verdict but `exact`), and each row's true quotation gets a result in
data/rows/ocr_quote_checks.tsv:
  exact       the lane read the page and found the quotation word for word (for an altered item: the lane's own transcription
              of the passage equals the true quotation)
  differs     the page prints something else; `as_printed` holds the lane's transcription
  not_found / unreadable   as the lane said
  unchecked   the lane passed an altered copy as exact, so the true quotation was not really compared
Writes data/rows/ocr_quote_checks.tsv, data/keys/pagecheck_score.tsv and prints a summary.
"""
import collections, csv, glob, json, os, re, subprocess, sys, unicodedata

P = '.'
V1 = './lanes_work/v1'


def norm(s):
    s = unicodedata.normalize('NFKC', s).replace('­', '')
    s = s.replace('’', "'").replace('‘', "'").replace('“', '"').replace('”', '"').replace('–', '-').replace('—', '-')
    s = re.sub(r'-\s+', '', s)                      # a hyphen at a line end
    return re.sub(r'[\s•●•]+', ' ', s).strip().lower()


def main():
    rows = {}
    for l in open(P + '/data/rows/rows_v2.jsonl', encoding='utf-8'):
        r = json.loads(l); rows[r['uid']] = r
    plants = {}
    if os.path.exists(P + '/data/keys/pagecheck_plants.jsonl'):
        for l in open(P + '/data/keys/pagecheck_plants.jsonl'):
            k = json.loads(l); plants[(k['lane'], k['item'])] = k
    out, score, notdone = [], [], []
    for F in sorted(glob.glob(V1 + '/v1_[0-9][0-9]')):
        lane = os.path.basename(F)
        if not os.path.exists(F + '/DONE'):
            notdone.append(lane); continue
        c = subprocess.run([sys.executable, '-I', P + '/scripts/check_pagecheck.py', F], capture_output=True, text=True)
        if c.returncode != 0:
            notdone.append(lane + '(check fails)'); continue
        uid_of = {json.loads(l)['item']: json.loads(l)['uid'] for l in open(f'{P}/data/keys/pagecheck_items_{lane}.jsonl')}
        s = collections.Counter()
        for l in open(F + '/verdicts.jsonl', encoding='utf-8'):
            if not l.strip():
                continue
            v = json.loads(l)
            uid = uid_of[v['item']]
            r = rows[uid]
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
                        same = norm(as_printed) == norm(r['quote']) or norm(r['quote']) in norm(as_printed) or norm(as_printed) in norm(r['quote'])
                        verdict = 'exact' if same else 'differs'
                        what = "(altered item) the lane's own reading of the page equals the true quotation" if same else what
                        as_printed = '' if same else as_printed
            out.append(dict(uid=uid, doc_id=r['doc_id'], page=r['page'], tests=' '.join(r['tests']), grade=r['grade'], verdict=verdict,
                            what_differs=what, as_printed=as_printed, lane=lane))
        score.append(dict(lane=lane, planted=s['planted'], caught=s['caught'], missed=s['missed']))
    with open(P + '/data/rows/ocr_quote_checks.tsv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['uid', 'doc_id', 'page', 'tests', 'grade', 'verdict', 'what_differs', 'as_printed', 'lane'], delimiter='\t')
        w.writeheader(); w.writerows(out)
    with open(P + '/data/keys/pagecheck_score.tsv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['lane', 'planted', 'caught', 'missed'], delimiter='\t')
        w.writeheader(); w.writerows(score)
    vc = collections.Counter(o['verdict'] for o in out)
    print(f'lanes scored {len(score)}; not done {notdone}; altered quotations {sum(s["planted"] for s in score)}: caught {sum(s["caught"] for s in score)}, '
          f'MISSED {sum(s["missed"] for s in score)}')
    print(f'quotations compared with their page image {len(out)}: ' + ' · '.join(f'{k} {v}' for k, v in vc.most_common()))
    for o in out:
        if o['verdict'] not in ('exact',):
            print(f"  {o['verdict']:<10} {o['uid']} {o['doc_id']} p{o['page']} [{o['tests']} {o['grade']}] {o['what_differs'][:150]}")


if __name__ == '__main__':
    main()
