"""Builds the colour grade as a 3D LUT (.cube), in two strengths. Input and output are ordinary Rec.709 video RGB."""
import numpy as np
from scipy.interpolate import PchipInterpolator

LOOKS = {
    # tone curve points (in -> out), saturation, tint added to shadows, tint added to highlights, red and green trims on lit areas
    'A': dict(curve=[(0, 0), (0.02, 0.022), (0.05, 0.06), (0.10, 0.13), (0.20, 0.28), (0.35, 0.49), (0.50, 0.67), (0.65, 0.82), (0.80, 0.93), (1, 1)],
              sat=1.08, shadow=(-0.003, 0.003, 0.010), high=(0.006, 0.002, -0.008), red=0.97, green=1.03),
    'B': dict(curve=[(0, 0), (0.02, 0.018), (0.05, 0.055), (0.10, 0.13), (0.20, 0.30), (0.35, 0.53), (0.50, 0.72), (0.65, 0.87), (0.80, 0.955), (1, 1)],
              sat=1.16, shadow=(-0.006, 0.004, 0.016), high=(0.010, 0.003, -0.012), red=0.965, green=1.035),
    # Look A with a cooler white balance on the lit areas (his key light was orange; the dark neutrals -- shirt, microphone -- were already neutral,
    # so the correction is tied to brightness instead of applied everywhere). A2 = a little cooler, A3 = cooler still.
    'A2': dict(curve=[(0, 0), (0.02, 0.022), (0.05, 0.06), (0.10, 0.13), (0.20, 0.28), (0.35, 0.49), (0.50, 0.67), (0.65, 0.82), (0.80, 0.93), (1, 1)],
               sat=1.08, shadow=(-0.003, 0.003, 0.010), high=(0, 0, 0), red=0.975, green=1.0, blue=1.10),
    'A3': dict(curve=[(0, 0), (0.02, 0.022), (0.05, 0.06), (0.10, 0.13), (0.20, 0.28), (0.35, 0.49), (0.50, 0.67), (0.65, 0.82), (0.80, 0.93), (1, 1)],
               sat=1.08, shadow=(-0.003, 0.003, 0.010), high=(0, 0, 0), red=0.955, green=1.0, blue=1.17),
}
W = np.array([0.2126, 0.7152, 0.0722])

def grade(rgb, look):
    L = LOOKS[look]; rgb = np.asarray(rgb, dtype=np.float64)
    Y = rgb @ W
    xs, ys = zip(*L['curve']); Yc = PchipInterpolator(xs, ys)(np.clip(Y, 0, 1))
    out = rgb * (Yc / np.maximum(Y, 1e-4))[..., None]                 # exposure and contrast on brightness only, so hues hold
    lit = np.clip((Yc - 0.12) / 0.25, 0, 1)                           # only where the key light falls: face, door
    for c, k in enumerate(('red', 'green', 'blue')): out[..., c] *= 1 + (L.get(k, 1.0) - 1) * lit   # white balance of the lit areas
    sh = np.clip(1 - Yc / 0.25, 0, 1) ** 1.5; hi = np.clip((Yc - 0.45) / 0.4, 0, 1)
    out = out + sh[..., None] * np.array(L['shadow']) + hi[..., None] * np.array(L['high'])   # cool shadows, warm highlights
    Y2 = (out @ W)[..., None]
    chroma = (out.max(axis=-1) - out.min(axis=-1)) / np.maximum(out.max(axis=-1), 1e-4)
    out = Y2 + (out - Y2) * (1 + (L['sat'] - 1) * (1 - 0.6 * np.clip(chroma, 0, 1)))[..., None]   # lifts muted colours more than strong ones
    return np.clip(out, 0, 1)

def write_cube(path, look, n=33):
    g = np.linspace(0, 1, n)
    b, gg, r = np.meshgrid(g, g, g, indexing='ij')                    # .cube order: red changes fastest
    out = grade(np.stack([r, gg, b], axis=-1).reshape(-1, 3), look)
    with open(path, 'w') as fh:
        fh.write('TITLE "Code Mode video - look %s"\nLUT_3D_SIZE %d\nDOMAIN_MIN 0.0 0.0 0.0\nDOMAIN_MAX 1.0 1.0 1.0\n' % (look, n))
        fh.write('\n'.join('%.6f %.6f %.6f' % tuple(v) for v in out) + '\n')

if __name__ == '__main__':
    for k in LOOKS: write_cube('look_%s.cube' % k, k); print('wrote look_%s.cube' % k)
    # identity LUT, to check the colour round trip changes nothing
    n = 17; g = np.linspace(0, 1, n); b, gg, r = np.meshgrid(g, g, g, indexing='ij')
    open('identity.cube', 'w').write('LUT_3D_SIZE %d\n' % n + '\n'.join('%.6f %.6f %.6f' % t for t in zip(r.ravel(), gg.ravel(), b.ravel())) + '\n')
