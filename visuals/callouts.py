#!/usr/bin/env python3
"""Adds highlights to a filmed session: for part of a cue, everything but one area of the screen is dimmed, the area gets a
border and a short label. Writes a new session folder; assemble.py then treats it like any other.

    python3 visuals/callouts.py <session> <callouts.json> <new session>

callouts.json   { "cue": [ { "from": 0.0, "to": 0.35, "box": [x, y, w, h], "label": "text" } ] }
                from/to are fractions of the cue, so they keep their place when the cue is fitted to a voice-over line
                (use assemble.py --even). box is in pixels of the full 1920x1080 view.
"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont


def main():
    src, spec, dst = sys.argv[1:4]; t = json.load(open(os.path.join(src, 'timeline.json'))); C = json.load(open(spec)); k = t['size'][0] / 1920
    os.makedirs(os.path.join(dst, 'frames'), exist_ok=True); font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', round(24 * k)); out, n = [], 0
    cues = {}
    for f in t['frames']: cues.setdefault(f['cue'], []).append(f)
    for cue, frames in cues.items():
        total = sum(f['dur'] for f in frames); marks = C.get(cue, []); edges = sorted({0.0, 1.0} | {c['from'] for c in marks} | {c['to'] for c in marks}); pos = 0.0
        for f in frames:
            a, b = pos / total, (pos + f['dur']) / total; pos += f['dur']; cuts = [a] + [e for e in edges if a < e < b] + [b]
            for s, e in zip(cuts, cuts[1:]):
                live = [c for c in marks if c['from'] <= (s + e) / 2 < c['to']]; dur = (e - s) * total
                if not live: out.append(dict(f, dur=round(dur, 4), file=os.path.relpath(os.path.join(src, f['file']), dst))); continue
                im = Image.open(os.path.join(src, f['file'])).convert('RGB'); dim = Image.eval(im, lambda v: v * 38 // 100)
                for c in live:
                    x, y, w, h = [round(v * k) for v in c['box']]; dim.paste(im.crop((x, y, x + w, y + h)), (x, y)); d = ImageDraw.Draw(dim)
                    d.rounded_rectangle((x - 3 * k, y - 3 * k, x + w + 3 * k, y + h + 3 * k), radius=8 * k, outline=(242, 184, 75), width=round(3 * k))
                    if c.get('label'):
                        tw = d.textlength(c['label'], font=font); lx, ly = x, (y - 56 * k if c['box'][1] + c['box'][3] > 640 else y + h + 12 * k)          # above the area when it sits low on the screen
                        d.rounded_rectangle((lx, ly, lx + tw + 28 * k, ly + 44 * k), radius=8 * k, fill=(242, 184, 75)); d.text((lx + 14 * k, ly + 8 * k), c['label'], font=font, fill=(20, 16, 6))
                n += 1; name = 'frames/c%04d.png' % n; dim.save(os.path.join(dst, name)); out.append(dict(cue=cue, dur=round(dur, 4), file=name))
    json.dump(dict(t, frames=out), open(os.path.join(dst, 'timeline.json'), 'w')); print('%d highlighted pictures written to %s' % (n, dst))


if __name__ == '__main__':
    main()
