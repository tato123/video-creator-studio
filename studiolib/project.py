"""Projects.

A project is any folder that holds a studio.project.json. It can live anywhere on disk; the studio only keeps a list of the
projects it has seen (like the recent-projects list in an editing application) and remembers which one is current.

    studio new  ~/Videos/my-video --title "My video"     create a project folder
    studio add  ~/Movies/some-existing-folder            register (and, if needed, initialise) a folder
    studio use  my-video                                 make it the current project

Every tool finds its project the same way, see find():
    1. --project / the STUDIO_PROJECT environment variable (a registered name or a folder path)
    2. the folder you are in, or a parent of it, if it holds a project file
    3. the current project in the registry

Only the standard library is used here, so project commands work before any other dependency is installed.
"""
import json, os, re, shutil, sys

PROJECT_FILE = 'studio.project.json'
STUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join(STUDIO, 'studiolib', 'template')

DEFAULTS = {
    'studio_project': 1,
    'name': '', 'title': '', 'source': '', 'rev': 1,
    'script': 'script.md',          # the spoken script
    'lines': 'lines.json',          # how each beat is split into lines to record (optional)
    'delivery': 'delivery.md',      # phrase breaks, pauses and stressed words per line (optional)
    'takes': 'takes',               # where the recorder saves takes; may be an absolute path elsewhere
    'edit': 'edit',                 # edit decisions (plan, cues) and the cutter's intermediates
    'graphics': 'graphics',         # this video's graphics sources
    'work': 'work',                 # other disposable intermediates (sound, colour, background)
    'out': 'out',                   # finished videos
    'pace': {'wpm': 170, 'short_pause': 0.25, 'long_pause': 0.6},
    'syllables': {},                # spoken length of unusual tokens, e.g. {"2.1.323": 7}
    'pronunciations': {},           # words the aligner's dictionary lacks, in ARPAbet: {"ripgrep": "R IH P G R EH P"}
    'spoken': {},                   # how tokens that are not words are said: {"2.1.323": "two point one point three two three"}
    'sound': 'B', 'look': 'A2',     # voice clean-up strength and colour look used for the final cut
    'free_lines': [],               # extra lines with no script text, e.g. a sign-off: [{"beat": 11, "id": "b11-p3", "text": "Your sign-off.", "note": "say it your way"}]
}


class Project:
    def __init__(self, root, cfg):
        self.root = os.path.abspath(root); self.cfg = cfg

    def path(self, key, *more):
        """Folder or file named by a setting. Relative settings are relative to the project folder; STUDIO_<KEY> overrides."""
        p = os.environ.get('STUDIO_' + key.upper()) or self.cfg.get(key) or DEFAULTS[key]
        p = os.path.expanduser(p)
        return os.path.join(p if os.path.isabs(p) else os.path.join(self.root, p), *more)

    name = property(lambda s: s.cfg['name'])
    title = property(lambda s: s.cfg['title'] or s.cfg['name'])
    takes = property(lambda s: s.path('takes'))
    edit = property(lambda s: s.path('edit'))
    work = property(lambda s: s.path('work'))
    out = property(lambda s: s.path('out'))
    graphics = property(lambda s: s.path('graphics'))

    def workdir(self, *parts):
        d = self.path('work', *parts); os.makedirs(d, exist_ok=True); return d

    def save(self):
        keep = {k: v for k, v in self.cfg.items() if k in ('studio_project', 'name', 'title') or v != DEFAULTS.get(k)}
        with open(os.path.join(self.root, PROJECT_FILE), 'w') as fh: json.dump(keep, fh, indent=2, ensure_ascii=False); fh.write('\n')


def read(path):
    with open(path) as fh: return fh.read()


def read_json(path):
    return json.loads(read(path))


def is_project(folder):
    return os.path.isfile(os.path.join(folder, PROJECT_FILE))


def load(folder):
    folder = os.path.abspath(os.path.expanduser(folder))
    if not is_project(folder): raise SystemExit('No %s in %s. Use "studio add %s" to turn that folder into a project.' % (PROJECT_FILE, folder, folder))
    cfg = dict(DEFAULTS); raw = read_json(os.path.join(folder, PROJECT_FILE))
    cfg.update(raw); cfg['pace'] = dict(DEFAULTS['pace'], **(raw.get('pace') or {}))
    if not cfg['name']: cfg['name'] = slug(os.path.basename(folder))
    return Project(folder, cfg)


def slug(text):
    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-') or 'project'


# ------------------------------------------------------------------ the list of known projects
def registry_file():
    return os.environ.get('STUDIO_REGISTRY') or os.path.join(STUDIO, '.studio', 'projects.json')


def registry():
    try: reg = read_json(registry_file())
    except (OSError, ValueError): reg = {}
    reg.setdefault('projects', {}); reg.setdefault('current', '')
    return reg


def save_registry(reg):
    f = registry_file(); os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f, 'w') as fh: json.dump(reg, fh, indent=2); fh.write('\n')


def register(project, make_current=True):
    reg = registry(); name = project.name
    other = reg['projects'].get(name)
    if other and os.path.abspath(other) != project.root:                # two folders with the same name: keep both apart
        n = 2
        while reg['projects'].get('%s-%d' % (name, n), project.root) != project.root: n += 1
        name = '%s-%d' % (name, n)
    reg['projects'][name] = project.root
    if make_current or not reg['current']: reg['current'] = name
    save_registry(reg); return name


def forget(name):
    reg = registry()
    if name not in reg['projects']: raise SystemExit('No project called "%s" in the list.' % name)
    del reg['projects'][name]
    if reg['current'] == name: reg['current'] = next(iter(reg['projects']), '')
    save_registry(reg)


def find(ref=None):
    """The project to work on. See the module text for the order."""
    ref = ref or os.environ.get('STUDIO_PROJECT')
    reg = registry()
    if ref:
        if ref in reg['projects']: return load(reg['projects'][ref])
        if os.path.isdir(os.path.expanduser(ref)): return load(ref)
        raise SystemExit('"%s" is neither a project in the list nor a folder. Known projects: %s' % (ref, ', '.join(reg['projects']) or 'none'))
    d = os.getcwd()
    while True:
        if is_project(d): return load(d)
        up = os.path.dirname(d)
        if up == d: break
        d = up
    if reg['current'] and reg['current'] in reg['projects']: return load(reg['projects'][reg['current']])
    raise SystemExit('No project chosen. Create one with "studio new <folder>", add one with "studio add <folder>", or pass --project.')


def current():
    """For the tool scripts: the project named by STUDIO_PROJECT, the working folder or the registry."""
    return find()


# ------------------------------------------------------------------ making projects
def create(folder, title='', name='', takes=''):
    """New project folder from the template. The folder may exist as long as it has no project file yet."""
    folder = os.path.abspath(os.path.expanduser(folder))
    if is_project(folder): raise SystemExit('%s is already a project. Use "studio add" to put it in the list.' % folder)
    os.makedirs(folder, exist_ok=True)
    for f in sorted(os.listdir(TEMPLATE)):                              # never overwrites what is already in the folder
        dst = os.path.join(folder, '.' + f[4:] if f.startswith('dot.') else f)
        if not os.path.exists(dst): shutil.copyfile(os.path.join(TEMPLATE, f), dst)
    cfg = dict(DEFAULTS, name=name or slug(os.path.basename(folder)), title=title or os.path.basename(folder))
    if takes: cfg['takes'] = takes
    p = Project(folder, cfg); p.save()
    for key in ('takes', 'edit', 'graphics', 'out'):
        d = p.path(key)
        if not os.path.isabs(os.path.expanduser(cfg[key])): os.makedirs(d, exist_ok=True)
    return load(folder)


def add(folder, title='', name='', takes=''):
    """Put an existing folder in the list; if it is not a project yet, make it one without touching its files."""
    folder = os.path.abspath(os.path.expanduser(folder))
    if not os.path.isdir(folder): raise SystemExit('No such folder: %s' % folder)
    return load(folder) if is_project(folder) else create(folder, title, name, takes)
