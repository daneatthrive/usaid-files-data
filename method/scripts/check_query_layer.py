#!/usr/bin/env python3
"""The seven checks of the query layer of a built data part (docs/waves/QUERY_LAYER_BRIEF.md, "Checks"), each with a control that
must fail. Reads the data folder and never changes it; writes only into --scratch (a new folder: copies for the controls and two
rebuilds for check 7).

Run:  python3 -I scripts/check_query_layer.py <data folder> --scratch <new folder> [--pandas-python <a python with pandas>]
          [--brief <the brief, to confirm the fixed texts held here are the brief's>]

1. SQLite: the row count of every table equals the files (documents.tsv, rows.jsonl, rows_excluded.jsonl, the page markers of text/,
   the split of `country`, the award files); every `quote` byte-identical to rows.jsonl (and every other field equal); every page's
   text equal to its slice of text/<id>.txt; no column named like a field left out of the data part; no cell matching a test code
   outside `pages` and its search; PRAGMA integrity_check and the FTS5 integrity checks pass. Control: a copy with a `tests` column.
2. Search: for every row, a phrase from the middle of its `quote` finds the row in `rows_fts` and its page in `pages_fts`; a made-up
   word finds nothing. Control: a copy whose search indexes are emptied.
3. Every SQL block of QUERY.md and AGENTS.md (and the sqlite3 command line, and the Python blocks: pandas ones only with
   --pandas-python) runs and prints what the file shows. Control: one result line altered.
4. Every relative link of README.md, INDEX*.md, llms.txt, AGENTS.md, QUERY.md and index/ points to a file of the folder; every raw
   address maps to one; every row is on exactly one card, its document's; every card's row count equals documents.tsv's; no
   generated page over 120 KB. Control: one broken link.
5. rows.csv and documents.csv parse back to rows.tsv and documents.tsv cell for cell. Control: one cell altered.
6. The three prompts and the six rules stand word for word where the brief puts them (round 2: about.how_to_answer is the rules
   followed by the How to query block; the line under prompt A; the word-index sentence of llms.txt). Control: one word changed.
   Extended (round 2): every query of the "How to query this database" block after the six rules in about.how_to_answer runs and
   returns at least one line, its Python line runs, the column lists it states are the real ones, and AGENTS.md and schema.sql
   carry the same block. Control: also the block with one query asking for a made-up place.
7. Two rebuilds (query_layer.py beside this script, from the folder's own files into scratch) give identical bytes, equal to the
   folder's, for every generated file. Control: one byte changed.
8. Word index: for 300 words taken by a fixed rule (every Nth distinct word of a scan of text/), index/words lists exactly the pages
   the scan finds (round 3: every page, grouped by document, and the right counts), or names the word as too common with the right
   count; a made-up word is absent; every file within 120 KB. Control: one page taken out of one word's list (then every word is checked).
9. Lists: every row recorded for a place stands on that place's list, every row on its kind's list and on its card, with its
   quotation and second quotation byte-identical to rows.jsonl. Control: one quotation altered.
Prints `check N: PASS|FAIL ...` and `control N: fails as it should|DID NOT FAIL`; exit 0 only when every check passes and every
control fails.
"""
import argparse, collections, csv, hashlib, importlib.util, io, json, os, posixpath, re, shutil, sqlite3, subprocess, sys, unicodedata, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
LEFT_OUT = ['tests', 'tests_why', 'tests_unclear', 'attribution', 'confidence', 'note', 'status_before_final', 'added_id', 'joins_row',
            'overlaps_recorded', 'refound_of', 'same_activity_as', 'test']
BAD_COL = re.compile(r'(^|_)(' + '|'.join(LEFT_OUT) + r')($|_)')
TCODE = re.compile(r'\bT[1-6]\b')
MARKER = re.compile(r'^===== page (\d+) \[([^\]]*)\] =====$', re.M)
RAW = 'https://raw.githubusercontent.com/kevinnbass/usaid-files-data/main/'
RAW_RE = re.compile(r'https://raw\.githubusercontent\.com/kevinnbass/usaid-files-data/main/([^\s)<>`"\']+)')
GH_RE = re.compile(r'https://github\.com/kevinnbass/usaid-files-data/(?:blob|raw|tree)/main/([^\s)<>`"\']+)')
LINK_RE = re.compile(r'\[(?:\\.|[^\]\\\n])*\]\(([^)\s]+)\)')
PAGE_LIMIT = 120_000
MADE_UP = 'qzxwvjkplmnbt'
csv.field_size_limit(1 << 30)

# The fixed texts as the brief gives them (held here, apart from scripts/query_layer.py; --brief confirms them against the brief).
HOW = '''You are answering from the USAID Files database: the {n} files that usaid.gov posted as the "USAID Files" in November and December 2026, with the text of every page and one row for each thing a document shows USAID (or a party it funds) doing, paying for, asking for or proposing.
1. Answer only from this database. If it has nothing on the question, say so. Do not fill gaps from memory.
2. Search `rows` first (full-text search `rows_fts`, or filter by `row_countries.country`, `grade`, `activity`), then read the page in `pages` for context. For a word or name that may not be in any row, search `pages_fts`.
3. Quote the `quote` exactly and cite every claim: the document's title, the page, the row's `uid`, and the document's address on usaid.gov (view `rows_cited`).
4. Say how firmly the document shows it, from `grade`: paid for (the document shows USAID funding or presents the work as USAID's own program), done (shown done or under way, no funding shown), proposed (a plan, draft, recommendation or funding request), discussed (raised or briefed, no USAID action shown). Never describe a proposal as something that happened.
5. A row says what one document shows. The same program appears in many documents, so a count of rows is not a count of programs; do not add up amounts.
6. The administration chose which files to post. Nothing here is a share of USAID's work or budget, and the rows are not a complete list of what the documents contain.'''
WAY_A_LINE = "If the chatbot's first query fails, tell it: 'read the How to query block again and use those query forms.'"
TOPIC = ("For a topic rather than a single word (for example polling about USAID's reputation), open the list of the kind of activity "
         "that fits (index/by_kind.md): its pages give every row with its exact quotation. Or look up two or three words of the topic in the "
         "word index and open the cards of the documents that have them all.")
WORDS_SENTENCE = ("To find where a word or a name appears: open index/words/<first two letters>.md and look the word up. That file either "
                  "lists the word or points on to a file named by the word's first three letters (and that one, for some words, to a file of its "
                  "first four), which lists it. If a word of 3 or more letters or digits is neither listed in them nor named in one of them as too "
                  "common to list, it does not appear in the text of any page.")
# (changed 2026-12-08 with scripts/query_layer.py: the second README check found the sentence false where a two-letter file points on; the
# supervisor ruled that a false sentence does not stay fixed (docs/waves/README_FIX2_BRIEF.md, ruling 5); old copy check_query_layer.v3-20261208.py.txt.
# Its last sentence changed the same way after the third README check, llms.txt #16 (docs/waves/README_FIX3_BRIEF.md, ruling 8): words under
# 3 characters and too-common words are not listed; old copy check_query_layer.v4-20261208.py.txt)
BLOCK_HEAD = 'How to query this database:'
WORD = re.compile(r'[^\W_]+')
PROMPTS = {
    'A': "I uploaded usaid_files.sqlite (from github.com/kevinnbass/usaid-files-data). Open it, run SELECT value FROM about WHERE key='how_to_answer'; and follow those rules exactly. My question: <your question>",
    'B': 'Read https://raw.githubusercontent.com/kevinnbass/usaid-files-data/main/llms.txt and follow it to answer from the USAID Files, citing document, page and exact quotation. My question: <your question>',
    'C': 'Clone https://github.com/kevinnbass/usaid-files-data, read AGENTS.md, and answer from usaid_files.sqlite, citing document, page and exact quotation. My question: <your question>',
}


def tsv(path, delimiter='\t'):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.reader(f, delimiter=delimiter))


def jsonl(path):
    return [json.loads(l) for l in open(path, encoding='utf-8') if l.strip()] if os.path.exists(path) else []


def ro(db):
    return sqlite3.connect(f'file:{db}?mode=ro', uri=True)


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def text_pages(D, doc_ids):
    out = []
    for i in sorted(doc_ids):
        p = f'{D}/text/{i}.txt'
        if not os.path.exists(p):
            continue
        s = open(p, encoding='utf-8', newline='').read()
        ms = list(MARKER.finditer(s))
        for k, m in enumerate(ms):
            a = m.end() + (s[m.end():m.end() + 1] == '\n')
            b = ms[k + 1].start() if k + 1 < len(ms) else len(s)
            out.append((i, int(m.group(1)), m.group(2), s[a:b]))
    return out


# ---------------------------------------------------------------- check 1

def check1(D, db, with_pages=True):
    bad = []
    head, *docs = tsv(D + '/documents.tsv')
    ids = [dict(zip(head, d))['id'] for d in docs]
    rows, exc = jsonl(D + '/rows.jsonl'), jsonl(D + '/rows_excluded.jsonl')
    pages = text_pages(D, ids)
    split = [(r['uid'], p.strip()) for r in rows for p in (r.get('country') or '').split(';') if p.strip()]
    want = {'documents': len(docs), 'rows': len(rows), 'rows_excluded': len(exc), 'row_countries': len(split)}
    if with_pages:
        want['pages'] = len(pages)
    for f in sorted(os.listdir(D + '/awards')):
        if f.endswith('.tsv'):
            want[f[:-4]] = len(tsv(f'{D}/awards/{f}')) - 1
    con = ro(db)
    got = {}
    for t, n in want.items():
        try:
            got[t] = con.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0]
        except sqlite3.Error as e:
            got[t] = f'error {e}'
        if got[t] != n:
            bad.append(f'{t}: {got[t]} in the SQLite file, {n} in the files')
    db_rows = {}
    cur = con.execute('SELECT * FROM rows')
    cols = [c[0] for c in cur.description]
    for r in cur:
        db_rows[r[cols.index('uid')]] = dict(zip(cols, r))
    q_diff, f_diff = [], []
    for r in rows:
        d = db_rows.get(r['uid'])
        if d is None:
            q_diff.append(r['uid']); continue
        if (d['quote'] or '').encode('utf-8') != r['quote'].encode('utf-8'):
            q_diff.append(r['uid'])
        for k, v in r.items():
            w = None if v in ('', None) and k in ('page', 'quote2_page') else v
            if d.get(k, '<missing column>') != w:
                f_diff.append(f'{r["uid"]}.{k}')
    if q_diff:
        bad.append(f'quotes differing from rows.jsonl {len(q_diff)} (first {q_diff[0]})')
    if f_diff:
        bad.append(f'other fields differing from rows.jsonl {len(f_diff)} (first {f_diff[0]})')
    db_pages = sorted(con.execute('SELECT doc_id, page, source, text FROM pages').fetchall()) if with_pages else []
    if with_pages and db_pages != sorted(pages):
        bad.append(f'page texts differ from text/ ({sum(1 for a, b in zip(db_pages, sorted(pages)) if a != b)} of {len(pages)} in order)')
    if sorted(con.execute('SELECT uid, country FROM row_countries').fetchall()) != sorted(split):
        bad.append('row_countries differs from the split of `country`')
    named, cells = [], []
    objs = con.execute("SELECT name, type, sql FROM sqlite_master WHERE type IN ('table', 'view') ORDER BY name").fetchall()
    for name, typ, sql in objs:
        names = [c[1] for c in con.execute(f'PRAGMA table_info("{name}")')]
        named += [f'{name}.{c}' for c in names if BAD_COL.search(c.lower())]
        if typ != 'table' or name.startswith('pages') or (sql or '').upper().startswith('CREATE VIRTUAL'):
            continue
        for r in con.execute(f'SELECT * FROM "{name}"'):
            cells += [f'{name}: {v[:60]!r}' for v in r if isinstance(v, str) and TCODE.search(v)]
    if named:
        bad.append('columns named like a left-out field: ' + ', '.join(named[:5]))
    if cells:
        bad.append(f'cells naming a test code outside pages {len(cells)} (first {cells[0]})')
    ic = con.execute('PRAGMA integrity_check').fetchone()[0]
    if ic != 'ok':
        bad.append(f'integrity_check: {ic}')
    con.close()
    return bad, f"tables: {', '.join(f'{t} {got[t]}' for t in want)}; quotes byte-identical {len(rows) - len(q_diff)} of {len(rows)}; integrity_check {ic}"


def fts_integrity(db_copy):
    con = sqlite3.connect(db_copy)
    out = []
    for t in ('rows_fts', 'pages_fts'):
        if con.execute("SELECT count(*) FROM sqlite_master WHERE name = ?", (t,)).fetchone()[0]:
            try:
                con.execute(f"INSERT INTO {t}({t}, rank) VALUES('integrity-check', 1)")
                out.append(f'{t} ok')
            except sqlite3.Error as e:
                out.append(f'{t} FAILED {e}')
    con.close()
    return out


# ---------------------------------------------------------------- check 2

def check2(D, db):
    rows = jsonl(D + '/rows.jsonl')
    con = ro(db)
    has_pages = con.execute("SELECT count(*) FROM sqlite_master WHERE name = 'pages_fts'").fetchone()[0]
    in_rows = in_pages = tried = 0
    miss_r, miss_p = [], []
    for r in rows:
        toks = re.findall(r'[^\W_]+', r['quote'])[1:-1][:12]
        if len(toks) < 2:
            continue
        tried += 1
        ph = '"' + ' '.join(toks) + '"'
        try:
            uids = {u for (u,) in con.execute('SELECT uid FROM rows_fts WHERE rows_fts MATCH ?', ('quote : ' + ph,))}
        except sqlite3.Error:
            uids = set()
        if r['uid'] in uids:
            in_rows += 1
        else:
            miss_r.append(r['uid'])
        if has_pages:
            try:
                pg = set(con.execute('SELECT doc_id, page FROM pages_fts WHERE pages_fts MATCH ?', ('text : ' + ph,)).fetchall())
            except sqlite3.Error:
                pg = set()
            if (r['doc_id'], r['page']) in pg:
                in_pages += 1
            else:
                miss_p.append(r['uid'])
    made = con.execute('SELECT count(*) FROM rows_fts WHERE rows_fts MATCH ?', (MADE_UP,)).fetchone()[0]
    made += con.execute('SELECT count(*) FROM pages_fts WHERE pages_fts MATCH ?', (MADE_UP,)).fetchone()[0] if has_pages else 0
    con.close()
    bad = []
    if not tried or miss_r:
        bad.append(f'rows not found by a phrase of their own quote {len(miss_r)}' + (f' (first {miss_r[0]})' if miss_r else ''))
    if has_pages and miss_p:
        bad.append(f'pages not found by a phrase of a row\'s quote {len(miss_p)} (first {miss_p[0]})')
    if made:
        bad.append(f'the made-up word {MADE_UP} found {made} times')
    return bad, f'rows tried {tried}; found in rows_fts {in_rows}; their page found in pages_fts {in_pages}; made-up word {MADE_UP!r} hits {made}'


# ---------------------------------------------------------------- check 3

def blocks(md):
    """[(language, body)] of the fenced blocks of a markdown text."""
    out, lang, body = [], None, []
    for l in md.split('\n'):
        if lang is None and l.startswith('```'):
            lang, body = l[3:].strip(), []
        elif lang is not None and l == '```':
            out.append((lang, '\n'.join(body))); lang = None
        elif lang is not None:
            body.append(l)
    return out


def shown(cols, rows, k):
    lines = [' | '.join(cols)] + [' | '.join('NULL' if v is None else str(v) for v in r) for r in rows[:k]]
    lines.append(f'({len(rows)} row{"" if len(rows) == 1 else "s"}' + (f'; the first {k} shown)' if len(rows) > k else ')'))
    return '\n'.join(lines)


def check3(D, db, texts, pandas_python):
    bad, n_sql, n_cli, n_py, n_pd, skipped = [], 0, 0, 0, 0, 0
    con = ro(db)
    for name, md in texts.items():
        bl = blocks(md)
        for i, (lang, body) in enumerate(bl):
            nxt = bl[i + 1] if i + 1 < len(bl) and bl[i + 1][0] == 'text' else None
            if lang == 'sql':
                n_sql += 1
                if nxt is None:
                    bad.append(f'{name}: SQL block {n_sql} has no result block'); continue
                m = re.search(r'the first (\d+) shown\)$', nxt[1])
                try:
                    cur = con.execute(body)
                    rows = cur.fetchall()
                    got = shown([c[0] for c in cur.description], rows, int(m.group(1)) if m else len(rows))
                except sqlite3.Error as e:
                    got = f'error: {e}'
                if got != nxt[1]:
                    bad.append(f'{name}: the result of SQL block {n_sql} differs from the file ({body.splitlines()[0][:60]})')
            elif lang == 'sh' and body.startswith('sqlite3 '):
                n_cli += 1
                sql = re.search(r'"(.*)"', body, re.S).group(1)
                got = '\n'.join('|'.join('' if v is None else str(v) for v in r) for r in con.execute(sql))
                if nxt is None or got != nxt[1]:
                    bad.append(f'{name}: the sqlite3 command line prints something else')
            elif lang == 'python':
                py = pandas_python if 'import pandas' in body else sys.executable
                if not py:
                    skipped += 1; continue
                n_py += 1; n_pd += 'import pandas' in body
                p = subprocess.run([py, '-I', '-c', body], cwd=D, capture_output=True, text=True, timeout=600)
                got = p.stdout.rstrip('\n') if p.returncode == 0 else f'exit {p.returncode}: {p.stderr[-300:]}'
                if nxt is None or got != nxt[1]:
                    bad.append(f'{name}: Python block {n_py} prints something else: {got[:200]!r}')
    con.close()
    return bad, f'SQL blocks {n_sql}; sqlite3 command lines {n_cli}; Python blocks run {n_py} ({n_pd} pandas); not run (no --pandas-python) {skipped}'


def query_block(db):
    con = ro(db)
    v = con.execute("SELECT value FROM about WHERE key = 'how_to_answer'").fetchone()
    con.close()
    return v[0][v[0].index(BLOCK_HEAD):] if v and BLOCK_HEAD in v[0] else ''


def check3_block(D, db, block):
    """Every query line of the How to query block runs and returns at least one line; its Python line prints something; the column
    lists it states are the real ones; AGENTS.md and schema.sql carry the same block."""
    bad, n = [], 0
    if not block:
        return ['no How to query block after the six rules in about.how_to_answer'], 'no block'
    con = ro(db)
    for l in block.split('\n'):
        if l.startswith('SELECT '):
            n += 1
            try:
                got = con.execute(l).fetchall()
            except sqlite3.Error as e:
                got = None; bad.append(f'block query {n} fails: {e}')
            if got is not None and not got:
                bad.append(f'block query {n} returns nothing: {l[:80]}')
    for t in ('rows_cited', 'activity_codes'):
        real = [c[1] for c in con.execute(f'PRAGMA table_info("{t}")')]
        m = re.search(r'%s has the columns: ([^.]*)\.' % t, block)
        if not m or [x.strip() for x in m.group(1).split(',')] != real:
            bad.append(f'the block does not give the real columns of {t}')
    con.close()
    m = re.search(r'does the same: (.*)$', block, re.M)
    if not m:
        bad.append('no Python line in the block')
    else:
        p = subprocess.run([sys.executable, '-I', '-c', m.group(1)], cwd=D, capture_output=True, text=True, timeout=300)
        if p.returncode != 0 or not p.stdout.strip():
            bad.append(f'the Python line of the block fails: {p.stderr[-200:]}')
        n += 1
    if block not in open(D + '/AGENTS.md', encoding='utf-8').read():
        bad.append('AGENTS.md does not carry the block')
    if ''.join('-- ' + l + '\n' for l in block.split('\n')) not in open(D + '/schema.sql', encoding='utf-8').read():
        bad.append('schema.sql does not carry the block as comments')
    return bad, f'How to query block: {n} queries run, each returns at least one line; real columns stated; the same block in AGENTS.md and schema.sql'


# ---------------------------------------------------------------- check 4

def page_files(D):
    out = [f for f in ('README.md', 'llms.txt', 'AGENTS.md', 'QUERY.md') if os.path.exists(f'{D}/{f}')]
    out += sorted(f for f in os.listdir(D) if re.fullmatch(r'INDEX(-\d+)?\.md', f))
    for root, _, fs in os.walk(D + '/index'):
        out += sorted(os.path.relpath(os.path.join(root, f), D) for f in fs)
    return out


def check4(D, override=None):
    override = override or {}
    files = page_files(D)
    read = lambda rel: override.get(rel) if rel in override else open(f'{D}/{rel}', encoding='utf-8').read()
    seen_paths = {}

    def exists(rel):
        if rel not in seen_paths:
            seen_paths[rel] = os.path.exists(f'{D}/{rel}')
        return seen_paths[rel]
    broken, n_rel, n_raw, big = [], 0, 0, []
    for rel in files:
        s = read(rel)
        if len(s.encode('utf-8')) > PAGE_LIMIT and rel != 'README.md':
            big.append(rel)
        for t in LINK_RE.findall(s):
            if re.match(r'(https?|mailto):', t) or t.startswith('#'):
                continue
            n_rel += 1
            target = posixpath.normpath(posixpath.join(posixpath.dirname(rel), urllib.parse.unquote(t.split('#')[0])))
            if target.startswith('..') or not exists(target):
                broken.append(f'{rel} -> {t}')
        for m in list(RAW_RE.finditer(s)) + list(GH_RE.finditer(s)):
            n_raw += 1
            target = urllib.parse.unquote(m.group(1).rstrip('.,;:'))
            if not exists(target):
                broken.append(f'{rel} -> {m.group(0)}')
    head, *docs = tsv(D + '/documents.tsv')
    docs = [dict(zip(head, d)) for d in docs]
    rows = jsonl(D + '/rows.jsonl')
    seen = collections.defaultdict(list)
    count_bad = []
    for d in docs:
        rel = f"index/doc/{d['id']}.md"
        if not exists(rel):
            count_bad.append(f"{d['id']}: no card"); continue
        parts = [rel] + [f"index/doc/{p}" for p in re.findall(r'^- \[part \d+\]\(([^)]+)\)', read(rel), re.M)]
        n = 0
        for p in parts:
            for uid, page in re.findall(r'^### `([^`]+)` · page (\d+) · ', read(p), re.M):
                seen[uid].append((d['id'], int(page))); n += 1
        if n != int(d['rows']):
            count_bad.append(f"{d['id']}: card {n} rows, documents.tsv {d['rows']}")
    row_bad = [r['uid'] for r in rows if seen.get(r['uid']) != [(r['doc_id'], r['page'])]]
    extra = [u for u in seen if u not in {r['uid'] for r in rows}]
    bad = ([f'broken links {len(broken)} (first {broken[0]})'] if broken else []) + \
          ([f'rows not on exactly one card of their document, at their page {len(row_bad)} (first {row_bad[0]})'] if row_bad else []) + \
          ([f'unknown rows on cards {len(extra)}'] if extra else []) + ([f'cards whose row count differs {len(count_bad)} (first {count_bad[0]})'] if count_bad else []) + \
          ([f'pages over {PAGE_LIMIT} bytes: {", ".join(big[:5])}'] if big else [])
    largest = max(files, key=lambda r: len(read(r).encode('utf-8')) if r != 'README.md' else 0)
    return bad, (f'pages read {len(files)}; relative links {n_rel}; raw or GitHub addresses {n_raw}; broken {len(broken)}; rows on cards '
                 f'{sum(len(v) for v in seen.values())} of {len(rows)}; largest generated page {largest} {len(read(largest).encode("utf-8"))} bytes')


# ---------------------------------------------------------------- check 5

def check5(D, override=None):
    override = override or {}
    bad, n = [], 0
    for name in ('rows', 'documents'):
        raw = override.get(f'{name}.csv') or open(f'{D}/{name}.csv', encoding='utf-8', newline='').read()
        got = list(csv.reader(io.StringIO(raw, newline='')))
        want = tsv(f'{D}/{name}.tsv')
        n += sum(len(r) for r in want)
        if got != want:
            diff = next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want)))
            bad.append(f'{name}.csv differs from {name}.tsv at line {diff + 1} ({len(got)} lines against {len(want)})')
        if not raw.endswith('\r\n') or raw.count('\n') != raw.count('\r\n'):      # no cell of these tables holds a line break
            bad.append(f'{name}.csv: lines do not all end in CRLF (RFC 4180)')
    return bad, f'cells compared {n}'


# ---------------------------------------------------------------- check 6

def sec(md, heading):
    lines, out, on = md.split('\n'), [], False
    lvl = len(heading.split(' ')[0])
    for l in lines:
        if l.startswith(heading):
            on = True; continue
        if on and re.match(r'#{1,%d} ' % lvl, l):
            break
        if on:
            out.append(l)
    return '\n'.join(out)


def check6(D, db, n_docs, override=None):
    override = override or {}
    read = lambda rel: override.get(rel) or open(f'{D}/{rel}', encoding='utf-8').read()
    how = HOW.format(n=n_docs)
    bad = []
    con = ro(db)
    v = con.execute("SELECT value FROM about WHERE key = 'how_to_answer'").fetchone()
    con.close()
    if not v or not v[0].startswith(how + '\n\n' + BLOCK_HEAD):
        bad.append('about.how_to_answer is not the fixed rules followed by the How to query block')
    readme = read('README.md')
    first_h2 = re.search(r'^## .*$', readme, re.M).group(0)
    if first_h2 != '## Ask a chatbot about these files':
        bad.append(f'the first section of README.md is {first_h2!r}')
    ask = sec(readme, '## Ask a chatbot about these files')
    for k in 'ABC':
        b = [body for lang, body in blocks(sec(ask, f'### {k}. ')) if lang == 'text']
        if b != [PROMPTS[k]]:
            bad.append(f'README.md, way {k}: the prompt differs from the fixed text')
    if WAY_A_LINE not in sec(ask, '### A. '):
        bad.append('README.md, way A: the line on a failed first query is missing or changed')
    if WORDS_SENTENCE + ' ' + TOPIC not in sec(read('llms.txt'), '## Where to go'):
        bad.append('llms.txt, "Where to go": the word-index sentence followed by the topic sentences is missing or changed')
    if TOPIC not in sec(ask, '### B. '):
        bad.append('README.md, way B: the topic sentences are missing or changed')
    if how not in sec(ask, '### Rules for answers'):
        bad.append('README.md, "Rules for answers": the rules differ from the fixed text')
    if len(re.findall(r'^\d+\. ', sec(ask, '### Things to ask'), re.M)) != 8:
        bad.append('README.md, "Things to ask": not eight questions')
    for rel in ('llms.txt', 'AGENTS.md'):
        if how not in sec(read(rel), '## Rules for answers'):
            bad.append(f'{rel}, "Rules for answers": the rules differ from the fixed text')
    return bad, ('prompts A, B, C in README.md ways A, B, C, and the line under prompt A; the six rules in about.how_to_answer (then the How to query '
                 'block), README.md, llms.txt, AGENTS.md; the word-index sentence and after it the topic sentences in llms.txt; the topic sentences in way B')


def check_brief(brief):
    s = open(brief, encoding='utf-8').read()
    lines = s.split('\n')
    i = next(k for k, l in enumerate(lines) if l.startswith('`about.how_to_answer`'))
    how = []
    for l in lines[i + 1:]:
        if not l.startswith('> '):
            break
        how.append(l[2:])
    how = '\n'.join(how)
    n = re.search(r'the (\d+) files', how).group(1)
    prompts = dict(re.findall(r'^Prompt ([ABC]) \([^)]*\): `(.*)`$', s, re.M))
    return how == HOW.format(n=n) and prompts == PROMPTS


# ---------------------------------------------------------------- check 7

def check7(D, scratch, ql_path):
    spec = importlib.util.spec_from_file_location('query_layer', ql_path)
    ql = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ql)
    res = [ql.build(D, f'{scratch}/build{i}') for i in (1, 2)]
    bad, n = [], 0
    for rel, _ in res[0]['files']:
        n += 1
        h = [sha(f'{scratch}/build1/{rel}'), sha(f'{scratch}/build2/{rel}'), sha(f'{D}/{rel}') if os.path.exists(f'{D}/{rel}') else 'missing']
        if len(set(h)) != 1:
            bad.append(f'{rel}: build 1 {h[0][:12]}, build 2 {h[1][:12]}, folder {h[2][:12]}')
    if [f for f, _ in res[0]['files']] != [f for f, _ in res[1]['files']]:
        bad.append('the two builds wrote different file lists')
    readme, fields = open(D + '/README.md', encoding='utf-8').read(), open(D + '/FIELDS.md', encoding='utf-8').read()
    for k, where in (('readme_section', readme), ('readme_table', readme), ('fields_section', fields)):
        if res[0][k] != res[1][k] or res[0][k] not in where:
            bad.append(f'{k}: differs between builds or not in the folder')
    return bad, f'generated files compared {n} (two builds and the folder)', res[0]['files']


# ---------------------------------------------------------------- check 8 (word index) and check 9 (lists and cards)

def fold(s):
    return ''.join(c for c in unicodedata.normalize('NFKD', s) if unicodedata.category(c) != 'Mn').casefold()


def check8(D, override=None, n_sample=300):
    """For n_sample words taken by a fixed rule (every Nth of the sorted distinct words of a direct scan of text/), the index gives
    exactly the pages of the scan (the first ones in document order, and the right counts); a made-up word is absent; every file of
    the index is within the size limit."""
    override = override or {}
    cache = {}

    def read(rel):
        if rel not in cache:
            cache[rel] = override[rel] if rel in override else open(f'{D}/{rel}', encoding='utf-8').read()
        return cache[rel]
    hub = read('index/words.md')
    n = int(re.search(r'words of at least (\d+) letters or digits', hub).group(1))
    common = int(re.search(r'A word on more than (\d+) pages', hub).group(1))
    head, *docs = tsv(D + '/documents.tsv')
    occ = collections.defaultdict(set)
    for d, p, _, text in text_pages(D, [dict(zip(head, x))['id'] for x in docs]):
        for w in set(WORD.findall(fold(text))):
            if len(w) >= n:
                occ[w].add((d, p))
    distinct = sorted(occ)
    step = max(1, len(distinct) // n_sample)
    sample = distinct[::step][:n_sample]
    top = {p: posixpath.normpath(posixpath.join('index', urllib.parse.unquote(t))) for p, t in re.findall(r'\[([^\]]+)\]\((words/[^)]+)\)', sec(hub, '## Files'))}

    def file_of(w):
        rel = top.get(w[:2])
        while rel:
            s = read(rel)
            subs = {p: posixpath.normpath(posixpath.join(posixpath.dirname(rel), urllib.parse.unquote(t)))
                    for p, t in re.findall(r'^- \[([^\]]+)\]\(([^)]+)\): \d+ words?$', s, re.M)}
            k = len(next(iter(subs))) if subs else 0
            if subs and len(w) >= k and w[:k] in subs:
                rel = subs[w[:k]]; continue
            return rel, s
        return None, ''
    bad, listed, counted = [], 0, 0
    for w in sample:
        rel, s = file_of(w)
        pg = sorted(occ[w])
        if len(pg) > common:
            m = re.search(r'Too common to list[^\n]*[:,] %s \((\d+) pages\)' % re.escape(w), s)
            if not m or int(m.group(1)) != len(pg):
                bad.append(f'{w}: not named as too common with {len(pg)} pages')
            counted += 1; continue
        m = re.search(r'^- %s: (\d+) pages? in (\d+) documents?: (.*)$' % re.escape(w), s, re.M)
        if not m:
            bad.append(f'{w}: not listed ({rel})'); continue
        groups = re.findall(r'\[([^\]]+)\]\([^)]+\) p\. (\d+(?:, \d+)*)(?:; |$)', m.group(3))
        got = [(d, int(x)) for d, ps in groups for x in ps.split(', ')]
        if (int(m.group(1)), int(m.group(2))) != (len(pg), len({d for d, _ in pg})) or got != pg or len(groups) != len({d for d, _ in pg}):
            bad.append(f'{w}: the index lists other pages or counts than a scan of text/ finds ({rel})')
        listed += 1
    made = 'qzxwvjkplmnbt'
    rel, s = file_of(made)
    if made in occ or re.search(r'^- %s:' % made, s, re.M):
        bad.append('the made-up word is listed')
    files = ['index/words.md'] + sorted(os.path.relpath(os.path.join(r, f), D) for r, _, fs in os.walk(D + '/index/words') for f in fs)
    sizes = {f: len(read(f).encode('utf-8')) for f in files}
    big = [f for f in files if sizes[f] > PAGE_LIMIT]
    if big:
        bad.append(f'word index files over {PAGE_LIMIT} bytes: {", ".join(big[:3])}')
    lg = max(sizes, key=lambda f: (sizes[f], f))
    return bad, (f'distinct words in a scan of text/ {len(distinct)} (at least {n} characters); words checked {len(sample)} (every {step}th): '
                 f'listed and equal {listed}, too common and counted right {counted}; made-up word absent; index files {len(files)}, '
                 f'{sum(sizes.values())} bytes, largest {lg} {sizes[lg]} bytes')


def quotes_on(text):
    """uid -> list of the quotation runs of each block of a card or list (the '> ' lines, with the surrounding quotation marks taken off)."""
    out = collections.defaultdict(list)
    for block in re.split(r'(?m)^(?=### `)', text)[1:]:
        uid = re.match(r'### `([^`]+)`', block).group(1)
        runs, cur = [], None
        for l in block.split('\n'):
            if l.startswith('> '):
                if cur is None:
                    cur = []; runs.append(cur)
                cur.append(l[2:])
            else:
                cur = None
        qs = ['\n'.join(r) for r in runs]
        out[uid].append([q[1:-1] if len(q) >= 2 and q[0] == '"' and q[-1] == '"' else '<no quotation marks>' + q for q in qs])
    return out


def check9(D, override=None):
    """Every row recorded for a place stands on that place's list, every row on its kind's list and on its card, each time with its
    quotation (and second quotation) byte-identical to rows.jsonl."""
    override = override or {}
    read = lambda rel: override[rel] if rel in override else (open(f'{D}/{rel}', encoding='utf-8').read() if os.path.exists(f'{D}/{rel}') else '')

    cache = {}

    def on(rel):
        """The rows of a page and of the parts it lists, each file parsed on its own."""
        if rel not in cache:
            s = read(rel)
            got = quotes_on(s)
            for p in re.findall(r'^- \[part \d+\]\(([^)]+)\)', s, re.M):
                for u, v in quotes_on(read(posixpath.normpath(posixpath.join(posixpath.dirname(rel), urllib.parse.unquote(p))))).items():
                    got[u] += v
            cache[rel] = got
        return cache[rel]
    bad = collections.Counter()
    first = {}
    n = collections.Counter()
    for r in jsonl(D + '/rows.jsonl'):
        want = [r['quote']] + ([r['quote2']] if r.get('quote2') else [])
        targets = [('place', f"index/country/{'-'.join(WORD.findall(fold(p.strip())))[:60] or 'place'}.md") for p in r['country'].split(';') if p.strip()]
        targets += [('kind', f"index/kind/{r['activity']}.md"), ('card', f"index/doc/{r['doc_id']}.md")]
        for what, rel in targets:
            n[what] += 1
            got = on(rel).get(r['uid'], [])
            if not got or any(g != want for g in got):
                bad[what] += 1
                first.setdefault(what, f"{r['uid']} on {rel}")
    msg = [f'{k}: {bad[k]} rows missing or with a quotation that differs (first {first[k]})' for k in ('place', 'kind', 'card') if bad[k]]
    return msg, (f"rows checked on place lists {n['place']} (one per place a row names), on kind lists {n['kind']}, on cards {n['card']}; "
                 f"quotations byte-identical to rows.jsonl everywhere: {not msg}")


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('folder'); ap.add_argument('--scratch', required=True); ap.add_argument('--pandas-python', default='')
    ap.add_argument('--brief', default='')
    a = ap.parse_args()
    D, S = os.path.abspath(a.folder), os.path.abspath(a.scratch)
    if os.path.exists(S):
        sys.exit(f'{S} exists: give a new folder (nothing is overwritten)')
    os.makedirs(S)
    db = D + '/usaid_files.sqlite'
    results = []

    def report(n, bad, detail, control_bad, control_what):
        ok, cfail = not bad, bool(control_bad)
        print(f'check {n}: {"PASS" if ok else "FAIL"}: {detail}' + ('' if ok else '; ' + '; '.join(bad[:4])))
        print(f'control {n}: {control_what}: ' + ('fails as it should (' + control_bad[0][:150] + ')' if cfail else 'DID NOT FAIL'))
        results.append(ok and cfail)
    n_docs = len(tsv(D + '/documents.tsv')) - 1
    for name in ('usaid_files.sqlite', 'usaid_files_rows_only.sqlite'):
        if not os.path.exists(f'{D}/{name}'):
            continue
        p = f'{D}/{name}'
        bad, detail = check1(D, p, with_pages=name == 'usaid_files.sqlite')
        cp = f'{S}/c1_{name}'
        shutil.copyfile(p, cp)
        fi = fts_integrity(cp)
        bad += [x for x in fi if 'FAILED' in x]
        cc = f'{S}/c1_tests_{name}'
        shutil.copyfile(p, cc)
        con = sqlite3.connect(cc); con.execute('ALTER TABLE rows ADD COLUMN tests TEXT'); con.commit(); con.close()
        report(1, bad, f'{name}: {detail}; FTS5 {", ".join(fi)}', check1(D, cc, with_pages=name == 'usaid_files.sqlite')[0], 'a copy with a `tests` column added to `rows`')
    bad, detail = check2(D, db)
    cc = f'{S}/c2_emptied.sqlite'
    shutil.copyfile(db, cc)
    con = sqlite3.connect(cc)
    for t in ('rows_fts', 'pages_fts'):
        con.execute(f"INSERT INTO {t}({t}) VALUES('delete-all')")
    con.commit(); con.close()
    report(2, bad, detail, check2(D, cc)[0], 'a copy whose search indexes are emptied')
    texts = {rel: open(f'{D}/{rel}', encoding='utf-8').read() for rel in ('QUERY.md', 'AGENTS.md')}
    bad, detail = check3(D, db, texts, a.pandas_python)
    alt = dict(texts)
    q = alt['QUERY.md']
    i = q.index('```text\n', q.index('```sql\n')) + len('```text\n')
    j = q.index('\n', q.index('\n', i) + 1)       # the end of the first result line (after the header line)
    alt['QUERY.md'] = q[:j] + ' (altered)' + q[j:]
    block = query_block(db)
    bb, bdetail = check3_block(D, db, block)
    bad, detail = bad + bb, detail + '; ' + bdetail
    c3a = check3(D, db, {'QUERY.md': alt['QUERY.md']}, '')[0]
    c3b = check3_block(D, db, block.replace("rc.country = 'kenya'", "rc.country = 'qzxwvjkplmnbt'", 1))[0]
    report(3, bad, detail, [c3a[0] + ' | and ' + c3b[0]] if c3a and c3b else [],
           'QUERY.md with one result line altered; and the block with one query asking for a made-up place')
    bad, detail = check4(D)
    card = sorted(f for f in os.listdir(D + '/index/doc'))[0]
    s = open(f'{D}/index/doc/{card}', encoding='utf-8').read()
    report(4, bad, detail, check4(D, {f'index/doc/{card}': s.replace('](../../text/', '](../../text/missing-', 1)})[0], f'index/doc/{card} with one broken link')
    bad, detail = check5(D)
    raw = open(D + '/rows.csv', encoding='utf-8', newline='').read()
    report(5, bad, detail, check5(D, {'rows.csv': raw.replace('C_proposed', 'C_proposal', 1)})[0], 'rows.csv with one cell altered')
    bad, detail = check6(D, db, n_docs)
    if a.brief:
        same = check_brief(a.brief)
        detail += f'; the texts held by this checker equal the brief\'s: {same}'
        if not same:
            bad.append('the fixed texts held by this checker differ from the brief')
    readme = open(D + '/README.md', encoding='utf-8').read()
    report(6, bad, detail, check6(D, db, n_docs, {'README.md': readme.replace('follow those rules exactly', 'follow those rules closely', 1)})[0],
           'README.md with one word of prompt A changed')
    bad, detail, files = check7(D, S, os.path.join(HERE, 'query_layer.py'))
    rel = 'QUERY.md'
    b = bytearray(open(f'{S}/build1/{rel}', 'rb').read()); b[-2] ^= 1
    os.makedirs(f'{S}/c7', exist_ok=True)
    open(f'{S}/c7/{rel}', 'wb').write(bytes(b))
    report(7, bad, detail, [f'{rel}: one byte changed is seen'] if sha(f'{S}/c7/{rel}') != sha(f'{S}/build2/{rel}') else [], f'a copy of {rel} with one byte changed')
    bad, detail = check8(D)
    hub = open(D + '/index/words.md', encoding='utf-8').read()
    w8, ov = None, {}
    for r, _, fs in sorted(os.walk(D + '/index/words')):      # the first word whose first document has two pages or more: drop one page number
        for f in sorted(fs):
            t = open(os.path.join(r, f), encoding='utf-8').read()
            m = re.search(r'^- (\S+): \d+ pages in \d+ documents?: \[[^\]]+\]\([^)]+\) p\. (\d+, )', t, re.M)
            if m and w8 is None:
                w8 = m.group(1)
                ov[os.path.relpath(os.path.join(r, f), D)] = t[:m.start(2)] + t[m.end(2):]
    c8 = check8(D, ov, n_sample=10 ** 9)[0] if ov else []
    report(8, bad, detail, c8, f'the word index with one page taken out of the list of "{w8}" (every word checked)')
    bad, detail = check9(D)
    ukr = next(f'index/country/{f}' for f in sorted(os.listdir(D + '/index/country')) if '\n> "' in open(f'{D}/index/country/{f}', encoding='utf-8').read())
    t = open(f'{D}/{ukr}', encoding='utf-8').read()
    i = t.index('\n> "') + 5
    report(9, bad, detail, check9(D, {ukr: t[:i] + 'X' + t[i:]})[0], f'{ukr} with one quotation altered by one character')
    print(f'query layer checks: {sum(results)} of {len(results)} pass with their control failing')
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
