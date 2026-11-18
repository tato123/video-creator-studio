#!/usr/bin/env python3
"""Finds where speech sits in each kept take: lead-in, tail, internal pauses, level."""
import json, os, subprocess, sys, wave
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from studiolib import project, script as script_text

P = project.current(); TAKES = P.takes
os.makedirs(P.edit, exist_ok=True); os.chdir(P.edit)          # the analysis, the plan and the cutter's files all live in the project's edit folder
log = json.load(open(os.path.join(TAKES, 'takes.json')))
script = script_text.build(P)[0]
lines = [p for b in script['beats'] for p in b['pieces']]
rank = lambda t: (1e15 if t.get('status') == 'keep' else 0) + t['created']
best = {}
for t in log['takes']:
    if t.get('status') == 'reject': continue
    for s in t['segments']:
        c = best.get(s['piece'])
        if not c or rank(t) >= rank(c[0]): best[s['piece']] = (t, s)

by_id = {t['id']: t for t in log['takes']}
for pid, tid in (log.get('picks') or {}).items():          # the newer recorder stores an explicit choice per line
    t = by_id.get(tid)
    seg = t and t.get('status') != 'reject' and next((s for s in t['segments'] if s['piece'] == pid), None)
    if seg: best[pid] = (t, seg)

HOP = 0.01
def envelope(path):
    os.makedirs('wav', exist_ok=True)
    wav = os.path.join('wav', os.path.basename(path).replace('.webm', '.wav'))
    if not os.path.exists(wav):
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', path, '-ac', '1', '-ar', '16000', '-c:a', 'pcm_s16le', wav], check=True)
    w = wave.open(wav); x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    n = int(16000 * HOP); m = len(x) // n
    rms = np.sqrt((x[:m * n].reshape(m, n) ** 2).mean(axis=1) + 1e-12)
    return 20 * np.log10(rms), len(x) / 16000.0

def speech_runs(db, floor):
    thr = max(floor + 14, -48)            # speech sits well above the room
    on = db > thr
    runs, i = [], 0
    while i < len(on):
        if on[i]:
            j = i
            while j < len(on) and on[j]: j += 1
            runs.append([i * HOP, j * HOP]); i = j
        else: i += 1
    merged = []
    for r in runs:                         # bridge gaps under 0.22 s (stops inside words)
        if merged and r[0] - merged[-1][1] < 0.22: merged[-1][1] = r[1]
        else: merged.append(r)
    return [r for r in merged if r[1] - r[0] >= 0.09], thr

out = {}
print('%-8s %-7s %6s %6s %6s %6s %6s  %s' % ('line', 'take', 'seg', 'lead', 'tail', 'speech', 'level', 'pauses over 0.6 s (at, length)'))
tot_seg = tot_speech = 0
for p in lines:
    if p['id'] not in best: print(p['id'], 'NO TAKE'); continue
    t, s = best[p['id']]
    db, dur = envelope(os.path.join(TAKES, t['file']))
    floor = float(np.percentile(db[int(0.3 / HOP):int(2.6 / HOP)], 50))
    runs, thr = speech_runs(db, floor)
    runs = [r for r in runs if r[1] > s['start'] - 0.25 and r[0] < s['end'] + 0.6]
    if not runs: print(p['id'], t['id'], 'NO SPEECH FOUND'); continue
    a, b = runs[0][0], runs[-1][1]
    pauses = [(round(runs[i][1], 2), round(runs[i + 1][0] - runs[i][1], 2)) for i in range(len(runs) - 1)]
    sp = db[int(a / HOP):int(b / HOP)]; level = float(np.percentile(sp, 80))
    out[p['id']] = dict(take=t['id'], file=t['file'], seg=[s['start'], s['end']], speech=[round(a, 3), round(b, 3)], runs=[[round(x, 3), round(y, 3)] for x, y in runs],
                        floor=round(floor, 1), thr=round(thr, 1), level=round(level, 1), dur=round(dur, 3), kind=p['kind'], words=len(p['text'].split()))
    tot_seg += s['end'] - s['start']; tot_speech += b - a
    print('%-8s %-7s %6.2f %6.2f %6.2f %6.2f %6.1f  %s' % (p['id'], t['id'], s['end'] - s['start'], a - s['start'], s['end'] - b, b - a, level,
          ' '.join('%.1f:%.2f' % (x - a, d) for x, d in pauses if d >= 0.6)))
json.dump(out, open('analysis.json', 'w'), indent=1)
print('segments total %.1fs, speech spans total %.1fs, lines %d' % (tot_seg, tot_speech, len(out)))
