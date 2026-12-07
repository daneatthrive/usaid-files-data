#!/usr/bin/env python3
"""Struck-text sweep: which kept rows quote words a document shows struck through (docs/waves/CLOSING_ROUND3_struck_text.md, step 1).

Run:  nice -n 19 python3 -I scripts/check_struck_text.py [--jobs 4] [--only DOC_ID ...] [--control-pdf FILE] [--no-render]

Reads only: data/originals (through data/record/verification.tsv), data/given_text, data/rows/rows_v2.jsonl, activities.jsonl.
How each kind of page is checked:
  PDF pages with a text layer   the words and their boxes (`/usr/bin/pdftotext -bbox-layout`, one call per document) and the page's
                                vector drawings (`/usr/bin/pdftocairo -svg -f N -l N ... -`, to stdout, one call per such page; both in
                                points from the top left). A word is struck when a near-horizontal stroked line (line width at most
                                2.5 pt) or a thin filled bar (height at most 2.5 pt) crosses its box between 25% and 75% of the box's
                                height and covers at least 60% of its width. A line at the foot of the box (an underline) or at or
                                outside its edges (a table rule) does not count. What this cannot see: a deletion shown only by colour,
                                by a struck-through image of text, or by a line drawn as a text glyph; and a line that meets vertical rules at both ends is
                                taken for a table rule (a cell border can cross text that spills over it).
  PDF annotations               the bytes of the file and of every Flate stream in it are searched for `/StrikeOut` (counted per
                                document; a drawn annotation is also caught by the stroke test, which reads what pdftocairo draws).
  pages read by OCR             the OCR's own strike marks `~~...~~` in data/given_text.
  xlsx originals                fonts with <strike/> in xl/styles.xml and rich-text runs with <strike/> in xl/sharedStrings.xml.
  transcripts of the videos     nothing to see (counted).
  margin balloons               labels `Deleted:`, `Formatted:`, `Commented [` in data/given_text; the words after `Deleted:` up to
                                the next label or a blank line count as struck (field `balloon`).
Then every kept row's `quote` (on its page) and `quote2` (on its quote2_page) is found as a word sequence (the normalisation of
scripts/check_quotes.py; a hyphen at a line end may join two words), first in the text layer's words, then in the OCR text, and every
struck word inside the span is listed.
Writes data/rows/struck_text_docs.tsv (one line per document), data/rows/struck_text_hits.tsv (one line per row and field with a
struck word), data/rows/struck_text_unlocated.tsv (rows whose quotation could not be placed as a word sequence on a page with a text
layer or OCR text, so not checked word by word; with the page's struck words and those that also stand among the quotation's words),
data/rows/struck_text_pages.tsv (every page with a struck word), renders the three text-layer pages with the most struck words, and renders every hit page at 110 dpi to data/record/struck_pages/<doc>_p<page>.png
(unless --no-render). --control-pdf FILE runs the stroke test on one file only and prints the struck words (writes nothing).
"""
import argparse, collections, csv, html, json, os, re, subprocess, sys, unicodedata, zipfile, zlib
from concurrent.futures import ProcessPoolExecutor
import xml.etree.ElementTree as ET

P = '.'
R = P + '/data/rows'
MARK = re.compile(r'^===== page (\d+) \[([^\]]+)\] =====$', re.M)
MAXW = 2.5          # the thickest stroke or bar that still counts as a strike line, in points
LABEL = re.compile(r'(Deleted:|Formatted:|Commented \[|Inserted:)')


def norm(s):
    s = unicodedata.normalize('NFKC', s).replace('­', '')
    s = s.replace('’', "'").replace('‘', "'").replace('“', '"').replace('”', '"').replace('–', '-').replace('—', '-')
    return re.sub(r'\s+', ' ', s).strip()


# ---------------------------------------------------------------- geometry from the SVG that pdftocairo draws
def parse_transform(t):
    m = [1, 0, 0, 1, 0, 0]
    for name, args in re.findall(r'(\w+)\s*\(([^)]*)\)', t or ''):
        v = [float(x) for x in re.split(r'[\s,]+', args.strip()) if x]
        if name == 'matrix':
            n = v
        elif name == 'translate':
            n = [1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0]
        elif name == 'scale':
            n = [v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0]
        else:
            continue
        m = mul(m, n)
    return m


def mul(a, b):
    return [a[0] * b[0] + a[2] * b[1], a[1] * b[0] + a[3] * b[1], a[0] * b[2] + a[2] * b[3], a[1] * b[2] + a[3] * b[3],
            a[0] * b[4] + a[2] * b[5] + a[4], a[1] * b[4] + a[3] * b[5] + a[5]]


def ap(m, x, y):
    return m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]


def subpaths(d):
    """Absolute subpaths as lists of (command, point); curves keep only their end points (they are never strike lines)."""
    out, cur, x, y, start = [], [], 0.0, 0.0, (0.0, 0.0)
    toks = re.findall(r'[MLHVCSQTAZmlhvcsqtaz]|-?[\d.]+(?:e-?\d+)?', d or '')
    i, cmd = 0, None
    while i < len(toks):
        t = toks[i]
        if t.isalpha():
            cmd = t; i += 1
            if cmd in 'Zz':
                if cur:
                    cur.append(('L', start)); out.append(cur); cur = []
                x, y = start
            continue
        try:
            if cmd in ('M', 'm'):
                nx, ny = float(toks[i]), float(toks[i + 1]); i += 2
                if cmd == 'm':
                    nx, ny = x + nx, y + ny
                if cur:
                    out.append(cur)
                cur = [('M', (nx, ny))]; x, y = nx, ny; start = (x, y)
                cmd = 'L' if cmd == 'M' else 'l'
            elif cmd in ('L', 'l'):
                nx, ny = float(toks[i]), float(toks[i + 1]); i += 2
                if cmd == 'l':
                    nx, ny = x + nx, y + ny
                cur.append(('L', (nx, ny))); x, y = nx, ny
            elif cmd in ('H', 'h'):
                nx = float(toks[i]); i += 1
                nx = x + nx if cmd == 'h' else nx
                cur.append(('L', (nx, y))); x = nx
            elif cmd in ('V', 'v'):
                ny = float(toks[i]); i += 1
                ny = y + ny if cmd == 'v' else ny
                cur.append(('L', (x, ny))); y = ny
            elif cmd in ('C', 'c'):
                v = [float(t) for t in toks[i:i + 6]]; i += 6
                nx, ny = (v[4], v[5]) if cmd == 'C' else (x + v[4], y + v[5])
                cur.append(('C', (nx, ny))); x, y = nx, ny
            elif cmd in ('Q', 'q', 'S', 's'):
                v = [float(t) for t in toks[i:i + 4]]; i += 4
                nx, ny = (v[2], v[3]) if cmd in 'QS' else (x + v[2], y + v[3])
                cur.append(('C', (nx, ny))); x, y = nx, ny
            elif cmd in ('T', 't'):
                v = [float(t) for t in toks[i:i + 2]]; i += 2
                nx, ny = (v[0], v[1]) if cmd == 'T' else (x + v[0], y + v[1])
                cur.append(('C', (nx, ny))); x, y = nx, ny
            elif cmd in ('A', 'a'):
                v = [float(t) for t in toks[i:i + 7]]; i += 7
                nx, ny = (v[5], v[6]) if cmd == 'A' else (x + v[5], y + v[6])
                cur.append(('C', (nx, ny))); x, y = nx, ny
            else:
                i += 1
        except (IndexError, ValueError):
            break
    if cur:
        out.append(cur)
    return out


def style_of(e, inherited):
    st = dict(inherited)
    for k in ('fill', 'stroke', 'stroke-width'):
        if k in e.attrib:
            st[k] = e.attrib[k]
    for part in (e.attrib.get('style') or '').split(';'):
        if ':' in part:
            k, v = part.split(':', 1)
            if k.strip() in ('fill', 'stroke', 'stroke-width'):
                st[k.strip()] = v.strip()
    return st


def bars_of(page_el):
    """Near-horizontal thin lines and bars drawn on one page: (y, x1, x2, thickness), page points from the top left."""
    bars, verts = [], []

    def walk(e, m, st):
        tag = e.tag.split('}')[-1]
        if tag in ('defs', 'clipPath', 'mask', 'pattern', 'symbol', 'marker'):
            return
        m = mul(m, parse_transform(e.attrib.get('transform')))
        st = style_of(e, st)
        if tag == 'path' or tag == 'rect' or tag == 'line':
            if tag == 'rect':
                x, y, w, h = (float(e.attrib.get(k, 0)) for k in ('x', 'y', 'width', 'height'))
                sps = [[('M', (x, y)), ('L', (x + w, y)), ('L', (x + w, y + h)), ('L', (x, y + h)), ('L', (x, y))]]
            elif tag == 'line':
                sps = [[('M', (float(e.attrib.get('x1', 0)), float(e.attrib.get('y1', 0)))), ('L', (float(e.attrib.get('x2', 0)), float(e.attrib.get('y2', 0))))]]
            else:
                sps = subpaths(e.attrib.get('d'))
            sy = (m[1] ** 2 + m[3] ** 2) ** 0.5
            stroked = st.get('stroke', 'none') not in ('none', '')
            filled = st.get('fill', 'black') not in ('none', '')
            lw = float(re.sub(r'[^\d.]', '', st.get('stroke-width', '1')) or 1) * sy
            for sp in sps:
                pts = [ap(m, *p) for _, p in sp]
                kinds = [k for k, _ in sp]
                if stroked and lw <= MAXW:
                    for (k, a), (k2, b) in zip(zip(kinds, pts), zip(kinds[1:], pts[1:])):
                        if k2 == 'L' and abs(a[1] - b[1]) <= 0.6 and abs(a[0] - b[0]) >= 2:
                            bars.append(((a[1] + b[1]) / 2, min(a[0], b[0]), max(a[0], b[0]), lw))
                        elif k2 == 'L' and abs(a[0] - b[0]) <= 0.6 and abs(a[1] - b[1]) >= 2:
                            verts.append(((a[0] + b[0]) / 2, min(a[1], b[1]), max(a[1], b[1])))
                if filled and len(pts) >= 4 and all(k in ('M', 'L') for k in kinds):
                    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                    w, h = max(xs) - min(xs), max(ys) - min(ys)
                    rect = all(abs(p[0] - min(xs)) < 0.05 or abs(p[0] - max(xs)) < 0.05 for p in pts) and \
                        all(abs(p[1] - min(ys)) < 0.05 or abs(p[1] - max(ys)) < 0.05 for p in pts)
                    if rect and 0 < h <= MAXW and w >= 2 and w > 3 * h:
                        bars.append(((min(ys) + max(ys)) / 2, min(xs), max(xs), h))
                    elif rect and 0 < w <= MAXW and h >= 2 and h > 3 * w:
                        verts.append(((min(xs) + max(xs)) / 2, min(ys), max(ys)))
        for c in e:
            walk(c, m, st)
    walk(page_el, [1, 0, 0, 1, 0, 0], {})
    # a table rule meets the cell's vertical rules at both its ends; a strike line does not (it may start at a cell border, as the
    # struck "(SBU)" marks of publication-022 do). A line meeting vertical rules at both ends is a rule even where text spills over
    # it (a data-sheet cell, publication-022 p. 18), so it does not count.
    meets = lambda b, x: any(v[1] - 2.5 <= b[0] <= v[2] + 2.5 and abs(v[0] - x) <= 2.5 for v in verts)
    return [b for b in bars if not (meets(b, b[1]) and meets(b, b[2]))]   # a rule meets vertical rules at both ends; a strike may start at a cell border


def struck_flags(words, bars):
    """words: [(x0, y0, x1, y1, text)]; True where a bar crosses the box between 25% and 75% of its height over 60% of its width."""
    out = []
    for x0, y0, x1, y1, _ in words:
        h, w = y1 - y0, x1 - x0
        hit = False
        if h > 0 and w > 0:
            for y, bx0, bx1, th in bars:
                if y0 + 0.25 * h <= y <= y0 + 0.75 * h and th <= 0.5 * h:
                    if min(x1, bx1) - max(x0, bx0) >= 0.6 * w:
                        hit = True; break
        out.append(hit)
    return out


def bbox_pages(pdf):
    """{page: [(x0, y0, x1, y1, word)]} from one pdftotext -bbox-layout call."""
    r = subprocess.run(['/usr/bin/pdftotext', '-bbox-layout', pdf, '-'], capture_output=True, timeout=900)
    s = r.stdout.decode('utf-8', 'replace')
    pages, n = {}, 0
    for m in re.finditer(r'<page [^>]*>|<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', s):
        if m.group(0).startswith('<page'):
            n += 1; pages[n] = []
        else:
            pages[n].append((float(m.group(1)), float(m.group(2)), float(m.group(3)), float(m.group(4)), html.unescape(m.group(5))))
    return pages


def page_bars(pdf, page):
    r = subprocess.run(['/usr/bin/pdftocairo', '-svg', '-f', str(page), '-l', str(page), pdf, '-'], capture_output=True, timeout=600)
    if r.returncode != 0 or not r.stdout:
        return None
    try:
        root = ET.fromstring(r.stdout)
    except ET.ParseError:
        return None
    return bars_of(root)


def annotations(pdf):
    b = open(pdf, 'rb').read()
    n = b.count(b'/StrikeOut')
    for m in re.finditer(rb'stream\r?\n', b):
        end = b.find(b'endstream', m.end())
        if end < 0:
            continue
        try:
            n += zlib.decompress(b[m.end():end]).count(b'/StrikeOut')
        except zlib.error:
            pass
    return n


def xlsx_struck(path):
    """Strings shown with a struck font: rich-text runs and cells whose style's font is struck."""
    out = []
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        st = z.read('xl/styles.xml').decode('utf-8', 'replace') if 'xl/styles.xml' in names else ''
        fonts = re.findall(r'<font>(.*?)</font>|<font/>', re.search(r'<fonts[^>]*>(.*?)</fonts>', st, re.S).group(1), re.S) if '<fonts' in st else []
        struck_fonts = {i for i, f in enumerate(fonts) if '<strike' in (f or '') and 'val="0"' not in (f or '')}
        xfs = re.findall(r'<xf [^>]*fontId="(\d+)"', re.search(r'<cellXfs[^>]*>(.*?)</cellXfs>', st, re.S).group(1)) if '<cellXfs' in st else []
        struck_xf = {i for i, f in enumerate(xfs) if int(f) in struck_fonts}
        sst = z.read('xl/sharedStrings.xml').decode('utf-8', 'replace') if 'xl/sharedStrings.xml' in names else ''
        strings = re.findall(r'<si>(.*?)</si>', sst, re.S)
        for si in strings:
            for run in re.findall(r'<r>(.*?)</r>', si, re.S):
                if re.search(r'<strike(?! val="0")', run):
                    out.append(html.unescape(''.join(re.findall(r'<t[^>]*>(.*?)</t>', run, re.S))))
        plain = [html.unescape(''.join(re.findall(r'<t[^>]*>(.*?)</t>', si, re.S))) for si in strings]
        for nm in names:
            if nm.startswith('xl/worksheets/') and nm.endswith('.xml'):
                ws = z.read(nm).decode('utf-8', 'replace')
                for c in re.finditer(r'<c [^>]*?s="(\d+)"[^>]*?(?:t="(\w+)")?[^>]*>(.*?)</c>', ws, re.S):
                    if int(c.group(1)) in struck_xf:
                        v = re.search(r'<v>(.*?)</v>', c.group(3), re.S)
                        if v:
                            out.append(plain[int(v.group(1))] if c.group(2) == 's' and v.group(1).isdigit() and int(v.group(1)) < len(plain) else html.unescape(v.group(1)))
    return [s for s in out if s.strip()]


# ---------------------------------------------------------------- words with struck flags, and finding a quotation among them
def tokens_ocr(text):
    """[(word, struck)] from OCR text, the `~~` marks toggling struck."""
    out, on = [], False
    for tok in text.split():
        parts = tok.split('~~')
        word = ''.join(parts)
        flags = []
        for k, part in enumerate(parts):
            if part:
                flags.append(on)
            if k < len(parts) - 1:
                on = not on
        if word.strip():
            out.append((word, any(flags) if flags else on))
    return out


def find_span(tokens, quote):
    """Index range (i, j) of the quotation's words among the tokens, or None."""
    q = norm(quote.replace('~', ''))
    if not q:
        return None
    toks = [norm(t.replace('~', '')) for t, _ in tokens]
    for join_hyphen, drop_hyphen in ((False, False), (True, False), (True, True)):
        s, idx = [], []
        for k, t in enumerate(toks):
            if s and not (join_hyphen and toks[k - 1].endswith('-')):
                s.append(' '); idx.append(k)
            if join_hyphen and drop_hyphen and toks[k - 1:k] and toks[k - 1].endswith('-') and s and s[-1] == '-':
                s.pop(); idx.pop()
            for ch in t:
                s.append(ch); idx.append(k)
        S = ''.join(s)
        for qq in (q, q.replace('- ', '-'), q.replace('- ', '')):
            at = S.find(qq)
            if at >= 0 and qq:
                return idx[at], idx[at + len(qq) - 1] + 1
    return None


def check_doc(job):
    doc, path, sections, want_render = job
    ext = os.path.splitext(path)[1].lower()
    res = dict(doc_id=doc, format=ext[1:], pages=len(sections), text_layer_pages=0, ocr_pages=0, transcript_pages=0, sheets=0, strikeout_annotations=0,
               balloon_labels=0, struck_text_layer=0, struck_ocr=0, struck_xlsx=0, svg_failed=0)
    words = {}          # page -> {'text layer': [(word, struck)], 'OCR': [...], 'balloon': [deleted texts], 'xlsx': [struck strings]}
    labels = {p: [lab for lab, _ in secs] for p, secs in sections.items()}
    if ext == '.pdf':
        res['strikeout_annotations'] = annotations(path)
        tl_pages = [p for p, labs in labels.items() if 'text layer' in labs]
        if tl_pages:
            bb = bbox_pages(path)
            for p in tl_pages:
                ws = bb.get(p, [])
                res['text_layer_pages'] += 1
                if not ws:
                    continue
                bars = page_bars(path, p)
                if bars is None:
                    res['svg_failed'] += 1; bars = []
                fl = struck_flags(ws, bars)
                words.setdefault(p, {})['text layer'] = [(w[4], f) for w, f in zip(ws, fl)]
                res['struck_text_layer'] += sum(fl)
    if ext == '.xlsx':
        xs = xlsx_struck(path)
        res['struck_xlsx'] = sum(len(x.split()) for x in xs)
        for p, labs in labels.items():
            if any('spreadsheet' in l for l in labs):
                words.setdefault(p, {})['xlsx'] = xs
    for p, secs in sections.items():
        for lab, body in secs:
            if 'OCR' in lab:
                res['ocr_pages'] += 1
                tk = tokens_ocr(body)
                words.setdefault(p, {})['OCR'] = tk
                res['struck_ocr'] += sum(1 for _, f in tk if f)
            if 'transcript' in lab:
                res['transcript_pages'] += 1
            if 'spreadsheet' in lab:
                res['sheets'] += 1
            if LABEL.search(body):
                res['balloon_labels'] += len(LABEL.findall(body))
                dels = []
                for m in re.finditer(r'Deleted:', body):
                    rest = body[m.end():]
                    stop = re.search(r'Deleted:|Formatted:|Commented \[|Inserted:|\n\s*\n', rest)
                    dels.append(rest[:stop.start() if stop else len(rest)])
                if dels:
                    words.setdefault(p, {}).setdefault('balloon', []).extend(dels)
    return res, words


def main():
    ap_ = argparse.ArgumentParser()
    ap_.add_argument('--jobs', type=int, default=4)
    ap_.add_argument('--only', nargs='*', default=[])
    ap_.add_argument('--control-pdf', default='')
    ap_.add_argument('--no-render', action='store_true')
    a = ap_.parse_args()
    if a.control_pdf:
        bb = bbox_pages(a.control_pdf)
        for p, ws in sorted(bb.items()):
            fl = struck_flags(ws, page_bars(a.control_pdf, p) or [])
            print(f'page {p}: words {len(ws)}; struck: ' + ' '.join(w[4] for w, f in zip(ws, fl) if f))
        print(f'StrikeOut annotations: {annotations(a.control_pdf)}')
        return
    ver = {r['id']: r for r in csv.DictReader(open(P + '/data/record/verification.tsv', newline=''), delimiter='\t')}
    listing = [r['id'] for r in csv.DictReader(open(P + '/data/record/official_listing.tsv', newline=''), delimiter='\t')]
    if a.only:
        listing = [d for d in listing if d in a.only]
    jobs = []
    for doc in listing:
        text = open(f'{P}/data/given_text/{doc}.txt', encoding='utf-8').read()
        ms = list(MARK.finditer(text))
        secs = collections.defaultdict(list)
        for i, m in enumerate(ms):
            secs[int(m.group(1))].append((m.group(2), text[m.end(): ms[i + 1].start() if i + 1 < len(ms) else len(text)]))
        jobs.append((doc, ver[doc]['path'], dict(secs), not a.no_render))
    results, page_words = {}, {}
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        for res, words in ex.map(check_doc, jobs, chunksize=1):
            results[res['doc_id']] = res; page_words[res['doc_id']] = words
    rows = [json.loads(l) for l in open(R + '/rows_v2.jsonl', encoding='utf-8')]
    act_of = collections.defaultdict(list)
    if os.path.exists(R + '/activities.jsonl'):
        for l in open(R + '/activities.jsonl', encoding='utf-8'):
            x = json.loads(l)
            for u in x['members']:
                act_of[u].append(x['id'])
    hits, unlocated, touched = [], [], collections.Counter()
    for r in rows:
        if r['doc_id'] not in page_words:
            continue
        for field, pg in (('quote', r['page']), ('quote2', r.get('quote2_page') or r['page'])):
            q = r.get(field) or ''
            if not q.strip():
                continue
            pw = page_words[r['doc_id']].get(int(pg), {})
            found = False
            for src in ('text layer', 'OCR'):
                tk = pw.get(src)
                if not tk:
                    continue
                sp = find_span(tk, q)
                if sp is None:
                    continue
                found = True
                span = tk[sp[0]:sp[1]]
                struck = [w for w, f in span if f]
                if struck:
                    kind = ('punctuation only' if not any(re.search(r'\w', w) for w in struck) else 'whole span' if len(struck) == len(span) else 'part of the span')
                    hits.append(dict(uid=r['uid'], doc_id=r['doc_id'], page=pg, field=field, source=src, kind=kind, words_in_span=len(span), struck_words_in_span=len(struck),
                                     struck_words=' '.join(struck), tests=' '.join(r['tests']), activity_ids=' '.join(act_of.get(r['uid'], []))))
                    touched[r['doc_id']] += 1
                break
            nq = norm(q.replace('~', ''))
            for d in pw.get('balloon', []):
                nd = norm(d)
                if nd and (nq in nd or (len(nd) > 20 and nd in nq)):
                    hits.append(dict(uid=r['uid'], doc_id=r['doc_id'], page=pg, field=field, source='balloon', kind='balloon', words_in_span=len(nq.split()),
                                     struck_words_in_span=len(nd.split()) if nd in nq else len(nq.split()), struck_words=nd[:300], tests=' '.join(r['tests']),
                                     activity_ids=' '.join(act_of.get(r['uid'], []))))
                    touched[r['doc_id']] += 1
            for sx in pw.get('xlsx', []):
                ns = norm(sx)
                if ns and (ns in nq or nq in ns):
                    hits.append(dict(uid=r['uid'], doc_id=r['doc_id'], page=pg, field=field, source='xlsx', kind='xlsx', words_in_span=len(nq.split()),
                                     struck_words_in_span=len(ns.split()), struck_words=ns[:300], tests=' '.join(r['tests']), activity_ids=' '.join(act_of.get(r['uid'], []))))
                    touched[r['doc_id']] += 1
            if not found and ('text layer' in pw or 'OCR' in pw):
                ps = sum(1 for k in ('text layer', 'OCR') for _, f in pw.get(k, []) if f)
                # a quotation not placed word by word: are any of the page's struck words among its words? (a looser test)
                qw = set(norm(q.replace('~', '')).lower().split())
                near = [w for k in ('text layer', 'OCR') for w, f in pw.get(k, []) if f and norm(w).lower() in qw]
                unlocated.append(dict(uid=r['uid'], doc_id=r['doc_id'], page=pg, field=field, sources=' '.join(k for k in ('text layer', 'OCR') if k in pw),
                                      struck_words_on_page=ps, struck_words_also_in_quotation=' '.join(near)))
    os.makedirs(P + '/data/record/struck_pages', exist_ok=True)
    for h in hits:
        out = f'{P}/data/record/struck_pages/{h["doc_id"]}_p{int(h["page"])}.png'
        h['page_image'] = os.path.relpath(out, P)
        if not a.no_render and not os.path.exists(out):
            subprocess.run(['/usr/bin/pdftocairo', '-png', '-r', '110', '-f', str(h['page']), '-l', str(h['page']), '-singlefile', ver[h['doc_id']]['path'], out[:-4]],
                           capture_output=True, timeout=300)
    sfx = '' if not a.only else '.only'
    cols = ['doc_id', 'format', 'pages', 'text_layer_pages', 'ocr_pages', 'transcript_pages', 'sheets', 'strikeout_annotations', 'balloon_labels',
            'struck_text_layer', 'struck_ocr', 'struck_xlsx', 'svg_failed', 'rows_touched', 'how']
    with open(f'{R}/struck_text_docs{sfx}.tsv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter='\t', lineterminator='\n'); w.writeheader()
        for doc in listing:
            x = results[doc]
            how = '; '.join(h for h in (
                f'text layer: strokes over word boxes on {x["text_layer_pages"]} pages' if x['text_layer_pages'] else '',
                f'OCR: ~~ marks on {x["ocr_pages"]} pages' if x['ocr_pages'] else '',
                f'transcript: nothing to see ({x["transcript_pages"]} parts)' if x['transcript_pages'] else '',
                f'xlsx: struck fonts and runs ({x["sheets"]} sheets)' if x['format'] == 'xlsx' else '',
                'annotations: /StrikeOut searched' if x['format'] == 'pdf' else '', 'balloon labels searched') if h)
            w.writerow(dict(x, rows_touched=touched[doc], how=how))
    with open(f'{R}/struck_text_hits{sfx}.tsv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['uid', 'doc_id', 'page', 'field', 'source', 'kind', 'words_in_span', 'struck_words_in_span', 'struck_words', 'tests', 'activity_ids', 'page_image'],
                           delimiter='\t', lineterminator='\n'); w.writeheader(); w.writerows(hits)
    with open(f'{R}/struck_text_unlocated{sfx}.tsv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['uid', 'doc_id', 'page', 'field', 'sources', 'struck_words_on_page', 'struck_words_also_in_quotation'], delimiter='\t',
                           lineterminator='\n'); w.writeheader(); w.writerows(unlocated)
    pages = []
    for doc in listing:
        for pg, pw in sorted(page_words[doc].items()):
            for src in ('text layer', 'OCR'):
                n = sum(1 for _, f in pw.get(src, []) if f)
                if n:
                    pages.append(dict(doc_id=doc, page=pg, source=src, struck_words=n, words=len(pw[src]),
                                      struck_text=' '.join(w for w, f in pw[src] if f)[:400]))
    with open(f'{R}/struck_text_pages{sfx}.tsv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['doc_id', 'page', 'source', 'struck_words', 'words', 'struck_text'], delimiter='\t', lineterminator='\n')
        w.writeheader(); w.writerows(pages)
    top = sorted((p_ for p_ in pages if p_['source'] == 'text layer'), key=lambda p_: -p_['struck_words'])[:3]
    for p_ in top:                     # control (c): the three text-layer pages with the most struck words, for a person to look at
        out = f'{P}/data/record/struck_pages/{p_["doc_id"]}_p{p_["page"]}.png'
        if not a.no_render and not os.path.exists(out):
            subprocess.run(['/usr/bin/pdftocairo', '-png', '-r', '110', '-f', str(p_['page']), '-l', str(p_['page']), '-singlefile', ver[p_['doc_id']]['path'], out[:-4]],
                           capture_output=True, timeout=300)
    print('pages with the most struck words (text layer), rendered: ' + ' · '.join(f'{p_["doc_id"]} p{p_["page"]} ({p_["struck_words"]} of {p_["words"]})' for p_ in top))
    print(f'pages with struck words: {len(pages)}; quotations not placed on a page that has struck words: {sum(1 for u in unlocated if u["struck_words_on_page"])}'
          f' (of which with a struck word among their own words: {sum(1 for u in unlocated if u["struck_words_also_in_quotation"])})')
    fm = collections.Counter(x['format'] for x in results.values())
    print(f'documents {len(results)} ({" · ".join(f"{k} {v}" for k, v in sorted(fm.items()))}); pages with a text layer checked by strokes '
          f'{sum(x["text_layer_pages"] for x in results.values())} (SVG failed {sum(x["svg_failed"] for x in results.values())}); OCR pages '
          f'{sum(x["ocr_pages"] for x in results.values())}; transcript parts {sum(x["transcript_pages"] for x in results.values())}; sheets {sum(x["sheets"] for x in results.values())}')
    print(f'struck words: text layer {sum(x["struck_text_layer"] for x in results.values())}, OCR {sum(x["struck_ocr"] for x in results.values())}, '
          f'xlsx {sum(x["struck_xlsx"] for x in results.values())}; StrikeOut annotations {sum(x["strikeout_annotations"] for x in results.values())}; '
          f'balloon labels {sum(x["balloon_labels"] for x in results.values())}')
    sd = [d for d, x in results.items() if x['struck_text_layer'] or x['struck_ocr'] or x['struck_xlsx'] or x['strikeout_annotations']]
    print(f'documents with struck words or StrikeOut annotations {len(sd)}: ' + ' '.join(f'{d}({results[d]["struck_text_layer"] + results[d]["struck_ocr"] + results[d]["struck_xlsx"]})' for d in sd))
    print(f'rows: {len(rows)}; quotations checked {sum(1 for r in rows for f in ("quote", "quote2") if (r.get(f) or "").strip())}; not placed as a word sequence {len(unlocated)}; '
          f'hits {len(hits)} on {len({h["uid"] for h in hits})} rows: ' + ' '.join(f'{h["uid"]}:{h["field"]}:{h["source"]}({h["struck_words_in_span"]}/{h["words_in_span"]})' for h in hits))


if __name__ == '__main__':
    main()
