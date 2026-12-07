#!/usr/bin/env python3
"""Build the reading lanes of wave x1 (contract lanes/COMMON_extract_v1.md).

Run:  python3 -I scripts/make_extract_lanes.py [--budget 30000] [--engine codex|opus]

1. Writes data/given_text/<doc_id>.txt for every document: each page under a marker line, the PDF's text layer and, where
   data/ocr has one, the OCR of the page image; a spreadsheet's sheets and a video's transcript segments are its pages.
2. Packs whole documents, in the order of usaid.gov's listing, into lanes of about --budget words. A document larger than
   1.5 budgets is cut by pages into parts; each part goes to a different lane and keeps its true page numbers.
3. Writes ./lanes_work/x1/<lane>/ with BRIEF.md, run.sh and given/ (the contract, the checker, docs_index.tsv, docs/). A lane folder
   that already exists is left exactly as it is. Writes x1/LANES.tsv (one line per lane and document).
Refuses to build while OCR pages on the worklist are missing, unless --allow-missing-ocr.
"""
import argparse, csv, glob, json, os, re, shutil, sys

P = '.'
REC = P + '/data/record'
WAVE = './lanes_work/x1'   # lane trees live on the pg pool (canon disk-tiers); --wave-dir overrides for tests
COMMON = P + '/lanes/COMMON_extract_v1.md'
RUN = {
    'codex': ('exec cluster-agents/codex-retry/codex-retry -- codex exec --skip-git-repo-check -s danger-full-access '
              '-C "$F" -m gpt-6.2-sol -c model_reasoning_effort=xhigh -o "$F/last-message.txt" "$PROMPT" < /dev/null'),
    'opus': ('exec claude -p "$PROMPT" --model claude-opus-5-5 --effort medium --dangerously-skip-permissions '
             '--output-format text < /dev/null > "$F/last-message.txt"'),
}


def words(s):
    return len(s.split())


def doc_pages(v, npages):
    """[(page number, [(label, text), ...])] for one document."""
    name, batch = v['filename'], v['batch']
    ext = name.rsplit('.', 1)[-1].lower()
    tpath = f'{P}/data/text/batch{batch}/{name}.txt'
    raw = open(tpath, encoding='utf-8').read().split('\f') if os.path.exists(tpath) else []
    if ext == 'pdf' and raw and not raw[-1].strip() and len(raw) == npages + 1:
        raw = raw[:-1]
    label = {'pdf': 'text layer', 'xlsx': 'spreadsheet sheet', 'mp4': 'machine transcript of video segment'}[ext]
    out = []
    for i in range(max(len(raw), npages if ext == 'pdf' else 0)):
        parts = []
        t = raw[i] if i < len(raw) else ''
        if t.strip():
            parts.append((label, t.rstrip()))
        o = f'{P}/data/ocr/batch{batch}/{name}/p{i + 1:04d}.json'
        if os.path.exists(o):
            d = json.load(open(o))
            if d.get('status') == 'ok' and d.get('text', '').strip() and d['text'].strip() != '[no text]':
                parts.append(('OCR of page image', d['text'].rstrip()))
        if not parts:
            parts.append((label, '[no text on this page]'))
        out.append((i + 1, parts))
    return out


def render(pages):
    return '\n'.join(f'===== page {n} [{lab}] =====\n{txt}\n' for n, parts in pages for lab, txt in parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--budget', type=int, default=30000)
    ap.add_argument('--engine', choices=sorted(RUN), default='codex')
    ap.add_argument('--allow-missing-ocr', action='store_true')
    ap.add_argument('--wave-dir', default=WAVE)
    ap.add_argument('--no-given-text', action='store_true', help='do not rewrite data/given_text (tests)')
    a = ap.parse_args()
    wave = a.wave_dir
    ver = {r['id']: r for r in csv.DictReader(open(REC + '/verification.tsv', newline=''), delimiter='\t')}
    listing = list(csv.DictReader(open(REC + '/official_listing.tsv', newline=''), delimiter='\t'))
    npages = {r['filename']: int(r['pages'] or 0) for r in csv.DictReader(open(REC + '/documents.tsv', newline=''), delimiter='\t')}
    # OCR completeness
    need = set()
    for r in csv.DictReader(open(REC + '/pages.tsv', newline=''), delimiter='\t'):
        if r['filename'].lower().endswith('.pdf') and int(r['chars']) < 40:
            need.add((r['batch'], r['filename'], int(r['page'])))
    for r in csv.DictReader(open(REC + '/image_pages.tsv', newline=''), delimiter='\t'):
        b = next(v['batch'] for v in ver.values() if v['filename'] == r['filename'])
        need.add((b, r['filename'], int(r['page'])))
    missing = [k for k in sorted(need) if not os.path.exists(f'{P}/data/ocr/batch{k[0]}/{k[1]}/p{k[2]:04d}.json')]
    chars = {(r['filename'], int(r['page'])): int(r['chars']) for r in csv.DictReader(open(REC + '/pages.tsv', newline=''), delimiter='\t')}
    notok, declined = [], []
    for k in sorted(need):
        if k in missing:
            continue
        st = json.load(open(f'{P}/data/ocr/batch{k[0]}/{k[1]}/p{k[2]:04d}.json')).get('status')
        if st == 'recitation' and chars.get((k[1], k[2]), 0) >= 40:
            declined.append(k)   # the service declined the page image twice; the page's own text layer is still given
        elif st != 'ok':
            notok.append(k)
    with open(REC + '/ocr_declined.tsv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, delimiter='\t')
        w.writerow(['batch', 'filename', 'page', 'text_layer_chars', 'what_is_missing'])
        w.writerows([k[0], k[1], k[2], chars.get((k[1], k[2]), 0), 'words inside the embedded image, if any'] for k in declined)
    print(f'OCR worklist {len(need)}; missing {len(missing)}; present but not ok {len(notok)}; '
          f'declined by the service on pages that have a text layer {len(declined)} (data/record/ocr_declined.tsv)')
    if (missing or notok) and not a.allow_missing_ocr:
        sys.exit('OCR is not complete: run scripts/ocr_gemini.py first (or pass --allow-missing-ocr)')

    os.makedirs(P + '/data/given_text', exist_ok=True)
    units = []   # (doc_id, title, type, filename, first page, last page, words, text)
    for L in listing:
        v = ver[L['id']]
        pages = doc_pages(v, npages.get(v['filename'], 0))
        full = render(pages)
        if not a.no_given_text:
            with open(f"{P}/data/given_text/{L['id']}.txt.tmp", 'w', encoding='utf-8') as f:
                f.write(full)
            os.replace(f"{P}/data/given_text/{L['id']}.txt.tmp", f"{P}/data/given_text/{L['id']}.txt")
        w = words(full)
        if w <= a.budget * 1.5 or len(pages) < 2:
            units.append((L['id'], L['title'], L['type_on_page'], v['filename'], pages[0][0] if pages else 1, pages[-1][0] if pages else 1, w, full))
        else:   # cut by pages into parts of about one budget
            cur, cw = [], 0
            for pg in pages:
                pw = words(render([pg]))
                if cur and cw + pw > a.budget:
                    units.append((L['id'], L['title'], L['type_on_page'], v['filename'], cur[0][0], cur[-1][0], cw, render(cur)))
                    cur, cw = [], 0
                cur.append(pg); cw += pw
            if cur:
                units.append((L['id'], L['title'], L['type_on_page'], v['filename'], cur[0][0], cur[-1][0], cw, render(cur)))
    # pack: first-fit in listing order; two parts of one document never share a lane
    lanes = []
    for u in units:
        placed = False
        if lanes and lanes[-1]['words'] + u[6] <= a.budget and u[0] not in lanes[-1]['ids']:
            lanes[-1]['units'].append(u); lanes[-1]['words'] += u[6]; lanes[-1]['ids'].add(u[0]); placed = True
        if not placed:
            lanes.append(dict(units=[u], words=u[6], ids={u[0]}))
    os.makedirs(wave, exist_ok=True)
    made = kept = 0
    with open(wave + '/LANES.tsv.tmp', 'w', newline='', encoding='utf-8') as lf:
        lw = csv.writer(lf, delimiter='\t')
        lw.writerow(['lane', 'doc_id', 'first_page', 'last_page', 'words', 'filename'])
        for i, lane in enumerate(lanes, 1):
            name = f'x1_{i:02d}'
            F = f'{wave}/{name}'
            for u in lane['units']:
                lw.writerow([name, u[0], u[4], u[5], u[6], u[3]])
            if os.path.exists(F):
                kept += 1
                continue
            os.makedirs(F + '/given/docs')
            shutil.copyfile(COMMON, F + '/given/COMMON_extract_v1.md')
            shutil.copyfile(P + '/scripts/check_rows.py', F + '/given/check_rows.py')
            with open(F + '/given/docs_index.tsv', 'w', newline='', encoding='utf-8') as f:
                w = csv.writer(f, delimiter='\t')
                w.writerow(['doc_id', 'file', 'title', 'type_on_usaid_gov', 'first_page', 'last_page', 'words'])
                for u in lane['units']:
                    fn = f'{u[0]}.txt'
                    w.writerow([u[0], fn, u[1], u[2], u[4], u[5], u[6]])
                    open(f'{F}/given/docs/{fn}', 'w', encoding='utf-8').write(u[7])
            part_note = ''
            if any(u[4] != 1 or u[5] != npages.get(u[3], u[5]) for u in lane['units'] if u[3].lower().endswith('.pdf')):
                part_note = ('\nOne of your files is a part of a long document (see `first_page` and `last_page` in the index): read the '
                             'pages you were given; other lanes have the rest.\n')
            open(F + '/BRIEF.md', 'w', encoding='utf-8').write(
                f'# Reading lane {name} (wave x1, contract extract-v1; supervisor: the project session)\n\n'
                f'Your folder: `{F}/`. You write only inside it.\n\n'
                f'Read `{F}/given/COMMON_extract_v1.md` completely before anything else; it is your contract and binds you.\n\n'
                f'Your documents: the {len(lane["units"])} files listed in `{F}/given/docs_index.tsv` (about {lane["words"]:,} words), '
                f'texts in `{F}/given/docs/`.{part_note}\n\n'
                f'Hand in, in your folder: `rows.jsonl`, `docs.tsv`, `REPORT.md` (last line `report: complete` or '
                f'`report: incomplete <reason>`), `ROUNDS.md`. Before finishing run `python3 -I given/check_rows.py` here until it '
                f'prints `CHECK PASS`.\n')
            prompt = (f'Read {F}/BRIEF.md completely and carry it out exactly. Work until {F}/REPORT.md ends with '
                      f'report: complete or report: incomplete <reason>.')
            open(F + '/run.sh', 'w', encoding='utf-8').write(
                '#!/bin/bash\n'
                f'# {name}: reading lane of wave x1 (brief BRIEF.md). Started by the shared worker launcher. Supervisor: the project session.\n'
                'set -eu\n'
                f'F={F}\n'
                '[ ! -e "$F/DONE" ] || exit 0\n'
                f'PROMPT="{prompt}"\n'
                + RUN[a.engine] + '\n')
            os.chmod(F + '/run.sh', 0o755)
            made += 1
    os.replace(wave + '/LANES.tsv.tmp', wave + '/LANES.tsv')
    ws = [l['words'] for l in lanes]
    print(f'documents {len(listing)}; units {len(units)}; lanes {len(lanes)} (made {made}, already there {kept}); '
          f'words total {sum(ws):,}; per lane min {min(ws):,} median {sorted(ws)[len(ws) // 2]:,} max {max(ws):,}')


if __name__ == '__main__':
    main()
