#!/usr/bin/env python3
"""Score the image-reading lane i1_01 and collect what it read and proposes.

Run:  python3 -I scripts/score_image.py      (then scripts/score_third.py, which joins the rows to the third reading's)

Needs ./lanes_work/i1/i1_01 with DONE and a passing CHECK.supervisor.txt; otherwise prints that it is not done and
writes nothing. Key: data/keys/i1_key.tsv (which pages are controls and the quotation known to be printed on each).
Writes:
  data/image_text/<doc_id>_pNNNN.txt     the words the lane read inside the image(s) of each page (the lane's own file, copied)
  data/rows/image_pages_read.tsv         the pages of data/record/ocr_declined.tsv: doc_id, page, lane, rows_written,
                                         what_the_image_is, words_in_image
  data/rows/third_reading_rows.i1.jsonl  rows the lane proposes from the images (uid i1_01-nnn; `quote_stands_in` names the
                                         image_text file, because these words are not in data/given_text); a row from a control
                                         page that is the passage of an adjudicated row of that page (the control row, or one of
                                         the page's other rows, which were all withheld from the lane) is not new and is left out;
                                         those are listed in data/rows/third_reading_refound.i1.jsonl
  data/keys/i1_score.tsv                 per control page: share of the known quotation's words that the lane's reading holds in
                                         order (`agrees` at 0.95 or more), and whether the lane proposed the control row again
"""
import csv, difflib, json, os, re, runpy, shutil

P = '.'
F = './lanes_work/i1/i1_01'
R = P + '/data/rows'
chk = runpy.run_path(P + '/scripts/check_third.py', run_name='lib')
norm, overlap = chk['norm'], chk['overlap']


def tsv(path):
    return list(csv.DictReader(open(path, newline='', encoding='utf-8'), delimiter='\t')) if os.path.exists(path) else []


def words(t):
    return re.findall(r"[a-z0-9']+", norm(t).lower().replace('’', "'"))


def main():
    c = F + '/CHECK.supervisor.txt'
    if not (os.path.exists(F + '/DONE') and os.path.exists(c) and open(c, encoding='utf-8').read().strip().endswith('CHECK PASS')):
        print('image lane i1_01: not done; nothing written')
        return
    key = tsv(P + '/data/keys/i1_key.tsv')
    recmap = {m['rec']: m['uid'] for m in tsv(P + '/data/keys/i1_recmap.tsv')}
    images = {(r['doc_id'], int(r['page'])): r for r in tsv(F + '/images.tsv')}
    os.makedirs(P + '/data/image_text', exist_ok=True)
    text = {}
    for k in key:
        fn = f'{k["doc_id"]}_p{int(k["page"]):04d}.txt'
        text[(k['doc_id'], int(k['page']))] = open(f'{F}/image_text/{fn}', encoding='utf-8').read()
        shutil.copyfile(f'{F}/image_text/{fn}', f'{P}/data/image_text/{fn}')
    prop = []
    for n, line in enumerate((l for l in open(F + '/rows.jsonl', encoding='utf-8') if l.strip()), 1):
        r = json.loads(line)
        r = dict(uid=f'i1_01-{n:03d}', lane='i1_01', **r)
        m = re.match(r'\s*same activity as (k-\d+)', str(r.get('note', '')))
        r['same_activity_as'] = recmap.get(m.group(1), '') if m else ''
        r['note'] = re.sub(r'\bk-\d+\b', lambda mm: recmap.get(mm.group(0), mm.group(0)), str(r.get('note', '')))
        r['refound_of'] = ''
        r['quote_stands_in'] = f'data/image_text/{r["doc_id"]}_p{r["page"]:04d}.txt'
        prop.append(r)
    score = []
    for k in key:
        if k['kind'] != 'control':
            continue
        q, s = words(k['quote']), words(text[(k['doc_id'], int(k['page']))])
        blocks = [b for b in difflib.SequenceMatcher(None, q, s, autojunk=False).get_matching_blocks() if b.size]
        share = sum(b.size for b in blocks) / max(1, len(q))
        again = [r for r in prop if r['doc_id'] == k['doc_id'] and r['page'] == int(k['page']) and overlap(r['quote'], k['quote']) >= 0.5]
        for r in again:
            r['refound_of'] = k['control_uid']
        score.append(dict(doc_id=k['doc_id'], page=k['page'], control_uid=k['control_uid'], share=f'{share:.3f}', reading='agrees' if share >= 0.95 else 'differs',
                          row_proposed_again='yes' if any(set(r['tests']) & set(k['tests'].split()) for r in again) else ('other test' if again else 'no')))
    control_pages = {(k['doc_id'], int(k['page'])) for k in key if k['kind'] == 'control'}
    for l in open(R + '/rows_v2.jsonl', encoding='utf-8'):
        o = json.loads(l)
        if (o['doc_id'], o['page']) in control_pages:
            for r in prop:
                if not r['refound_of'] and r['doc_id'] == o['doc_id'] and r['page'] == o['page'] and overlap(r['quote'], o['quote']) >= 0.5:
                    r['refound_of'] = o['uid']
    new = [dict(r, origin='third reader', status='proposed by the third reader (read from the page image)') for r in prop if not r['refound_of']]
    with open(R + '/third_reading_refound.i1.jsonl', 'w', encoding='utf-8') as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + '\n' for r in prop if r['refound_of'])
    declined = [(k['doc_id'], int(k['page'])) for k in key if k['kind'] == 'declined']
    with open(R + '/third_reading_rows.i1.jsonl', 'w', encoding='utf-8') as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + '\n' for r in new)
    with open(R + '/image_pages_read.tsv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['doc_id', 'page', 'lane', 'rows_written', 'what_the_image_is', 'words_in_image'])
        for d, p in declined:
            im = images.get((d, p), {})
            w.writerow([d, p, 'i1_01', sum(1 for r in new if r['doc_id'] == d and r['page'] == p), im.get('what_the_image_is', ''), im.get('words_in_image', '')])
    with open(P + '/data/keys/i1_score.tsv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['doc_id', 'page', 'control_uid', 'share', 'reading', 'row_proposed_again'], delimiter='\t', lineterminator='\n')
        w.writeheader(); w.writerows(score)
    fake = words('the quarterly budget of seventeen ministries was approved by the southern regional commission yesterday')
    ctl = max((sum(b.size for b in difflib.SequenceMatcher(None, fake, words(t), autojunk=False).get_matching_blocks()) / len(fake) for t in text.values()), default=0)
    print(f'image lane i1_01: pages {len(key)} (declined {len(declined)}, controls {len(score)}); rows proposed {len(prop)}; new {len(new)}')
    print('controls: ' + ' · '.join(f'{s["doc_id"]} p{s["page"]} reading {s["reading"]} ({s["share"]}), row again: {s["row_proposed_again"]}' for s in score)
          + f'; control sentence that is on no page: best share {ctl:.3f}')
    for d, p in declined:
        im = images.get((d, p), {})
        print(f'  {d} p{p}: {im.get("what_the_image_is", "?")} | words in image: {im.get("words_in_image", "?")} | rows {sum(1 for r in new if r["doc_id"] == d and r["page"] == p)}')


if __name__ == '__main__':
    main()
