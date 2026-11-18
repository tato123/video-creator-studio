#!/usr/bin/env python3
"""Builds a project's recorder: one self-contained recorder.html with the script, the delivery marks and thumbnails of the
graphics inside it. Open the file in Chrome, choose the project folder, and record line by line.

    studio recorder                    writes recorder.html into the project folder
    studio recorder --out FILE         writes it somewhere else
    studio recorder --data FILE        also writes the script data as JSON (used by the tests)
"""
import argparse, base64, io, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
from studiolib import project, script


def thumbnails(folder):
    """Small pictures of the graphics' finished frames, keyed by frame name. Needs Pillow; without it there are none."""
    out = {}
    if not os.path.isdir(folder): return out
    try: from PIL import Image
    except ImportError: return out
    for f in sorted(os.listdir(folder)):
        if f.endswith('.png'):
            buf = io.BytesIO(); Image.open(os.path.join(folder, f)).convert('RGB').resize((480, 270), Image.LANCZOS).save(buf, 'JPEG', quality=82)
            out[f[:-4]] = 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode()
    return out


def page(p, api=None, parts=None):
    """The recorder as one HTML string. With api (the studio app's address for this project) the page saves takes through
    the app instead of asking for a folder."""
    data, problems, drafted = script.build(p)
    if problems: raise SystemExit('The script and its marks do not line up:\n  ' + '\n  '.join(problems))
    thumbs = thumbnails(os.path.join(p.graphics, 'out'))
    js = lambda o: json.dumps(o, ensure_ascii=False).replace('</', '<\\/')
    html = project.read(os.path.join(HERE, 'recorder.template.html'))
    html = html.replace('/*LIB*/', project.read(os.path.join(HERE, 'lib.js'))).replace('__SCRIPT_JSON__', js(data)).replace('__THUMBS_JSON__', js(thumbs))
    if api:
        html = html.replace('<script id="script-data"', '<script>window.STUDIO_API=%s;window.STUDIO_BACK=%s;window.STUDIO_TAKES=%s;</script>\n<script id="script-data"' % (js(api), js('/p/' + p.name + '/record'), js(p.takes)), 1)
    if parts is not None: parts.update(data=data, drafted=drafted, thumbs=thumbs)
    return html


def build(p, out=None, data_out=None):
    parts = {}; html = page(p, parts=parts); data, drafted, thumbs = parts['data'], parts['drafted'], parts['thumbs']
    out = out or os.path.join(p.root, 'recorder.html')
    with open(out, 'w') as fh: fh.write(html)
    if data_out:
        with open(data_out, 'w') as fh: json.dump(data, fh, indent=1, ensure_ascii=False)
    t = script.totals(data)
    print('built %s (%d KB): %d beats, %d lines (%d voice-over), %d words' % (out, len(html) // 1024, len(data['beats']), t['lines'],
          sum(1 for b in data['beats'] for x in b['pieces'] if x['kind'] == 'vo'), t['words']))
    print('delivery: %d phrases, %d short and %d long pauses, %d stressed words; pacer at %d wpm = %.2f syllables a second' % (
          t['phrases'], t['short'], t['long'], t['stressed'], data['pace']['wpm'], 1 / script.syllable_seconds(data)))
    if drafted: print('no delivery marks yet for %d lines (pauses drafted from punctuation): %s' % (len(drafted), ' '.join(drafted[:12]) + (' ...' if len(drafted) > 12 else '')))
    if not thumbs: print('no graphics thumbnails (none rendered in %s, or Pillow is not installed)' % os.path.join(p.graphics, 'out'))
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--out'); ap.add_argument('--data'); a = ap.parse_args()
    build(project.current(), a.out, a.data)
