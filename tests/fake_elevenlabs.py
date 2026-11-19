"""A stand-in for the ElevenLabs API, for tests: the same paths and answer shapes, no network, no credits.

Speech is a tone for every letter (70 ms each) and silence for spaces and punctuation, so tests can measure exactly where the
words and pauses are. Counts the text-to-speech requests it gets: GET /_count.
Speech-to-text (POST /v1/speech-to-text, a multipart upload) answers with STATE['heard'], one word every half second, in the
real answer's shape: words, the spacing between them and a sound that is not speech.

    python3 tests/fake_elevenlabs.py [port]          then point the studio at it with ELEVENLABS_BASE_URL=http://127.0.0.1:<port>
"""
import array, base64, io, json, math, sys, threading, time, wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

RATE, PER = 22050, 0.07
STATE = dict(tts=0, texts=[], keys=set(), refuse_context=False, no_timing=False, calls=0, delay=0.0, ways=[], stt=[], heard='So TypeScript 7.1 is here. It is fast!', old_scribe_only=False)


def speak(text):
    pcm = array.array('h'); start, end = [], []
    for i, ch in enumerate(text):
        start.append(round(i * PER, 4)); end.append(round((i + 1) * PER, 4)); n = int(PER * RATE)
        pcm.extend(int(9000 * math.sin(2 * math.pi * 220 * k / RATE)) if ch.isalnum() else 0 for k in range(n))
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(pcm.tobytes())
    return buf.getvalue(), dict(characters=list(text), character_start_times_seconds=start, character_end_times_seconds=end)


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def out(self, code, body):
        raw = json.dumps(body).encode(); self.send_response(code); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(raw))); self.end_headers(); self.wfile.write(raw)

    def do_GET(self):
        path = self.path.split('?')[0]
        if path == '/_count': return self.out(200, dict(tts=STATE['tts'], texts=STATE['texts'], keys=sorted(STATE['keys']), stt=STATE['stt']))
        if self.headers.get('xi-api-key') != 'test-key': return self.out(401, dict(detail=dict(status='invalid_api_key', message='Invalid API key')))
        if path == '/v2/voices':                  # two pages, the account's own voice on the second
            if 'next_page_token=page2' not in self.path: return self.out(200, dict(voices=[dict(voice_id='premade1', name='Stock Voice', category='premade', fine_tuning=dict(state={}))], has_more=True, next_page_token='page2'))
            return self.out(200, dict(voices=[dict(voice_id='pvc123', name='My Own Voice', category='professional', fine_tuning=dict(state={'eleven_multilingual_v2': 'fine_tuned', 'eleven_turbo_v2_5': 'not_started'}))], has_more=False, next_page_token=None))
        if path == '/v1/models': return self.out(200, [dict(model_id='eleven_multilingual_v2', name='Eleven Multilingual v2', can_do_text_to_speech=True, model_rates=dict(character_cost_multiplier=1)),
                                                       dict(model_id='eleven_flash_v2_5', name='Eleven Flash v2.5', can_do_text_to_speech=True, model_rates=dict(character_cost_multiplier=0.5)),
                                                       dict(model_id='eleven_v4', name='Eleven v4', can_do_text_to_speech=True, model_rates=dict(character_cost_multiplier=1)),
                                                       dict(model_id='scribe_v1', name='Scribe', can_do_text_to_speech=False)])
        if path == '/v1/user/subscription': return self.out(200, dict(tier='creator', character_count=1200 + sum(len(t) for t in STATE['texts']), character_limit=100000))
        self.out(404, dict(detail='not found'))

    def hear(self, raw):
        """Speech-to-text: the form's fields and the size and first bytes of the file are noted, the words come from STATE['heard']."""
        mark = ('--' + self.headers.get('Content-Type', '').split('boundary=')[-1]).encode(); fields, blob = {}, b''
        for part in raw.split(mark)[1:-1]:
            head, _, data = part.partition(b'\r\n\r\n'); data = data[:-2]; name = head.split(b'name="')[1].split(b'"')[0].decode()
            if b'filename="' in head: blob = data
            else: fields[name] = data.decode()
        if fields.get('model_id') not in ('scribe_v3', 'scribe_v2') or (STATE['old_scribe_only'] and fields['model_id'] != 'scribe_v2'): return self.out(400, dict(detail=dict(status='invalid_model_id', message='Unknown speech-to-text model.')))
        if len(blob) < 100: return self.out(422, dict(detail=dict(message='The file is shorter than 100 ms.')))
        STATE['stt'].append(dict(fields=fields, bytes=len(blob), magic=blob[:4].decode('latin1'))); words, t = [], 0.25
        for i, w in enumerate(STATE['heard'].split()):
            if i: words.append(dict(text=' ', start=t - 0.1, end=t, type='spacing', logprob=0.0))
            words.append(dict(text=w, start=round(t, 3), end=round(t + 0.4, 3), type='word', speaker_id='speaker_0', logprob=-0.01)); t += 0.5
        words.append(dict(text='(click)', start=t, end=t + 0.2, type='audio_event', logprob=-1.0))
        self.out(200, dict(language_code=fields.get('language_code', 'en'), language_probability=0.99, text=STATE['heard'], words=words))

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get('Content-Length') or 0)); STATE['keys'].add(self.headers.get('xi-api-key') or '')
        if self.headers.get('xi-api-key') != 'test-key': return self.out(401, dict(detail=dict(status='invalid_api_key', message='Invalid API key')))
        if self.path.split('?')[0] == '/v1/speech-to-text': return self.hear(raw)
        body = json.loads(raw or b'{}')
        speech = '/v1/text-to-speech/' in self.path and '/with-timestamps' in self.path; dialogue = self.path.startswith('/v1/text-to-dialogue/with-timestamps')
        if speech or dialogue:
            voice = body['inputs'][0]['voice_id'] if dialogue else self.path.split('/')[3]
            if dialogue: body['text'] = body['inputs'][0]['text']
            STATE['ways'].append('dialogue' if dialogue else 'speech')
            if voice not in ('pvc123', 'premade1'): return self.out(404, dict(detail=dict(message='voice not found')))
            # as documented: v4 only through Text to Dialogue; the older models only through Text to Speech here
            if speech and body.get('model_id', '').startswith('eleven_v4'): return self.out(400, dict(detail=dict(status='unsupported_model', message='This model is available through the Text to Dialogue API.')))
            if dialogue and not body.get('model_id', '').startswith(('eleven_v3', 'eleven_v4', 'only_dialogue')): return self.out(400, dict(detail=dict(status='unsupported_model', message='This model cannot be used for dialogue.')))
            if speech and body.get('model_id') == 'only_dialogue': return self.out(422, dict(detail=dict(message='unsupported model')))
            if dialogue and (len(body.get('previous_text') or '') > 100 or len(body.get('future_text') or '') > 100 or 'next_text' in body): return self.out(422, dict(detail=dict(message='previous_text and future_text take at most 100 characters')))
            STATE['calls'] += 1; time.sleep(STATE['delay'])
            if STATE['refuse_context'] and ('previous_text' in body or 'next_text' in body or 'future_text' in body): return self.out(422, dict(detail=dict(message='previous_text is not supported by this model')))
            STATE['tts'] += 1; STATE['texts'].append(body['text']); audio, al = speak(body['text'])
            if STATE['no_timing']: al = None
            return self.out(200, dict(audio_base64=base64.b64encode(audio).decode(), alignment=al, normalized_alignment=al))
        self.out(404, dict(detail='not found'))


def start(port=0):
    srv = ThreadingHTTPServer(('127.0.0.1', port), H); srv.daemon_threads = True; threading.Thread(target=srv.serve_forever, daemon=True).start(); return srv


if __name__ == '__main__':
    srv = start(int(sys.argv[1]) if len(sys.argv) > 1 else 4799); print('fake ElevenLabs at http://127.0.0.1:%d' % srv.server_address[1], flush=True); threading.Event().wait()
