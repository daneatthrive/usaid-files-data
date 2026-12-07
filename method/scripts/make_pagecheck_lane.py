#!/usr/bin/env python3
"""Build the page-image check lanes: quotations that stand only in OCR text are compared with the page image itself.

Run:  python3 -I scripts/make_pagecheck_lane.py [--per-lane 34]

Rows: every adjudicated row with a test (data/rows/rows_v2.jsonl) whose quotation is not in the PDF's own text layer (it was
read from the page image by the OCR service). For each, the page is rendered from the proven original at 120 dpi into the
lane. In about one item in eight the quotation is altered on purpose (one word replaced, or one digit changed); the key goes
to data/keys/pagecheck_plants.jsonl. Lanes: ./lanes_work/v1/v1_NN (BRIEF.md, given/items.jsonl, given/pages/).
A lane folder that exists is left as it is.
"""
import argparse, csv, hashlib, json, os, random, re, runpy, shutil, subprocess

P = '.'
V1 = './lanes_work/v1'
SWAP = ['regional', 'quarterly', 'internal', 'ministry', 'seventeen', 'military', 'southern', 'voluntary', 'commercial', 'temporary']

BRIEF = '''# Page-image check lane {name} (contract pagecheck-v1; supervisor: the project session)

Your folder: `{F}/`. You write only inside it and read nothing outside it. You launch no lane, use no web, no Grok, run no OCR
program, contact nobody, delete nothing, and never run from `~/.claude`.

## Why
Readers quoted passages from scanned pages of released USAID documents. The quotations were taken from a machine reading (OCR) of
each page. Before anything rests on them, each quotation is compared with the page itself. You are that comparison: you look at
the page image with your own eyes (open each PNG with your file-reading tool) and say whether the page prints the quotation.
**Some quotations have been altered on purpose by the supervisor** (one word replaced, or a digit changed). You are not told which
or how many. A lane that passes an altered quotation is reported by name. Read every quotation against its page word by word.

## What you are given
`given/items.jsonl`: {n} items, each with `item`, `doc_id`, `page`, `image` (a PNG in `given/pages/`) and `quote`.

## What to hand in: `verdicts.jsonl`, one JSON object per item
| field | content |
|---|---|
| `item` | the item id |
| `verdict` | `exact`: the page prints these words, in this order, with these numbers and names (ignore line breaks, hyphens at line ends, straight or curly quote marks, and bullet marks). `differs`: the passage is on the page but one or more words, numbers or names are different, missing or added. `not_found`: the passage is not on this page. `unreadable`: the image cannot be read where the passage would be |
| `as_printed` | for `differs`: the passage exactly as the page prints it. Otherwise `` |
| `what_differs` | for `differs`: the words in the quotation and what the page prints instead, in at most twenty words. Otherwise `` |
Do not judge what the passage means. Do not correct the page. A redaction box inside the passage that the quotation writes as
`[REDACTED]` is `exact`.

## Finishing
1. `python3 -I given/check_pagecheck.py` here until it prints `CHECK PASS`.
2. `REPORT.md`: items checked; counts per verdict; every `differs` and `not_found` with one line each; images that were hard to
   read. Its last line is exactly `pagecheck: complete` or `pagecheck: incomplete <reason>`.
3. `ROUNDS.md`: an entry of at most 30 lines. If it already has an entry you were restarted: keep your files and continue from the
   first item without a verdict.
Time limit: two hours.
'''

CHECKER = r'''#!/usr/bin/env python3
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
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--per-lane', type=int, default=34)
    a = ap.parse_args()
    qs = runpy.run_path(P + '/scripts/build_activities.py', run_name='lib')['quote_source']
    ver = {r['id']: r for r in csv.DictReader(open(P + '/data/record/verification.tsv', newline=''), delimiter='\t')}
    rows = [json.loads(l) for l in open(P + '/data/rows/rows_v2.jsonl', encoding='utf-8')]
    todo = []
    for r in rows:
        if r['tests'] and qs(r['doc_id'], r['page'], r['quote']) in ('OCR of page image', 'spans text layer and OCR'):
            todo.append(r)
    todo.sort(key=lambda r: (r['doc_id'], r['page'], r['uid']))
    seed = open(P + '/data/keys/x2_seed.txt').read().strip()
    rng = random.Random(hashlib.sha256(f'{seed}:pagecheck'.encode()).hexdigest())
    os.makedirs(V1, exist_ok=True)
    open(P + '/scripts/check_pagecheck.py', 'w', encoding='utf-8').write(CHECKER)
    lanes = [todo[i:i + a.per_lane] for i in range(0, len(todo), a.per_lane)]
    keylines, made = [], 0
    n_item = 0
    for li, chunk in enumerate(lanes, 1):
        name = f'v1_{li:02d}'
        F = f'{V1}/{name}'
        picks = set(rng.sample(range(len(chunk)), max(3, len(chunk) // 8))) if len(chunk) >= 6 else set()
        items = []
        for ci, r in enumerate(chunk):
            n_item += 1
            item = f'pc-{n_item:03d}'
            quote = r['quote']
            if ci in picks:
                m = list(re.finditer(r'\d', quote))
                words = [w for w in re.finditer(r'\b[A-Za-z]{6,}\b', quote)]
                if m and rng.random() < 0.4:
                    d = rng.choice(m)
                    nd = str((int(d.group(0)) + rng.choice([2, 3, 5])) % 10)
                    quote = quote[:d.start()] + nd + quote[d.end():]
                    keylines.append(dict(lane=name, item=item, uid=r['uid'], kind='digit', true=d.group(0), planted=nd))
                elif words:
                    w = rng.choice(words[len(words) // 4: max(len(words) // 4 + 1, 3 * len(words) // 4)])
                    new = rng.choice([s for s in SWAP if s.lower() not in quote.lower()])
                    quote = quote[:w.start()] + new + quote[w.end():]
                    keylines.append(dict(lane=name, item=item, uid=r['uid'], kind='word', true=w.group(0), planted=new))
            items.append(dict(item=item, uid=r['uid'], doc_id=r['doc_id'], page=r['page'], image=f'given/pages/{r["doc_id"]}_p{r["page"]:04d}.png', quote=quote))
        if os.path.exists(F):
            continue
        os.makedirs(F + '/given/pages')
        for it in items:
            out = f'{F}/{it["image"]}'
            if not os.path.exists(out):
                src = ver[it['doc_id']]['path']
                r = subprocess.run(['/usr/bin/pdftoppm', '-r', '120', '-f', str(it['page']), '-l', str(it['page']), '-png', '-singlefile', src, out[:-4]],
                                   capture_output=True, timeout=180)
                if r.returncode != 0 or not os.path.exists(out):
                    raise SystemExit(f'could not render {it["doc_id"]} page {it["page"]}: {r.stderr[:200]!r}')
        with open(F + '/given/items.jsonl', 'w', encoding='utf-8') as f:
            f.writelines(json.dumps({k: v for k, v in it.items() if k != 'uid'}, ensure_ascii=False) + '\n' for it in items)
        with open(P + f'/data/keys/pagecheck_items_{name}.jsonl', 'w', encoding='utf-8') as f:   # item -> row uid, kept out of the lane
            f.writelines(json.dumps(dict(item=it['item'], uid=it['uid'])) + '\n' for it in items)
        shutil.copyfile(P + '/scripts/check_pagecheck.py', F + '/given/check_pagecheck.py')
        open(F + '/BRIEF.md', 'w', encoding='utf-8').write(BRIEF.format(name=name, F=F, n=len(items)))
        made += 1
    if keylines and made:
        with open(P + '/data/keys/pagecheck_plants.jsonl', 'a', encoding='utf-8') as f:
            f.writelines(json.dumps(k) + '\n' for k in keylines)
        os.chmod(P + '/data/keys/pagecheck_plants.jsonl', 0o600)
    print(f'rows to check against their page image {len(todo)}; lanes {len(lanes)} (made {made}); altered on purpose {len(keylines)}')


if __name__ == '__main__':
    main()
