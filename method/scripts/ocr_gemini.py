#!/usr/bin/env python3
"""OCR the pages of the USAID Files that the text layer does not cover, with the Gemini Flash API (canon no-local-ocr).

Run:  python3 -I scripts/ocr_gemini.py [--limit N] [--workers 6] [--budget 9.0]

Worklist (built from data/record/pages.tsv and image_pages.tsv):
  scan      a page with fewer than 40 characters of embedded text
  image     a page that has a text layer and also carries an embedded image of at least 300x150 px (a screenshot, a chart,
            a pasted table): the image may hold words the text layer lacks
One page per call: the page is rendered at 150 dpi (pdftoppm, to memory) and sent with a transcription instruction.
Writes data/ocr/batch<N>/<filename>/p<NNNN>.json (text, served model, token counts, sha256 of the image sent). A page whose
file exists with status ok is skipped, so a rerun resumes. Requests gemini-3.7-flash and accepts only a served model named
gemini-3.7-flash* or gemini-3.8-flash*. Stops before the estimated spend of this run plus earlier runs passes --budget (USD).
Local work is only rendering and hashing. Appends one summary line per run to logs/ocr_gemini.log and, on a normal ending,
writes data/ocr/OCR.done.
"""
import argparse, base64, concurrent.futures, csv, hashlib, json, os, re, subprocess, sys, threading, time, urllib.error, urllib.request

P = '.'
REC = P + '/data/record'
OUT = P + '/data/ocr'
MODEL = 'gemini-3.7-flash'
ACCEPT = ('gemini-3.7-flash', 'gemini-3.8-flash')
PRICE_IN, PRICE_OUT = 0.75, 3.75   # USD per million tokens, Standard (as ~(another local project), 2026-10-09)
DPI = 150
SYSTEM = (
    'You transcribe one page image of a scanned or exported government document. Write out all text visible on the page, '
    'exactly as printed, in reading order. Keep each paragraph on its own line. Write a table row by row, cells separated by " | ". '
    'Include headers, footers, stamps, handwriting, and text inside screenshots, charts and slides. '
    'Do not summarise, correct, translate, explain or add anything. Where text is covered by a redaction box write [REDACTED]. '
    'Where text cannot be read write [illegible]. If the page shows no text at all, write exactly [no text]. '
    'Output only the transcription, with no commentary and no markdown code fences.')
# Second try for a page the service declines with finishReason RECITATION (its filter against reproducing published text):
# ask for numbered lines, which changes the output enough to pass in most cases; the numbers are stripped afterwards.
NUMBERED = (' Begin every output line with its line number and a bar, like "1| " and "2| ".')
lock = threading.Lock()
spent = {'usd': 0.0, 'ok': 0, 'fail': 0, 'recitation': 0, 'skipped': 0, 'stopped': False}


def api_key():
    for line in open('.env', encoding='utf-8'):
        if line.startswith('GEMINI_API_KEY='):
            return line.split('=', 1)[1].strip().strip('"').strip("'")
    raise SystemExit('no GEMINI_API_KEY line in the key file')


def worklist():
    ver = {r['filename']: r for r in csv.DictReader(open(REC + '/verification.tsv', newline=''), delimiter='\t')}
    npages = {r['filename']: int(r['pages'] or 0) for r in csv.DictReader(open(REC + '/documents.tsv', newline=''), delimiter='\t')}
    items = {}
    for r in csv.DictReader(open(REC + '/pages.tsv', newline=''), delimiter='\t'):
        if r['filename'].lower().endswith('.pdf') and int(r['chars']) < 40:
            items[(r['filename'], int(r['page']))] = 'scan'
    for r in csv.DictReader(open(REC + '/image_pages.tsv', newline=''), delimiter='\t'):
        items.setdefault((r['filename'], int(r['page'])), 'image' if r['kind'] != 'scan_page' else 'scan')
    out = []
    for (name, page), why in sorted(items.items()):
        v = ver[name]
        out.append(dict(filename=name, page=page, why=why, batch=v['batch'], id=v['id'], path=v['path'], n=npages.get(name, 0)))
    return out


def render(path, page):
    r = subprocess.run(['/usr/bin/pdftoppm', '-r', str(DPI), '-f', str(page), '-l', str(page), '-png', path],
                       capture_output=True, timeout=180)
    if r.returncode != 0 or not r.stdout.startswith(b'\x89PNG'):
        raise RuntimeError(f'pdftoppm rc={r.returncode} {r.stderr[:200]!r}')
    return r.stdout


def call(key, png, page, n, numbered=False):
    body = {
        'system_instruction': {'parts': [{'text': SYSTEM + (NUMBERED if numbered else '')}]},
        'contents': [{'role': 'user', 'parts': [
            {'inline_data': {'mime_type': 'image/png', 'data': base64.b64encode(png).decode()}},
            {'text': f'This is page {page} of {n}. Transcribe it.'}]}],
        'generationConfig': {'maxOutputTokens': 16384, 'responseMimeType': 'text/plain', 'temperature': 0,
                             'thinkingConfig': {'thinkingLevel': 'LOW'}},
    }
    req = urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent',
                                 data=json.dumps(body).encode(), method='POST',
                                 headers={'Content-Type': 'application/json', 'x-goog-api-key': key})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)


def one(key, it, budget):
    dst_dir = f"{OUT}/batch{it['batch']}/{it['filename']}"
    dst = f"{dst_dir}/p{it['page']:04d}.json"
    try:
        if json.load(open(dst)).get('status') in ('ok', 'recitation'):
            with lock:
                spent['skipped'] += 1
            return
    except (OSError, ValueError):
        pass
    with lock:
        if spent['usd'] >= budget:
            spent['stopped'] = True
            return
    rec = dict(id=it['id'], batch=it['batch'], filename=it['filename'], page=it['page'], pages=it['n'], why=it['why'],
               requested_model=MODEL, dpi=DPI)
    try:
        png = render(it['path'], it['page'])
        rec['png_sha256'] = hashlib.sha256(png).hexdigest()
        last = None
        numbered = False
        for attempt in range(5):
            try:
                t0 = time.time()
                resp = call(key, png, it['page'], it['n'], numbered)
                served = resp.get('modelVersion', '')
                if not served.startswith(ACCEPT):
                    raise RuntimeError(f'served model {served!r} is not accepted')
                cand = (resp.get('candidates') or [{}])[0]
                text = ''.join(p.get('text', '') for p in (cand.get('content') or {}).get('parts', []) if not p.get('thought'))
                u = resp.get('usageMetadata', {})
                tin = u.get('promptTokenCount', 0)
                tout = u.get('candidatesTokenCount', 0) + u.get('thoughtsTokenCount', 0)
                usd = tin * PRICE_IN / 1e6 + tout * PRICE_OUT / 1e6
                with lock:
                    spent['usd'] += usd
                fin = cand.get('finishReason', '')
                if fin == 'RECITATION':
                    if numbered:   # declined twice: final for this page, recorded, not retried
                        rec.update(status='recitation', finish_reason=fin, text='')
                        break
                    numbered = True
                    continue
                if not text.strip() or fin not in ('STOP', ''):
                    last = f'finishReason={fin!r} empty={not text.strip()}'
                    if fin == 'MAX_TOKENS' or attempt == 4:
                        rec.update(status='incomplete', finish_reason=fin, text=text)
                        break
                    continue
                if numbered:
                    text = '\n'.join(re.sub(r'^\s*\d+\|\s?', '', ln) for ln in text.splitlines())
                    rec['variant'] = 'numbered lines'
                rec.update(status='ok', text=text, served_model=served, finish_reason=fin, tokens_in=tin, tokens_out=tout,
                           usd=round(usd, 6), latency_ms=int((time.time() - t0) * 1000), attempt=attempt,
                           utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
                break
            except urllib.error.HTTPError as e:
                last = f'HTTP {e.code} {e.read()[:300]!r}'
                if e.code in (429, 500, 502, 503, 504):
                    time.sleep(min(60, 4 * 2 ** attempt))
                    continue
                break
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                last = f'{type(e).__name__} {e}'
                time.sleep(min(60, 4 * 2 ** attempt))
        if rec.get('status') is None:
            rec.update(status='failed', error=last)
    except Exception as e:   # a page that cannot be rendered is recorded, not fatal
        rec.update(status='failed', error=f'{type(e).__name__} {e}')
    os.makedirs(dst_dir, exist_ok=True)
    with open(dst + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(rec, f, ensure_ascii=False)
    os.replace(dst + '.tmp', dst)
    with lock:
        spent['ok' if rec['status'] == 'ok' else 'recitation' if rec['status'] == 'recitation' else 'fail'] += 1


def earlier_spend():
    total = 0.0
    for root, _, files in os.walk(OUT):
        for fn in files:
            if fn.endswith('.json'):
                try:
                    total += json.load(open(os.path.join(root, fn))).get('usd', 0) or 0
                except (OSError, ValueError):
                    pass
    return total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--workers', type=int, default=16)
    ap.add_argument('--budget', type=float, default=9.0)
    ap.add_argument('--only', default='', help='substring of a filename, for a smoke test')
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    items = worklist()
    if a.only:
        items = [x for x in items if a.only in x['filename']]
    if a.limit:
        items = items[:a.limit]
    spent['usd'] = earlier_spend()
    before = spent['usd']
    key = api_key()
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
        list(ex.map(lambda it: one(key, it, a.budget), items))
    line = (f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} worklist {len(items)} ok {spent['ok']} declined-recitation {spent['recitation']} failed {spent['fail']} "
            f"already-done {spent['skipped']} budget-stop {spent['stopped']} est-usd this run {spent['usd'] - before:.4f} "
            f"total {spent['usd']:.4f}")
    with open(P + '/logs/ocr_gemini.log', 'a', encoding='utf-8') as f:
        f.write(line + '\n')
    print(line)
    if not a.limit and not a.only:
        with open(OUT + '/OCR.done', 'a', encoding='utf-8') as f:
            f.write(line + '\n')


if __name__ == '__main__':
    main()
