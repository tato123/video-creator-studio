"""The words actually said: a recorded voice track is sent to ElevenLabs speech-to-text once, and every word comes back
with when it starts and ends. That is what captions, and graphics that land on a word, are timed from, and it is the only
record of what was said when a line was ad-libbed instead of read.

    studio words                 says which file would be sent and how long it is; sends nothing
    studio words --send          sends it (billed by ElevenLabs by length of audio), or reuses the answer already paid for
    studio words --from FILE     a file in the project's out folder, or any path; default: the cut (edit/joined.mov),
                                 else the newest voice track in out/, else the newest video there

Kept in the project:  work/words/raw/<hash>.json   what ElevenLabs returned, keyed by the file's contents and the model
                      edit/words.json              source, text, and words as [text, start, end] in seconds of that file
The audio is sent as mono 16 kHz FLAC (lossless, so word times are times in the file you gave). The key is the one the
guide voice uses (studiolib/voice.py); it is never printed or stored here. Standard library only; ffmpeg does the audio.
"""
import hashlib, json, os, subprocess, time, uuid
from . import project
from .voice import VoiceError, call

MODELS = ('scribe_v3', 'scribe_v2')            # newest first; a refusal of the first (400, 404, 422: nothing is charged) moves on to the next
AUDIO, VIDEO = ('.m4a', '.wav', '.mp3', '.flac', '.aac'), ('.mp4', '.mov', '.webm')
NOT_SPEECH = ('talk-track.wav',)               # the guide voice's track is a synthetic reading of the script, not what was said


def source(p, src=''):
    """The file to listen to: the one named, else the cut, else the newest voice track in out/, else the newest video there."""
    if src:
        for f in (src if os.path.isabs(src) else os.path.join(p.out, src), os.path.abspath(src)):
            if os.path.isfile(f): return f
        raise VoiceError('No such file: %s' % src)
    cut = os.path.join(p.edit, 'joined.mov')
    if os.path.isfile(cut): return cut
    found = sorted((os.path.join(p.out, f) for f in os.listdir(p.out) if f not in NOT_SPEECH and f.lower().endswith(AUDIO + VIDEO)), key=os.path.getmtime, reverse=True) if os.path.isdir(p.out) else []
    for kinds in (AUDIO, VIDEO):
        for f in found:
            if f.lower().endswith(kinds): return f
    raise VoiceError('Nothing to listen to yet: cut the video first, or put a voice track in %s.' % p.out)


def seconds(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=duration:format=duration', '-of', 'json', path], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try: d = json.loads(r.stdout or b'{}'); return float((d.get('streams') or [{}])[0].get('duration') or d['format']['duration'])
    except (ValueError, KeyError, IndexError, TypeError): raise VoiceError('%s has no sound that ffprobe can read.' % os.path.basename(path))


def content_key(path, model):
    h = hashlib.sha1(model.encode())
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''): h.update(chunk)
    return h.hexdigest()[:20]


def paid(p, path):
    """The answer already bought for this exact file, from whichever model gave it: (model, file) or (None, None)."""
    for m in MODELS:
        f = p.path('work', 'words', 'raw', content_key(path, m) + '.json')
        if os.path.exists(f): return m, f
    return None, None


def status(p, src=''):
    """What would be sent and whether it has been already. Asks ElevenLabs nothing."""
    from . import voice
    try: f = source(p, src)
    except VoiceError as e: return dict(source=None, why=str(e), has_key=bool(voice.api_key()), ready=False, paid=False)
    out = dict(source=os.path.relpath(f, p.root), seconds=round(seconds(f), 2), has_key=bool(voice.api_key()), model=MODELS[0], ready=False, paid=bool(paid(p, f)[0]), file=os.path.join(p.edit, 'words.json'))
    try:
        w = project.read_json(out['file'])
        if w.get('source') == out['source'] and w.get('source_bytes') == os.path.getsize(f) and out['paid']:
            out.update(ready=True, model=w.get('model'), words=len(w['words']), text=w.get('text', ''), made=w.get('made'))
    except (OSError, ValueError, KeyError): pass
    return out


def form(fields, name, filename, blob, ctype):
    """multipart/form-data by hand: the standard library has no writer for it."""
    b = uuid.uuid4().hex; out = []
    for k, v in fields.items(): out.append(('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n' % (b, k, v)).encode())
    out.append(('--%s\r\nContent-Disposition: form-data; name="%s"; filename="%s"\r\nContent-Type: %s\r\n\r\n' % (b, name, filename, ctype)).encode() + blob + b'\r\n')
    out.append(('--%s--\r\n' % b).encode()); return b''.join(out), 'multipart/form-data; boundary=' + b


def ask(blob, language=''):
    """The one request that costs credits."""
    last = None
    for m in MODELS:
        fields = dict(model_id=m, timestamps_granularity='word', tag_audio_events='false', diarize='false')
        if language: fields['language_code'] = language
        body, ctype = form(fields, 'file', 'voice.flac', blob, 'audio/flac')
        try: return m, call('/v1/speech-to-text', raw=body, ctype=ctype, timeout=600)
        except VoiceError as e:
            if e.code not in (400, 404, 422): raise
            last = last or e
    raise last


def transcribe(p, src=''):
    """Makes (or finds) edit/words.json for a file. Returns its facts plus spent: the seconds of audio sent this time."""
    f = source(p, src); dur = seconds(f); model, rawf = paid(p, f); spent = 0.0
    if not rawf:
        r = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-vn', '-ac', '1', '-ar', '16000', '-c:a', 'flac', '-f', 'flac', '-'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if r.returncode or len(r.stdout) < 100: raise VoiceError('ffmpeg could not read the audio: %s' % r.stderr.decode()[-200:])
        model, answer = ask(r.stdout, str(p.cfg.get('language') or '')); spent = dur
        rawf = os.path.join(p.workdir('words', 'raw'), content_key(f, model) + '.json')
        with open(rawf + '.part', 'w') as fh: json.dump(answer, fh)                  # paid for: keep it whatever else goes wrong
        os.replace(rawf + '.part', rawf)
    answer = project.read_json(rawf)
    said = [[w['text'], round(float(w['start']), 3), round(float(w['end']), 3)] for w in answer.get('words') or [] if w.get('type', 'word') == 'word' and w.get('start') is not None and w.get('end') is not None]
    if not said: raise VoiceError('ElevenLabs answered without any words. Its answer is kept in %s.' % rawf)
    info = dict(source=os.path.relpath(f, p.root), source_bytes=os.path.getsize(f), seconds=round(dur, 3), model=model, language=answer.get('language_code'), text=answer.get('text') or ' '.join(w[0] for w in said), words=said, made=time.time())
    os.makedirs(p.edit, exist_ok=True)
    with open(os.path.join(p.edit, 'words.json'), 'w') as fh: json.dump(info, fh, indent=1); fh.write('\n')
    return dict(info, spent=spent, file=os.path.join(p.edit, 'words.json'))


def rows(said, gap=0.45):
    """The transcript a row at a time, for reading: a new row after a pause or the end of a sentence."""
    out, row = [], []
    for i, w in enumerate(said):
        row.append(w); nxt = said[i + 1] if i + 1 < len(said) else None
        if not nxt or nxt[1] - w[2] >= gap or w[0][-1:] in '.?!': out.append((row[0][1], ' '.join(x[0] for x in row))); row = []
    return out


def clock(s): return '%d:%04.1f' % (s // 60, s % 60)
