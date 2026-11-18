#!/usr/bin/env python3
"""Reference measurements for checking the recorder's take readout (see readout_check.js).

For every recorded line it works out, from the word-by-word alignment in the edit plan and the cleaned voice track, how long the
speaker actually paused at each delivery mark. That is the yardstick the in-browser measurement is compared with.

    python3 recorder/tests/readout_truth.py <cleaned voice track .wav> > truth.json        (run inside a project, after "studio plan" and "studio sound")
"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'polish'))
from studiolib import project, script
import lab

P = project.current(); data, _, _ = script.build(P)
plan = {q['id']: q for q in json.load(open(os.path.join(P.edit, 'plan.json')))}
log = json.load(open(os.path.join(P.takes, 'takes.json'))); takes = {t['id']: t for t in log['takes']}
x = lab.load(sys.argv[1]); db, hop = lab.env_db(x); quiet = db < np.percentile(db, 90) - 26
gaps, i = [], 0
while i < len(quiet):
    if quiet[i]:
        j = i
        while j < len(quiet) and quiet[j]: j += 1
        if (j - i) * hop >= 0.08: gaps.append((i * hop, j * hop))
        i = j
    else: i += 1
out = []
for b in data['beats']:
    for p in b['pieces']:
        q = plan.get(p['id'])
        if not q or q.get('how') != 'aligned' or len(q['words']) != len(p['text'].split()): continue
        take = next((t for t in takes.values() if t['file'] == q['file']), None)
        if not take: continue
        seg = next(s for s in take['segments'] if s['piece'] == p['id'])
        marks, k = [], -1
        for pi, ph in enumerate(p['phr']):
            k += len(ph['w'])
            if ph['p'] and pi < len(p['phr']) - 1:
                end = q['at'] + q['words'][k][2]                                   # programme time where the word before the mark ends
                near = [g for g in gaps if g[0] - 0.25 <= end <= g[1] + 0.25]
                # neighbouring quiet stretches belong to the same pause
                lo = min((g[0] for g in near), default=0); hi = max((g[1] for g in near), default=0)
                marks.append(dict(after=k, kind=ph['p'], len=round(hi - lo, 3)))
        w = q['words']
        out.append(dict(id=p['id'], file=os.path.join(P.takes, q['file']), seg=seg, cut_in=q['cut_in'], first=w[0][1], last=w[-1][2], words=len(w), marks=marks))
json.dump(out, sys.stdout)
