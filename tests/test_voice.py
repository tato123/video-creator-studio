"""Guide audio against a stand-in for ElevenLabs (tests/fake_elevenlabs.py). Needs ffmpeg."""
import array, http.client, json, os, shutil, subprocess, sys, tempfile, threading, unittest, wave
from http.server import ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'tests'))
from studiolib import project, script, server, voice
import fake_elevenlabs as fake


def rms(pcm, rate, a, b):
    seg = pcm[int(a * rate):int(b * rate)]; return (sum(v * v for v in seg) / max(1, len(seg))) ** 0.5


@unittest.skipUnless(shutil.which('ffmpeg'), 'ffmpeg is not installed')
class Voice(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.srv = fake.start()

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='studio-voice-'); os.environ['STUDIO_REGISTRY'] = os.path.join(self.tmp, 'reg', 'projects.json')
        os.environ['ELEVENLABS_BASE_URL'] = 'http://127.0.0.1:%d' % self.srv.server_address[1]; os.environ.pop('ELEVENLABS_API_KEY', None)
        self.p = project.create(os.path.join(self.tmp, 'p')); fake.STATE.update(tts=0, texts=[], refuse_context=False, no_timing=False, calls=0, delay=0.0, ways=[])
        with open(self.p.path('script'), 'w') as fh: fh.write('## B1\nIt runs a command, then stops to read the output. It opens a file.\n\nSet retryPolicy to 2.1.\n')
        with open(self.p.path('delivery'), 'w') as fh: fh.write('## b01-p1\nIt runs a **command**, /\nthen **stops** to read the output. //\nIt opens a file.\n\n## b01-p2\nSet **retryPolicy** to 2.1.\n')
        self.p.cfg['spoken'] = {'2.1': 'two point one'}; self.p.save(); self.p = project.load(self.p.root)

    def audio(self, line):
        with wave.open(self.p.path('work', 'voice', line + '.wav')) as w: a = array.array('h'); a.frombytes(w.readframes(w.getnframes())); return a, w.getframerate()

    def test_key_is_kept_out_of_what_the_browser_sees(self):
        with self.assertRaises(voice.VoiceError): voice.voices()
        pub = voice.save(dict(api_key='test-key', voice_id='pvc123', voice_name='My Own Voice'))
        self.assertTrue(pub['has_key']); self.assertNotIn('api_key', pub); self.assertNotIn('test-key', json.dumps(voice.public()))
        self.assertEqual(oct(os.stat(voice.settings_file()).st_mode & 0o777), '0o600')
        vs = voice.voices(); self.assertEqual(len(vs), 2); self.assertEqual(vs[0]['voice_id'], 'pvc123'); self.assertEqual(vs[0]['tuned'], ['eleven_multilingual_v2'])       # your own voices first
        self.assertEqual([m['model_id'] for m in voice.models()], ['eleven_multilingual_v2', 'eleven_flash_v2_5', 'eleven_v4']); self.assertEqual(voice.usage()['limit'], 100000)
        voice.save(dict(forget_key=True)); self.assertFalse(voice.public()['has_key'])

    def test_a_wrong_key_is_reported_plainly(self):
        voice.save(dict(api_key='nope', voice_id='pvc123'))
        with self.assertRaises(voice.VoiceError) as e: voice.guide(self.p, 'b01-p1')
        self.assertIn('API key was not accepted', str(e.exception))

    def test_guide_has_exact_pauses_and_costs_one_request(self):
        voice.save(dict(api_key='test-key', voice_id='pvc123', match_pace=False))
        st = voice.status(self.p); self.assertEqual(st['missing_chars'], st['total_chars']); self.assertFalse(st['lines']['b01-p1']['ready'])
        g = voice.guide(self.p, 'b01-p1')
        self.assertEqual(fake.STATE['texts'][0], 'It runs a COMMAND, then STOPS to read the output. It opens a file.')        # stressed words in capitals
        self.assertEqual(g['spent'], len(fake.STATE['texts'][0])); self.assertEqual(len(g['words']), 14)
        self.assertEqual([round(b - a, 2) for a, b, _ in g['pauses']], [0.25, 0.6]); self.assertEqual([k for _, _, k in g['pauses']], [1, 2])
        pcm, rate = self.audio('b01-p1')
        for a, b, _ in g['pauses']: self.assertLess(rms(pcm, rate, a + 0.02, b - 0.02), 40)             # really silent there
        for a, b in g['words']: self.assertGreater(rms(pcm, rate, a + 0.01, b - 0.01), 2000)            # and the words are where it says
        self.assertAlmostEqual(g['duration'], len(pcm) / rate, places=2)
        again = voice.guide(self.p, 'b01-p1'); self.assertTrue(again['cached']); self.assertEqual(fake.STATE['tts'], 1)
        # changing a pause length or the pace is free: the answer already paid for is reshaped
        self.p.cfg['pace']['long_pause'] = 0.9; self.p.save(); self.p = project.load(self.p.root)
        g2 = voice.guide(self.p, 'b01-p1'); self.assertEqual(round(g2['pauses'][1][1] - g2['pauses'][1][0], 2), 0.9); self.assertEqual((g2['spent'], fake.STATE['tts']), (0, 1))
        self.assertTrue(voice.status(self.p)['lines']['b01-p1']['ready'])

    def test_pace_is_matched_without_a_new_request(self):
        voice.save(dict(api_key='test-key', voice_id='pvc123', match_pace=True))
        data = script.build(self.p)[0]; g = voice.guide(self.p, 'b01-p1', data); piece = data['beats'][0]['pieces'][0]
        target = sum(w[1] for ph in piece['phr'] for w in ph['w']) * script.syllable_seconds(data)
        speaking = g['words'][-1][1] - g['words'][0][0] - sum(b - a for a, b, _ in g['pauses'])
        self.assertNotEqual(g['tempo'], 1.0)
        if 0.8 < g['tempo'] < 1.3: self.assertAlmostEqual(speaking, target, delta=0.05 * target)
        self.assertEqual([round(b - a, 2) for a, b, _ in g['pauses']], [0.25, 0.6])                    # pauses stay exact whatever the pace

    def test_unusual_tokens_are_sent_as_they_are_said(self):
        voice.save(dict(api_key='test-key', voice_id='pvc123', caps=False))
        g = voice.guide(self.p, 'b01-p2'); self.assertEqual(fake.STATE['texts'][-1], 'Set retry Policy to two point one.'); self.assertEqual(len(g['words']), 4)

    def test_a_model_that_takes_no_neighbouring_text_is_asked_again_without_it(self):
        voice.save(dict(api_key='test-key', voice_id='pvc123')); fake.STATE['refuse_context'] = True
        g = voice.guide(self.p, 'b01-p1'); self.assertEqual((fake.STATE['calls'], fake.STATE['tts']), (2, 1)); self.assertEqual(len(g['words']), 14)

    def test_audio_without_timing_is_kept_and_played_as_it_is(self):
        voice.save(dict(api_key='test-key', voice_id='pvc123')); fake.STATE['no_timing'] = True
        g = voice.guide(self.p, 'b01-p1'); self.assertFalse(g['shaped']); self.assertEqual(g['pauses'], []); self.assertEqual(len(g['words']), 14)
        self.assertTrue(voice.guide(self.p, 'b01-p1')['cached']); self.assertEqual(fake.STATE['tts'], 1)        # paid once, not again

    def test_command_line_makes_what_is_missing_then_the_talk_track(self):
        voice.save(dict(api_key='test-key', voice_id='pvc123', voice_name='My Own Voice')); voice.guide(self.p, 'b01-p1')
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'studio'), '-p', self.p.root, 'voice', '--all'], capture_output=True, text=True, env=dict(os.environ))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn('My Own Voice', r.stdout); self.assertIn('1 lines to make', r.stdout); self.assertIn('talk track:', r.stdout)
        self.assertNotIn('test-key', r.stdout + r.stderr); self.assertEqual(fake.STATE['tts'], 2)                 # the line that had a guide was not sent again
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'studio'), '-p', self.p.root, 'voice'], capture_output=True, text=True, env=dict(os.environ))
        self.assertIn('2 of 2 lines have a guide', r.stdout)

    def test_through_the_server_on_one_connection(self):
        voice.save(dict(api_key='test-key', voice_id='pvc123')); name = project.register(self.p)
        srv = ThreadingHTTPServer(('127.0.0.1', 0), server.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
        c = http.client.HTTPConnection('127.0.0.1', srv.server_address[1])
        def ask(method, path, body=None):
            c.request(method, path, body=json.dumps(body) if body is not None else None, headers={'Content-Type': 'application/json'} if body is not None else {}); r = c.getresponse(); raw = r.read(); return r.status, raw
        code, raw = ask('POST', '/api/p/%s/voice/b01-p1' % name, {}); self.assertEqual(code, 200); g = json.loads(raw); self.assertEqual(g['spent'], g['chars'])
        code, raw = ask('GET', '/api/p/%s/voice' % name); self.assertEqual(code, 200, raw[:200])        # a body the server did not need must not break the next request
        st = json.loads(raw); self.assertTrue(st['lines']['b01-p1']['ready']); self.assertNotIn('test-key', raw.decode())
        code, raw = ask('GET', '/api/p/%s/voice/b01-p1.wav' % name); self.assertEqual(code, 200); self.assertEqual(raw[:4], b'RIFF')
        code, raw = ask('GET', '/api/voice'); self.assertNotIn(b'test-key', raw); self.assertTrue(json.loads(raw)['has_key'])
        code, raw = ask('POST', '/api/p/%s/voice/nope' % name, {}); self.assertEqual(code, 400); self.assertIn('No line called', json.loads(raw)['error'])
        c.close(); srv.shutdown(); srv.server_close()

    def test_two_requests_for_one_line_pay_once(self):
        voice.save(dict(api_key='test-key', voice_id='pvc123')); fake.STATE['delay'] = 0.6; got = []
        ts = [threading.Thread(target=lambda: got.append(voice.guide(self.p, 'b01-p1'))) for _ in range(2)]
        for t in ts: t.start()
        for t in ts: t.join()
        self.assertEqual(fake.STATE['tts'], 1); self.assertEqual(len(got), 2); self.assertEqual(sorted(g['spent'] for g in got)[0], 0)
        self.assertEqual([f for f in os.listdir(self.p.path('work', 'voice', 'raw')) if f.endswith(('.asking', '.part'))], [])

    def test_eleven_v4_goes_through_text_to_dialogue(self):
        voice.save(dict(api_key='test-key', voice_id='pvc123', model_id='eleven_v4'))
        g = voice.guide(self.p, 'b01-p1'); self.assertEqual(fake.STATE['ways'], ['dialogue']); self.assertEqual(fake.STATE['tts'], 1)
        self.assertEqual(len(g['words']), 14); self.assertEqual([round(b - a, 2) for a, b, _ in g['pauses']], [0.25, 0.6])

    def test_a_refused_way_in_falls_back_to_the_other_and_pays_once(self):
        voice.save(dict(api_key='test-key', voice_id='pvc123', model_id='only_dialogue'))               # an id this code has never heard of
        g = voice.guide(self.p, 'b01-p1'); self.assertEqual(fake.STATE['ways'], ['speech', 'speech', 'dialogue']); self.assertEqual(fake.STATE['tts'], 1); self.assertEqual(g['spent'], g['chars'])
        voice.save(dict(model_id='eleven_multilingual_v2')); fake.STATE['ways'] = []
        voice.guide(self.p, 'b01-p2'); self.assertEqual(fake.STATE['ways'], ['speech'])                  # the older models stay on Text to Speech
        voice.save(dict(voice_id='nobody')); fake.STATE['ways'] = []
        with self.assertRaises(voice.VoiceError) as e: voice.guide(self.p, 'b01-p1')
        self.assertIn('does not know that voice or model', str(e.exception)); self.assertEqual(fake.STATE['tts'], 2)

    def test_talk_track(self):
        voice.save(dict(api_key='test-key', voice_id='pvc123'))
        for i in ('b01-p1', 'b01-p2'): voice.guide(self.p, i)
        f, n, dur = voice.talk_track(self.p); self.assertEqual(n, 2); self.assertTrue(os.path.exists(f))
        a, ra = self.audio('b01-p1'); b, rb = self.audio('b01-p2')
        self.assertAlmostEqual(dur, len(a) / ra + len(b) / rb + voice.JOIN, delta=0.01)


if __name__ == '__main__':
    unittest.main()
