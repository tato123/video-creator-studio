"""The words actually said (studiolib/words.py), against a stand-in for ElevenLabs speech-to-text. Needs ffmpeg."""
import contextlib, io, json, os, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'tests'))
from studiolib import cli, project, voice, words
import fake_elevenlabs as fake


def tone(path, seconds, hz=220):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'sine=f=%d:d=%s' % (hz, seconds)] + (['-c:a', 'aac'] if path.endswith('.m4a') else []) + [path], check=True)


@unittest.skipUnless(shutil.which('ffmpeg'), 'ffmpeg is not installed')
class Words(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.srv = fake.start()

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='studio-words-'); os.environ['STUDIO_REGISTRY'] = os.path.join(self.tmp, 'reg', 'projects.json')
        os.environ['ELEVENLABS_BASE_URL'] = 'http://127.0.0.1:%d' % self.srv.server_address[1]; os.environ.pop('ELEVENLABS_API_KEY', None)
        self.p = project.create(os.path.join(self.tmp, 'p')); fake.STATE.update(stt=[], heard='So TypeScript 7.1 is here. It is fast!', old_scribe_only=False)
        self.voice = os.path.join(self.p.out, 'demo-voice.m4a'); tone(self.voice, 3)

    def run_cli(self, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf): cli.main(['-p', self.p.root, 'words'] + list(args))
        return buf.getvalue()

    def test_nothing_is_sent_until_asked_and_the_length_is_shown_first(self):
        voice.save(dict(api_key='test-key'))
        st = words.status(self.p); self.assertEqual(st['source'], os.path.join('out', 'demo-voice.m4a')); self.assertAlmostEqual(st['seconds'], 3, delta=0.1); self.assertFalse(st['ready']); self.assertFalse(st['paid'])
        out = self.run_cli(); self.assertIn('0:03.0 of audio', out); self.assertIn('Nothing was sent', out); self.assertEqual(fake.STATE['stt'], [])
        self.assertFalse(os.path.exists(os.path.join(self.p.edit, 'words.json')))

    def test_words_come_back_timed_and_are_paid_for_once(self):
        voice.save(dict(api_key='test-key')); w = words.transcribe(self.p)
        sent = fake.STATE['stt']; self.assertEqual(len(sent), 1); self.assertEqual(sent[0]['magic'], 'fLaC')                    # lossless, so times are times in the file
        self.assertEqual(sent[0]['fields'], dict(model_id='scribe_v3', timestamps_granularity='word', tag_audio_events='false', diarize='false'))
        self.assertEqual([x[0] for x in w['words']], 'So TypeScript 7.1 is here. It is fast!'.split())                            # spacing and sounds that are not speech are left out
        self.assertEqual(w['words'][1], ['TypeScript', 0.75, 1.15]); self.assertAlmostEqual(w['spent'], 3, delta=0.1); self.assertEqual(w['model'], 'scribe_v3')
        saved = project.read_json(os.path.join(self.p.edit, 'words.json')); self.assertEqual(saved['source'], os.path.join('out', 'demo-voice.m4a')); self.assertEqual(saved['words'], w['words'])
        st = words.status(self.p); self.assertTrue(st['ready']); self.assertEqual(st['words'], 8); self.assertNotIn('test-key', json.dumps(st) + json.dumps(saved))
        again = words.transcribe(self.p); self.assertEqual(again['spent'], 0); self.assertEqual(len(fake.STATE['stt']), 1)        # the answer is kept: asking again costs nothing
        os.remove(os.path.join(self.p.edit, 'words.json')); words.transcribe(self.p); self.assertEqual(len(fake.STATE['stt']), 1)   # even when words.json is gone
        out = self.run_cli(); self.assertIn('already paid for', out); self.assertIn(' 0:00.2  So TypeScript 7.1 is here.', out)
        self.assertIn('So TypeScript 7.1 is here.', out); self.assertIn('8 words (scribe_v3)', out); self.assertIn('none (already paid for)', out)

    def test_a_different_recording_is_a_new_request(self):
        voice.save(dict(api_key='test-key')); words.transcribe(self.p); tone(self.voice, 2, 330)
        self.assertFalse(words.status(self.p)['ready']); self.assertFalse(words.status(self.p)['paid']); words.transcribe(self.p); self.assertEqual(len(fake.STATE['stt']), 2)

    def test_the_cut_is_preferred_and_the_guide_track_is_never_the_source(self):
        tone(os.path.join(self.p.out, 'talk-track.wav'), 1); os.remove(self.voice)
        with self.assertRaises(voice.VoiceError): words.source(self.p)
        tone(self.voice, 3); self.assertEqual(words.source(self.p), self.voice)
        cut = os.path.join(self.p.edit, 'joined.mov'); os.makedirs(self.p.edit, exist_ok=True)
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=d=1:s=64x64:r=30', '-f', 'lavfi', '-i', 'sine=d=1', '-shortest', cut], check=True)
        self.assertEqual(words.source(self.p), cut); self.assertEqual(words.source(self.p, 'demo-voice.m4a'), self.voice)
        self.assertEqual(words.status(self.p, 'nope.wav')['source'], None)

    def test_an_older_model_is_tried_when_the_newest_is_refused(self):
        voice.save(dict(api_key='test-key')); fake.STATE['old_scribe_only'] = True
        w = words.transcribe(self.p); self.assertEqual(w['model'], 'scribe_v2'); self.assertEqual(len(fake.STATE['stt']), 1)
        self.assertTrue(words.status(self.p)['ready']); self.assertEqual(words.transcribe(self.p)['spent'], 0)

    def test_no_key_and_a_wrong_key_are_reported_plainly(self):
        with self.assertRaises(voice.VoiceError) as e: words.transcribe(self.p)
        self.assertIn('No ElevenLabs API key yet', str(e.exception)); self.assertFalse(words.status(self.p)['has_key'])
        voice.save(dict(api_key='nope'))
        with self.assertRaises(SystemExit) as e: self.run_cli('--send')
        self.assertIn('API key was not accepted', str(e.exception)); self.assertEqual(fake.STATE['stt'], [])

    def test_rows_break_at_pauses_and_sentence_ends(self):
        said = [['One', 0, 0.3], ['two.', 0.35, 0.6], ['Three', 0.65, 0.9], ['four', 1.5, 1.8]]
        self.assertEqual(words.rows(said), [(0, 'One two.'), (0.65, 'Three'), (1.5, 'four')])


if __name__ == '__main__': unittest.main()
