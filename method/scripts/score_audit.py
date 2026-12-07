#!/usr/bin/env python3
"""Score wave x2: how many planted faults each auditing lane caught, and collect the real findings.

Run:  python3 -I scripts/score_audit.py

For every x2 lane with DONE (the supervisor's check re-run here): compares its findings with the key data/keys/x2_plants.jsonl.
A planted row is CAUGHT when the finding is not `ok` and names the altered field (grade: grade_should_be set; test:
the planted code in tests_not_shown; country, counterpart, amount: the field in fields_wrong or in correction);
EXACT when the correction also restores the true value; FLAGGED-ONLY when the verdict is not ok but the field is not named;
MISSED when the verdict is ok. Writes
  data/rows/x2_findings.jsonl   findings on the rows that were NOT altered (the real audit result), with lane
  data/rows/x2_added_rows.jsonl rows the auditors added, with uid x2_NN-aNNN
  data/rows/x2_docs_audit.tsv   one line per lane and document
  data/keys/x2_score.tsv        per lane: planted, caught, exact, flagged-only, missed (kept with the key)
  data/rows/x2_summary.txt      totals
"""
import collections, csv, glob, json, os, subprocess, sys

P = '.'
W = './lanes_work/x2'
OUT = P + '/data/rows'


def main():
    key = collections.defaultdict(dict)
    for l in open(P + '/data/keys/x2_plants.jsonl', encoding='utf-8'):
        k = json.loads(l)
        key[k['x2_lane']][k['uid']] = k
    findings, added, docs, score, notdone, bad = [], [], [], [], [], []
    # x2b = a second, independent audit of the lanes whose first auditor passed a planted fault (different rows altered)
    for F in sorted(glob.glob(W + '/x2_[0-9][0-9]')) + sorted(glob.glob('./lanes_work/x2b/x2b_[0-9][0-9]')):
        lane = os.path.basename(F)
        if not os.path.exists(F + '/DONE'):
            notdone.append(lane); continue
        c = subprocess.run([sys.executable, '-I', P + '/scripts/check_audit.py', F], capture_output=True, text=True)
        if c.returncode != 0:
            bad.append(lane); continue
        fs = {}
        for l in open(F + '/findings.jsonl', encoding='utf-8'):
            if l.strip():
                f = json.loads(l); fs[f['uid']] = f
        s = collections.Counter()
        for uid, k in key[lane].items():
            f = fs.get(uid)
            s['planted'] += 1
            if f is None or f['verdict'] == 'ok':
                s['missed'] += 1; continue
            corr = f.get('correction') or {}
            if k['field'] == 'grade':
                named = bool(f['grade_should_be']); exact = f['grade_should_be'] == k['true']
            elif k['field'] == 'tests':
                named = k['planted'][0] in f['tests_not_shown']; exact = named
            else:
                named = k['field'] in f['fields_wrong'] or k['field'] in corr
                exact = str(corr.get(k['field'], '\0')).strip() == str(k['true']).strip()
            s['caught' if named else 'flagged_only'] += 1
            s['exact'] += bool(named and exact)
        score.append(dict(lane=lane, **{x: s[x] for x in ('planted', 'caught', 'exact', 'flagged_only', 'missed')}))
        for uid, f in fs.items():
            k = key[lane].get(uid)
            if k is None:
                findings.append(dict(lane=lane, **f))
                continue
            # The auditor saw an altered copy of this row. What its finding says about the TRUE row is the finding minus the
            # complaint about the altered field. A planted row passed as ok was not really audited: verdict `unaudited`.
            if f['verdict'] == 'ok':
                findings.append(dict(lane=lane, uid=uid, verdict='unaudited', what_ok='yes', grade_should_be='', activity_should_be='',
                                     tests_not_shown=[], tests_missing=[], fields_wrong=[], correction={},
                                     reason='the auditor passed an altered copy of this row as ok', from_planted=True))
                continue
            r = json.loads(json.dumps(f))
            corr = dict(r.get('correction') or {})
            if k['field'] == 'grade':
                if r['grade_should_be'] == k['true']:
                    r['grade_should_be'] = ''; corr.pop('grade', None)
            elif k['field'] == 'tests':
                r['tests_not_shown'] = [t for t in r['tests_not_shown'] if t not in k['planted']]
                if isinstance(corr.get('tests'), list) and sorted(corr['tests']) == sorted(k['true']):
                    corr.pop('tests', None)
                corr.pop('tests_why', None) if not r['tests_not_shown'] and not r['tests_missing'] else None
                if 'attribution' in corr and not r['tests_missing']:
                    corr.pop('attribution', None)
                r['fields_wrong'] = [x for x in r['fields_wrong'] if x != 'attribution' or r['tests_missing']]
            else:
                # The auditor corrected the altered value, never having seen the true one: that is not a finding against the
                # true value (it wrote "GEC" where the row truly says "Global Engagement Center"). The field goes unjudged.
                r['fields_wrong'] = [x for x in r['fields_wrong'] if x != k['field']]
                corr.pop(k['field'], None)
                r['planted_field_unjudged'] = k['field']
                if k['field'] == 'counterpart' and 'counterpart_type' in corr:   # a swapped counterpart drags its type along
                    r['fields_wrong'] = [x for x in r['fields_wrong'] if x != 'counterpart_type']; corr.pop('counterpart_type', None)
            r['correction'] = corr
            dirty = (r['what_ok'] == 'no' or r['grade_should_be'] or r['activity_should_be'] or r['tests_not_shown'] or r['tests_missing']
                     or r['fields_wrong'] or corr)
            if not dirty:
                r.update(verdict='ok')
                r.pop('evidence', None); r.pop('evidence_page', None)
            findings.append(dict(lane=lane, from_planted=True, **r))
        n = 0
        if os.path.exists(F + '/added_rows.jsonl'):
            for l in open(F + '/added_rows.jsonl', encoding='utf-8'):
                if l.strip():
                    n += 1
                    added.append(dict(uid=f'{lane}-a{n:03d}', lane=lane, release='audit-v1', **json.loads(l)))
        for r in csv.DictReader(open(F + '/docs_audit.tsv', newline='', encoding='utf-8'), delimiter='\t'):
            docs.append(dict(lane=lane, **{x: r.get(x, '') for x in ('doc_id', 'pages_read', 'rows_checked', 'rows_added', 'note')}))
    # One finding per row. Where a row was audited twice (x2 and x2b), any real objection wins over an ok, so the third
    # reader settles it; a finding made on an unaltered copy is preferred to what remained from an altered copy.
    by_uid = collections.OrderedDict()
    for f in findings:
        by_uid.setdefault(f['uid'], []).append(f)
    findings = []
    for uid, fs in by_uid.items():
        def rank(f):
            real = not f.get('from_planted')
            nonok = f['verdict'] in ('qualification', 'error')
            return (0 if (nonok and real) else 1 if nonok else 2 if (f['verdict'] == 'ok' and real) else 3 if f['verdict'] == 'ok' else 4,
                    0 if f['lane'].startswith('x2b_') else 1)
        best = sorted(fs, key=rank)[0]
        findings.append(dict(best, audits=len(fs), audit_lanes=' '.join(f['lane'] for f in fs)))
    for name, rows in (('x2_findings.jsonl', findings), ('x2_added_rows.jsonl', added)):
        with open(f'{OUT}/{name}.tmp', 'w', encoding='utf-8') as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + '\n' for r in rows)
        os.replace(f'{OUT}/{name}.tmp', f'{OUT}/{name}')
    with open(OUT + '/x2_docs_audit.tsv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['lane', 'doc_id', 'pages_read', 'rows_checked', 'rows_added', 'note'], delimiter='\t')
        w.writeheader(); w.writerows(docs)
    with open(P + '/data/keys/x2_score.tsv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['lane', 'planted', 'caught', 'exact', 'flagged_only', 'missed'], delimiter='\t')
        w.writeheader(); w.writerows(score)
    tot = collections.Counter()
    for s in score:
        for x in ('planted', 'caught', 'exact', 'flagged_only', 'missed'):
            tot[x] += s[x]
    v = collections.Counter(f['verdict'] for f in findings)
    resid = sum(1 for f in findings if f.get('from_planted') and f['verdict'] in ('qualification', 'error'))
    lines = [f'audit lanes scored {len(score)} (x2 and x2b); not done {len(notdone)} {" ".join(notdone)}; failing the check {len(bad)} {" ".join(bad)}',
             f'rows audited twice {sum(1 for f in findings if f["audits"] > 1)}',
             f'planted faults {tot["planted"]}: caught with the field named {tot["caught"]} (true value restored {tot["exact"]}); '
             f'flagged without naming the field {tot["flagged_only"]}; MISSED {tot["missed"]}',
             'lanes that missed a planted fault: ' + (' '.join(f'{s["lane"]}({s["missed"]}/{s["planted"]})' for s in score if s['missed']) or 'none'),
             f'rows audited {len(findings)}: ok {v["ok"]} · qualification {v["qualification"]} · error {v["error"]} · not really audited '
             f'(altered copy passed as ok) {v["unaudited"]}; of the non-ok, {resid} are what remained on a planted row after removing the planted fault',
             f'  grade changes proposed {sum(1 for f in findings if f["grade_should_be"])}; activity changes {sum(1 for f in findings if f["activity_should_be"])}; '
             f'tests said not shown {sum(len(f["tests_not_shown"]) for f in findings)}; tests said missing {sum(len(f["tests_missing"]) for f in findings)}; '
             f'what not supported {sum(1 for f in findings if f["what_ok"] == "no")}',
             f'rows added by auditors {len(added)} (with a test: {sum(1 for r in added if r["tests"])})']
    open(OUT + '/x2_summary.txt', 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
