"""Turns a project's script into the lines the recorder and the cutter work with.

script.md      "## " headings start a beat; paragraphs under it are the spoken text.
lines.json     optional. How each beat is split into lines to record, and what is on screen for each:
                 {"beats": {"1": {"title": "...", "time": "0:00 to 0:35",
                                  "lines": [{"kind": "camera", "src": [0]},                 whole paragraph 0
                                            {"kind": "vo", "graphic": "Graphic 1", "frame": "mg1", "note": "...", "src": [1, 0, 3]}]}}}
                                                                                           sentences 0 to 2 of paragraph 1
               Without it, every paragraph is one on-camera line.
delivery.md    optional. How to say each line: one phrase per row, " /" for a short pause, " //" for a long one,
               **bold** for the word to lean on. Lines without an entry get a draft from their punctuation.

Line ids are b<beat>-p<n>, e.g. b03-p2. Every word of a beat must land in exactly one line, in order; build() checks that,
and checks that the delivery marks, once stripped, give back the script text exactly.
"""
import json, os, re
from . import syllables
from .project import read, read_json

SENT = re.compile(r'(?<=[.?!])\s+')
BREAK_BEFORE = {'and', 'or', 'but', 'that', 'which', 'who', 'to', 'in', 'on', 'with', 'for', 'from', 'before', 'after', 'because', 'so', 'then', 'when',
                'where', 'while', 'if', 'instead', 'under', 'into', 'like', 'as', 'by'}


def parse_script(text):
    """-> [(heading, [paragraphs])] in order."""
    parts = re.split(r'^##[ \t]+(.*)$', text, flags=re.M)[1:]
    return [(parts[i].strip(), [p.strip().replace('\n', ' ') for p in re.split(r'\n\s*\n', parts[i + 1].strip()) if p.strip()]) for i in range(0, len(parts), 2)]


def parse_delivery(text):
    """-> {line id: [(phrase text with ** marks, pause 0/1/2)]}"""
    parts = re.split(r'^##[ \t]+(\S+)[ \t]*$', text, flags=re.M)[1:]; out = {}
    for i in range(0, len(parts), 2):
        rows = []
        for row in parts[i + 1].split('\n'):
            row = row.strip()
            if not row or row.startswith('<!--'): continue
            pause = 2 if row.endswith(' //') or row == '//' else 1 if row.endswith(' /') or row == '/' else 0
            rows.append((row[:-pause - 1].rstrip() if pause else row, pause))
        if rows: out[parts[i]] = rows
    return out


def words_of(phrase):
    """Marked phrase -> [(word, stressed)]"""
    out, bold = [], False
    for tok in phrase.split():
        n = tok.count('**'); out.append((tok.replace('**', ''), bold or n > 0))
        if n % 2: bold = not bold
    return out


def draft(text):
    """A first guess from punctuation: long pause after a sentence, short pause after a comma, long stretches broken where a
    new clause starts. No stressed words: those need a reader's judgment."""
    rows, cur = [], []
    toks = text.split()
    for i, tok in enumerate(toks):
        last = i == len(toks) - 1
        if cur and len(cur) >= 7 and tok.lower().strip('"\'(') in BREAK_BEFORE and len(toks) - i >= 3:
            rows.append((' '.join(cur), 0)); cur = []
        cur.append(tok)
        end = re.search(r'[.?!:]["\')]?$', tok) and not re.fullmatch(r'[\d.]+\.?', tok) or tok.endswith('.') and re.fullmatch(r'[\d.]+\.', tok)
        if not last and end: rows.append((' '.join(cur), 2)); cur = []
        elif not last and re.search(r'[,;]["\')]?$|—$', tok): rows.append((' '.join(cur), 1)); cur = []
    if cur: rows.append((' '.join(cur), 0))
    return rows


def format_delivery(lines):
    """[(id, rows)] -> text of a delivery.md"""
    out = ['<!-- How to say each line. One phrase per row; " /" = short pause, " //" = long pause, **bold** = lean on this word.',
           '     The words must stay exactly as in script.md; "studio marks" checks that. -->', '']
    for lid, rows in lines:
        out.append('## ' + lid); out += [t + ('', ' /', ' //')[p] for t, p in rows]; out.append('')
    return '\n'.join(out)


def build(project):
    cfg = project.cfg
    beats_src = parse_script(read(project.path('script')))
    lines_file = project.path('lines'); plan = read_json(lines_file).get('beats', {}) if os.path.exists(lines_file) else {}
    dfile = project.path('delivery'); marks = parse_delivery(read(dfile)) if os.path.exists(dfile) else {}
    pinned = cfg.get('syllables') or {}
    beats, seen, problems, drafted = [], set(), [], []
    for n, (heading, paras) in enumerate(beats_src, 1):
        bp = plan.get(str(n)) or {}
        title = bp.get('title') or re.sub(r'^B\d+[\s:.\-]*', '', heading).strip() or 'Beat %d' % n
        specs = bp.get('lines') or [{'kind': 'camera', 'src': [i]} for i in range(len(paras))]
        # a plan written for another version of the script must not crash the page: say what does not fit and fall back to one line a paragraph
        bad = [sp for sp in specs if not isinstance(sp.get('src'), list) or not sp['src'] or not all(isinstance(v, int) for v in sp['src']) or not 0 <= sp['src'][0] < len(paras) or len(sp['src']) not in (1, 3)]
        if bad:
            problems.append('beat %d ("%s"): the line plan asks for paragraph %s, but this beat of the script has %d paragraph%s. The plan was ignored for this beat.' % (
                n, title, ', '.join(str(sp.get('src', ['?'])[0] + 1 if isinstance(sp.get('src'), list) and sp['src'] and isinstance(sp['src'][0], int) else '?') for sp in bad), len(paras), '' if len(paras) == 1 else 's'))
            specs = [{'kind': 'camera', 'src': [i]} for i in range(len(paras))]
        pieces = []
        for i, sp in enumerate(specs, 1):
            src = sp['src']
            text = paras[src[0]] if len(src) == 1 else ' '.join(SENT.split(paras[src[0]])[src[1]:src[2]])
            pieces.append(dict(id='b%02d-p%d' % (n, i), text=text, kind=sp.get('kind', 'camera'), graphic=sp.get('graphic', ''), frame=sp.get('frame', ''), note=sp.get('note', '')))
        if ' '.join(p['text'] for p in pieces).split() != ' '.join(paras).split():
            problems.append('beat %d: the lines in %s do not cover the script text word for word' % (n, cfg['lines']))
        for fl in cfg.get('free_lines') or []:
            if int(fl.get('beat', 0)) == n: pieces.append(dict(id=fl['id'], text=fl['text'], kind=fl.get('kind', 'camera'), graphic='', frame='', note=fl.get('note', ''), free=True))
        for p in pieces:
            rows = marks.get(p['id'])
            if rows is None: rows = draft(p['text']); drafted.append(p['id'])
            flat = [w for t, _ in rows for w, _ in words_of(t)]
            if flat != p['text'].split():
                want = p['text'].split(); k = next((j for j in range(min(len(flat), len(want))) if flat[j] != want[j]), min(len(flat), len(want)))
                problems.append('%s: delivery marks differ from the script at word %d ("%s" vs "%s")' % (p['id'], k + 1, flat[k] if k < len(flat) else '(end)', want[k] if k < len(want) else '(end)'))
                rows = draft(p['text'])
            p['phr'] = [dict(w=[[w, syllables.count(w, pinned), 1 if s else 0] for w, s in words_of(t)], p=pz) for t, pz in rows]
            p['phr'][-1]['p'] = 0                                           # nothing to hold after the last phrase: the take ends there
            seen.add(p['id'])
        beats.append(dict(n=n, id='b%02d' % n, title=title, time=bp.get('time', ''), pieces=pieces))
    for lid in marks:
        if lid not in seen: problems.append('%s: delivery marks for a line that is not in the script' % lid)
    pace = cfg['pace']
    data = dict(title=project.title, name=project.name, source=cfg.get('source', ''), rev=cfg.get('rev', 1),
                pace=dict(wpm=pace['wpm'], short=pace['short_pause'], long=pace['long_pause']), beats=beats)
    extra = sorted(k for k in plan if not (k.isdigit() and 1 <= int(k) <= len(beats_src)))
    if extra: problems.append('the line plan has beat%s %s, but the script has %d beat%s (each starts with a "## " heading)' % ('s' if len(extra) > 1 else '', ', '.join(extra), len(beats_src), '' if len(beats_src) == 1 else 's'))
    return data, problems, drafted


def totals(data):
    t = dict(lines=0, words=0, syl=0, short=0, long=0, phrases=0, stressed=0)
    for b in data['beats']:
        for p in b['pieces']:
            t['lines'] += 1
            for ph in p['phr']:
                t['phrases'] += 1; t['short'] += ph['p'] == 1; t['long'] += ph['p'] == 2
                for w, s, st in ph['w']: t['words'] += 1; t['syl'] += s; t['stressed'] += st
    return t


def syllable_seconds(data, wpm=None):
    """Seconds per syllable so that the whole script, read with its marked pauses, averages the target pace."""
    t = totals(data); pc = data['pace']; wpm = wpm or pc['wpm']
    return max(0.11, min(0.5, (60.0 * t['words'] / wpm - t['short'] * pc['short'] - t['long'] * pc['long']) / max(1, t['syl'])))
