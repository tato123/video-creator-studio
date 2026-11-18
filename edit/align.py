#!/usr/bin/env python3
"""Forced alignment of each kept take against its script line (offline, PocketSphinx)."""
import json, os, re, sys, wave
import numpy as np
from pocketsphinx import Decoder

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from studiolib import project, script as script_text

P = project.current(); TAKES = P.takes
os.makedirs(P.edit, exist_ok=True); os.chdir(P.edit)          # the analysis, the plan and the cutter's files all live in the project's edit folder
script = script_text.build(P)[0]
ana = json.load(open('analysis.json'))
lines = {p['id']: p for b in script['beats'] for p in b['pieces']}

# Words the recogniser's dictionary lacks, and how tokens that are not words are said, come from the project file:
#   "pronunciations": {"ripgrep": "R IH P G R EH P", "src": "S AO R S", "src(2)": "EH S AA R S IY"}     (ARPAbet; "(2)" = a second way to say it)
#   "spoken": {"2.1.323": "two point one point three two three"}
EXTRA = dict(P.cfg.get('pronunciations') or {})
NUM = dict({'0': 'zero', '1': 'one', '2': 'two', '3': 'three', '4': 'four', '5': 'five', '6': 'six', '7': 'seven', '8': 'eight', '9': 'nine', '10': 'ten'}, **(P.cfg.get('spoken') or {}))

def spoken(text):
    t = text
    for k in sorted((k for k in NUM if not k.isdigit()), key=len, reverse=True): t = t.replace(k, NUM[k])
    t = re.sub(r'\b(\d+)\b', lambda m: NUM.get(m.group(1), m.group(1)), t)
    return [w.lower() for w in re.findall(r"[A-Za-z']+", t.replace('_', ' ').replace('-', ' '))]

def make():
    d = Decoder(samprate=16000, loglevel='FATAL')
    for w, ph in EXTRA.items():
        if d.lookup_word(w) is None: d.add_word(w, ph, True)
    return d

def align(d, pid):
    a = ana[pid]; words = spoken(lines[pid]['text'])
    w = wave.open(os.path.join('wav', a['file'].replace('.webm', '.wav')))
    x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    t0 = max(0.0, a['seg'][0] - 0.3); t1 = min(len(x) / 16000.0, a['seg'][1] + 0.65)
    d.set_align_text(' '.join(words))
    d.start_utt(); d.process_raw(x[int(t0 * 16000):int(t1 * 16000)].tobytes(), full_utt=True); d.end_utt()
    out = [(s.word, round(t0 + s.start_frame / 100.0, 2), round(t0 + (s.end_frame + 1) / 100.0, 2)) for s in d.seg()]
    return [o for o in out if not o[0].startswith('<') and not o[0].startswith('(')], words

if __name__ == '__main__':
    d = make()
    res = {}
    ids = sys.argv[1:] or list(ana)
    for pid in ids:
        try:
            al, words = align(d, pid)
        except Exception as e:
            print(pid, 'ALIGN FAILED', e); continue
        res[pid] = al
        a = ana[pid]
        ok = len(al) == len(words)
        print('%-7s words %2d/%2d  first %.2f (energy %.2f)  last %.2f (energy %.2f)%s' % (pid, len(al), len(words), al[0][1] if al else -1, a['speech'][0], al[-1][2] if al else -1, a['speech'][1], '' if ok else '  <-- word count differs'))
        if len(sys.argv) > 1: print('   ', ' '.join('%s@%.2f' % (w, s) for w, s, e in al))
    if len(sys.argv) == 1: json.dump(res, open('align.json', 'w'))
