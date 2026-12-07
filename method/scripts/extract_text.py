#!/usr/bin/env python3
"""Text-layer inventory of the USAID Files (no OCR: local OCR is not allowed on this machine).

Run:  python3 -I scripts/extract_text.py

For every PDF named in data/record/verification.tsv: page count and PDF metadata (pdfinfo), the embedded text of each
page (pdftotext -layout), and a per-page character count. A page with fewer than MIN_CHARS characters of embedded text
is counted as needing OCR. Spreadsheets (.xlsx) are read with the standard library. Videos are only listed.
Writes data/text/batch<N>/<filename>.txt (pages separated by form feeds), data/record/documents.tsv (one row per file)
and data/record/pages.tsv (one row per page). Skips a file whose text output is newer than the file.
"""
import csv, os, re, subprocess, sys, zipfile
import xml.etree.ElementTree as ET

P = '.'
REC = P + '/data/record'
MIN_CHARS = 40


def pdf_info(path):
    r = subprocess.run(['/usr/bin/pdfinfo', path], capture_output=True, text=True, errors='replace', timeout=120)
    info = {}
    for line in r.stdout.splitlines():
        k, _, v = line.partition(':')
        info[k.strip()] = v.strip()
    return info, r.returncode


def pdf_text(path):
    r = subprocess.run(['/usr/bin/pdftotext', '-layout', path, '-'], capture_output=True, timeout=600)
    return r.stdout.decode('utf-8', errors='replace'), r.returncode


def xlsx_text(path):
    ns = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    out = []
    with zipfile.ZipFile(path) as z:
        shared = []
        if 'xl/sharedStrings.xml' in z.namelist():
            for si in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('m:si', ns):
                shared.append(''.join(t.text or '' for t in si.iter('{%s}t' % ns['m'])))
        for name in sorted(n for n in z.namelist() if re.match(r'xl/worksheets/sheet\d+\.xml$', n)):
            rows = []
            for row in ET.fromstring(z.read(name)).iter('{%s}row' % ns['m']):
                cells = []
                for c in row.findall('m:c', ns):
                    v = c.find('m:v', ns)
                    t = c.get('t')
                    if t == 's' and v is not None:
                        cells.append(shared[int(v.text)])
                    elif t == 'inlineStr':
                        cells.append(''.join(x.text or '' for x in c.iter('{%s}t' % ns['m'])))
                    else:
                        cells.append(v.text if v is not None and v.text else '')
                rows.append('\t'.join(cells))
            out.append(f'## {name}\n' + '\n'.join(rows))
    return '\f'.join(out)


def main():
    ver = list(csv.DictReader(open(REC + '/verification.tsv', newline=''), delimiter='\t'))
    docs, pages = [], []
    for v in ver:
        name, path, batch = v['filename'], v['path'], v['batch']
        ext = name.rsplit('.', 1)[-1].lower()
        row = dict(id=v['id'], batch=batch, filename=name, ext=ext, size=v['size'], sha256=v['sha256'], pages='', text_pages='',
                   ocr_pages='', chars='', words='', producer='', creator='', pdf_title='', created='', error='')
        if ext == 'mp4':
            docs.append(row)
            continue
        out_dir = f'{P}/data/text/batch{batch}'
        os.makedirs(out_dir, exist_ok=True)
        out_path = os.path.join(out_dir, name + '.txt')
        text = None
        if os.path.exists(out_path) and os.path.getmtime(out_path) >= os.path.getmtime(path):
            text = open(out_path, encoding='utf-8').read()
        if ext == 'pdf':
            info, rc = pdf_info(path)
            row.update(producer=info.get('Producer', ''), creator=info.get('Creator', ''), pdf_title=info.get('Title', ''),
                       created=info.get('CreationDate', ''))
            if rc != 0:
                row['error'] = f'pdfinfo rc={rc}'
            if text is None:
                text, rc2 = pdf_text(path)
                if rc2 != 0:
                    row['error'] = (row['error'] + f' pdftotext rc={rc2}').strip()
            n_pages = int(info.get('Pages', '0') or 0)
        elif ext == 'xlsx':
            if text is None:
                text = xlsx_text(path)
            n_pages = text.count('\f') + 1
        else:
            row['error'] = 'unknown type'
            docs.append(row)
            continue
        with open(out_path + '.tmp', 'w', encoding='utf-8') as f:
            f.write(text)
        os.replace(out_path + '.tmp', out_path)
        per_page = text.split('\f')
        if ext == 'pdf' and per_page and not per_page[-1].strip() and len(per_page) == n_pages + 1:
            per_page = per_page[:-1]
        counts = [len(re.sub(r'\s+', '', p)) for p in per_page]
        while len(counts) < n_pages:
            counts.append(0)
        for i, c in enumerate(counts, 1):
            pages.append(dict(id=v['id'], batch=batch, filename=name, page=i, chars=c, needs_ocr=int(c < MIN_CHARS)))
        row.update(pages=n_pages, text_pages=sum(1 for c in counts if c >= MIN_CHARS), ocr_pages=sum(1 for c in counts if c < MIN_CHARS),
                   chars=sum(counts), words=len(text.split()))
        docs.append(row)
    for name, rows in (('documents.tsv', docs), ('pages.tsv', pages)):
        with open(f'{REC}/{name}.tmp', 'w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), delimiter='\t')
            w.writeheader(); w.writerows(rows)
        os.replace(f'{REC}/{name}.tmp', f'{REC}/{name}')
    print(f'documents {len(docs)}; pages {len(pages)}; errors {sum(1 for d in docs if d["error"])}')


if __name__ == '__main__':
    main()
