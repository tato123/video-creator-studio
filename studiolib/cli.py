"""The studio command. Run "studio help" for the list."""
import argparse, json, os, subprocess, sys
from . import project, script

STUDIO = project.STUDIO
HELP = """studio: record, cut and finish talking videos, one project folder per video.

The app
  studio app [--port 4780] [--no-open]             start the web app: projects page, editors, recorder, edit and finishing steps

The same things from the command line

Projects (a project is any folder; the studio keeps a list of the ones it knows)
  studio new <folder> [--title T] [--takes PATH]   create a project folder with a starter script
  studio add <folder>                              put an existing folder in the list (made into a project if it is not one)
  studio list                                      the projects the studio knows, current one marked
  studio use <name or folder>                      choose the current project
  studio info                                      where the current project keeps things, and how far it is
  studio forget <name>                             take a project off the list (its files are left alone)

Record
  studio marks [--draft]                           check the delivery marks against the script; --draft adds lines that have none
  studio recorder                                  build recorder.html into the project folder

Edit (in this order, after recording)
  studio analyze | align | plan                    find the speech in each take, line words up with the sound, write the edit plan
  studio frames                                    render the project's still frames (used as thumbnails in the recorder)
  studio graphics                                  build and film the project's animated graphics
  studio browser [--only IDS] [--show] [--open]    film the web pages of the lines whose frame is "browser:<cue>" (url and highlight in lines.json); --open to sign in first
  studio cut [--name cut-1] [options]              cut the video; pass --look and --sound for the finished version
  studio sound [--strength B] [--from FILE]        clean the joined voice track and set its loudness
  studio looks                                     write the colour looks as .cube files
  studio voice [--all | --line ID] [--track]       guide audio from ElevenLabs for lines that lack it; --track joins them into out/talk-track.wav
  studio words [--from FILE] [--send]              the words actually said, each with its time, from ElevenLabs speech-to-text; sends only with --send

Anything else
  studio run <script> [args...]                    run one of the studio's scripts with the project's settings in place
  -p, --project <name or folder>                   use this project for one command (or set STUDIO_PROJECT)
"""


def run(p, cmd, cwd=None):
    env = dict(os.environ, STUDIO_PROJECT=p.root, STUDIO_HOME=STUDIO, STUDIO_EDIT=p.edit, NODE_PATH=os.path.join(STUDIO, 'node_modules') + os.pathsep + os.environ.get('NODE_PATH', ''))
    r = subprocess.run(cmd, cwd=cwd, env=env)          # paths given on the command line stay relative to where the user is
    if r.returncode: raise SystemExit(r.returncode)


def py(p, rel, *args, cwd=None):
    run(p, [sys.executable, os.path.join(STUDIO, rel)] + list(args), cwd)


def browser(p, rest):
    """Films the project's web page lines (visuals/browser-pages.js). What it needs is installed the first time, so the step
    works from the app on a machine where "make setup" was never run."""
    env = dict(os.environ, STUDIO_PROJECT=p.root, STUDIO_HOME=STUDIO, STUDIO_EDIT=p.edit, STUDIO_WORK=p.path('work'), NODE_PATH=os.path.join(STUDIO, 'node_modules') + os.pathsep + os.environ.get('NODE_PATH', ''))
    def tool(cmd, what):
        print(what, flush=True)
        try: r = subprocess.run(cmd, cwd=STUDIO, env=env)
        except OSError: raise SystemExit('Could not run "%s". Node.js has to be installed on this computer (nodejs.org) for filming web pages.' % cmd[0])
        if r.returncode: raise SystemExit('"%s" failed; see above.' % ' '.join(cmd))
    try: have = subprocess.run(['node', '-e', "require.resolve('playwright'); require.resolve('pdfjs-dist/package.json')"], cwd=STUDIO, env=env, stderr=subprocess.DEVNULL).returncode == 0
    except OSError: raise SystemExit('Node.js is not installed on this computer (nodejs.org). Filming web pages needs it.')
    if not have: tool(['npm', 'install', '--no-audit', '--no-fund'], 'First run: installing the page-filming tools (Playwright, pdf.js) into the studio folder...')
    cmd = ['node', os.path.join(STUDIO, 'visuals', 'browser-pages.js'), p.root] + list(rest) + (['--show'] if sys.platform == 'darwin' and '--show' not in rest and not os.environ.get('STUDIO_BROWSER_HIDDEN') else [])
    r = subprocess.run(cmd, env=env)
    if r.returncode == 3:                             # the browser itself is missing: fetch it once and try again
        tool(['npx', 'playwright', 'install', 'chromium'], 'First run: downloading the browser that films the pages (about 150 MB)...'); r = subprocess.run(cmd, env=env)
    if r.returncode: raise SystemExit(r.returncode)


def info(p):
    data, problems, drafted = script.build(p); t = script.totals(data)
    print('%s  (%s)\n  folder    %s' % (p.title, p.name, p.root))
    for key in ('script', 'lines', 'delivery', 'takes', 'edit', 'graphics', 'work', 'out'):
        f = p.path(key); print('  %-9s %s%s' % (key, f, '' if os.path.exists(f) else '   (not there yet)'))
    print('  script    %d beats, %d lines, %d words; pacer %d wpm' % (len(data['beats']), t['lines'], t['words'], data['pace']['wpm']))
    try:
        log = project.read_json(os.path.join(p.takes, 'takes.json')); ids = {x['id'] for b in data['beats'] for x in b['pieces']}
        live = [x for x in log.get('takes') or [] if x.get('status') != 'reject']; got = {s_['piece'] for x in live for s_ in x.get('segments', [])}
        print('  recorded  %d of %d lines (%d takes)' % (len(ids & got), t['lines'], len(live)))
    except (OSError, ValueError): print('  recorded  nothing yet')
    for f, what in (('analysis.json', 'analysed'), ('align.json', 'aligned'), ('plan.json', 'edit plan')):
        print('  %-9s %s' % (what, 'yes' if os.path.exists(os.path.join(p.edit, f)) else 'no'))
    if problems: print('  PROBLEMS\n    ' + '\n    '.join(problems))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv); ref = None
    for flag in ('-p', '--project'):
        if flag in argv: i = argv.index(flag); ref = argv[i + 1]; del argv[i:i + 2]
    if not argv or argv[0] in ('help', '-h', '--help'): print(HELP); return
    cmd, rest = argv[0], argv[1:]

    if cmd == 'app':
        ap = argparse.ArgumentParser(prog='studio app'); ap.add_argument('--port', type=int, default=4780); ap.add_argument('--no-open', action='store_true'); a = ap.parse_args(rest)
        from . import server; server.serve(a.port, not a.no_open); return
    if cmd in ('new', 'add'):
        ap = argparse.ArgumentParser(prog='studio ' + cmd); ap.add_argument('folder'); ap.add_argument('--title', default=''); ap.add_argument('--name', default=''); ap.add_argument('--takes', default='')
        a = ap.parse_args(rest); was = project.is_project(os.path.abspath(os.path.expanduser(a.folder)))
        p = project.create(a.folder, a.title, a.name, a.takes) if cmd == 'new' else project.add(a.folder, a.title, a.name, a.takes)
        name = project.register(p)
        print('%s project "%s" at %s. It is now the current project.' % ('Added' if was else 'Created', name, p.root))
        if not was: print('Next: write the script in %s, then run "studio recorder".' % p.path('script'))
        return
    if cmd == 'list':
        reg = project.registry()
        if not reg['projects']: print('No projects yet. Create one with "studio new <folder>" or add one with "studio add <folder>".'); return
        for name, root in reg['projects'].items(): print('%s %-24s %s%s' % ('*' if name == reg['current'] else ' ', name, root, '' if project.is_project(root) else '   (folder or project file missing)'))
        return
    if cmd == 'use':
        if not rest: raise SystemExit('studio use <name or folder>')
        p = project.find(rest[0]); print('Current project: %s (%s)' % (project.register(p), p.root)); return
    if cmd == 'forget':
        project.forget(rest[0]); print('Forgot "%s". Its folder was not touched.' % rest[0]); return

    p = project.find(ref)
    if cmd == 'info': info(p)
    elif cmd == 'marks':
        data, problems, drafted = script.build(p)
        if '--draft' in rest and drafted:
            f = p.path('delivery'); pieces = {x['id']: x for b in data['beats'] for x in b['pieces']}
            rows = [(i, [(' '.join(w[0] for w in ph['w']), ph['p']) for ph in pieces[i]['phr']]) for i in drafted]
            text = script.format_delivery(rows)
            if os.path.exists(f): text = project.read(f).rstrip('\n') + '\n\n' + text.split('-->', 1)[1].lstrip('\n')
            with open(f, 'w') as fh: fh.write(text)
            print('wrote drafts for %d lines to %s; add **bold** on the words to lean on and adjust the pauses' % (len(drafted), f))
        t = script.totals(data)
        print('%d lines, %d phrases, %d short and %d long pauses, %d stressed words' % (t['lines'], t['phrases'], t['short'], t['long'], t['stressed']))
        if drafted and '--draft' not in rest: print('%d lines have no delivery marks yet: %s\n  "studio marks --draft" writes a starting point for them.' % (len(drafted), ' '.join(drafted)))
        if problems: raise SystemExit('PROBLEMS\n  ' + '\n  '.join(problems))
        print('marks match the script word for word')
    elif cmd == 'recorder': py(p, 'recorder/build.py', *rest)
    elif cmd in ('analyze', 'align', 'plan'): py(p, 'edit/%s.py' % cmd, *rest)
    elif cmd == 'frames':
        g = os.path.join(p.graphics, 'frames_build.py')
        if not os.path.exists(g): raise SystemExit('This project has no graphics/frames_build.py.')
        run(p, [sys.executable, g]); run(p, ['node', os.path.join(p.graphics, 'shoot.js')] + rest)
    elif cmd == 'graphics':
        g = os.path.join(p.graphics, 'anim_build.py')
        if not os.path.exists(g): raise SystemExit('This project has no graphics/anim_build.py.')
        run(p, [sys.executable, g]); run(p, ['node', os.path.join(STUDIO, 'edit', 'render.js')] + rest)
    elif cmd == 'browser': browser(p, rest)
    elif cmd == 'cut': py(p, 'edit/cut.py', *rest)
    elif cmd == 'sound':
        ap = argparse.ArgumentParser(prog='studio sound'); ap.add_argument('--strength', default=p.cfg.get('sound', 'B')); ap.add_argument('--from', dest='src', default=''); ap.add_argument('--ceiling', default='-1.8')
        a = ap.parse_args(rest); w = p.workdir('polish'); src = os.path.abspath(a.src) if a.src else os.path.join(p.edit, 'joined.mov'); raw = os.path.join(w, 'joined.wav')
        run(p, ['ffmpeg', '-y', '-v', 'error', '-i', src, '-vn', '-ac', '1', '-ar', '48000', raw])
        py(p, 'polish/full.py', raw, os.path.join(p.edit, 'plan.json'), os.path.join(w, 'voice_%s.wav' % a.strength), '--strength', a.strength, '--ceiling', a.ceiling)
    elif cmd == 'looks': py(p, 'polish/grade.py', *rest, cwd=p.workdir('polish'))
    elif cmd == 'voice':
        from . import voice
        ap = argparse.ArgumentParser(prog='studio voice'); ap.add_argument('--all', action='store_true'); ap.add_argument('--line', default=''); ap.add_argument('--track', action='store_true'); a = ap.parse_args(rest)
        try:
            data = script.build(p)[0]; st = voice.status(p, data); ids = [a.line] if a.line else [i for i, v in st['lines'].items() if not v['ready']] if a.all else []
            s = st['settings']; print('voice: %s (%s), %d lines to make' % (s['voice_name'] or s['voice_id'] or 'none chosen', s['model_id'], len(ids)), flush=True); spent = 0
            for i in ids:
                g = voice.guide(p, i, data); spent += g['spent']
                print('%-8s %5.1f s  %4d characters%s' % (i, g['duration'], g['chars'], '' if g['spent'] else '  (already paid for)'), flush=True)
            if ids: print('characters sent to ElevenLabs this run: %d' % spent)
            if a.all or a.track: f, n, dur = voice.talk_track(p, data); print('talk track: %s (%d lines, %d:%02d)' % (f, n, dur // 60, dur % 60))
            if not ids and not a.track and not a.all: print('%d of %d lines have a guide; the rest would cost %d characters' % (sum(v['ready'] for v in st['lines'].values()), len(st['lines']), st['missing_chars']))
        except voice.VoiceError as e: raise SystemExit(str(e))
    elif cmd == 'words':
        from . import voice, words
        ap = argparse.ArgumentParser(prog='studio words'); ap.add_argument('--from', dest='src', default=''); ap.add_argument('--send', action='store_true'); a = ap.parse_args(rest)
        try:
            st = words.status(p, a.src)
            if not st['source']: raise SystemExit(st['why'])
            print('%s: %s of audio%s' % (st['source'], words.clock(st['seconds']), ', already paid for' if st['paid'] else ''), flush=True)
            if not a.send and not st['paid']: print('Nothing was sent. "studio words --send" sends it to ElevenLabs speech-to-text (%s), which bills by length of audio.' % st['model']); return
            w = words.transcribe(p, a.src)
            for t, text in words.rows(w['words']): print('%7s  %s' % (words.clock(t), text))
            print('%d words (%s) -> %s' % (len(w['words']), w['model'], w['file']))
            print('audio sent to ElevenLabs this run: %s' % (words.clock(w['spent']) if w['spent'] else 'none (already paid for)'))
        except voice.VoiceError as e: raise SystemExit(str(e))
    elif cmd == 'run':
        if not rest: raise SystemExit('studio run <script> [args...]')
        s = rest[0] if os.path.isabs(rest[0]) else os.path.join(STUDIO, rest[0])
        run(p, (['node'] if s.endswith('.js') else [sys.executable]) + [s] + rest[1:])
    else: raise SystemExit('Unknown command "%s". Run "studio help".' % cmd)
