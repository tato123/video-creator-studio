"""The studio app's local server: `studio app`.

It serves the web interface (apps/classic/dist) and gives it what a page cannot do on its own: read and write project folders
anywhere on this machine, save takes from the recorder, run the edit and finishing tools, play results, open Finder.
It listens on 127.0.0.1 only and refuses requests that do not come from its own pages.

    GET    /api/state                          the projects this machine knows, with how far along each is
    POST   /api/projects                       {mode: new|add, folder, title}
    DELETE /api/projects/<name>                take a project off the list (files untouched)
    GET    /api/fs?path=                       folders under a path, for choosing a project folder
    GET    /api/p/<name>                       everything about one project
    GET|PUT /api/p/<name>/text/<script|delivery|lines>
    POST   /api/p/<name>/draft                 draft delivery marks for lines that have none
    PUT    /api/p/<name>/settings              title, pace, sound, look
    GET|PUT /api/p/<name>/takes/<file>         take files and the takes log (the recorder saves through this)
    POST   /api/p/<name>/pick                  {line, take}: which take of a line goes in the cut
    PUT    /api/p/<name>/marks/<line>          {text}: one line's block of delivery.md
    GET    /api/p/<name>/out/<file>            a finished video
    GET|PUT /api/voice                         guide-voice settings (the API key goes in, never comes out); /voices /models /usage ask ElevenLabs
    GET    /api/p/<name>/voice                 which lines have guide audio, and what the rest would cost in characters
    POST   /api/p/<name>/voice/<line>          make (or find) a line's guide; GET .../<line>.wav plays it
    GET    /api/p/<name>/words?from=           the file speech-to-text would hear, its length, and the transcript if there is one (sends nothing; the "words" step sends)
    POST   /api/p/<name>/jobs                  {step, args}: run a tool; GET /api/jobs/<id>?from=n follows it; DELETE stops it
    POST   /api/reveal                         {path}: show a project folder in Finder
    GET    /recorder/<name>                    the project's recorder, saving straight into the project
"""
import json, mimetypes, os, re, shutil, subprocess, sys, threading, time, urllib.parse, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from . import project, script, voice, words

STUDIO = project.STUDIO
DIST = os.path.join(STUDIO, 'apps', 'classic', 'dist')
SAFE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._ -]{0,120}$')
MEDIA = ('.mp4', '.mov', '.webm', '.jpg', '.png', '.wav', '.m4a', '.mp3')
JOBS, LOCK = {}, threading.Lock()


def recorder_page(p, api):
    """The project's recorder, built fresh on every visit so it always has the current script, marks and pace."""
    import importlib.util
    spec = importlib.util.spec_from_file_location('studio_recorder_build', os.path.join(STUDIO, 'recorder', 'build.py')); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod.page(p, api=api)


class Fail(Exception):
    def __init__(self, msg, code=400): super().__init__(msg); self.code = code


def mtime(*parts):
    f = os.path.join(*parts); return os.path.getmtime(f) if os.path.exists(f) else None


def takes_summary(p, ids):
    try: log = project.read_json(os.path.join(p.takes, 'takes.json'))
    except (OSError, ValueError): return dict(count=0, lines={}, saved=None)
    live = [t for t in log.get('takes') or [] if t.get('status') != 'reject']; lines = {}
    for lid in ids:
        mine = sorted((t for t in live if any(s.get('piece') == lid for s in t.get('segments', []))), key=lambda t: t.get('created', 0))
        if not mine: continue
        pick = next((t for t in mine if t['id'] == (log.get('picks') or {}).get(lid)), None)
        if not pick: kept = [t for t in mine if t.get('status') == 'keep']; pick = (kept or mine)[-1]
        seg = next(s for s in pick['segments'] if s.get('piece') == lid); st = pick.get('stats')
        lines[lid] = dict(takes=len(mine), use=pick['id'], file=pick.get('file'), start=seg['start'], length=round(seg['end'] - seg['start'], 2),
                          stats=st and dict(wpm=st['wpm'], target=st['target'], held=st['held'], n=st['n'], short=st['short'], skipped=st['skipped'], run=st['run']['words']))
    return dict(count=len(live), lines=lines, saved=log.get('saved'))


def pick_take(p, lid, tid):
    """Choose which take of a line the cut uses. The recorder keeps the same "picks" in takes.json."""
    f = os.path.join(p.takes, 'takes.json')
    try: log = project.read_json(f)
    except (OSError, ValueError): raise Fail('This project has no takes yet.', 404)
    if not any(t.get('id') == tid and t.get('status') != 'reject' and any(s.get('piece') == lid for s in t.get('segments', [])) for t in log.get('takes') or []):
        raise Fail('%s is not a take of %s.' % (tid, lid), 404)
    log.setdefault('picks', {})[lid] = tid; tmp = f + '.part'
    with open(tmp, 'w') as fh: json.dump(log, fh, indent=1)
    os.replace(tmp, f)


def set_marks(p, lid, text):
    """Replace one line's block in delivery.md (adding the file or the block if needed). Words are checked by script.build, as for the whole file."""
    data, _, _ = script.build(p)
    if lid not in {x['id'] for b in data['beats'] for x in b['pieces']}: raise Fail('No line %s in this script.' % lid, 404)
    rows = [r.rstrip() for r in text.strip().split('\n') if r.strip() and not r.lstrip().startswith('#')]
    if not rows: raise Fail('Write at least one phrase.')
    f = p.path('delivery'); old = project.read(f) if os.path.exists(f) else script.format_delivery([])
    block = '## %s\n%s\n' % (lid, '\n'.join(rows)); pat = re.compile(r'^##[ \t]+%s[ \t]*\n(?:(?!##[ \t]).*\n?)*' % re.escape(lid), re.M)
    new = pat.sub(lambda m: block + ('\n' if m.group(0).endswith('\n\n') else ''), old, count=1) if pat.search(old) else old.rstrip('\n') + '\n\n' + block
    with open(f, 'w') as fh: fh.write(new)


def browser_lines(p):
    """Ids of the lines whose picture is a filmed web page (frame "browser:<cue>" in lines.json)."""
    try: beats = project.read_json(p.path('lines')).get('beats') or {}
    except (OSError, ValueError, AttributeError): return []
    return ['b%02d-p%d' % (int(b), i + 1) for b in sorted(beats, key=lambda k: int(k) if str(k).isdigit() else 0) if str(b).isdigit() for i, l in enumerate((beats[b] or {}).get('lines') or []) if str((l or {}).get('frame') or '').startswith('browser:')]


def steps(p):
    e = p.edit; clips = os.path.join(e, 'clips'); frames = os.path.join(p.graphics, 'out'); web = browser_lines(p)
    try: rep = project.read_json(os.path.join(e, 'browser.json')).get('lines') or {}
    except (OSError, ValueError, AttributeError): rep = {}
    filmed = [i for i in web if (rep.get(i) or {}).get('found') and os.path.exists(os.path.join(clips, i + '.mp4'))]
    n = lambda d, ext: len([x for x in os.listdir(d) if x.endswith(ext)]) if os.path.isdir(d) else 0
    return dict(analyze=mtime(e, 'analysis.json'), align=mtime(e, 'align.json'), plan=mtime(e, 'plan.json'),
                frames=mtime(frames) if n(frames, '.png') else None, graphics=mtime(e, 'cues.json') if n(clips, '.mp4') else None, clips=n(clips, '.mp4'),
                cut=mtime(e, 'joined.mov'), looks=mtime(p.path('work', 'polish', 'look_%s.cube' % p.cfg.get('look', 'A2'))),
                sound=mtime(p.path('work', 'polish', 'voice_%s.wav' % p.cfg.get('sound', 'B'))),
                has_graphics=os.path.exists(os.path.join(p.graphics, 'anim_build.py')), has_frames=os.path.exists(os.path.join(p.graphics, 'frames_build.py')),
                takes_log=mtime(p.takes, 'takes.json'),
                browser=mtime(e, 'browser.json') if web and len(filmed) == len(web) else None, browser_lines=len(web), browser_filmed=len(filmed),
                browser_problems=[dict(id=i, problem=rep[i]['problem']) for i in web if (rep.get(i) or {}).get('problem')])


def outputs(p):
    if not os.path.isdir(p.out): return []
    rows = [dict(name=f, size=os.path.getsize(os.path.join(p.out, f)), time=os.path.getmtime(os.path.join(p.out, f)), video=f.lower().endswith(('.mp4', '.mov', '.webm')), audio=f.lower().endswith(('.wav', '.m4a', '.mp3')))
            for f in os.listdir(p.out) if f.lower().endswith(MEDIA) and os.path.isfile(os.path.join(p.out, f))]
    return sorted(rows, key=lambda r: -r['time'])


def brief(name, root, current):
    """One card on the projects page. A project whose folder has gone missing still shows, so it can be removed."""
    row = dict(name=name, root=root, current=name == current, ok=project.is_project(root))
    if not row['ok']: return row
    try:
        p = project.load(root); data, problems, _ = script.build(p); t = script.totals(data)
        ids = [x['id'] for b in data['beats'] for x in b['pieces']]; tk = takes_summary(p, ids); st = steps(p)
        row.update(title=p.title, lines=t['lines'], words=t['words'], recorded=len(tk['lines']), takes=tk['count'], problems=len(problems),
                   planned=bool(st['plan']), cuts=len([o for o in outputs(p) if o['video']]), changed=max(filter(None, [mtime(root, project.PROJECT_FILE), mtime(p.path('script')), st['takes_log'], st['cut']]), default=None))
    except (SystemExit, OSError, ValueError, KeyError) as e: row.update(ok=False, error=str(e))
    return row


def detail(p):
    data, problems, drafted = script.build(p); t = script.totals(data); ids = [x['id'] for b in data['beats'] for x in b['pieces']]
    paths = {k: dict(path=p.path(k), exists=os.path.exists(p.path(k))) for k in ('script', 'lines', 'delivery', 'takes', 'edit', 'graphics', 'work', 'out')}
    return dict(name=p.name, title=p.title, root=p.root, cfg={k: p.cfg[k] for k in ('pace', 'sound', 'look', 'source', 'rev')}, paths=paths, data=data, problems=problems, drafted=drafted,
                totals=t, syllable=script.syllable_seconds(data), takes=takes_summary(p, ids), steps=steps(p), outputs=outputs(p), job=running(p.name))


# ------------------------------------------------------------------ running the tools
def commands(p, step, a):
    s = [sys.executable, os.path.join(STUDIO, 'studio'), '-p', p.root]; look = a.get('look') or p.cfg.get('look', 'A2'); snd = a.get('sound') or p.cfg.get('sound', 'B')
    name = lambda key, default: (a.get(key) or default) if SAFE.match(a.get(key) or default) else default
    cut = s + ['cut', '--out', name('out', 'cut-1.mp4')] + (['--no-punch'] if a.get('no_punch') else [])
    final = s + ['cut', '--out', name('out', 'cut-2.mp4'), '--look', look, '--parts', 'parts2', '--reuse-from', 'parts', '--joined', 'joined2.mov', '--sound', snd] + (['--no-punch'] if a.get('no_punch') else [])
    one = dict(analyze=[s + ['analyze']], align=[s + ['align']], plan=[s + ['plan']], frames=[s + ['frames']], graphics=[s + ['graphics']], cut=[cut],
               looks=[s + ['looks']], sound=[s + ['sound', '--strength', snd]], final=[final], marks=[s + ['marks']])
    graphics = [s + ['graphics']] if os.path.exists(os.path.join(p.graphics, 'anim_build.py')) else []
    web = [s + ['browser']] if browser_lines(p) else []
    one['edit_all'] = [s + ['analyze'], s + ['align'], s + ['plan']] + graphics + web + [cut]
    one['browser'] = [s + ['browser']]; one['browser_open'] = [s + ['browser', '--open']]
    one['finish_all'] = [s + ['looks'], s + ['sound', '--strength', snd], final]
    one['voice_all'] = [s + ['voice', '--all']]
    one['words'] = [s + ['words', '--send'] + (['--from', a['from']] if SAFE.match(a.get('from') or '') else [])]       # a file in the project's out folder, by name only
    if step not in one: raise Fail('Unknown step "%s".' % step)
    return one[step]


def running(name):
    with LOCK: return next((j['id'] for j in JOBS.values() if j['project'] == name and j['state'] == 'running'), None)


def start_job(p, step, args):
    if running(p.name): raise Fail('Something is already running for this project.', 409)
    cmds = commands(p, step, args or {})
    job = dict(id=uuid.uuid4().hex[:10], project=p.name, step=step, state='running', code=None, log=[], started=time.time(), ended=None, proc=None, stop=False)
    with LOCK: JOBS[job['id']] = job

    def work():
        env = dict(os.environ, PYTHONUNBUFFERED='1')
        for argv in cmds:
            job['log'].append('$ studio ' + ' '.join(argv[4:]))
            try: proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, env=env, cwd=p.root)
            except OSError as e: job['log'].append(str(e)); job['code'] = 1; break
            job['proc'] = proc
            for line in proc.stdout: job['log'].append(line.rstrip('\n'))
            job['code'] = proc.wait()
            if job['code'] or job['stop']: break
        job['state'] = 'stopped' if job['stop'] else 'failed' if job['code'] else 'done'; job['ended'] = time.time(); job['proc'] = None
    threading.Thread(target=work, daemon=True).start()
    return job


def job_view(job, start=0):
    return dict(id=job['id'], project=job['project'], step=job['step'], state=job['state'], code=job['code'], started=job['started'], ended=job['ended'], log=job['log'][start:], n=len(job['log']))


# ------------------------------------------------------------------ http
class Handler(BaseHTTPRequestHandler):
    server_version = 'video-creator-studio'
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a): pass

    def send(self, code, body, ctype='application/json', extra=None):
        if not isinstance(body, bytes): body = (json.dumps(body) if ctype == 'application/json' else body).encode()
        self.send_response(code); self.send_header('Content-Type', ctype + ('; charset=utf-8' if ctype.startswith('text/') or ctype == 'application/json' else ''))
        self.send_header('Content-Length', str(len(body))); self.send_header('Cache-Control', 'no-store')
        for k, v in (extra or {}).items(): self.send_header(k, v)
        self.end_headers()
        if self.command != 'HEAD': self.wfile.write(body)

    def body(self):
        n, self.unread = self.unread, 0; raw = self.rfile.read(n) if n else b''
        try: return json.loads(raw or b'{}')
        except ValueError: raise Fail('That request was not valid JSON.')

    def send_file(self, path):
        """A file from disk, with byte ranges so videos can be scrubbed."""
        if not os.path.isfile(path): raise Fail('No such file.', 404)
        size = os.path.getsize(path); a, b, code = 0, size - 1, 200
        m = re.match(r'bytes=(\d*)-(\d*)$', self.headers.get('Range') or '')
        if m and (m.group(1) or m.group(2)):
            if m.group(1): a = int(m.group(1)); b = min(int(m.group(2)), size - 1) if m.group(2) else size - 1
            else: a = max(0, size - int(m.group(2)))
            if a > b or a >= size: self.send_response(416); self.send_header('Content-Range', 'bytes */%d' % size); self.send_header('Content-Length', '0'); self.end_headers(); return
            code = 206
        self.send_response(code); self.send_header('Content-Type', mimetypes.guess_type(path)[0] or 'application/octet-stream'); self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Length', str(b - a + 1)); self.send_header('Cache-Control', 'no-store')
        if code == 206: self.send_header('Content-Range', 'bytes %d-%d/%d' % (a, b, size))
        self.end_headers()
        if self.command == 'HEAD': return
        with open(path, 'rb') as fh:
            fh.seek(a); left = b - a + 1
            while left > 0:
                chunk = fh.read(min(1 << 16, left))
                if not chunk: break
                try: self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError): return
                left -= len(chunk)

    def receive_file(self, path):
        n, self.unread = self.unread, 0; self.close_connection = True; os.makedirs(os.path.dirname(path), exist_ok=True); tmp = path + '.part'
        with open(tmp, 'wb') as fh:
            left = n
            while left > 0:
                chunk = self.rfile.read(min(1 << 16, left))
                if not chunk: raise Fail('The upload stopped early.')
                fh.write(chunk); left -= len(chunk)
        os.replace(tmp, path); self.close_connection = False

    def handle_one(self):
        url = urllib.parse.urlsplit(self.path); path = urllib.parse.unquote(url.path); q = dict(urllib.parse.parse_qsl(url.query)); meth = self.command
        host = (self.headers.get('Host') or '').split(':')[0]; origin = self.headers.get('Origin')
        if host not in ('127.0.0.1', 'localhost') or (origin and urllib.parse.urlsplit(origin).hostname not in ('127.0.0.1', 'localhost')): raise Fail('This server only answers its own pages.', 403)
        seg = [s for s in path.split('/') if s]

        if seg[:1] == ['recorder'] and len(seg) == 2 and meth == 'GET':
            p = project.find(seg[1]); return self.send(200, recorder_page(p, api='/api/p/' + urllib.parse.quote(seg[1])), 'text/html')
        if seg[:1] != ['api']: return self.static(path)
        seg = seg[1:]

        if seg == ['state'] and meth == 'GET':
            reg = project.registry()
            return self.send(200, dict(home=os.path.expanduser('~'), studio=STUDIO, projects=[brief(n, r, reg['current']) for n, r in reg['projects'].items()]))
        if seg == ['projects'] and meth == 'POST':
            b = self.body(); folder = os.path.abspath(os.path.expanduser((b.get('folder') or '').strip()))
            if not b.get('folder'): raise Fail('Choose a folder.')
            p = project.create(folder, b.get('title') or '') if b.get('mode') == 'new' else project.add(folder, b.get('title') or '')
            return self.send(200, dict(name=project.register(p)))
        if seg[:1] == ['projects'] and len(seg) == 2 and meth == 'DELETE': project.forget(seg[1]); return self.send(200, dict(ok=True))
        if seg == ['fs'] and meth == 'GET':
            d = os.path.abspath(os.path.expanduser(q.get('path') or '~'))
            if not os.path.isdir(d): raise Fail('No such folder: %s' % d, 404)
            try: dirs = sorted((x for x in os.listdir(d) if not x.startswith('.') and os.path.isdir(os.path.join(d, x))), key=str.lower)
            except OSError: raise Fail('That folder cannot be read.', 403)
            return self.send(200, dict(path=d, parent=os.path.dirname(d) if os.path.dirname(d) != d else None, dirs=dirs, is_project=project.is_project(d), home=os.path.expanduser('~')))
        if seg == ['reveal'] and meth == 'POST':
            target = os.path.abspath(self.body().get('path') or ''); roots = []
            for r in project.registry()['projects'].values():
                if project.is_project(r): pr = project.load(r); roots += [pr.root, pr.takes, pr.out]
            if not os.path.exists(target) or not any(target == r or target.startswith(r + os.sep) for r in roots): raise Fail('That path is not part of a project.', 403)
            opener = 'open' if sys.platform == 'darwin' else 'explorer' if sys.platform.startswith('win') else 'xdg-open'
            if shutil.which(opener): subprocess.Popen([opener, target if os.path.isdir(target) else os.path.dirname(target)])
            return self.send(200, dict(ok=bool(shutil.which(opener))))
        if seg[:1] == ['voice']:
            if len(seg) == 1 and meth == 'GET': return self.send(200, voice.public())
            if len(seg) == 1 and meth == 'PUT': return self.send(200, voice.save(self.body()))
            if seg[1:] == ['voices'] and meth == 'GET': return self.send(200, voice.voices())
            if seg[1:] == ['models'] and meth == 'GET': return self.send(200, voice.models())
            if seg[1:] == ['usage'] and meth == 'GET': return self.send(200, voice.usage())
        if seg[:1] == ['jobs']:
            if len(seg) == 1 and meth == 'GET':
                with LOCK: return self.send(200, [job_view(j, len(j['log'])) for j in JOBS.values()])
            job = JOBS.get(seg[1]) if len(seg) == 2 else None
            if not job: raise Fail('No such job.', 404)
            if meth == 'DELETE':
                job['stop'] = True
                if job['proc']: job['proc'].terminate()
                return self.send(200, dict(ok=True))
            return self.send(200, job_view(job, int(q.get('from') or 0)))

        if seg[:1] == ['p'] and len(seg) >= 2:
            p = project.find(seg[1]); rest = seg[2:]
            if not rest and meth == 'GET': return self.send(200, detail(p))
            if rest[:1] == ['text'] and len(rest) == 2 and rest[1] in ('script', 'delivery', 'lines'):
                f = p.path(rest[1])
                if meth == 'GET': return self.send(200, dict(text=project.read(f) if os.path.exists(f) else '', exists=os.path.exists(f)))
                if meth == 'PUT':
                    text = self.body().get('text', '')
                    if rest[1] == 'lines' and text.strip():
                        try: json.loads(text)
                        except ValueError as e: raise Fail('The line plan is not valid JSON: %s' % e)
                    if rest[1] != 'script' and not text.strip():
                        if os.path.exists(f): os.remove(f)
                    else:
                        with open(f, 'w') as fh: fh.write(text if text.endswith('\n') else text + '\n')
                    return self.send(200, detail(p))
            if rest == ['draft'] and meth == 'POST':
                data, problems, drafted = script.build(p); pieces = {x['id']: x for b in data['beats'] for x in b['pieces']}
                if drafted:
                    text = script.format_delivery([(i, [(' '.join(w[0] for w in ph['w']), ph['p']) for ph in pieces[i]['phr']]) for i in drafted]); f = p.path('delivery')
                    if os.path.exists(f): text = project.read(f).rstrip('\n') + '\n\n' + text.split('-->', 1)[1].lstrip('\n')
                    with open(f, 'w') as fh: fh.write(text)
                return self.send(200, detail(p))
            if rest == ['settings'] and meth == 'PUT':
                b = self.body()
                if 'title' in b and str(b['title']).strip(): p.cfg['title'] = str(b['title']).strip()
                if isinstance(b.get('pace'), dict):
                    for k, lo, hi in (('wpm', 100, 260), ('short_pause', 0.05, 2), ('long_pause', 0.1, 4)):
                        if k in b['pace']: p.cfg['pace'][k] = max(lo, min(hi, float(b['pace'][k])))
                    p.cfg['pace']['wpm'] = int(round(p.cfg['pace']['wpm']))
                for k, allowed in (('sound', ('A', 'B')), ('look', ('A', 'A2', 'A3', 'B'))):
                    if b.get(k) in allowed: p.cfg[k] = b[k]
                p.save(); return self.send(200, detail(project.load(p.root)))
            if rest[:1] in (['takes'], ['out']) and len(rest) == 2:
                if not SAFE.match(rest[1]): raise Fail('Not a file name.')
                f = os.path.join(p.takes if rest[0] == 'takes' else p.out, rest[1])
                if meth in ('GET', 'HEAD'): return self.send_file(f)
                if meth == 'PUT' and rest[0] == 'takes': self.receive_file(f); return self.send(200, dict(ok=True, bytes=os.path.getsize(f)))
            if rest == ['pick'] and meth == 'POST': b = self.body(); pick_take(p, str(b.get('line') or ''), str(b.get('take') or '')); return self.send(200, detail(p))
            if rest[:1] == ['marks'] and len(rest) == 2 and meth == 'PUT': set_marks(p, rest[1], str(self.body().get('text') or '')); return self.send(200, detail(p))
            if rest == ['voice'] and meth == 'GET': return self.send(200, voice.status(p))
            if rest[:1] == ['voice'] and len(rest) == 2:
                if rest[1].endswith('.wav') and SAFE.match(rest[1]) and meth in ('GET', 'HEAD'): return self.send_file(p.path('work', 'voice', rest[1]))
                if meth == 'POST' and SAFE.match(rest[1]): return self.send(200, voice.guide(p, rest[1]))
            if rest == ['words'] and meth == 'GET': return self.send(200, words.status(p, q.get('from') if SAFE.match(q.get('from') or '') else ''))
            if rest == ['jobs'] and meth == 'POST':
                b = self.body(); return self.send(200, job_view(start_job(p, b.get('step'), b.get('args')), 0))
        raise Fail('Nothing here.', 404)

    def static(self, path):
        if not os.path.isdir(DIST):
            return self.send(200, '<!doctype html><title>Video Creator Studio</title><body style="font:16px system-ui;padding:40px;background:#0E1014;color:#E9EBEF">'
                                  '<h2>The interface has not been built yet</h2><p>In the studio folder run <code>npm install</code> then <code>npm run build</code>, then reload.</p>', 'text/html')
        f = os.path.normpath(os.path.join(DIST, path.lstrip('/')))
        if not f.startswith(DIST) or not os.path.isfile(f): f = os.path.join(DIST, 'index.html')          # the interface does its own routing
        return self.send_file(f)

    def run(self):
        self.unread = int(self.headers.get('Content-Length') or 0)
        try: self.handle_one()
        except Fail as e: self.send(e.code, dict(error=str(e)))
        except voice.VoiceError as e: self.send(400, dict(error=str(e)))
        except SystemExit as e: self.send(400, dict(error=str(e)))
        except (BrokenPipeError, ConnectionResetError): pass
        except Exception as e: self.send(500, dict(error='%s: %s' % (type(e).__name__, e)))
        finally:                               # a body nobody read would be taken for the start of the next request on this connection
            n, self.unread = self.unread, 0
            if n > (1 << 20): self.close_connection = True
            elif n:
                try: self.rfile.read(n)
                except OSError: self.close_connection = True

    do_GET = do_POST = do_PUT = do_DELETE = do_HEAD = run


def serve(port=4780, open_browser=True):
    try: srv = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    except OSError:                                                  # most likely the app is already running: just show it
        url = 'http://localhost:%d' % port; print('Port %d is in use. If the studio is already running it is at %s' % (port, url))
        if open_browser:
            import webbrowser; webbrowser.open(url)
        return None
    srv.daemon_threads = True; url = 'http://localhost:%d' % srv.server_address[1]
    print('Video Creator Studio is running at %s  (Ctrl+C stops it)' % url, flush=True)
    if open_browser:
        import webbrowser; threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try: srv.serve_forever()
    except KeyboardInterrupt: print('\nStopped.')
    return srv
