#!/usr/bin/env python3
"""Cuts the video from the edit plan: camera lines from their takes, animated graphics under the voice-over lines.

    studio cut --out cut-1.mp4 [--no-punch] [--only b01,b02]

A finished version (graded camera lines, cleaned sound), leaving the first cut's parts untouched:

    studio looks && studio sound
    studio cut --out cut-2.mp4 --look A2 --parts parts2 --reuse-from parts --joined joined2.mov --sound B

  --out         file name; a bare name goes into the project's out folder

  --look        a look name (A2 -> work/polish/look_A2.cube) or a .cube file; applied to camera lines only, with a light denoise before it and a light sharpen after
  --parts       folder for the per-line parts (default: parts)
  --reuse-from  take the graphics parts from this folder as they are (hard link) instead of encoding them again
  --joined      name of the joined intermediate (default: joined.mov)
  --sound       a strength (B -> work/polish/voice_B.wav) or a finished 48 kHz wav as long as the joined video; replaces the built-in loudness pass
"""
import argparse, json, os, subprocess, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from studiolib import project

P = project.current()
HERE = P.edit                 # plan.json, the parts, the graphics clips and the joined file all live in the project's edit folder
TAKES = P.takes
W, H, FPS = 1920, 1080, 30
VENC = ['-c:v', 'libx264', '-crf', '19', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-r', str(FPS), '-g', '60']
ZOOM = 1.08


def run(cmd, capture=False):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if r.returncode:
        sys.exit('ffmpeg failed:\n' + ' '.join(cmd) + '\n' + r.stderr[-1500:])
    return r.stderr if capture else None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); ap.add_argument('--no-punch', action='store_true'); ap.add_argument('--only', default=''); ap.add_argument('--redo', default='', help='with existing parts: re-encode only these line ids')
    ap.add_argument('--look', default=''); ap.add_argument('--parts', default='parts'); ap.add_argument('--reuse-from', default=''); ap.add_argument('--joined', default='joined.mov'); ap.add_argument('--sound', default='')
    a = ap.parse_args()
    if not os.path.dirname(a.out): os.makedirs(P.out, exist_ok=True); a.out = os.path.join(P.out, a.out)
    if a.look and not os.path.exists(a.look): a.look = P.path('work', 'polish', 'look_%s.cube' % a.look)
    if a.sound and not os.path.exists(a.sound): a.sound = P.path('work', 'polish', 'voice_%s.wav' % a.sound)
    for f in (a.look, a.sound):
        if f and not os.path.exists(f): sys.exit('Not found: %s (run "studio looks" / "studio sound" first)' % f)
    plan = json.load(open(os.path.join(HERE, 'plan.json')))
    if a.only: plan = [q for q in plan if q['id'][:3] in a.only.split(',')]
    parts_dir = os.path.join(HERE, a.parts); os.makedirs(parts_dir, exist_ok=True)
    if a.look:
        look = os.path.abspath(a.look)
        # the look is applied in full-range RGB at 16 bits; the take is Rec.709 video range, and so is the result
        grade_in = 'hqdn3d=1.2:1.2:4:4,scale=in_color_matrix=bt709:in_range=limited:out_range=full,format=gbrp16le,lut3d=file=%s:interp=tetrahedral,' % look
        grade_out = 'scale=%d:%d:flags=lanczos:out_color_matrix=bt709:out_range=limited:sws_dither=bayer,format=yuv420p,unsharp=5:5:0.5:5:5:0.0' % (W, H)
    else:
        grade_in, grade_out = '', 'scale=%d:%d:flags=lanczos,format=yuv420p' % (W, H)
    names, punch = [], False
    for i, q in enumerate(plan):
        n = q['frames']; d = n / FPS; cin = q['cut_in']
        src = os.path.join(TAKES, q['file'])
        # the second and fourth camera lines in a row are pushed in slightly, so cuts between takes read as cuts
        punch = (not punch) if (q['kind'] == 'camera' and i and plan[i - 1]['kind'] == 'camera') else False
        audio = ('[%%d:a]atrim=start=%.3f:end=%.3f,asetpts=PTS-STARTPTS,highpass=f=70,afade=t=in:st=0:d=0.03,afade=t=out:st=%.3f:d=0.05,'
                 'aresample=48000,aformat=sample_fmts=s16:channel_layouts=stereo,apad=whole_len=%d,atrim=end_sample=%d[a]') % (cin, cin + d + 0.02, max(0, d - 0.05), n * 1600, n * 1600)
        final = os.path.join(parts_dir, '%02d_%s.mov' % (i, q['id'])); tmp = final.replace('.mov', '.tmp.mov')
        if a.redo and q['id'] not in a.redo.split(',') and os.path.exists(final): names.append(final); continue
        if a.reuse_from and q['kind'] != 'camera':
            old = os.path.join(HERE, a.reuse_from, os.path.basename(final))
            if os.path.exists(old):
                if os.path.exists(final): os.remove(final)
                os.link(old, final); names.append(final); print('%2d %-7s %-6s %5.2fs  reused' % (i, q['id'], q['kind'], d), flush=True); continue
        if q['kind'] == 'camera':
            z = ZOOM if (punch and not a.no_punch) else 1.0
            crop = ('crop=iw/%.3f:ih/%.3f:(iw-iw/%.3f)/2:(ih-ih/%.3f)*0.12,' % (z, z, z, z)) if z > 1 else ''
            fc = ('[0:v]trim=start=%.3f:end=%.3f,setpts=PTS-STARTPTS,fps=%d,trim=end_frame=%d,setpts=PTS-STARTPTS,%s%s%s[v];' % (cin, cin + d + 0.3, FPS, n, grade_in, crop, grade_out)) + audio % 0
            cmd = ['ffmpeg', '-y', '-v', 'error', '-i', src, '-filter_complex', fc]
        else:
            clip = os.path.join(HERE, 'clips', q['id'] + '.mp4')
            fc = ('[0:v]fps=%d,format=yuv420p,tpad=stop_mode=clone:stop_duration=90,trim=end_frame=%d,setpts=PTS-STARTPTS[v];' % (FPS, n)) + audio % 1
            cmd = ['ffmpeg', '-y', '-v', 'error', '-i', clip, '-i', src, '-filter_complex', fc]
        # no -frames:v here: it stops the encode before the last audio is written; both filter chains end on exactly n frames instead
        tagged = ['-colorspace', 'bt709', '-color_range', 'tv'] if (a.look and q['kind'] == 'camera') else []   # the RGB round trip drops the take's colour tags
        run(cmd + ['-map', '[v]', '-map', '[a]'] + VENC + tagged + ['-c:a', 'pcm_s16le', tmp])
        os.rename(tmp, final); names.append(final)
        got_a = len(subprocess.run(['ffmpeg', '-v', 'error', '-i', final, '-vn', '-f', 's16le', '-ac', '2', '-ar', '48000', '-'], stdout=subprocess.PIPE).stdout) // 4
        got_v = int(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_packets', '-show_entries', 'stream=nb_read_packets', '-of', 'csv=p=0', final], stdout=subprocess.PIPE, text=True).stdout.strip())
        if got_v != n or got_a != n * 1600: sys.exit('part %s is off: %d frames (want %d), %d audio samples (want %d)' % (q['id'], got_v, n, got_a, n * 1600))
        print('%2d %-7s %-6s %5.2fs%s' % (i, q['id'], q['kind'], d, '  pushed in' if (q['kind'] == 'camera' and punch and not a.no_punch) else ''), flush=True)

    lst = os.path.join(parts_dir, 'list.txt'); open(lst, 'w').write(''.join("file '%s'\n" % n for n in names))
    joined = os.path.join(HERE, a.joined)
    run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', joined])
    if a.sound:
        tmp = a.out + '.tmp.mp4'
        run(['ffmpeg', '-y', '-v', 'error', '-i', joined, '-i', a.sound, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-af', 'aformat=channel_layouts=stereo',
             '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-shortest', '-movflags', '+faststart', tmp])
        os.rename(tmp, a.out); print('wrote', a.out, 'with sound from', a.sound, '%.2fs planned' % (sum(q['frames'] for q in plan) / FPS), flush=True); return
    # loudness: measure once, then apply one fixed gain so nothing pumps
    log = run(['ffmpeg', '-hide_banner', '-i', joined, '-vn', '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'], capture=True)
    m = json.loads(log[log.rindex('{'):log.rindex('}') + 1])
    ln = 'loudnorm=I=-16:TP=-1.5:LRA=11:measured_I=%s:measured_TP=%s:measured_LRA=%s:measured_thresh=%s:offset=%s:linear=true' % (
        m['input_i'], m['input_tp'], m['input_lra'], m['input_thresh'], m['target_offset'])
    tmp = a.out + '.tmp.mp4'
    run(['ffmpeg', '-y', '-v', 'error', '-i', joined, '-c:v', 'copy', '-af', 'aresample=async=1:first_pts=0,' + ln, '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-movflags', '+faststart', tmp])
    os.rename(tmp, a.out)
    print('measured loudness %s LUFS, peak %s dBTP -> -16 LUFS' % (m['input_i'], m['input_tp']))
    print('wrote', a.out, '%.2fs planned' % (sum(q['frames'] for q in plan) / FPS), flush=True)


if __name__ == '__main__':
    main()
