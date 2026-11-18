"""Person matte for each frame, with Robust Video Matting (ONNX, CPU).

  python3 matte.py <video> <first frame> <count> <out .npy> [--model resnet50|mobilenetv3] [--gamma 0.6] [--reset-at N ...]

The model keeps a memory from frame to frame (steadier edges). The memory is cleared at each cut (--reset-at, frame numbers
counted from <first frame>) and warmed up on the first frame of each stretch.
Output: uint8 array (count, 1080, 1920), 255 = person.
"""
import argparse, os, subprocess, sys, time
import numpy as np, onnxruntime as ort

W, H = 1920, 1080

def frames(video, first, count):
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', video, '-vf', 'select=gte(n\\,%d)' % first, '-vsync', '0', '-frames:v', str(count),
                          '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    for _ in range(count):
        b = p.stdout.read(W * H * 3)
        if len(b) < W * H * 3: break
        yield np.frombuffer(b, np.uint8).reshape(H, W, 3)
    p.stdout.close(); p.wait()

class Matter:
    def __init__(self, model='mobilenetv3', ratio=0.25, gamma=1.0):
        so = ort.SessionOptions(); so.intra_op_num_threads = 2
        self.s = ort.InferenceSession(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'models', 'rvm_%s_fp32.onnx' % model), so, providers=['CPUExecutionProvider'])
        self.ratio = np.array([ratio], np.float32); self.gamma = gamma; self.reset()
    def reset(self):
        self.rec = [np.zeros((1, 1, 1, 1), np.float32)] * 4
    def __call__(self, rgb):
        x = (rgb.astype(np.float32) / 255.0) ** self.gamma            # gamma < 1 lifts a dark room so the outline is easier to find
        x = x.transpose(2, 0, 1)[None]
        fgr, pha, *self.rec = self.s.run(None, {'src': x, 'r1i': self.rec[0], 'r2i': self.rec[1], 'r3i': self.rec[2], 'r4i': self.rec[3],
                                                'downsample_ratio': self.ratio})
        return pha[0, 0]

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('video'); ap.add_argument('first', type=int); ap.add_argument('count', type=int); ap.add_argument('out')
    ap.add_argument('--model', default='mobilenetv3'); ap.add_argument('--gamma', type=float, default=1.0); ap.add_argument('--ratio', type=float, default=0.25)
    ap.add_argument('--reset-at', type=int, nargs='*', default=[])
    a = ap.parse_args()
    m = Matter(a.model, a.ratio, a.gamma); out = np.lib.format.open_memmap(a.out, mode='w+', dtype=np.uint8, shape=(a.count, H, W)); t = time.time()
    for i, f in enumerate(frames(a.video, a.first, a.count)):
        if i == 0 or i in a.reset_at:
            m.reset()
            for _ in range(8): m(f)                                   # warm the memory up on the first frame of the stretch
        out[i] = np.clip(m(f) * 255 + 0.5, 0, 255).astype(np.uint8)
        if i % 50 == 0: print('frame %d  %.1f fps' % (i, (i + 1) / (time.time() - t)), flush=True)
    out.flush(); print('done: %d frames in %.0f s' % (a.count, time.time() - t))
