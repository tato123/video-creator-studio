#!/usr/bin/env python3
"""A watch-through of the whole script with the guide voice: every line's guide in order, the coding session re-timed so
each cue lasts as long as its line, and a plain card for lines whose graphic is not designed yet.

    python3 watchthrough.py <guides folder> <filmed session folder> <out.mp4> [takes folder]      (run from the repository root)

With a takes folder, an on-camera line that has a chosen take uses it (picture and voice, trimmed to the speech, level
matched to the guides); the first cut from camera to the editor is a short cross-fade.
"""
import array, json, os, subprocess, sys, tempfile, wave
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, '.')
from studiolib import project, script

GAP, FPS, RATE = 0.3, 30, 44100
CARDS = {'b01-p1': 'Agents think in streams.\nFront ends get one response.', 'b01-p2': 'AG-UI\n+ Effect 4.1.3', 'b02-p1': 'AG-UI\nAgent–User Interaction protocol\nopen · event-based',
         'b02-p2': 'MCP    agent → tools\nA2A    agent → agent\nAG-UI  agent → human', 'b02-p3': 'RUN_STARTED\nTEXT_MESSAGE_CONTENT\nTOOL_CALL_START\nTOOL_CALL_RESULT\nRUN_FINISHED',
         'b03-p1': 'effect/ai  (experimental)\nAgUiSchema · AgUi · AgUiServer', 'b06-p1': 'One agent.\nReact · terminal · Slack', 'b06-p2': 'Experimental.\nYour agents just learned to talk to people.'}
guides, session, out = sys.argv[1:4]; takes = sys.argv[4] if len(sys.argv) > 4 else None; FADE = 10      # frames
picks = json.load(open(os.path.join(takes, 'takes.json'))).get('picks', {}) if takes else {}
def level(path, extra=()):
    r = subprocess.run(['ffmpeg', '-v', 'info', *extra, '-i', path, '-vn', '-af', 'volumedetect', '-f', 'null', '-'], capture_output=True, text=True).stderr
    return float(r.split('mean_volume:')[1].split('dB')[0])
def speech(path):
    """Where the talking starts and stops in a take, from its silences."""
    r = subprocess.run(['ffmpeg', '-v', 'info', '-i', path, '-vn', '-af', 'silencedetect=noise=-34dB:d=0.3', '-f', 'null', '-'], capture_output=True, text=True).stderr
    starts = [float(x.split()[0]) for x in r.split('silence_start: ')[1:]]; ends = [float(x.split()[0]) for x in r.split('silence_end: ')[1:]]
    h, m, sec = r.split('time=')[-1].split()[0].split(':'); dur = int(h) * 3600 + int(m) * 60 + float(sec)          # recorder files carry no length of their own
    a = ends[0] if starts and starts[0] < 0.6 and ends else 0.0; b = starts[-1] if starts and (len(ends) < len(starts) or ends[-1] > dur - 0.3) else dur
    return max(0, a - 0.12), b + 0.2
here0 = None; here = os.path.dirname(os.path.abspath(__file__));
if os.path.exists(os.path.join(here, 'coding.callouts.json')):          # highlights are drawn into a copy of the session first
    marked = tempfile.mkdtemp(prefix='marked-'); subprocess.run([sys.executable, 'visuals/callouts.py', session, os.path.join(here, 'coding.callouts.json'), marked], check=True); session = marked
p = project.load(os.path.dirname(here)); data = script.build(p)[0]; tmp = tempfile.mkdtemp(prefix='watch-')
font = lambda size, mono=False: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans%s-Bold.ttf' % ('Mono' if mono else ''), size)

audio = array.array('h'); slots = []                    # (line id, cue or None, frames)
for b in data['beats']:
    for x in b['pieces']:
        take = os.path.join(takes, picks[x['id']] + '.webm') if x['kind'] == 'camera' and x['id'] in picks else None
        if take:
            t0, t1 = speech(take); ref = level(os.path.join(guides, x['id'] + '.wav')); gain = ref - level(take, ('-ss', '%.3f' % t0, '-t', '%.3f' % (t1 - t0)))
            raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', '%.3f' % t0, '-t', '%.3f' % (t1 - t0), '-i', take, '-vn', '-af', 'volume=%.2fdB,alimiter=limit=0.84' % gain, '-ac', '1', '-ar', str(RATE), '-f', 's16le', '-'], capture_output=True).stdout
            seg = array.array('h'); seg.frombytes(raw[:len(raw) // 2 * 2]); print('  %s: take %s, speech %.2f to %.2f s, level %+.1f dB' % (x['id'], picks[x['id']], t0, t1, gain))
        else:
          with wave.open(os.path.join(guides, x['id'] + '.wav')) as w: seg = array.array('h'); seg.frombytes(w.readframes(w.getnframes()))
        start = len(audio) / RATE; audio.extend(seg); audio.extend(array.array('h', bytes(2 * int(GAP * RATE)))); end = len(audio) / RATE
        slots.append((x['id'], ('take', take, t0) if take else x['frame'].split(':', 1)[1] if x['frame'].startswith('coding:') else None, round(end * FPS) - round(start * FPS)))
with wave.open(os.path.join(tmp, 'voice.wav'), 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(audio.tobytes())

def card(line, frames, path):
    im = Image.new('RGB', (1920, 1080), (14, 16, 20)); d = ImageDraw.Draw(im); text = CARDS.get(line, line); mono = '→' in text or '_' in text; f = font(64 if mono else 84, mono)
    box = d.multiline_textbbox((0, 0), text, font=f, spacing=28); d.multiline_text(((1920 - box[2]) / 2, (1080 - box[3]) / 2), text, font=f, fill=(233, 235, 239), spacing=28, align='left' if mono else 'center')
    d.text((60, 1000), 'placeholder card · graphic not designed yet', font=font(26), fill=(102, 112, 128)); png = path + '.png'; im.save(png)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-loop', '1', '-framerate', str(FPS), '-i', png, '-frames:v', str(frames), '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_range', 'tv', path], check=True)

parts, i, cam_parts, tail_at, tail_lead = [], 0, 0, 0, False
while i < len(slots):
    line, cue, frames = slots[i]; part = os.path.join(tmp, '%02d.mov' % len(parts))
    if cue is None: card(line, frames, part); i += 1
    elif isinstance(cue, tuple):                        # his own take; the last one before the editor runs on a little for the cross-fade
        last = i + 1 < len(slots) and not isinstance(slots[i + 1][1], tuple); n = frames + (FADE // 2 if last else 0)
        first = cam_parts and i > 0 and not isinstance(slots[i - 1][1], tuple); lead = FADE // 2 / FPS if first and cue[2] >= FADE // 2 / FPS else 0          # a closing take starts a little early, for the fade in
        if first: tail_at, tail_lead = len(parts), bool(lead); n += FADE // 2 if lead else 0
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', '%.3f' % (cue[2] - lead), '-i', cue[1], '-an', '-vf', 'fps=%d,scale=1920:1080:flags=lanczos,tpad=stop_mode=clone:stop=-1,trim=end_frame=%d,format=yuv420p' % (FPS, n), '-c:v', 'libx264', '-crf', '16', '-colorspace', 'bt709', '-color_range', 'tv', part], check=True); i += 1
        if last: cam_parts = len(parts) + 1
    else:                                               # a run of coding lines: one assemble call, each cue fitted to its line
        fit = {}
        while i < len(slots) and slots[i][1] and not isinstance(slots[i][1], tuple): fit[slots[i][1]] = slots[i][2] / FPS; i += 1
        json.dump(fit, open(os.path.join(tmp, 'fit.json'), 'w'))
        subprocess.run([sys.executable, 'visuals/assemble.py', session, '--views', os.path.join(here, 'coding.views.json'), '--fit', os.path.join(tmp, 'fit.json'), '--even', '--only-fitted', '--out', part], check=True, stdout=subprocess.DEVNULL)
    parts.append(part)
def join(items, name):
    lst = os.path.join(tmp, name + '.txt'); open(lst, 'w').write(''.join("file '%s'\n" % x for x in items)); o = os.path.join(tmp, name + '.mov')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', o], check=True); return o
if cam_parts:                                           # camera opening, then a cross-fade centred on the cut so the sound stays in step
    A, B = join(parts[:cam_parts], 'A'), join(parts[cam_parts:], 'B'); na = sum(s[2] for s in slots[:cam_parts]); X = os.path.join(tmp, 'X.mov')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', A, '-i', B, '-filter_complex', '[1:v]tpad=start_mode=clone:start=%d[b];[0:v][b]xfade=transition=fade:duration=%.4f:offset=%.4f,format=yuv420p' % (FADE // 2, FADE / FPS, (na - FADE // 2) / FPS), '-c:v', 'libx264', '-crf', '16', '-colorspace', 'bt709', '-color_range', 'tv', X], check=True)
    if tail_at and tail_lead:                           # and the same into the closing takes
        Bm, C = join(parts[cam_parts:tail_at], 'Bm'), join(parts[tail_at:], 'C'); nm = sum(s[2] for s in slots if not isinstance(s[1], tuple))          # everything between the opening and closing takes; X1, X2 = os.path.join(tmp, 'X1.mov'), os.path.join(tmp, 'X2.mov')
        X1, X2 = os.path.join(tmp, 'X1.mov'), os.path.join(tmp, 'X2.mov')
        enc = ['-c:v', 'libx264', '-crf', '16', '-colorspace', 'bt709', '-color_range', 'tv']
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', A, '-i', Bm, '-filter_complex', '[1:v]tpad=start_mode=clone:start=%d[b];[0:v][b]xfade=transition=fade:duration=%.4f:offset=%.4f,format=yuv420p' % (FADE // 2, FADE / FPS, (na - FADE // 2) / FPS), *enc, X1], check=True)
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', X1, '-i', C, '-filter_complex', '[0:v]tpad=stop_mode=clone:stop=%d[a];[a][1:v]xfade=transition=fade:duration=%.4f:offset=%.4f,format=yuv420p' % (FADE // 2, FADE / FPS, (na + nm - FADE // 2) / FPS), *enc, X2], check=True); X = X2
    parts = [X]
with open(os.path.join(tmp, 'all.txt'), 'w') as fh: fh.write(''.join("file '%s'\n" % x for x in parts))
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', os.path.join(tmp, 'all.txt'), '-i', os.path.join(tmp, 'voice.wav'), '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ac', '2', '-shortest', '-movflags', '+faststart', out], check=True)
print('%d lines, %d frames of picture, %.1f s of voice -> %s' % (len(slots), sum(s[2] for s in slots), len(audio) / RATE, out))
for l, c, f in slots: print('  %-7s %-12s %5.1f s' % (l, 'camera' if isinstance(c, tuple) else c or 'card', f / FPS))
