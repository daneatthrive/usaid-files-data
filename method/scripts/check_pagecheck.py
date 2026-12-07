#!/usr/bin/env python3
"""Check a page-image lane's hand-in. Run in the lane folder: python3 -I given/check_pagecheck.py  (or with the folder as argument)."""
import json, os, sys
lane = sys.argv[1] if len(sys.argv) > 1 else '.'
items = [json.loads(l)['item'] for l in open(os.path.join(lane, 'given/items.jsonl'), encoding='utf-8') if l.strip()]
fails, seen = [], set()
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
        if v.get('item') not in items:
            fails.append(f'line {ln}: {v.get("item")!r} is not one of your items'); continue
        if v['item'] in seen:
            fails.append(f'line {ln}: {v["item"]} has a second verdict'); continue
        seen.add(v['item'])
        if v.get('verdict') not in ('exact', 'differs', 'not_found', 'unreadable'):
            fails.append(f'line {ln}: verdict {v.get("verdict")!r}')
        if v.get('verdict') == 'differs' and (len(str(v.get('as_printed', ''))) < 10 or not str(v.get('what_differs', '')).strip()):
            fails.append(f'line {ln}: differs needs as_printed and what_differs')
    for i in items:
        if i not in seen:
            fails.append(f'no verdict for {i}')
for f in fails[:60]:
    print('FAIL', f)
print(f'items {len(items)}; verdicts {len(seen)}')
print('CHECK PASS' if not fails else f'CHECK FAIL {len(fails)}')
sys.exit(0 if not fails else 1)
