"""Puts the added background behind him, frame by frame.

  python3 comp.py <variant> <graded video> <matte .npy> <out video> [--zoom-from N] [--frames a,b,c --stills-prefix fr/x_]

Per frame, in linear light:   room' = room x (1 - A) + C + ADD        (objects over the room, then the added light)
                              out   = frame x matte + room' x (1 - matte) + a faint spill of the new light on his outline
Frames from --zoom-from on are the pushed-in framing the cut uses on every second camera line (8%, as in cut.py), so the layers
are moved the same way.
"""
import argparse, subprocess
import numpy as np, cv2

W, H = 1920, 1080
ZOOM = 1.08; ZX = (W - W / ZOOM) / 2; ZY = (H - H / ZOOM) * 0.12       # the crop cut.py takes before scaling back up

def zoomed(x):
    M = np.float32([[ZOOM, 0, -ZX * ZOOM], [0, ZOOM, -ZY * ZOOM]])
    return cv2.warpAffine(x, M, (W, H), flags=cv2.INTER_LINEAR)

def load(variant):
    d = np.load('static_%s.npz' % variant); s = {k: d[k].astype(np.float32) for k in d.files}
    return s, {k: zoomed(v) for k, v in s.items()}

LIN = (np.arange(256, dtype=np.float32) / 255.0) ** 2.2
def to_u8(x):
    return (np.clip(x, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)

def composite(frame, alpha, s, rng=None):
    f = LIN[frame]; a = alpha[..., None]
    room = f * (1 - s['A'][..., None]) + s['C'] + s['ADD']
    edge = alpha * (1 - cv2.GaussianBlur(alpha, (0, 0), 9))            # a thin band just inside his outline
    out = f * a + room * (1 - a) + (edge * 1.1)[..., None] * s['WRAP']
    if rng is not None:                                                # a little grain on the new parts so they are not cleaner than the footage
        cover = np.clip(s['A'] + s['ADD'].max(axis=-1) * 4, 0, 1) * (1 - alpha)
        out = out * (1 + (rng.standard_normal((H // 2, W // 2)).astype(np.float32) * 0.035).repeat(2, 0).repeat(2, 1) * cover)[..., None]
    return to_u8(out)

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('variant'); ap.add_argument('video'); ap.add_argument('matte'); ap.add_argument('out')
    ap.add_argument('--zoom-from', type=int, default=10 ** 9); ap.add_argument('--frames', default=''); ap.add_argument('--stills-prefix', default='')
    a = ap.parse_args()
    plain, zm = load(a.variant); m = np.load(a.matte, mmap_mode='r'); n = m.shape[0]; rng = np.random.default_rng(3)
    want = set(int(v) for v in a.frames.split(',')) if a.frames else None
    src = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', a.video, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    enc = None
    if not want:
        enc = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', '30', '-i', '-',
                                '-vf', 'scale=out_color_matrix=bt709:out_range=limited,format=yuv420p', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '10',
                                '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-color_range', 'tv', a.out], stdin=subprocess.PIPE)
    for i in range(n):
        b = src.stdout.read(W * H * 3)
        if len(b) < W * H * 3: break
        if want is not None and i not in want: continue
        frame = np.frombuffer(b, np.uint8).reshape(H, W, 3); alpha = m[i].astype(np.float32) / 255
        out = composite(frame, alpha, zm if i >= a.zoom_from else plain, rng)
        if want is not None: cv2.imwrite('%s%d.png' % (a.stills_prefix, i), cv2.cvtColor(out, cv2.COLOR_RGB2BGR))
        else: enc.stdin.write(out.tobytes())
        if i % 75 == 0: print('frame', i, flush=True)
    src.stdout.close(); src.wait()
    if enc: enc.stdin.close(); enc.wait()
