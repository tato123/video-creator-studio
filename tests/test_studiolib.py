"""Projects, script parsing, delivery marks and syllables. Standard library only: python3 -m unittest discover -s tests"""
import json, os, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studiolib import project, script, syllables


def put(path, text):
    with open(path, 'w') as fh: fh.write(text)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='studio-test-'); os.environ['STUDIO_REGISTRY'] = os.path.join(self.tmp, 'reg', 'projects.json')
        for k in ('STUDIO_PROJECT', 'STUDIO_TAKES', 'STUDIO_OUT', 'STUDIO_WORK'): os.environ.pop(k, None)
        self.cwd = os.getcwd(); os.chdir(self.tmp)

    def tearDown(self):
        os.chdir(self.cwd)

    def studio(self, *args):
        return subprocess.run([sys.executable, os.path.join(ROOT, 'studio')] + list(args), capture_output=True, text=True, env=dict(os.environ))


class PlanThatDoesNotFit(Base):
    def test_a_plan_for_another_script_is_reported_not_a_crash(self):
        p = project.create(os.path.join(self.tmp, 'v')); put(p.path('script'), '## One\nOnly paragraph.\n')
        put(p.path('lines'), json.dumps({'beats': {'1': {'lines': [{'kind': 'vo', 'src': [0]}, {'kind': 'vo', 'src': [1]}]}, '2': {'lines': [{'kind': 'camera', 'src': [0]}]}}}))
        data, problems, _ = script.build(project.load(p.root))
        self.assertEqual(len(data['beats'][0]['pieces']), 1); self.assertTrue(any('paragraph 2' in x and 'has 1 paragraph' in x for x in problems), problems); self.assertTrue(any('beat 2' in x and 'has 1 beat' in x for x in problems), problems)


class Projects(Base):
    def test_new_project_is_any_folder(self):
        folder = os.path.join(self.tmp, 'somewhere', 'My Next Video')
        p = project.create(folder, title='My next video'); name = project.register(p)
        self.assertEqual(name, 'my-next-video'); self.assertTrue(project.is_project(folder))
        for f in ('script.md', '.gitignore', 'README.md', 'takes', 'edit', 'out'): self.assertTrue(os.path.exists(os.path.join(folder, f)), f)
        self.assertEqual(project.find('my-next-video').root, folder)              # by name
        self.assertEqual(project.find(folder).root, folder)                       # by folder
        self.assertEqual(project.find().root, folder)                             # as the current project

    def test_add_keeps_existing_files(self):
        folder = os.path.join(self.tmp, 'existing'); os.makedirs(folder)
        put(os.path.join(folder, 'script.md'), '## B1\nMine. Do not touch.\n')
        p = project.add(folder); project.register(p)
        self.assertIn('Mine. Do not touch.', project.read(os.path.join(folder, 'script.md')))
        self.assertEqual(project.add(folder).root, folder)                        # adding twice is fine

    def test_takes_can_live_elsewhere(self):
        media = os.path.join(self.tmp, 'media'); p = project.create(os.path.join(self.tmp, 'p'), takes=media)
        self.assertEqual(p.takes, media)
        os.environ['STUDIO_TAKES'] = '/somewhere/else'; self.assertEqual(p.takes, '/somewhere/else')

    def test_found_from_inside_the_folder_and_two_with_one_name(self):
        a = project.create(os.path.join(self.tmp, 'a', 'video')); b = project.create(os.path.join(self.tmp, 'b', 'video'))
        self.assertEqual(project.register(a), 'video'); self.assertEqual(project.register(b), 'video-2')
        os.chdir(os.path.join(a.root, 'edit')); self.assertEqual(os.path.realpath(project.find().root), os.path.realpath(a.root))
        project.forget('video-2'); self.assertNotIn('video-2', project.registry()['projects']); self.assertTrue(os.path.isdir(b.root))

    def test_command_line(self):
        r = self.studio('new', os.path.join(self.tmp, 'cli'), '--title', 'From the command line'); self.assertEqual(r.returncode, 0, r.stderr)
        r = self.studio('list'); self.assertIn('* cli', r.stdout)
        r = self.studio('marks'); self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn('no delivery marks yet', r.stdout)
        r = self.studio('marks', '--draft'); self.assertTrue(os.path.exists(os.path.join(self.tmp, 'cli', 'delivery.md')))
        r = self.studio('recorder'); self.assertEqual(r.returncode, 0, r.stderr); self.assertTrue(os.path.exists(os.path.join(self.tmp, 'cli', 'recorder.html')))
        r = self.studio('info'); self.assertIn('3 lines', r.stdout)


class Script(Base):
    def make(self, text, delivery=None, lines=None, **cfg):
        p = project.create(os.path.join(self.tmp, 'p' + str(len(os.listdir(self.tmp)))))
        put(p.path('script'), text)
        if delivery is not None: put(p.path('delivery'), delivery)
        if lines is not None: put(p.path('lines'), json.dumps(lines))
        if cfg: p.cfg.update(cfg); p.save()
        return project.load(p.root)

    def test_paragraphs_become_lines(self):
        data, problems, drafted = script.build(self.make('## B1 Opening\nOne. Two.\n\nThree.\n\n## Close\nFour, five.\n'))
        self.assertEqual(problems, []); self.assertEqual([b['title'] for b in data['beats']], ['Opening', 'Close'])
        self.assertEqual([p['id'] for b in data['beats'] for p in b['pieces']], ['b01-p1', 'b01-p2', 'b02-p1']); self.assertEqual(len(drafted), 3)

    def test_marks_are_read_and_checked(self):
        d = '## b01-p1\nIt runs a **command**, /\nthen **stops** to read. //\nIt opens a file.\n'
        data, problems, drafted = script.build(self.make('## B1\nIt runs a command, then stops to read. It opens a file.\n', d))
        self.assertEqual((problems, drafted), ([], []))
        phr = data['beats'][0]['pieces'][0]['phr']
        self.assertEqual([ph['p'] for ph in phr], [1, 2, 0])
        self.assertEqual([w[0] for w in phr[0]['w'] if w[2]], ['command,'])
        data, problems, _ = script.build(self.make('## B1\nIt runs a command, then stops to read. It opens a file.\n', d.replace('stops', 'pauses')))
        self.assertTrue(problems and 'word 6' in problems[0], problems)                      # the marks may not change the words

    def test_bold_can_span_words_and_the_last_phrase_holds_no_pause(self):
        data, problems, _ = script.build(self.make('## B1\nWatch Claude Code work.\n', '## b01-p1\nWatch **Claude Code** /\nwork. //\n'))
        phr = data['beats'][0]['pieces'][0]['phr']
        self.assertEqual([w[2] for w in phr[0]['w']], [0, 1, 1]); self.assertEqual(phr[-1]['p'], 0)

    def test_the_editor_saves_one_lines_marks_and_picks_a_take(self):
        from studiolib import server
        p = self.make('## B1\nOne two three.\n\nFour five.\n', '## b01-p1\nOne two three.\n\n## b01-p2\nFour five.\n')
        server.set_marks(p, 'b01-p1', 'One **two** /\nthree. //')
        text = open(p.path('delivery')).read(); self.assertIn('## b01-p1\nOne **two** /\nthree. //\n\n## b01-p2\nFour five.', text)
        data, problems, _ = script.build(project.load(p.root)); self.assertEqual(problems, []); self.assertEqual(data['beats'][0]['pieces'][0]['phr'][0]['p'], 1)
        server.set_marks(p, 'b01-p2', 'Four **five.**'); self.assertTrue(open(p.path('delivery')).read().endswith('## b01-p2\nFour **five.**\n'))
        self.assertRaises(server.Fail, server.set_marks, p, 'b09-p1', 'x')
        os.makedirs(p.takes, exist_ok=True); seg = lambda i: dict(piece='b01-p1', start=0.2, end=1.0 + i)
        put(os.path.join(p.takes, 'takes.json'), json.dumps(dict(picks={'b01-p1': 'b01-p1-t2'}, takes=[dict(id='b01-p1-t%d' % i, file='b01-p1-t%d.webm' % i, created=i, segments=[seg(i)]) for i in (1, 2)])))
        server.pick_take(p, 'b01-p1', 'b01-p1-t1'); tk = server.takes_summary(p, ['b01-p1'])['lines']['b01-p1']
        self.assertEqual((tk['use'], tk['start'], tk['length']), ('b01-p1-t1', 0.2, 1.8))
        self.assertRaises(server.Fail, server.pick_take, p, 'b01-p2', 'b01-p1-t1')                      # a take of another line

    def test_lines_file_splits_by_sentence(self):
        lines = {'beats': {'1': {'title': 'T', 'lines': [{'kind': 'vo', 'graphic': 'Graphic 1', 'src': [0, 0, 2]}, {'kind': 'camera', 'src': [0, 2, 3]}]}}}
        data, problems, _ = script.build(self.make('## B1\nA b. C d. E f.\n', lines=lines))
        self.assertEqual(problems, []); self.assertEqual([(p['kind'], p['text']) for p in data['beats'][0]['pieces']], [('vo', 'A b. C d.'), ('camera', 'E f.')])
        lines['beats']['1']['lines'].pop()
        self.assertTrue(script.build(self.make('## B1\nA b. C d. E f.\n', lines=lines))[1])       # a sentence left out is reported

    def test_pace_arithmetic(self):
        data, _, _ = script.build(self.make('## B1\nOne two three, four five six. Seven eight nine ten.\n'))
        t = script.totals(data); self.assertEqual((t['words'], t['short'], t['long']), (10, 1, 1))
        d = script.syllable_seconds(data, 150)
        self.assertAlmostEqual(d * t['syl'] + 0.25 + 0.6, 10 / 150 * 60, places=6)             # syllables plus marked pauses add up to the target pace


class Syllables(unittest.TestCase):
    def test_counts(self):
        for word, n in dict(code=1, makes=1, changes=2, stopped=1, edited=3, table=2, console=2, examples=3, variable=4, experimental=5, session=2, video=3,
                            JavaScript=3, retryPolicy=5, SDK=3).items():
            self.assertEqual(syllables.count(word), n, word)
        self.assertEqual(syllables.count('2.1.323'), 7); self.assertEqual(syllables.count('"this",'), 1); self.assertEqual(syllables.count('odd', {'odd': 9}), 9)


if __name__ == '__main__':
    unittest.main()
