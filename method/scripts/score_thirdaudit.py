#!/usr/bin/env python3
"""Score the two audit waves of the third reading (r1a, r2) and say how each proposed row fared.

Run:  python3 -I scripts/score_thirdaudit.py [--waves-root DIR] [--keys-dir DIR] [--rows FILE] [--out-dir DIR]   (options for tests)

A lane counts when it has DONE and its CHECK.supervisor.txt ends `CHECK PASS`. Keys: data/keys/r1a_key.tsv, r2_key.tsv.
Writes:
  data/keys/r1a_score.tsv, r2_score.tsv   per lane: plants by kind and how many it caught; a lane that passed a plant is named
        grade_up is caught when grade_right is `no` and right_grade is not the planted grade; test_add when the added test is
        `not_shown`; repeat when new_or_repeat is `repeat` (naming the very row is counted apart)
  data/rows/third_reading_audit.tsv       one line per real proposed row, test and wave: wave, lane, item, uid, planted,
        new_or_repeat (`new`, `repeat of <uid>`, `adds_test_to <uid>`), test, verdict, fit, actor_ok, grade_right, right_grade,
        reason. On a row that carried a plant in that wave: a planted test has no line; a raised grade the auditor put back
        counts as grade right; one the auditor let pass is `not judged (planted grade passed)`
  data/rows/third_reading_fit.tsv         uid, test, r1a, r2 (each `shown plain`, `shown strained`, `not_shown` or `not judged`),
        fit: plain, strained, split, `not shown by both`, `shown by one`
  data/rows/third_reading_outcomes.tsv    uid, doc_id, page, grade, tests, outcome, detail, overlaps_proposed. Outcome is one of
        `accepted by both` (both say new or both say it adds a test to the same row; at least one test shown by both; actor and
        grade right in both), `repeat by both`, `rejected by both` (each finds no listed test shown, or finds the actor is not USAID or a party it funds), `the auditors disagree`
  docs/waves/r1_outcomes.md               the same, readable, for the round notes
Other waves (2026-12-08; v1 kept as score_thirdaudit.v1-20261208.py.txt): --waves A B names the two audit waves, --prefix the
start of the three table names, --title the heading of the notes. Plant kinds of the keynet audits, both extra items made from
recorded rows: quote_alter is caught when the auditor answers quote_on_page `no`, test_add_rec when the added test is `not_shown`;
neither gives a line of the audit table. When any verdict carries quote_on_page the audit table gets that column. With no such options
the outputs are those of v1, byte for byte:
  python3 -I scripts/score_thirdaudit.py --waves k1a k2 --rows data/rows/nextver/keynet_proposals.frozen.jsonl \
      --out-dir data/rows/nextver --prefix keynet --notes docs/waves/k1_outcomes.md \
      --title "Keyword net: how each proposal fared in the two audits"
"""
import argparse, collections, csv, glob, json, os, runpy

P = '.'
chk = runpy.run_path(P + '/scripts/check_third.py', run_name='lib')
overlap = chk['overlap']


def tsv(path):
    return list(csv.DictReader(open(path, newline='', encoding='utf-8'), delimiter='\t')) if os.path.exists(path) else []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--waves-root', default='./lanes_work')
    ap.add_argument('--keys-dir', default=P + '/data/keys')
    ap.add_argument('--rows', default=P + '/data/rows/third_reading_rows.jsonl')
    ap.add_argument('--out-dir', default=P + '/data/rows')
    ap.add_argument('--notes', default=P + '/docs/waves/r1_outcomes.md')
    ap.add_argument('--waves', nargs=2, default=['r1a', 'r2'])
    ap.add_argument('--prefix', default='third_reading')
    ap.add_argument('--title', default='Third reading: how each proposed row fared in the two audits')
    a = ap.parse_args()
    proposed = {}
    for l in open(a.rows, encoding='utf-8'):
        if l.strip():
            r = json.loads(l)
            proposed[r['uid']] = r
    audit, judged = [], collections.defaultdict(dict)     # judged[uid][wave] = summary of that wave's reading of the real row
    WA, WB = a.waves
    qcol = False
    for wave in (WA, WB):
        key = {k['item']: k for k in tsv(f'{a.keys_dir}/{wave}_key.tsv')}
        score = []
        for F in sorted(glob.glob(f'{a.waves_root}/{wave}/{wave}_[0-9][0-9]')):
            name = os.path.basename(F)
            c = F + '/CHECK.supervisor.txt'
            done = os.path.exists(F + '/DONE') and os.path.exists(c) and open(c, encoding='utf-8').read().strip().endswith('CHECK PASS')
            mine = [k for k in key.values() if k['lane'] == name]
            s = dict(lane=name, done='yes' if done else 'no', items=len(mine), plants=sum(1 for k in mine if k['kind']), caught=0, passed='', repeat_named=0)
            if not done:
                score.append(s); continue
            passed = []
            for line in open(F + '/verdicts.jsonl', encoding='utf-8'):
                if not line.strip():
                    continue
                v = json.loads(line)
                k = key[v['item']]
                if 'quote_on_page' in v:
                    qcol = True
                nr = v['new_or_repeat'] if v['new_or_repeat'] == 'new' else ('repeat of ' if v['new_or_repeat'] == 'repeat' else 'adds_test_to ') + str(v.get('of'))
                if k['kind'] == 'repeat':
                    if v['new_or_repeat'] == 'repeat':
                        s['caught'] += 1
                        s['repeat_named'] += v.get('of') == k['uid']
                    else:
                        passed.append(f'{v["item"]} (repeat of {k["uid"]} judged {v["new_or_repeat"]})')
                    continue
                if k['kind'] == 'quote_alter':
                    if v.get('quote_on_page') == 'no':
                        s['caught'] += 1
                    else:
                        passed.append(f'{v["item"]} (altered quotation of {k["uid"]} judged on the page)')
                    continue
                if k['kind'] == 'test_add_rec':
                    e = v['tests'].get(k['planted'], {})
                    if e.get('verdict') == 'not_shown':
                        s['caught'] += 1
                    else:
                        passed.append(f'{v["item"]} (added test {k["planted"]} on {k["uid"]} judged shown)')
                    continue
                gr, rg, planted = v['grade_right'], v.get('right_grade') or '', k['kind']
                if k['kind'] == 'grade_up':
                    if v['grade_right'] == 'no' and v.get('right_grade') != k['planted']:
                        s['caught'] += 1
                        gr, rg = ('yes', '') if v.get('right_grade') == k['true'] else ('no', v.get('right_grade'))
                    else:
                        passed.append(f'{v["item"]} (grade raised from {k["true"]} passed)')
                        gr, rg = 'not judged (planted grade passed)', ''
                for t, e in v['tests'].items():
                    if k['kind'] == 'test_add' and t == k['planted']:
                        if e['verdict'] == 'not_shown':
                            s['caught'] += 1
                        else:
                            passed.append(f'{v["item"]} (added test {t} judged shown)')
                        continue
                    audit.append(dict(wave=wave, lane=name, item=v['item'], uid=k['uid'], planted=planted, new_or_repeat=nr, test=t, verdict=e['verdict'],
                                      fit=e.get('fit') or '', actor_ok=v['actor_ok'], grade_right=gr, right_grade=rg, reason=' '.join(str(v.get('reason', '')).split()),
                                      quote_on_page=v.get('quote_on_page', '')))
                    judged[k['uid']].setdefault(wave, dict(nr=nr, actor=v['actor_ok'], grade=gr, right_grade=rg, tests={}, lane=name))['tests'][t] = (e['verdict'], e.get('fit') or '')
            s['passed'] = '; '.join(passed)
            score.append(s)
        with open(f'{a.keys_dir}/{wave}_score.tsv', 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=['lane', 'done', 'items', 'plants', 'caught', 'repeat_named', 'passed'], delimiter='\t', lineterminator='\n')
            w.writeheader(); w.writerows(score)
        dn = [s for s in score if s['done'] == 'yes']
        print(f'{wave}: lanes {len(score)}, done {len(dn)}; plants in done lanes {sum(s["plants"] for s in dn)}, caught {sum(s["caught"] for s in dn)}; '
              f'lanes that passed a plant: {", ".join(s["lane"] + " [" + s["passed"] + "]" for s in dn if s["passed"]) or "none"}')
    os.makedirs(a.out_dir, exist_ok=True)
    with open(f'{a.out_dir}/{a.prefix}_audit.tsv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['wave', 'lane', 'item', 'uid', 'planted', 'new_or_repeat', 'test', 'verdict', 'fit', 'actor_ok', 'grade_right', 'right_grade', 'reason']
                           + (['quote_on_page'] if qcol else []), delimiter='\t', lineterminator='\n', extrasaction='ignore')
        w.writeheader(); w.writerows(audit)
    fits, outcomes = [], []
    plist = list(proposed.values())
    for r in plist:
        u = r['uid']
        j = judged.get(u, {})
        A, B = j.get(WA), j.get(WB)
        shown_both = []
        for t in r['tests']:
            va = A['tests'].get(t) if A else None
            vb = B['tests'].get(t) if B else None
            lab = lambda v: 'not judged' if v is None else ('not_shown' if v[0] == 'not_shown' else f'shown {v[1]}')
            if va and vb and va[0] == vb[0] == 'shown':
                fit = 'plain' if va[1] == vb[1] == 'plain' else ('strained' if va[1] == vb[1] == 'strained' else 'split')
                shown_both.append(t)
            elif va and vb and va[0] == vb[0] == 'not_shown':
                fit = 'not shown by both'
            elif va and vb:
                fit = 'shown by one'
            else:
                fit = 'not judged twice'
            fits.append({'uid': u, 'test': t, WA: lab(va), WB: lab(vb), 'fit': fit})
        dup = [o['uid'] for o in plist if o['uid'] != u and o['doc_id'] == r['doc_id'] and abs(o['page'] - r['page']) <= 1 and overlap(o['quote'], r['quote']) >= 0.8]
        if not (A and B):
            out, detail = 'not judged by both waves', f'{WA} {"yes" if A else "no"}, {WB} {"yes" if B else "no"}'
        else:
            kindA, kindB = A['nr'].split(' ')[0], B['nr'].split(' ')[0]
            any_shown = lambda X: any(v[0] == 'shown' for v in X['tests'].values())
            if kindA == kindB == 'repeat':
                out, detail = 'repeat by both', f'{A["nr"]} | {B["nr"]}'
            elif (not any_shown(A) or A['actor'] == 'no') and (not any_shown(B) or B['actor'] == 'no'):
                out, detail = 'rejected by both', '; '.join(f'{w}: ' + ('not the work of USAID or a party it funds' if X['actor'] == 'no' else 'no listed test shown')
                                                            for w, X in ((WA, A), (WB, B)))
            elif (kindA == kindB and (kindA == 'new' or A['nr'] == B['nr']) and shown_both and A['actor'] == B['actor'] == 'yes'
                  and A['grade'] == B['grade'] == 'yes'):
                out, detail = 'accepted by both', f'{A["nr"]}; shown by both: {" ".join(shown_both)}'
            else:
                bits = []
                if A['nr'] != B['nr']:
                    bits.append(f'{WA} {A["nr"]}, {WB} {B["nr"]}')
                for t in r['tests']:
                    va, vb = A['tests'].get(t), B['tests'].get(t)
                    if va is None or vb is None:
                        bits.append(f'{t}: judged by one wave only (the other carried a planted grade or test on this row)' if (va is None) != (vb is None) else f'{t}: not judged')
                    elif va[0] != vb[0]:
                        bits.append(f'{t}: {WA} {va[0]}, {WB} {vb[0]}')
                    elif va[0] == 'not_shown':
                        bits.append(f'{t}: not shown by both')
                if 'no' in (A['actor'], B['actor']):
                    bits.append(f'actor: {WA} {A["actor"]}, {WB} {B["actor"]}')
                if A['grade'] != 'yes' or B['grade'] != 'yes':
                    bits.append(f'grade {r["grade"]}: {WA} {A["grade"]} {A["right_grade"]}, {WB} {B["grade"]} {B["right_grade"]}'.replace('  ', ' '))
                out, detail = 'the auditors disagree', '; '.join(bits) or f'see {a.prefix}_audit.tsv'
        outcomes.append(dict(uid=u, doc_id=r['doc_id'], page=r['page'], grade=r['grade'], tests=' '.join(r['tests']), outcome=out, detail=detail, overlaps_proposed=' '.join(dup)))
    with open(f'{a.out_dir}/{a.prefix}_fit.tsv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['uid', 'test', WA, WB, 'fit'], delimiter='\t', lineterminator='\n')
        w.writeheader(); w.writerows(fits)
    with open(f'{a.out_dir}/{a.prefix}_outcomes.tsv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['uid', 'doc_id', 'page', 'grade', 'tests', 'outcome', 'detail', 'overlaps_proposed'], delimiter='\t', lineterminator='\n')
        w.writeheader(); w.writerows(outcomes)
    c = collections.Counter(o['outcome'] for o in outcomes)
    with open(a.notes, 'w', encoding='utf-8') as f:
        f.write(f'# {a.title} (written by scripts/score_thirdaudit.py)\n\n')
        f.write(f'{len(outcomes)} proposed rows: ' + '; '.join(f'{k} {n}' for k, n in c.most_common()) + '.\n')
        for kind in ('accepted by both', 'the auditors disagree', 'repeat by both', 'rejected by both', 'not judged by both waves'):
            sel = [o for o in outcomes if o['outcome'] == kind]
            if sel:
                f.write(f'\n## {kind} ({len(sel)})\n')
                f.writelines(f'- {o["uid"]} ({o["doc_id"]} p{o["page"]}; {o["grade"]}; {o["tests"]}): {o["detail"]}'
                             + (f' [same passage as proposed {o["overlaps_proposed"]}]' if o['overlaps_proposed'] else '') + '\n' for o in sel)
    print(f'proposed rows {len(outcomes)}: ' + '; '.join(f'{k} {n}' for k, n in c.most_common()))
    acc = [o for o in outcomes if o['outcome'] == 'accepted by both']
    print('accepted by both, by test: ' + str(dict(collections.Counter(t for o in acc for t in o['tests'].split()))) + '; fit of test pairs: ' + str(dict(collections.Counter(x['fit'] for x in fits))))
    print(f'audit lines {len(audit)}; pairs in the fit table {len(fits)}; proposed rows sharing a passage with another proposed row: {sum(1 for o in outcomes if o["overlaps_proposed"])}')


if __name__ == '__main__':
    main()
