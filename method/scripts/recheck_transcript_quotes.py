#!/usr/bin/env python3
"""Take a second, separate machine transcription of each quoted passage that rests on a video transcript, and compare.

Run:  python3 -I scripts/recheck_transcript_quotes.py

Rows: every adjudicated row with a test (data/rows/rows_v2.jsonl) whose quotation stands on a page marked
`[machine transcript of video segment]`. For each, a clip of about 100 seconds around the passage is cut from the segment's audio
(data/audio/<filename>/seg_NNN.mp3; ffmpeg, no local speech recognition) and sent once to the Gemini Flash API with a plain
"write down the words" instruction, without time marks or speakers (the first transcript was made from the whole 10-minute
segment with both). The answer is kept in data/transcripts_recheck/<uid>.json; a row already checked is skipped. The quotation's
words are then looked for, in order, in the second transcription.
Writes data/rows/transcript_quote_checks.tsv: uid, doc_id, page, clip start, share of the quotation's words found in order,
verdict (`agrees` at 0.95 or more, else `differs`), and the second transcription of the passage.
This is a second machine reading, not a person listening: it lowers the chance that the quoted words were made up by the first
transcription; it does not replace hearing the passage. Accepts only a served model gemini-3.7-flash* or gemini-3.8-flash*.
"""
import base64, csv, difflib, json, os, re, subprocess, sys, time, urllib.request

P = '.'
MODEL = 'gemini-3.7-flash'
ACCEPT = ('gemini-3.7-flash', 'gemini-3.8-flash')
SEG, BEFORE, LENGTH = 600, 25, 110
MARK = re.compile(r'\[?(\d\d):(\d\d)\]?')


def api_key():
    for line in open('.env', encoding='utf-8'):
        if line.startswith('GEMINI_API_KEY='):
            return line.split('=', 1)[1].strip().strip('"').strip("'")
    raise SystemExit('no GEMINI_API_KEY line in the key file')


def words(t):
    t = re.sub(r'\[?\b\d\d:\d\d\]?', ' ', t)                      # time marks
    t = re.sub(r'\bSpeaker [A-Z]:', ' ', t)
    return re.findall(r"[a-z0-9']+", t.lower().replace('\u2019', "'"))


def main():
    ver = {r['id']: r for r in csv.DictReader(open(P + '/data/record/verification.tsv', newline=''), delimiter='\t')}
    rows = [json.loads(l) for l in open(P + '/data/rows/rows_v2.jsonl', encoding='utf-8')]
    os.makedirs(P + '/data/transcripts_recheck', exist_ok=True)
    out, key = [], None
    for r in rows:
        if not r['tests']:
            continue
        text = open(f'{P}/data/given_text/{r["doc_id"]}.txt', encoding='utf-8').read()
        m = re.search(r'^===== page %d \[machine transcript of video segment\] =====$' % r['page'], text, flags=re.M)
        if not m:
            continue
        nxt = re.search(r'^===== page %d \[' % (r['page'] + 1), text, flags=re.M)
        page = text[m.end(): nxt.start() if nxt else len(text)]
        head = ' '.join(r['quote'].split()[:6])
        at = page.find(head)
        if at < 0:
            at = re.sub(r'\s+', ' ', page).find(head)
        marks = [mm for mm in MARK.finditer(page[:max(at, 0) + len(head)])]
        if at < 0 or not marks:
            out.append(dict(uid=r['uid'], doc_id=r['doc_id'], page=r['page'], clip_start='', share='', verdict='not located', second_transcription=''))
            continue
        start = int(marks[-1].group(1)) * 60 + int(marks[-1].group(2))
        clip0 = max(0, start - BEFORE)
        name = os.path.basename(ver[r['doc_id']]['path'])
        seg = f'{P}/data/audio/{name}/seg_{r["page"] - 1:03d}.mp3'
        rec_path = f'{P}/data/transcripts_recheck/{r["uid"]}.json'
        if os.path.exists(rec_path):
            rec = json.load(open(rec_path, encoding='utf-8'))
        else:
            clip = subprocess.run(['/usr/bin/nice', '-n', '19', '/usr/bin/ffmpeg', '-nostdin', '-v', 'error', '-ss', str(clip0), '-t', str(LENGTH), '-i', seg,
                                   '-ac', '1', '-ar', '16000', '-b:a', '32k', '-f', 'mp3', '-'], capture_output=True)
            if clip.returncode != 0 or len(clip.stdout) < 2000:
                sys.exit(f'{r["uid"]}: could not cut the clip: {clip.stderr[-200:]!r}')
            key = key or api_key()
            body = {'system_instruction': {'parts': [{'text': 'Write down exactly the words spoken in this audio clip, in the language spoken, as plain running text. '
                                                               'No time marks, no speaker names, no summary, nothing added. Output only the words.'}]},
                    'contents': [{'role': 'user', 'parts': [{'inline_data': {'mime_type': 'audio/mp3', 'data': base64.b64encode(clip.stdout).decode()}},
                                                            {'text': 'Write down the words spoken.'}]}],
                    'generationConfig': {'maxOutputTokens': 4096, 'responseMimeType': 'text/plain', 'temperature': 0, 'thinkingConfig': {'thinkingLevel': 'LOW'}}}
            req = urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent', data=json.dumps(body).encode(),
                                         method='POST', headers={'Content-Type': 'application/json', 'x-goog-api-key': key})
            with urllib.request.urlopen(req, timeout=300) as resp:
                d = json.load(resp)
            served = d.get('modelVersion', '')
            if not served.startswith(ACCEPT):
                sys.exit(f'served model {served!r} is not accepted')
            cand = (d.get('candidates') or [{}])[0]
            got = ''.join(p.get('text', '') for p in (cand.get('content') or {}).get('parts', []) if not p.get('thought')).strip()
            if not got or cand.get('finishReason', '') not in ('STOP', ''):
                sys.exit(f'{r["uid"]}: no usable answer (finishReason {cand.get("finishReason")!r})')
            u = d.get('usageMetadata', {})
            rec = dict(uid=r['uid'], doc_id=r['doc_id'], segment=r['page'] - 1, clip_start_s=clip0, clip_seconds=LENGTH, requested_model=MODEL, served_model=served,
                       tokens_in=u.get('promptTokenCount', 0), tokens_out=u.get('candidatesTokenCount', 0) + u.get('thoughtsTokenCount', 0), text=got,
                       utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
            with open(rec_path, 'w', encoding='utf-8') as f:
                json.dump(rec, f, ensure_ascii=False, indent=1)
        q, s = words(r['quote']), words(rec['text'])
        sm = difflib.SequenceMatcher(None, q, s, autojunk=False)
        blocks = [b for b in sm.get_matching_blocks() if b.size]
        share = sum(b.size for b in blocks) / max(1, len(q))
        passage = ' '.join(s[blocks[0].b: blocks[-1].b + blocks[-1].size]) if blocks else ''
        out.append(dict(uid=r['uid'], doc_id=r['doc_id'], page=r['page'], clip_start=f'{clip0 // 60:02d}:{clip0 % 60:02d}', share=f'{share:.3f}',
                        verdict='agrees' if share >= 0.95 else 'differs', second_transcription=passage))
    with open(P + '/data/rows/transcript_quote_checks.tsv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['uid', 'doc_id', 'page', 'clip_start', 'share', 'verdict', 'second_transcription'], delimiter='\t')
        w.writeheader(); w.writerows(out)
    print(f'quotations resting on a video transcript, with a test: {len(out)}: ' + ' · '.join(f'{o["uid"]} {o["verdict"]} ({o["share"]})' for o in out))
    # control: the comparison must fail for words that were not spoken
    if out and out[0]['second_transcription']:
        fake = words('the quarterly budget of seventeen ministries was approved by the southern regional commission yesterday')
        s = words(json.load(open(f'{P}/data/transcripts_recheck/{out[0]["uid"]}.json', encoding='utf-8'))['text'])
        sm = difflib.SequenceMatcher(None, fake, s, autojunk=False)
        print(f'control (a sentence that was not spoken): share {sum(b.size for b in sm.get_matching_blocks()) / len(fake):.3f}')


if __name__ == '__main__':
    main()
