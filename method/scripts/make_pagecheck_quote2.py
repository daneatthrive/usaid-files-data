#!/usr/bin/env python3
"""Build the page-image check lane of wave v3 (supervisor, 2026-12-08): the SECOND quotations that stand only in OCR text and that
no page-image check ever took. Wave v1 took main quotations only and wave v2 took a second quotation only when it was set or
changed by the additions of 2026-12-07 (found by the independent check of the READMEs, data/postchecks/20261208_readme_check).
Made from scripts/make_pagecheck_additions.py (wave v2) with the selection widened; its docstring follows.

Run:  python3 -I scripts/make_pagecheck_quote2.py [--per-lane 34]

Items: for every row of data/rows/rows_v2.jsonl that carries a test, its `quote` when it stands only in OCR text (scripts/
build_activities.py quote_source) and no check holds for it yet (wave v1 `exact` with the quotation unchanged since, the
supervisor's own check, or wave v2 on these very words), and its `quote2` when that was set or changed since
data/rows/rows_v2.before-additions-20261207.jsonl (or the row is new) and stands only in OCR text. This is what
scripts/build_doc_checks.py requires for page_or_audio. The page is rendered from the proven original at 120 dpi. About one item in
eight is altered on purpose (one word replaced with a word from a list other than wave v1's, or one digit changed); a lane of six
or more items gets at least three. Keys (mode 600): data/keys/pagecheck_items_v2_NN.jsonl (item, uid, field, text_sha16) and
data/keys/pagecheck_plants_v2.jsonl. Lanes: ./lanes_work/v2/v2_NN. A lane folder that exists is left as it is.
"""
import argparse, csv, hashlib, json, os, random, re, runpy, shutil, subprocess

P = '.'
V2 = './lanes_work/v3'
R = P + '/data/rows'
SWAP = ['western', 'monthly', 'national', 'municipal', 'fifteen', 'civilian', 'central', 'optional', 'industrial', 'provisional']
OCR = ('OCR of page image', 'spans text layer and OCR')


def tsv(p):
    return list(csv.DictReader(open(p, newline='', encoding='utf-8'), delimiter='\t')) if os.path.exists(p) else []


def todo_items():
    qs = runpy.run_path(P + '/scripts/build_activities.py', run_name='lib')['quote_source']
    sha16 = lambda t: hashlib.sha256((t or '').encode('utf-8')).hexdigest()[:16]
    rows = [json.loads(l) for l in open(R + '/rows_v2.jsonl', encoding='utf-8')]
    ocr = {r['uid']: r['verdict'] for r in tsv(R + '/ocr_quote_checks.tsv')}
    ocr_sup = {r['uid']: r['verdict'] for r in tsv(R + '/ocr_quote_checks_supervisor.tsv')}
    v2 = {(r['uid'], r['field'], r['text_sha16']): r['verdict'] for r in tsv(R + '/ocr_quote_checks_additions.tsv') + tsv(R + '/ocr_quote_checks_quote2.tsv')}
    requoted = set()
    if os.path.exists(R + '/corrections_ledger.jsonl'):
        for l in open(R + '/corrections_ledger.jsonl', encoding='utf-8'):
            d = json.loads(l)
            if d.get('decision') == 'final_correction' and 'quote' in d['changed']:
                requoted.add(d['uid'])
    q2_before = {}
    for l in open(R + '/rows_v2.before-additions-20261207.jsonl', encoding='utf-8'):
        r = json.loads(l); q2_before[r['uid']] = r.get('quote2') or ''
    out = []
    for r in rows:
        if not r['tests']:
            continue
        if qs(r['doc_id'], r['page'], r['quote']) in OCR:
            good = ocr_sup.get(r['uid']) == 'exact' or (ocr.get(r['uid']) == 'exact' and r['uid'] not in requoted) \
                or (r['uid'], 'quote', sha16(r['quote'])) in v2
            if not good:
                out.append(dict(uid=r['uid'], field='quote', doc_id=r['doc_id'], page=int(r['page']), text=r['quote'], text_sha16=sha16(r['quote'])))
        q2 = r.get('quote2') or ''
        if q2:      # wave v3: every second quotation, whenever it was set
            pg = int(r.get('quote2_page') or r['page'])
            if qs(r['doc_id'], pg, q2) in OCR and (r['uid'], 'quote2', sha16(q2)) not in v2:
                out.append(dict(uid=r['uid'], field='quote2', doc_id=r['doc_id'], page=pg, text=q2, text_sha16=sha16(q2)))
    out.sort(key=lambda x: (x['doc_id'], x['page'], x['uid'], x['field']))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--per-lane', type=int, default=34)
    a = ap.parse_args()
    v1 = runpy.run_path(P + '/scripts/make_pagecheck_lane.py', run_name='lib')
    BRIEF = v1['BRIEF']
    ver = {r['id']: r for r in tsv(P + '/data/record/verification.tsv')}
    todo = todo_items()
    seed = open(P + '/data/keys/x2_seed.txt').read().strip()
    rng = random.Random(hashlib.sha256(f'{seed}:pagecheck:v3'.encode()).hexdigest())
    os.makedirs(V2, exist_ok=True)
    if not os.path.exists(P + '/scripts/check_pagecheck.py'):
        raise SystemExit('scripts/check_pagecheck.py (written by make_pagecheck_lane.py for wave v1) is missing')
    n = max(1, -(-len(todo) // a.per_lane))
    lanes = [todo[i::n] for i in range(n)] if todo else []
    keylines, made, n_item = [], 0, 0
    for li, chunk in enumerate(lanes, 1):
        name = f'v3_{li:02d}'
        F = f'{V2}/{name}'
        chunk.sort(key=lambda x: (x['doc_id'], x['page'], x['uid'], x['field']))
        k_n = max(3, len(chunk) // 8) if len(chunk) >= 6 else (1 if len(chunk) >= 2 else 0)
        picks = set(rng.sample(range(len(chunk)), k_n))
        items, plants = [], []
        for ci, it in enumerate(chunk):
            n_item += 1
            item = f'pc3-{n_item:03d}'
            quote = it['text']
            if ci in picks:
                m = list(re.finditer(r'\d', quote))
                words = list(re.finditer(r'\b[A-Za-z]{6,}\b', quote))
                if m and rng.random() < 0.4:
                    d = rng.choice(m)
                    nd = str((int(d.group(0)) + rng.choice([2, 3, 5])) % 10)
                    quote = quote[:d.start()] + nd + quote[d.end():]
                    plants.append(dict(lane=name, item=item, uid=it['uid'], field=it['field'], kind='digit', true=d.group(0), planted=nd))
                elif words:
                    w = rng.choice(words[len(words) // 4: max(len(words) // 4 + 1, 3 * len(words) // 4)])
                    new = rng.choice([s for s in SWAP if s.lower() not in quote.lower()])
                    quote = quote[:w.start()] + new + quote[w.end():]
                    plants.append(dict(lane=name, item=item, uid=it['uid'], field=it['field'], kind='word', true=w.group(0), planted=new))
            items.append(dict(item=item, uid=it['uid'], field=it['field'], text_sha16=it['text_sha16'], doc_id=it['doc_id'], page=it['page'],
                              image=f'given/pages/{it["doc_id"]}_p{it["page"]:04d}.png', quote=quote))
        if os.path.exists(F):
            continue
        os.makedirs(F + '/given/pages')
        for it in items:
            out = f'{F}/{it["image"]}'
            if not os.path.exists(out):
                r = subprocess.run(['/usr/bin/pdftoppm', '-r', '120', '-f', str(it['page']), '-l', str(it['page']), '-png', '-singlefile',
                                    ver[it['doc_id']]['path'], out[:-4]], capture_output=True, timeout=180)
                if r.returncode != 0 or not os.path.exists(out):
                    raise SystemExit(f'could not render {it["doc_id"]} page {it["page"]}: {r.stderr[:200]!r}')
        with open(F + '/given/items.jsonl', 'w', encoding='utf-8') as f:
            f.writelines(json.dumps({k: v for k, v in it.items() if k in ('item', 'doc_id', 'page', 'image', 'quote')}, ensure_ascii=False) + '\n'
                         for it in items)
        kp = P + f'/data/keys/pagecheck_items_{name}.jsonl'
        with open(kp, 'w', encoding='utf-8') as f:
            f.writelines(json.dumps({k: it[k] for k in ('item', 'uid', 'field', 'text_sha16')}) + '\n' for it in items)
        os.chmod(kp, 0o600)
        shutil.copyfile(P + '/scripts/check_pagecheck.py', F + '/given/check_pagecheck.py')
        open(F + '/BRIEF.md', 'w', encoding='utf-8').write(BRIEF.format(name=name, F=F, n=len(items)))
        keylines += plants
        made += 1
    if keylines:
        kp = P + '/data/keys/pagecheck_plants_v3.jsonl'
        with open(kp, 'a', encoding='utf-8') as f:
            f.writelines(json.dumps(k) + '\n' for k in keylines)
        os.chmod(kp, 0o600)
    print(f'quotations to compare with their page image {len(todo)} (quote {sum(1 for x in todo if x["field"] == "quote")}, '
          f'quote2 {sum(1 for x in todo if x["field"] == "quote2")}); lanes {len(lanes)} (made {made}); altered on purpose {len(keylines)}')


if __name__ == '__main__':
    main()
