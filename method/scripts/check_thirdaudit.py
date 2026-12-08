#!/usr/bin/env python3
"""Check an audit lane's hand-in for the third reading (contract lanes/COMMON_thirdaudit_v1.md).

Run in the lane folder:  python3 -I given/check_thirdaudit.py     (or: python3 -I scripts/check_thirdaudit.py <lane folder>)

One verdict per item of given/items.jsonl; allowed codes; `of` names a row of the document's recorded file for `repeat` and
`adds_test`; one entry in `tests` per test the item lists, `fit` given exactly when the test is `shown`; `right_grade` given
exactly when `grade_right` is `no`. Prints each failure and a last line `CHECK PASS` or `CHECK FAIL <n>`; exit 0 or 1.
Release thirdaudit-v1-keynet (given/RELEASE; addendum lanes/ADDENDUM_thirdaudit_keynet_v1.md, 2026-12-08) also needs
`quote_on_page` `yes` or `no` on every verdict, and every test `not_shown` when it is `no`. Lanes of release thirdaudit-v1 are
checked exactly as before (v1 kept as check_thirdaudit.v1-20261208.py.txt).
"""
import csv, json, os, sys

GRADE = {'A_funded', 'B_done', 'C_proposed', 'D_discussed'}


def main():
    lane = sys.argv[1] if len(sys.argv) > 1 else '.'
    items = {}
    for l in open(os.path.join(lane, 'given/items.jsonl'), encoding='utf-8'):
        if l.strip():
            x = json.loads(l)
            items[x['item']] = x
    rec = {}
    fails, seen = [], set()
    rp = os.path.join(lane, 'given/RELEASE')
    keynet = os.path.exists(rp) and open(rp, encoding='utf-8').read().strip().startswith('thirdaudit-v1-keynet')
    p = os.path.join(lane, 'verdicts.jsonl')
    if not os.path.exists(p):
        fails.append('verdicts.jsonl is missing')
    else:
        for ln, line in enumerate(open(p, encoding='utf-8'), 1):
            if not line.strip():
                continue
            try:
                v = json.loads(line)
            except ValueError as e:
                fails.append(f'line {ln}: not JSON ({e})'); continue
            it = items.get(v.get('item'))
            if it is None:
                fails.append(f'line {ln}: {v.get("item")!r} is not one of your items'); continue
            if v['item'] in seen:
                fails.append(f'line {ln}: {v["item"]} has a second verdict'); continue
            seen.add(v['item'])
            nr = v.get('new_or_repeat')
            if nr not in ('new', 'repeat', 'adds_test'):
                fails.append(f'line {ln}: new_or_repeat {nr!r}')
            elif nr == 'new':
                if str(v.get('of') or '').strip():
                    fails.append(f'line {ln}: `of` must be empty for new')
            else:
                d = it['doc_id']
                if d not in rec:
                    rec[d] = {r['uid'] for r in csv.DictReader(open(os.path.join(lane, it['recorded_file']), newline='', encoding='utf-8'), delimiter='\t')}
                if v.get('of') not in rec[d]:
                    fails.append(f'line {ln}: `of` {v.get("of")!r} is not a uid in {it["recorded_file"]}')
            t = v.get('tests')
            if not isinstance(t, dict) or set(t) != set(it['tests']):
                fails.append(f'line {ln}: tests must have exactly one entry for each of {it["tests"]}')
            else:
                for code, e in t.items():
                    if not isinstance(e, dict) or e.get('verdict') not in ('shown', 'not_shown'):
                        fails.append(f'line {ln}: tests.{code}.verdict must be shown or not_shown')
                    elif e['verdict'] == 'shown' and e.get('fit') not in ('plain', 'strained'):
                        fails.append(f'line {ln}: tests.{code} is shown: fit must be plain or strained')
                    elif e['verdict'] == 'not_shown' and str(e.get('fit') or '').strip():
                        fails.append(f'line {ln}: tests.{code} is not_shown: fit must be empty')
            if v.get('actor_ok') not in ('yes', 'no'):
                fails.append(f'line {ln}: actor_ok must be yes or no')
            if v.get('grade_right') not in ('yes', 'no'):
                fails.append(f'line {ln}: grade_right must be yes or no')
            elif v['grade_right'] == 'no' and (v.get('right_grade') not in GRADE or v.get('right_grade') == it['grade']):
                fails.append(f'line {ln}: grade_right no needs right_grade, a grade other than the item\'s')
            elif v['grade_right'] == 'yes' and str(v.get('right_grade') or '').strip():
                fails.append(f'line {ln}: right_grade must be empty when grade_right is yes')
            if keynet:
                qp = v.get('quote_on_page')
                if qp not in ('yes', 'no'):
                    fails.append(f'line {ln}: quote_on_page must be yes or no (addendum rule 1)')
                elif qp == 'no' and isinstance(t, dict) and any(isinstance(e, dict) and e.get('verdict') == 'shown' for e in t.values()):
                    fails.append(f'line {ln}: quote_on_page is no: every test must be not_shown (addendum rule 1)')
            if len(str(v.get('reason') or '').strip()) < 8:
                fails.append(f'line {ln}: reason is missing')
        for i in items:
            if i not in seen:
                fails.append(f'no verdict for {i}')
    for f in fails[:60]:
        print('FAIL', f)
    if len(fails) > 60:
        print(f'... and {len(fails) - 60} more')
    print(f'items {len(items)}; verdicts {len(seen)}')
    print('CHECK PASS' if not fails else f'CHECK FAIL {len(fails)}')
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
