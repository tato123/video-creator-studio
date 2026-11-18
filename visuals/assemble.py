#!/usr/bin/env python3
"""Turns a filmed session (visuals/vscode-session.js) into video. The frames are lossless and larger than the output, so a
cue can be shown whole or punched in on a part of the screen without going soft.

    python3 visuals/assemble.py <session-out> --out clip.mp4 [--views views.json] [--fit durations.json] [--fps 30] [--size 1920x1080]

views.json      { "cue": [x, y, w] }   the part of the picture to show for that cue, in output pixels of the full view
                (16:9, so only the left edge, top edge and width are given). Cues without an entry show the whole screen.
durations.json  { "cue": seconds }     stretch or squeeze a cue to this length, e.g. the length of the voice-over line it
                goes under. Holds (pictures shown longer than 0.5 s) absorb the change first; typing keeps its speed if it can.
"""
import argparse, json, os, subprocess, sys, tempfile


EVEN = False


def fit(frames, want):
    """New durations for one cue's frames so they total `want` seconds."""
    have = sum(f['dur'] for f in frames)
    if want is None or abs(want - have) < 0.02: return [f['dur'] for f in frames]
    if EVEN: return [f['dur'] * want / have for f in frames]          # --even: everything in the cue scales together, so lines of code arrive through the whole voice-over line
    holds = [i for i, f in enumerate(frames) if f['dur'] > 0.5]; slack = sum(frames[i]['dur'] - 0.5 for i in holds); d = [f['dur'] for f in frames]
    if want > have:                                              # longer: holds grow (or the last picture, if there are none)
        if holds:
            for i in holds: d[i] += (want - have) / len(holds)
        else: d[-1] += want - have
    elif have - want <= slack:                                   # a little shorter: only the holds shrink
        for i in holds: d[i] -= (have - want) * (frames[i]['dur'] - 0.5) / slack
    else:                                                        # much shorter: holds down to half a second, then everything speeds up together
        for i in holds: d[i] = 0.5
        k = want / sum(d); d = [x * k for x in d]
    return d


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('session'); ap.add_argument('--out', required=True); ap.add_argument('--views'); ap.add_argument('--fit'); ap.add_argument('--fps', type=int, default=30); ap.add_argument('--size', default='1920x1080'); ap.add_argument('--crf', default='16'); ap.add_argument('--even', action='store_true'); ap.add_argument('--only-fitted', action='store_true', help='leave out cues that --fit does not name')
    a = ap.parse_args(); global EVEN; EVEN = a.even; t = json.load(open(os.path.join(a.session, 'timeline.json'))); W, H = [int(v) for v in a.size.split('x')]; k = t['size'][0] / W
    views = json.load(open(a.views)) if a.views else {}; want = json.load(open(a.fit)) if a.fit else {}
    cues = []
    for f in t['frames']:
        if not cues or cues[-1][0] != f['cue']: cues.append((f['cue'], []))
        cues[-1][1].append(f)
    tmp = tempfile.mkdtemp(prefix='assemble-'); parts = []
    for n, (cue, frames) in enumerate(cues):
        if a.only_fitted and cue not in want: continue
        durs = fit(frames, want.get(cue)); lst = os.path.join(tmp, '%03d.txt' % n); part = os.path.join(tmp, '%03d.mov' % n); total = sum(durs); count = max(1, round(total * a.fps))
        with open(lst, 'w') as fh:
            fh.write('ffconcat version 1.0\n')
            for f, d in zip(frames, durs): fh.write("file '%s'\nduration %.5f\n" % (os.path.abspath(os.path.join(a.session, f['file'])), d))
            fh.write("file '%s'\n" % os.path.abspath(os.path.join(a.session, frames[-1]['file'])))
        v = views.get(cue); crop = 'crop=%d:%d:%d:%d,' % (round(v[2] * k), round(v[2] * k * H / W), round(v[0] * k), round(v[1] * k)) if v else ''
        vf = '%sscale=%d:%d:flags=lanczos,fps=%d,tpad=stop_mode=clone:stop=-1,trim=end_frame=%d,format=yuv420p' % (crop, W, H, a.fps, count)        # exactly `count` frames, as cut.py does
        r = subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-vf', vf, '-c:v', 'libx264', '-preset', 'medium', '-crf', a.crf, '-colorspace', 'bt709', '-color_range', 'tv', part])
        if r.returncode: sys.exit('ffmpeg failed on cue %s' % cue)
        parts.append(part); print('%-14s %6.2f s  %4d pictures%s%s' % (cue, count / a.fps, len(frames), '  view %s' % v if v else '', '  (fitted from %.2f s)' % sum(f['dur'] for f in frames) if cue in want else ''), flush=True)
    lst = os.path.join(tmp, 'all.txt')
    with open(lst, 'w') as fh: fh.write(''.join("file '%s'\n" % p for p in parts))
    r = subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', '-movflags', '+faststart', a.out])
    if r.returncode: sys.exit('ffmpeg could not join the cues')
    print('wrote', a.out)


if __name__ == '__main__':
    main()
