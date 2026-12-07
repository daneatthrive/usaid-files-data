#!/usr/bin/env python3
"""Transcribe the three webinar videos of USAID Files Batch 1 with the Gemini Flash API.

Run:  python3 -I scripts/transcribe_gemini.py [--budget 2.0]

1. ffmpeg cuts each video's sound into 10-minute mono 16 kHz MP3 segments under data/audio/<filename>/ (no video is re-encoded).
2. Each segment goes to gemini-3.7-flash with a verbatim-transcription instruction; the answer is kept in
   data/transcripts/<filename>/seg_NNN.json with the served model and token counts. A segment already ok is skipped.
3. data/text/batch1/<filename>.txt is written: one "page" per segment (form-feed separated), each headed by its time range, so a
   quotation from a video is located by segment number and time.
Accepts only a served model named gemini-3.7-flash* or gemini-3.8-flash*. On a normal ending writes data/transcripts/TRANSCRIPTS.done.
"""
import argparse, base64, csv, glob, json, os, subprocess, time, urllib.error, urllib.request

P = '.'
MODEL = 'gemini-3.7-flash'
ACCEPT = ('gemini-3.7-flash', 'gemini-3.8-flash')
PRICE_IN, PRICE_OUT = 0.75, 3.75   # USD per million tokens (image/text rate; audio input may be billed higher: an estimate only)
SEG = 600
SYSTEM = (
    'You transcribe one audio segment of a recorded webinar, verbatim, in the language spoken. Start a new line at each change of '
    'speaker. Begin every line with the time within this segment as [mm:ss], then the speaker: the name if it is said or shown to '
    'you in the audio, otherwise Speaker A, Speaker B and so on, then a colon and the words spoken. Do not summarise, tidy, '
    'translate or add anything. Write [inaudible] where words cannot be made out and [silence] for a segment with no speech. '
    'Output only the transcript.')


def api_key():
    for line in open('.env', encoding='utf-8'):
        if line.startswith('GEMINI_API_KEY='):
            return line.split('=', 1)[1].strip().strip('"').strip("'")
    raise SystemExit('no GEMINI_API_KEY line in the key file')


META = ('The user wants', 'Double check', "Let's carefully", 'Speaker identification', 'verbatim transcription')


def clean(text):
    t = text.strip()
    if t.startswith('The transcript is below:'):
        t = t[len('The transcript is below:'):].strip()
    return t


def leaky(text):
    """True when the answer carries the model's own planning notes instead of starting with the transcript."""
    t = clean(text)
    return any(m in t for m in META) or not (t[:1] == '[' or t[:1].isdigit())


def hms(s):
    return f'{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}'


def cut(src, adir):
    if os.path.exists(adir + '/CUT.done'):
        return
    os.makedirs(adir, exist_ok=True)
    r = subprocess.run(['/usr/bin/nice', '-n', '19', '/usr/bin/ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', src, '-vn', '-ac', '1',
                        '-ar', '16000', '-b:a', '32k', '-f', 'segment', '-segment_time', str(SEG), '-reset_timestamps', '1',
                        adir + '/seg_%03d.mp3'], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError('ffmpeg: ' + r.stderr[-400:])
    open(adir + '/CUT.done', 'w').write(time.strftime('%Y-%m-%dT%H:%M:%SZ\n', time.gmtime()))


def call(key, mp3, n, total):
    body = {
        'system_instruction': {'parts': [{'text': SYSTEM}]},
        'contents': [{'role': 'user', 'parts': [
            {'inline_data': {'mime_type': 'audio/mp3', 'data': base64.b64encode(mp3).decode()}},
            {'text': f'This is segment {n} of {total} (10 minutes each). Transcribe it.'}]}],
        'generationConfig': {'maxOutputTokens': 32768, 'responseMimeType': 'text/plain', 'temperature': 0,
                             'thinkingConfig': {'thinkingLevel': 'LOW'}},
    }
    req = urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent',
                                 data=json.dumps(body).encode(), method='POST',
                                 headers={'Content-Type': 'application/json', 'x-goog-api-key': key})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.load(r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--budget', type=float, default=2.0)
    a = ap.parse_args()
    key = api_key()
    ver = [r for r in csv.DictReader(open(P + '/data/record/verification.tsv', newline=''), delimiter='\t')
           if r['filename'].lower().endswith('.mp4')]
    usd, ok, fail = 0.0, 0, 0
    for v in ver:
        name = v['filename']
        adir, tdir = f'{P}/data/audio/{name}', f'{P}/data/transcripts/{name}'
        cut(v['path'], adir)
        os.makedirs(tdir, exist_ok=True)
        segs = sorted(glob.glob(adir + '/seg_*.mp3'))
        pages = []
        for i, seg in enumerate(segs):
            dst = f'{tdir}/seg_{i:03d}.json'
            rec = None
            try:
                rec = json.load(open(dst))
            except (OSError, ValueError):
                pass
            if not rec or rec.get('status') != 'ok':
                rec = dict(id=v['id'], filename=name, segment=i, start_s=i * SEG, requested_model=MODEL)
                if usd >= a.budget:
                    rec.update(status='failed', error='budget stop')
                else:
                    last = None
                    for attempt in range(6):
                        try:
                            resp = call(key, open(seg, 'rb').read(), i + 1, len(segs))
                            served = resp.get('modelVersion', '')
                            if not served.startswith(ACCEPT):
                                raise RuntimeError(f'served model {served!r} is not accepted')
                            cand = (resp.get('candidates') or [{}])[0]
                            text = ''.join(p.get('text', '') for p in (cand.get('content') or {}).get('parts', []) if not p.get('thought'))
                            u = resp.get('usageMetadata', {})
                            tin = u.get('promptTokenCount', 0)
                            tout = u.get('candidatesTokenCount', 0) + u.get('thoughtsTokenCount', 0)
                            cost = tin * PRICE_IN / 1e6 + tout * PRICE_OUT / 1e6
                            usd += cost
                            fin = cand.get('finishReason', '')
                            if text.strip() and fin in ('STOP', '') and leaky(text):
                                last = 'answer began with planning notes, not the transcript'
                                continue
                            if text.strip() and fin in ('STOP', ''):
                                rec.update(status='ok', text=clean(text), served_model=served, tokens_in=tin, tokens_out=tout, usd=round(cost, 6),
                                           utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
                                break
                            last = f'finishReason={fin!r} empty={not text.strip()}'
                        except urllib.error.HTTPError as e:
                            last = f'HTTP {e.code} {e.read()[:300]!r}'
                            if e.code not in (429, 500, 502, 503, 504):
                                break
                            time.sleep(min(60, 5 * 2 ** attempt))
                        except (urllib.error.URLError, TimeoutError, OSError, RuntimeError) as e:
                            last = f'{type(e).__name__} {e}'
                            time.sleep(min(60, 5 * 2 ** attempt))
                    if rec.get('status') is None:
                        rec.update(status='failed', error=last)
                with open(dst + '.tmp', 'w', encoding='utf-8') as f:
                    json.dump(rec, f, ensure_ascii=False)
                os.replace(dst + '.tmp', dst)
            ok += rec['status'] == 'ok'
            fail += rec['status'] != 'ok'
            head = f'[video segment {i + 1} of {len(segs)}: {hms(i * SEG)} to {hms((i + 1) * SEG)}; machine transcript]'
            pages.append(head + '\n' + (clean(rec.get('text') or '') or '[segment not transcribed]'))
        out = f'{P}/data/text/batch1/{name}.txt'
        with open(out + '.tmp', 'w', encoding='utf-8') as f:
            f.write('\f'.join(pages))
        os.replace(out + '.tmp', out)
    line = f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} videos {len(ver)} segments ok {ok} failed {fail} est-usd {usd:.4f}"
    with open(P + '/logs/transcribe_gemini.log', 'a', encoding='utf-8') as f:
        f.write(line + '\n')
    os.makedirs(P + '/data/transcripts', exist_ok=True)
    with open(P + '/data/transcripts/TRANSCRIPTS.done', 'a', encoding='utf-8') as f:
        f.write(line + '\n')
    print(line)


if __name__ == '__main__':
    main()
