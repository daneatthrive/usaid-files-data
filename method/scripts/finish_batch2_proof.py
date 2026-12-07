#!/usr/bin/env python3
"""Finish the proof of the files that have no per-file Internet Archive capture (95 Batch 2 PDFs on 2026-12-06).

Run:  python3 -I scripts/finish_batch2_proof.py      (idempotent; safe to run again after a reboot)

1. Fetch the Archive's capture index for usaid.gov/downloads/ and the front page (scripts/archive_record.sh).
2. Fetch the newest capture of the front page (the official listing of both batches) -> data/record/archive/home_<ts>.html
3. Fetch the Archive's capture of usaid.gov's own usaid-files-batch-2.zip, check its SHA-1 against the index.
4. Run scripts/verify_originals.py --promote, which compares every quarantined file with the ZIP's members.
Everything goes through wayback-get (the machine's one door to the Archive). Writes logs/finish_batch2_proof.log and,
on every normal ending, data/record/BATCH2_PROOF.done with a one-line outcome.
"""
import base64, hashlib, json, os, subprocess, sys, time

P = '.'
ARC = P + '/data/record/archive'
DONE = P + '/data/record/BATCH2_PROOF.done'
LOG = P + '/logs/finish_batch2_proof.log'


def log(msg):
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(time.strftime('%Y-%m-%dT%H:%M:%SZ ', time.gmtime()) + msg + '\n')


def wayback(url, out):
    """Fetch through the one door unless the output already exists. Returns True when the file is present."""
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return True
    r = subprocess.run(['wayback-get', url, '-o', out + '.part', '--max-wait', '7200'],
                       capture_output=True, text=True)
    log(f'wayback-get rc={r.returncode} {url} :: {r.stderr.strip().splitlines()[-1] if r.stderr.strip() else ""}')
    if r.returncode == 0:
        os.replace(out + '.part', out)
        return True
    return False


def cdx_rows(name):
    try:
        d = json.load(open(f'{ARC}/{name}'))
    except (OSError, ValueError):
        return []
    if not d:
        return []
    h = d[0]
    return [dict(zip(h, r)) for r in d[1:]]


def sha1_b32(path):
    s = hashlib.sha1()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            s.update(b)
    return base64.b32encode(s.digest()).decode()


def main():
    with open(P + '/logs/finish_batch2_proof.pid', 'w') as f:
        f.write(str(os.getpid()))
    outcome = []
    r = subprocess.run(['/bin/bash', P + '/scripts/archive_record.sh'], capture_output=True, text=True)
    log('archive_record.sh rc=%d :: %s' % (r.returncode, ' | '.join(r.stdout.strip().splitlines()[-4:])))

    home = [x for x in cdx_rows('cdx_home.json') if x['statuscode'] == '200' and x['mimetype'] == 'text/html']
    if home:
        best = max(home, key=lambda x: (x['timestamp']))
        ok = wayback(f"https://web.archive.org/web/{best['timestamp']}id_/{best['original']}", f"{ARC}/home_{best['timestamp']}.html")
        outcome.append(f"listing capture {best['timestamp']}: {'fetched' if ok else 'NOT fetched'}")
    else:
        outcome.append('listing: no status-200 capture in the index')

    # only captures the Archive recorded as a ZIP body: the same URL was also captured as a small HTML page (2026-12-04)
    zips = [x for x in cdx_rows('cdx_downloads.json') if x['statuscode'] == '200' and x['mimetype'] == 'application/zip'
            and x['original'].split('?')[0].endswith('.zip')]
    with open(ARC + '/official_zip_captures.tsv', 'w', encoding='utf-8') as f:
        f.write('timestamp\toriginal\tlength\tdigest\n')
        f.writelines(f"{x['timestamp']}\t{x['original']}\t{x['length']}\t{x['digest']}\n" for x in zips)
    b2 = [x for x in zips if 'batch-2' in x['original']]
    if b2:
        best = max(b2, key=lambda x: int(x['length']))
        out = ARC + '/usaid-files-batch-2.zip'
        ok = wayback(f"https://web.archive.org/web/{best['timestamp']}id_/{best['original']}", out)
        if ok:
            got = sha1_b32(out)
            same = got == best['digest'] and open(out, 'rb').read(4) == b'PK\x03\x04'
            outcome.append(f"batch-2 zip capture {best['timestamp']} ({os.path.getsize(out)} bytes): fetched, "
                           f"{'is a ZIP and its sha1 matches' if same else 'NOT a ZIP or sha1 DOES NOT match'} the index")
            if not same:
                os.replace(out, out + '.sha1-mismatch')   # set aside: verify_originals.py reads only usaid-files*.zip
        else:
            outcome.append(f"batch-2 zip capture {best['timestamp']}: NOT fetched")
    else:
        outcome.append('batch-2 zip: no status-200 capture in the index')

    for args in (['--promote'], []):
        v = subprocess.run([sys.executable, '-I', P + '/scripts/verify_originals.py'] + args, capture_output=True, text=True)
    log('verify_originals.py rc=%d\n%s' % (v.returncode, v.stdout))
    lines = [l.strip() for l in v.stdout.splitlines() if l.startswith('  batch ')]
    outcome.append('verdicts: ' + '; '.join(lines))
    with open(DONE, 'a', encoding='utf-8') as f:
        f.write(time.strftime('%Y-%m-%dT%H:%M:%SZ ', time.gmtime()) + ' | '.join(outcome) + '\n')
    print(' | '.join(outcome))


if __name__ == '__main__':
    main()
