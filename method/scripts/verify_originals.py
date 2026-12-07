#!/usr/bin/env python3
"""Verify the quarantined copies of the "USAID Files" against every record we hold of the official bytes.

Run:  python3 -I scripts/verify_originals.py [--promote]

A file is a candidate until its bytes match the official record. Checks, per file:
  name_prefix   Batch 1 only: USAID's own filename ends in the first 12 hex digits of the file's SHA-256.
  archive_sha1  SHA-1 of the bytes equals the digest the Internet Archive recorded when it captured
                https://www.usaid.gov/files/<filename> with status 200 (data/record/archive/cdx_*.json).
  official_zip  Batch 2: bytes equal the member of usaid.gov's own usaid-files-batch-2.zip as captured by the Archive
                (data/record/archive/usaid-files-batch-2.zip), when that file is present.
  listing       The filename is on the Archive's capture of the usaid.gov listing page (data/record/archive/home_*.html).
  lists         SHA-256 equals what each third-party mirror publishes (corroboration only, never proof by itself).
  magic         The bytes start like the type the extension claims.
Verdict: VERIFIED_OFFICIAL when archive_sha1 or official_zip holds (bytes proven equal to what usaid.gov served);
         VERIFIED_NAME_HASH when only name_prefix holds (48 bits of USAID's own hash, plus the mirror lists);
         UNVERIFIED otherwise. --promote moves verified files from quarantine into data/originals/batch{1,2}/ (read-only).
Writes data/record/verification.tsv and prints a summary. Reads only; hashes are cached in data/record/hashes.tsv.
"""
import base64, csv, glob, gzip, hashlib, html, json, os, re, sys, urllib.parse, zipfile, zlib

P = '.'
Q = P + '/data/quarantine'
REC = P + '/data/record'
ARC = REC + '/archive'
# where a file can be: the two quarantine folders it arrived in, or (after --promote moved it) data/originals/
SOURCES = [('fe_tarball', Q + '/fe_tarball/originals'), ('flybfree_lfs', Q + '/flybfree_lfs'),
           ('originals', P + '/data/originals/batch1'), ('originals', P + '/data/originals/batch2')]
ARRIVED_FROM = REC + '/arrived_from.tsv'   # filename -> the mirror transport it came through (kept across the move)
SUFFIX = re.compile(r'-([0-9a-f]{12})\.[A-Za-z0-9]+$')
MAGIC = {'pdf': [b'%PDF'], 'xlsx': [b'PK\x03\x04'], 'mp4': [b'ftyp']}


def hash_file(path):
    s256, s1, crc, n, head = hashlib.sha256(), hashlib.sha1(), 0, 0, b''
    with open(path, 'rb') as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            if not head:
                head = b[:16]
            s256.update(b); s1.update(b); crc = zlib.crc32(b, crc); n += len(b)
    return n, s256.hexdigest(), base64.b32encode(s1.digest()).decode(), crc & 0xffffffff, head.hex()


def load_hashes():
    cache = {}
    try:
        for r in csv.DictReader(open(REC + '/hashes.tsv', newline=''), delimiter='\t'):
            cache[(r['filename'], r['size'], r['mtime_ns'])] = r
    except OSError:
        pass
    arrived = {}
    try:
        for line in open(ARRIVED_FROM, encoding='utf-8'):
            k, _, v = line.rstrip('\n').partition('\t')
            arrived[k] = v
    except OSError:
        pass
    rows = []
    for src, root in SOURCES:
        if not os.path.isdir(root):
            continue
        for name in sorted(os.listdir(root)):
            path = os.path.join(root, name)
            if not os.path.isfile(path) or os.path.islink(path) or name.endswith('.part') or name == 'DONE':
                continue
            st = os.stat(path)
            key = (name, str(st.st_size), str(st.st_mtime_ns))   # a rename keeps size and mtime: no rehash after --promote
            r = cache.get(key)
            if r is None:
                n, s256, s1b32, crc, head = hash_file(path)
                r = dict(path=path, size=str(n), mtime_ns=str(st.st_mtime_ns), source=src, filename=name,
                         sha256=s256, sha1_b32=s1b32, crc32=str(crc), head_hex=head)
            if src != 'originals':
                arrived[name] = src
            r = dict(r, path=path, source=arrived.get(name, r['source']))
            rows.append(r)
    with open(ARRIVED_FROM + '.tmp', 'w', encoding='utf-8') as f:
        f.writelines(f'{k}\t{v}\n' for k, v in sorted(arrived.items()))
    os.replace(ARRIVED_FROM + '.tmp', ARRIVED_FROM)
    with open(REC + '/hashes.tsv.tmp', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['path', 'size', 'mtime_ns', 'source', 'filename', 'sha256', 'sha1_b32', 'crc32', 'head_hex'],
                           delimiter='\t')
        w.writeheader(); w.writerows(rows)
    os.replace(REC + '/hashes.tsv.tmp', REC + '/hashes.tsv')
    return rows


def archive_digests():
    """filename -> {digest: [timestamps]} for status-200 captures of www.usaid.gov/files/<filename>."""
    out, seen_files = {}, 0
    for path in sorted(glob.glob(ARC + '/cdx_*.json')):
        try:
            d = json.load(open(path))
        except (OSError, ValueError):
            continue
        if not d:
            continue
        hdr = d[0]
        ix = {k: hdr.index(k) for k in ('timestamp', 'original', 'statuscode', 'digest')}
        for r in d[1:]:
            u = urllib.parse.urlsplit(r[ix['original']])
            if not u.path.startswith('/files/') or r[ix['statuscode']] != '200':
                continue
            name = urllib.parse.unquote(u.path[len('/files/'):])
            out.setdefault(name, {}).setdefault(r[ix['digest']], []).append(r[ix['timestamp']])
            seen_files += 1
    return out, seen_files


def listing_names():
    """Filenames linked from the Archive's capture(s) of the usaid.gov listing page."""
    names, pages = set(), 0
    for path in sorted(glob.glob(ARC + '/home_*.html')):
        pages += 1
        raw = open(path, 'rb').read()
        if raw[:2] == b'\x1f\x8b':   # the Archive's raw (id_) body keeps the site's gzip encoding
            raw = gzip.decompress(raw)
        text = raw.decode('utf-8', errors='replace')
        # one <li class="record" data-record-id="..."> per file; its link is relative: href="files/<name>"
        rows = []
        for m in re.finditer(r'''<li class="record" data-record-id="([^"]+)">(.*?)</li>''', text, flags=re.S):
            rid, body = m.group(1), m.group(2)
            href = re.search(r'''href="(?:\./|/)?files/([^"]+)"''', body)
            if not href:
                continue
            name = urllib.parse.unquote(html.unescape(href.group(1)).split('?')[0].split('#')[0])
            title = re.search(r'<h3[^>]*>(.*?)</h3>', body, flags=re.S)
            kind = re.search(r'<p class="muted">(.*?)</p>', body, flags=re.S)
            label = re.search(r'</svg>([^<]*)</a>', body)
            names.add(name)
            rows.append((rid, '2' if rid.startswith('batch-2-') else '1', html.unescape(title.group(1).strip()) if title else '',
                         html.unescape(kind.group(1).strip()) if kind else '', name, label.group(1).strip() if label else ''))
        if rows:   # the official listing as the page prints it
            out = REC + '/official_listing.tsv'
            with open(out + '.tmp', 'w', newline='', encoding='utf-8') as f:
                w = csv.writer(f, delimiter='\t')
                w.writerow(['id', 'batch', 'title', 'type_on_page', 'filename', 'size_on_page', 'listing_capture'])
                w.writerows(r + (os.path.basename(path),) for r in rows)
            os.replace(out + '.tmp', out)
    return names, pages


def zip_members():
    """member basename -> sha256, for each official ZIP capture present."""
    out, zips = {}, 0
    for path in sorted(glob.glob(ARC + '/usaid-files*.zip')):
        if not zipfile.is_zipfile(path):
            print(f'  NOT A ZIP, ignored: {path}')
            continue
        zips += 1
        with zipfile.ZipFile(path) as z:
            for info in z.infolist():
                if info.is_dir():
                    continue
                h = hashlib.sha256()
                with z.open(info) as f:
                    for b in iter(lambda: f.read(1 << 20), b''):
                        h.update(b)
                out.setdefault(os.path.basename(info.filename), set()).add(h.hexdigest())
    return out, zips


def main():
    promote = '--promote' in sys.argv[1:]
    hashes = load_hashes()
    fe = {r['filename']: r for r in csv.DictReader(open(REC + '/mirror_lists/FreestyleEngineer_catalog.csv', newline=''))}
    fb = {r['fname']: r for r in json.load(open(REC + '/mirror_lists/flybfree_manifest.json'))}
    rr = {r['name']: r for r in json.load(open(REC + '/mirror_lists/revolutionary-refusal_expected-source-inventory.json'))}
    arc, arc_rows = archive_digests()
    listed, pages = listing_names()
    zmem, zips = zip_members()
    out, counts = [], {}
    for h in hashes:
        name, s256 = h['filename'], h['sha256']
        cat = fe.get(name, {})
        batch = cat.get('batch', '')
        ext = name.rsplit('.', 1)[-1].lower()
        m = SUFFIX.search(name)
        name_prefix = ('yes' if s256.startswith(m.group(1)) else 'NO') if m else 'n/a'
        if name in arc:
            archive_sha1 = 'yes' if h['sha1_b32'] in arc[name] else 'NO'
        else:
            archive_sha1 = 'no-capture' if arc_rows else 'pending'
        if name in zmem:
            official_zip = 'yes' if s256 in zmem[name] else 'NO'
        else:
            official_zip = 'not-in-zip' if zips else 'pending'
        listing = ('yes' if name in listed else 'NO') if listed else ('unparsed' if pages else 'pending')
        lists = []
        for label, d, key in (('FE', fe, 'sha256'), ('FB', fb, 'sha256'), ('RR', rr, 'sha256')):
            v = d.get(name, {}).get(key)
            if v:
                lists.append(label + ('=' if v == s256 else '!'))
        head = bytes.fromhex(h['head_hex'])
        magic = 'yes' if any(sig in head for sig in MAGIC.get(ext, [])) else 'NO'
        bad = 'NO' in (name_prefix, archive_sha1, official_zip, magic) or any(x.endswith('!') for x in lists)
        if bad:
            verdict = 'MISMATCH'
        elif archive_sha1 == 'yes' or official_zip == 'yes':
            verdict = 'VERIFIED_OFFICIAL'
        elif name_prefix == 'yes':
            verdict = 'VERIFIED_NAME_HASH'
        else:
            verdict = 'UNVERIFIED'
        counts[(batch, verdict)] = counts.get((batch, verdict), 0) + 1
        out.append(dict(id=cat.get('id', ''), batch=batch, filename=name, size=h['size'], sha256=s256, sha1_b32=h['sha1_b32'],
                        source=h['source'], name_prefix=name_prefix, archive_sha1=archive_sha1,
                        archive_captures=';'.join(sorted(t for ts in arc.get(name, {}).values() for t in ts))[:120],
                        official_zip=official_zip, listing=listing, lists=' '.join(lists), magic=magic, verdict=verdict,
                        path=h['path']))
    out.sort(key=lambda r: (r['batch'], r['id'], r['filename']))
    with open(REC + '/verification.tsv.tmp', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()), delimiter='\t')
        w.writeheader(); w.writerows(out)
    os.replace(REC + '/verification.tsv.tmp', REC + '/verification.tsv')
    print(f'files hashed: {len(out)}; archive file-capture rows read: {arc_rows} over {len(arc)} filenames; '
          f'listing pages: {pages} ({len(listed)} filenames); official zips: {zips} ({len(zmem)} members)')
    for k in sorted(counts):
        print(f'  batch {k[0] or "?"}  {k[1]:<20} {counts[k]}')
    for col in ('name_prefix', 'archive_sha1', 'official_zip', 'listing', 'magic'):
        c = {}
        for r in out:
            c[(r['batch'], r[col])] = c.get((r['batch'], r[col]), 0) + 1
        print(f'  {col}: ' + ', '.join(f'b{b}:{v}={n}' for (b, v), n in sorted(c.items())))
    lc = {}
    for r in out:
        lc[r['lists']] = lc.get(r['lists'], 0) + 1
    print('  lists: ' + ', '.join(f'[{k}]={n}' for k, n in sorted(lc.items())))
    catalog_names = set(fe)
    have = {r['filename'] for r in out}
    print(f'  catalogue filenames without a file here: {len(catalog_names - have)}; files here not in the catalogue: {len(have - catalog_names)}')
    if listed:
        print(f'  on the official listing but no file here: {len(listed - have)}; here but not on the listing: {len(have - listed)}')
        for n in sorted(listed - have)[:10]:
            print('     missing:', n)
    shown = 0
    for r in out:
        if r['verdict'] == 'MISMATCH' or (r['verdict'] == 'UNVERIFIED' and shown < 5):
            shown += r['verdict'] == 'UNVERIFIED'
            print('  ', r['verdict'], r['filename'], r['name_prefix'], r['archive_sha1'], r['official_zip'], r['lists'], r['magic'])
    if promote:
        n = 0
        for r in out:
            if not r['verdict'].startswith('VERIFIED') or r['batch'] not in ('1', '2'):
                continue
            dst_dir = f"{P}/data/originals/batch{r['batch']}"
            os.makedirs(dst_dir, exist_ok=True)
            dst = os.path.join(dst_dir, r['filename'])
            if r['path'] != dst and not os.path.exists(dst):
                os.rename(r['path'], dst)   # a move inside one file system: nothing is deleted or copied
                os.chmod(dst, 0o444)
                n += 1
        print(f'promoted (moved) {n} files into data/originals/; run again to refresh verification.tsv paths')


if __name__ == '__main__':
    main()
