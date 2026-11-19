"""Guide audio: hear how a line should sound, in a voice from ElevenLabs (for example your own professional voice clone).

A line is sent to ElevenLabs once, as plain text, and the answer (audio plus when each character is spoken) is kept. Everything
the delivery marks ask for is then done here, on this machine, so changing a pause or the pace never costs another request:

  1. words to lean on are sent in capitals (optional; the only mark that has to be part of the request)
  2. the speech is brought to the pacer's pace without changing its pitch (optional)
  3. every marked pause is set to its exact length: silence is added or taken out at the quietest point between the two words

Kept in the project:  work/voice/raw/<hash>.mp3 + .json   what ElevenLabs returned, keyed by the text, voice and model
                      work/voice/<line>.wav + .json       the guide for a line, with when each word starts and ends
The API key lives in .studio/settings.json (never committed, readable only by you) or in ELEVENLABS_API_KEY; it is never
sent to the browser. Standard library only; ffmpeg does the decoding and the pace change.
"""
import array, base64, hashlib, json, os, re, subprocess, time, urllib.error, urllib.parse, urllib.request, wave
from . import project, script, syllables

RATE = 44100
DEFAULT = dict(voice_id='', voice_name='', model_id='eleven_multilingual_v2', caps=True, match_pace=True)
JOIN = 0.45                                  # seconds between lines in the whole-script talk track, as in the cut


class VoiceError(Exception):
    def __init__(self, msg, code=0): super().__init__(msg); self.code = code


def base(): return os.environ.get('ELEVENLABS_BASE_URL', 'https://api.elevenlabs.io').rstrip('/')
def settings_file(): return os.path.join(os.path.dirname(project.registry_file()), 'settings.json')


def settings():
    try: saved = project.read_json(settings_file()).get('voice', {})
    except (OSError, ValueError): saved = {}
    return dict(DEFAULT, **saved)


def api_key(): return os.environ.get('ELEVENLABS_API_KEY') or settings().get('api_key', '')


def public():
    """Settings as the browser may see them: everything but the key itself."""
    s = settings(); s.pop('api_key', None); s.update(has_key=bool(api_key()), key_from_env=bool(os.environ.get('ELEVENLABS_API_KEY')), file=settings_file()); return s


def save(patch):
    f = settings_file(); os.makedirs(os.path.dirname(f), exist_ok=True)
    try: allset = project.read_json(f)
    except (OSError, ValueError): allset = {}
    v = dict(allset.get('voice', {}))
    for k in ('voice_id', 'voice_name', 'model_id'):
        if k in patch: v[k] = str(patch[k])
    for k in ('caps', 'match_pace'):
        if k in patch: v[k] = bool(patch[k])
    if patch.get('api_key'): v['api_key'] = str(patch['api_key']).strip()
    if patch.get('forget_key'): v.pop('api_key', None)
    allset['voice'] = v
    fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as fh: json.dump(allset, fh, indent=2); fh.write('\n')
    os.chmod(f, 0o600); return public()


def call(path, body=None, raw=None, ctype='application/json', timeout=120):
    """One request to ElevenLabs. body is sent as JSON; raw (bytes, with its ctype) is sent as it is: words.py uploads audio that way."""
    key = api_key()
    if not key: raise VoiceError('No ElevenLabs API key yet. Add one under Voice settings.')
    data = raw if raw is not None else json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base() + path, method='POST' if data is not None else 'GET', data=data, headers={'xi-api-key': key, 'Content-Type': ctype, 'Accept': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: return json.loads(r.read())
    except urllib.error.HTTPError as e:
        try: d = json.loads(e.read()).get('detail'); msg = d.get('message') if isinstance(d, dict) else str(d)
        except Exception: msg = ''
        hint = {401: 'The API key was not accepted.', 402: 'The account has no credits left for this.', 404: 'ElevenLabs does not know that voice or model.', 429: 'Too many requests at once; try again in a moment.'}.get(e.code, '')
        raise VoiceError(('ElevenLabs answered %d. %s %s' % (e.code, hint, msg or '')).strip(), e.code)
    except (urllib.error.URLError, OSError) as e: raise VoiceError('Could not reach ElevenLabs: %s' % getattr(e, 'reason', e))


def voices():
    order = {'professional': 0, 'cloned': 1, 'generated': 2}
    found, token = [], ''
    for _ in range(10):                           # the list comes in pages; your own voices are not always on the first
        r = call('/v2/voices?page_size=100' + ('&next_page_token=' + urllib.parse.quote(token) if token else '')); found += r.get('voices') or []; token = r.get('next_page_token') or ''
        if not r.get('has_more') or not token: break
    rows = [dict(voice_id=v['voice_id'], name=v.get('name') or v['voice_id'], category=v.get('category') or '',
                 tuned=sorted(m for m, st in ((v.get('fine_tuning') or {}).get('state') or {}).items() if st == 'fine_tuned'))
            for v in found]
    return sorted(rows, key=lambda r: (order.get(r['category'], 3), r['name'].lower()))


def models():
    return [dict(model_id=m['model_id'], name=m.get('name') or m['model_id'], cost=(m.get('model_rates') or {}).get('character_cost_multiplier', 1))
            for m in call('/v1/models') if m.get('can_do_text_to_speech')]


def usage():
    u = call('/v1/user/subscription'); return dict(used=u.get('character_count'), limit=u.get('character_limit'), tier=u.get('tier'))


# ------------------------------------------------------------------ what is sent
def sent_tokens(piece, cfg, caps):
    """One piece of text per script word: as it should be read out, in capitals when it is to be leaned on."""
    said = dict(cfg.get('spoken') or {}, **(cfg.get('guide_spoken') or {})); out = []      # guide_spoken: spellings for the voice only, when it misreads what the aligner needs
    for ph in piece['phr']:
        for w, _, stressed in ph['w']:
            bare = syllables.bare(w); t = w.replace(bare, said[bare], 1) if bare in said else w
            t = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', t.replace('_', ' ')).replace('**', '')
            out.append(t.upper() if stressed and caps else t)
    return out


def text_and_spans(tokens):
    spans, pos = [], 0
    for t in tokens: spans.append((pos, pos + len(t))); pos += len(t) + 1
    return ' '.join(tokens), spans


def chars_for(piece, cfg, s): return len(text_and_spans(sent_tokens(piece, cfg, s['caps']))[0])


def raw_key(text, s): return hashlib.sha1(json.dumps([text, s['voice_id'], s['model_id']]).encode()).hexdigest()[:20]


DIALOGUE_FIRST = re.compile(r'^eleven_v([4-9]|\d\d)')          # Eleven v4 and later are documented as "available via the Text to Dialogue API"


def ask(text, s, before='', after=''):
    """The one request that costs credits. ElevenLabs has two ways in: Text to Speech (models up to v3) and Text to Dialogue
    (v3, v4 and later), with the same answer shape. The likelier one for the model is tried first, with the neighbouring
    lines as context; a refusal (400, 404, 422: nothing is charged) moves on to the same request without context, then to
    the other way in. Anything else (a bad key, no credits, the network) stops at once."""
    q = '?output_format=mp3_44100_128'; m = s['model_id']
    def speech(ctx):
        b = dict(text=text, model_id=m)
        if ctx and before: b['previous_text'] = before[-600:]
        if ctx and after: b['next_text'] = after[:600]
        return '/v1/text-to-speech/%s/with-timestamps%s' % (urllib.parse.quote(s['voice_id']), q), b
    def dialogue(ctx):
        b = dict(inputs=[dict(text=text, voice_id=s['voice_id'])], model_id=m)
        if ctx and before: b['previous_text'] = before[-100:]                  # this way in allows 100 characters each side
        if ctx and after: b['future_text'] = after[:100]
        return '/v1/text-to-dialogue/with-timestamps' + q, b
    ways = [dialogue, speech] if DIALOGUE_FIRST.match(m) else [speech, dialogue]; tried, last = [], None
    for way in ways:
        for ctx in (True, False):
            req = way(ctx)
            if req in tried: continue
            tried.append(req)
            try: return call(*req)
            except VoiceError as e:
                if e.code not in (400, 404, 422): raise
                last = last or e                  # the first refusal is the one worth showing
    raise last


def fetch_raw(p, text, s, before='', after=''):
    """What ElevenLabs says for this exact text, voice and model. Asked once, then read from the project."""
    d = p.workdir('voice', 'raw'); k = raw_key(text, s); audio, meta = os.path.join(d, k + '.mp3'), os.path.join(d, k + '.json')
    if os.path.exists(audio) and os.path.exists(meta): return audio, project.read_json(meta), False
    if not s['voice_id']: raise VoiceError('No voice chosen yet. Pick one under Voice settings.')
    lock = os.path.join(d, k + '.asking'); mine = False
    for _ in range(600):                          # the same text is already being asked for (a second click, a "make all" run): wait for that answer, never pay twice
        try: os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)); mine = True; break
        except FileExistsError:
            try:
                if time.time() - os.path.getmtime(lock) > 180: os.remove(lock); continue           # left behind by a run that died
            except OSError: continue
            time.sleep(0.3)
            if os.path.exists(audio) and os.path.exists(meta): return audio, project.read_json(meta), False
    if not mine: raise VoiceError('Another request for this line is still running.')
    try:
        if os.path.exists(audio) and os.path.exists(meta): return audio, project.read_json(meta), False
        r = ask(text, s, before, after)
        if not r.get('audio_base64'): raise VoiceError('ElevenLabs answered without audio.')
        al = r.get('alignment') or {}
        if len(al.get('character_start_times_seconds') or []) < 2: al = r.get('normalized_alignment') or {}
        al = dict(start=al.get('character_start_times_seconds') or [], end=al.get('character_end_times_seconds') or [], text=text, voice_id=s['voice_id'], model_id=s['model_id'], asked=time.time())
        with open(audio + '.part', 'wb') as fh: fh.write(base64.b64decode(r['audio_base64']))        # paid for: keep it whatever else is missing
        with open(meta + '.part', 'w') as fh: json.dump(al, fh)
        os.replace(audio + '.part', audio); os.replace(meta + '.part', meta)
        return audio, al, True
    finally:
        try: os.remove(lock)
        except OSError: pass


# ------------------------------------------------------------------ shaping the audio
def word_times(al, text, spans):
    """Start and end of each word, from the per-character times. Punctuation at a word's edge is left out of it."""
    n, m = len(text), len(al['start']); idx = (lambda i: i) if m == n else (lambda i: min(m - 1, int(i * m / max(1, n))))
    out = []
    for a, b in spans:
        letters = [i for i in range(a, b) if text[i].isalnum()] or list(range(a, b))
        out.append([al['start'][idx(letters[0])], al['end'][idx(letters[-1])]])
    for i in range(1, len(out)):                      # keep them in order even if the timing data is ragged
        out[i][0] = max(out[i][0], out[i - 1][1]); out[i][1] = max(out[i][1], out[i][0] + 0.01)
    return out


def decode(path, tempo=1.0):
    af = [] if abs(tempo - 1) < 0.005 else ['-af', 'atempo=%.4f' % tempo]
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', path] + af + ['-ac', '1', '-ar', str(RATE), '-f', 's16le', '-'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode: raise VoiceError('ffmpeg could not read the audio: %s' % r.stderr.decode()[-200:])
    pcm = array.array('h'); pcm.frombytes(r.stdout[:len(r.stdout) // 2 * 2]); return pcm


def quietest(pcm, a, b):
    """Sample index of the quietest 20 ms between two times: the place to cut."""
    i0, i1, win = int(a * RATE), int(b * RATE), int(0.02 * RATE)
    if i1 - i0 <= win: return (i0 + i1) // 2
    best, at = None, (i0 + i1) // 2
    for i in range(i0, i1 - win, int(0.005 * RATE)):
        e = sum(abs(v) for v in pcm[i:i + win:8])
        if best is None or e < best: best, at = e, i + win // 2
    return at


def fade(seg, at_start):
    n = min(len(seg), int(0.006 * RATE))
    for i in range(n):
        j = i if at_start else len(seg) - 1 - i; seg[j] = int(seg[j] * i / n)
    return seg


def shape(pcm, times, marks, pauses):
    """Sets every marked pause to its length. marks: [(index of the word before the pause, kind)]. Returns new audio, word
    times, and where the pauses now are."""
    lead = max(0.0, times[0][0] - 0.08); end = min(len(pcm) / RATE, times[-1][1] + 0.3)
    out = array.array('h'); pos = int(lead * RATE); shift = -lead; shifts = [0.0] * len(times); done = 0; where = []
    for k, kind in marks:
        a, b = times[k][1], times[k + 1][0]; want = pauses[kind]; gap = max(0.0, b - a); c = quietest(pcm, a, b) if gap > 0.03 else int((a + b) / 2 * RATE)
        for i in range(done, k + 1): shifts[i] = shift
        done = k + 1
        if want >= gap:
            out.extend(fade(pcm[pos:c], False)); out.extend(array.array('h', bytes(2 * int((want - gap) * RATE)))); pos = c; shift += want - gap
        else:
            cut = min(gap - want, max(0.0, gap - 0.04)); c0 = max(int((a + 0.02) * RATE), c - int(cut * RATE / 2)); c1 = min(int((b - 0.02) * RATE), c0 + int(cut * RATE)); c1 = max(c1, c0)
            out.extend(fade(pcm[pos:c0], False)); pos = c1; shift -= (c1 - c0) / RATE
        tail = len(out)
        out.extend(fade(pcm[pos:pos + int(0.006 * RATE)], True)); pos += len(out) - tail
    for i in range(done, len(times)): shifts[i] = shift
    out.extend(pcm[pos:int(end * RATE)])
    new = [[round(t0 + shifts[i], 3), round(t1 + shifts[i], 3)] for i, (t0, t1) in enumerate(times)]
    for k, kind in marks: where.append([new[k][1], new[k + 1][0], kind])
    return out, new, where


def write_wav(path, pcm):
    with wave.open(path, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(pcm.tobytes())


# ------------------------------------------------------------------ a line's guide
def plan(p, data, piece, s):
    """Everything that decides what a line's guide sounds like, and the key that changes when any of it does."""
    tokens = sent_tokens(piece, p.cfg, s['caps']); text, spans = text_and_spans(tokens); pc = data['pace']
    marks, k = [], -1
    for i, ph in enumerate(piece['phr']):
        k += len(ph['w'])
        if ph['p'] and i < len(piece['phr']) - 1: marks.append((k, ph['p']))
    d = script.syllable_seconds(data); syl = sum(max(1, w[1]) for ph in piece['phr'] for w in ph['w'])
    key = hashlib.sha1(json.dumps([raw_key(text, s), marks, pc['short'], pc['long'], round(d, 4) if s['match_pace'] else 0]).encode()).hexdigest()[:16]
    return dict(text=text, spans=spans, marks=marks, pauses={1: pc['short'], 2: pc['long']}, target=syl * d, key=key)


def status(p, data=None):
    """For every line: how many characters it would cost, and whether its guide is already there and up to date."""
    data = data or script.build(p)[0]; s = settings(); d = p.path('work', 'voice'); lines, missing = {}, 0
    for b in data['beats']:
        for piece in b['pieces']:
            if piece.get('free'): continue
            pl = plan(p, data, piece, s); info = None
            try: info = project.read_json(os.path.join(d, piece['id'] + '.json'))
            except (OSError, ValueError): pass
            fresh = bool(info and info.get('key') == pl['key'] and os.path.exists(os.path.join(d, piece['id'] + '.wav')))
            paid = os.path.exists(os.path.join(d, 'raw', raw_key(pl['text'], s) + '.mp3'))
            lines[piece['id']] = dict(chars=len(pl['text']), ready=fresh, paid=paid, duration=info.get('duration') if fresh else None)
            if not paid: missing += len(pl['text'])
    track = os.path.join(p.out, 'talk-track.wav')
    return dict(settings=public(), lines=lines, missing_chars=missing, total_chars=sum(v['chars'] for v in lines.values()), track=os.path.exists(track))


def guide(p, line_id, data=None):
    """Makes (or finds) the guide for one line. Returns its facts; the audio is work/voice/<line>.wav."""
    data = data or script.build(p)[0]; s = settings(); pieces = [x for b in data['beats'] for x in b['pieces']]
    i = next((n for n, x in enumerate(pieces) if x['id'] == line_id), None)
    if i is None: raise VoiceError('No line called %s.' % line_id)
    piece = pieces[i]; pl = plan(p, data, piece, s); d = p.workdir('voice'); wav, meta = os.path.join(d, line_id + '.wav'), os.path.join(d, line_id + '.json')
    try:
        info = project.read_json(meta)
        if info.get('key') == pl['key'] and os.path.exists(wav): return dict(info, cached=True, spent=0)
    except (OSError, ValueError): pass
    audio, al, fresh = fetch_raw(p, pl['text'], s, pieces[i - 1]['text'] if i else '', pieces[i + 1]['text'] if i + 1 < len(pieces) else '')
    if len(al['start']) < 2 or len(al['start']) != len(al['end']):       # no timing came back: play it as it is, words spread evenly by length
        pcm = decode(audio); dur = len(pcm) / RATE; n = max(1, len(pl['text'])); write_wav(wav, pcm)
        info = dict(key=pl['key'], line=line_id, chars=len(pl['text']), duration=round(dur, 3), words=[[round(a / n * dur, 3), round(b / n * dur, 3)] for a, b in pl['spans']], pauses=[], tempo=1.0,
                    natural_wpm=round(len(pl['spans']) / max(0.2, dur) * 60), shaped=False, voice_id=s['voice_id'], voice_name=s['voice_name'], model_id=s['model_id'], made=time.time())
        with open(meta, 'w') as fh: json.dump(info, fh)
        return dict(info, cached=False, spent=len(pl['text']) if fresh else 0)
    times = word_times(al, pl['text'], pl['spans'])
    gaps = sum(max(0.0, times[k + 1][0] - times[k][1]) for k, _ in pl['marks']); speaking = max(0.2, times[-1][1] - times[0][0] - gaps)
    tempo = max(0.8, min(1.3, speaking / pl['target'])) if s['match_pace'] else 1.0
    pcm = decode(audio, tempo); times = [[a / tempo, b / tempo] for a, b in times]
    out, words, pauses = shape(pcm, times, pl['marks'], pl['pauses']); write_wav(wav, out)
    info = dict(key=pl['key'], line=line_id, chars=len(pl['text']), duration=round(len(out) / RATE, 3), words=words, pauses=pauses, tempo=round(tempo, 3),
                natural_wpm=round(len(times) / max(0.2, speaking + gaps) * 60), shaped=True, voice_id=s['voice_id'], voice_name=s['voice_name'], model_id=s['model_id'], made=time.time())
    with open(meta, 'w') as fh: json.dump(info, fh)
    return dict(info, cached=False, spent=len(pl['text']) if fresh else 0)


def talk_track(p, data=None):
    """Every line's guide in order, with the gap the cut leaves between lines. Lines without a guide are skipped."""
    data = data or script.build(p)[0]; d = p.path('work', 'voice'); out = array.array('h'); n = 0
    for b in data['beats']:
        for piece in b['pieces']:
            f = os.path.join(d, piece['id'] + '.wav')
            if not os.path.exists(f): continue
            with wave.open(f) as w: seg = array.array('h'); seg.frombytes(w.readframes(w.getnframes()))
            if n: out.extend(array.array('h', bytes(2 * int(JOIN * RATE))))
            out.extend(seg); n += 1
    if not n: raise VoiceError('No line has a guide yet.')
    os.makedirs(p.out, exist_ok=True); f = os.path.join(p.out, 'talk-track.wav'); write_wav(f, out)
    return f, n, len(out) / RATE
