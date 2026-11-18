#!/usr/bin/env python3
"""Builds the edit plan: for every script line, where to cut into and out of its take."""
import json, os, sys, wave
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from studiolib import project, script as script_text

P = project.current(); TAKES = P.takes
os.makedirs(P.edit, exist_ok=True); os.chdir(P.edit)          # the analysis, the plan and the cutter's files all live in the project's edit folder
script = script_text.build(P)[0]
ana = json.load(open('analysis.json')); al = json.load(open('align.json'))
lines = [dict(p, beat=b['n']) for b in script['beats'] for p in b['pieces']]

def run_level(file, a, b):
    w = wave.open(os.path.join('wav', file.replace('.webm', '.wav')))
    x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    s = x[int(a * 16000):int(b * 16000)]
    return 20 * np.log10(np.sqrt((s ** 2).mean()) + 1e-9)

plan, notes = [], []
for i, p in enumerate(lines):
    a = ana[p['id']]; seg0, seg1 = a['seg']
    runs = [r for r in a['runs'] if r[0] < seg1 - 0.02]          # sounds after the key press are not speech
    e_first, e_last = runs[0][0], runs[-1][1]
    words = al.get(p['id'], [])
    if p['id'] == 'b11-p3' or not words:                           # free sign-off: no script to align to
        first, last, how = e_first, e_last, 'energy'
    else:
        first, last, how = words[0][1], words[-1][2], 'aligned'
        if e_first < first - 0.15:                                 # something before the first word: a breath, or an extra word?
            pre = [r for r in runs if r[1] <= first + 0.05]
            lvl = max(run_level(a['file'], r[0], r[1]) for r in pre) if pre else run_level(a['file'], e_first, first)
            if lvl > a['level'] - 14:                              # as loud as speech: keep it
                first = e_first; notes.append('%s: kept sound before the first scripted word (%.2fs early, %.0f dB)' % (p['id'], words[0][1] - e_first, lvl))
            else:
                notes.append('%s: trimmed a quiet sound before the first word (%.2fs early, %.0f dB)' % (p['id'], words[0][1] - e_first, lvl))
        if e_last > last: last = min(e_last, last + 0.25)          # let the last word ring out
    prev, nxt = (lines[i - 1] if i else None), (lines[i + 1] if i + 1 < len(lines) else None)
    vis = lambda q: q and (q['kind'], q['graphic'])
    opens = prev is None or prev['beat'] != p['beat'] or vis(prev) != vis(p)
    closes = nxt is None or nxt['beat'] != p['beat'] or vis(nxt) != vis(p)
    cin = max(seg0 - 0.25, first - (0.20 if opens else 0.12))
    cout = min(last + (0.42 if closes else 0.20), seg1 - 0.04, a['dur'] - 0.05)
    if nxt is None: cout = min(last + 0.9, a['dur'] - 0.05)       # let the very last line breathe
    cout = max(cout, last + 0.05)
    frames = int(round((cout - cin) * 30))
    plan.append(dict(id=p['id'], beat=p['beat'], kind=p['kind'], graphic=p['graphic'], frame=p['frame'], file=a['file'], cut_in=round(cin, 3), frames=frames,
                     first=round(first, 3), last=round(last, 3), how=how, opens=opens, closes=closes, text=p['text'],
                     words=[[w, round(s - cin, 3), round(e - cin, 3)] for w, s, e in words]))
t = 0
for q in plan: q['at'] = round(t, 3); t += q['frames'] / 30
json.dump(plan, open('plan.json', 'w'), indent=1)
raw = sum(ana[q['id']]['seg'][1] - ana[q['id']]['seg'][0] for q in plan)
print('lines %d  runtime %d:%05.2f  (raw segments %d:%04.1f, trimmed %.1fs)' % (len(plan), t // 60, t % 60, raw // 60, raw % 60, raw - t))
print('camera %.1fs, graphics %.1fs' % (sum(q['frames'] for q in plan if q['kind'] == 'camera') / 30, sum(q['frames'] for q in plan if q['kind'] == 'vo') / 30))
for n in notes: print(' ', n)
gaps = []
for q in plan:
    gaps += [(round(q['words'][k + 1][1] - q['words'][k][2], 2), q['id'], q['words'][k][0], q['words'][k + 1][0]) for k in range(len(q['words']) - 1)]
gaps.sort(reverse=True); print('longest pauses inside lines:', gaps[:6])
