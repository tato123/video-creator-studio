"""Cleans the whole voice track with one strength and sets the loudness.

  python3 full.py <joined sound, mono 48 kHz wav> <plan.json> <out wav> [--strength B] [--lufs -16] [--ceiling -1.5]

1. De-reverberation (WPE) runs in blocks of about a minute, because it needs the whole block in memory at once. Blocks are split at
   joins between lines (pauses), each is processed with 2 s of extra sound on both sides, and neighbours are cross-faded over half a second.
2. The rest of the chain (late-reverb suppression, rumble filter, low-mid cut, and for B a gentle gate) runs over the whole track in one go.
3. One fixed gain brings the programme to the target loudness; a limiter holds the ceiling; the limiter's look-ahead delay is taken back out.

The result is written as stereo (the same signal on both sides), so nothing downstream has to convert channels.
"""
import argparse, json, re, subprocess, sys, time
import numpy as np
from scipy.io import wavfile
from scipy.signal import correlate
from pedalboard import Pedalboard, HighpassFilter, PeakFilter, NoiseGate
import lab

MARGIN, FADE, MIN_BLOCK = 2.0, 0.5, 55.0

def blocks(plan, total):
    cuts, last = [0.0], 0.0
    for q in plan:
        if q['at'] - last >= MIN_BLOCK: cuts.append(q['at']); last = q['at']
    if total - cuts[-1] < 25 and len(cuts) > 1: cuts.pop()
    return cuts + [total]

def dereverb(x, cuts):
    sr = lab.SR; out = np.zeros_like(x); wsum = np.zeros_like(x)
    for a, b in zip(cuts, cuts[1:]):
        i0, i1 = max(0, int((a - MARGIN) * sr)), min(len(x), int((b + MARGIN) * sr)); t = time.time()
        w = lab.wpe_dereverb(x[i0:i1], taps=20, delay=3, iterations=3)
        # weight: 1 inside the block, raised-cosine ramps centred on the block's two ends
        n = np.arange(i0, i1) / sr
        up = np.clip((n - (a - FADE / 2)) / FADE, 0, 1) if a > 0 else np.ones_like(n)
        dn = np.clip(((b + FADE / 2) - n) / FADE, 0, 1) if b < len(x) / sr - 1e-6 else np.ones_like(n)
        g = (0.5 - 0.5 * np.cos(np.pi * up)) * (0.5 - 0.5 * np.cos(np.pi * dn))
        out[i0:i1] += w * g; wsum[i0:i1] += g
        print('   block %.1f-%.1f s done in %.0f s' % (a, b, time.time() - t), flush=True)
    assert wsum.min() > 0.999 and wsum.max() < 1.001, 'cross-fade weights do not add up to 1'
    return out

def rest_of_chain(w, strength):
    y = lab.suppress_late(w, t60=0.5, floor_db=-10, over=1.0) if strength == 'A' else lab.suppress_late(w, t60=0.6, floor_db=-18, over=1.5)
    chain = [HighpassFilter(80), PeakFilter(300, gain_db=-2.0, q=1.0)]
    if strength == 'B': chain.append(NoiseGate(threshold_db=-45, ratio=2.0, attack_ms=2, release_ms=140))
    return Pedalboard(chain)(y.astype(np.float32)[None, :], lab.SR)[0].astype(np.float64)

def save_stereo(path, x):
    v = (np.clip(x, -1, 1) * 32767).astype(np.int16); wavfile.write(path, lab.SR, np.stack([v, v], axis=1))

def loudness(path):
    log = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-vn', '-af', 'ebur128=peak=true', '-f', 'null', '-'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
    s = log[log.rindex('Summary'):]
    return float(re.search(r'I:\s+(-?[\d.]+) LUFS', s).group(1)), float(re.search(r'Peak:\s+(-?[\d.]+) dBFS', s).group(1)), float(re.search(r'LRA:\s+(-?[\d.]+) LU', s).group(1))

def limit(x, ceiling_db, tmp):
    lim = 10 ** (ceiling_db / 20); save_stereo(tmp + '_pre.wav', x)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', tmp + '_pre.wav', '-af', 'alimiter=limit=%.4f:attack=5:release=60:level=disabled' % lim, '-ar', '48000', '-ac', '2', tmp + '_lim.wav'], check=True)
    z = lab.load(tmp + '_lim.wav')
    seg = slice(lab.SR * 5, lab.SR * 25); c = correlate(z[seg], x[seg], mode='full', method='fft'); lag = int(np.argmax(c)) - (seg.stop - seg.start - 1)
    if lag > 0: z = np.concatenate([z[lag:], np.zeros(lag)])
    z = z[:len(x)] if len(z) >= len(x) else np.concatenate([z, np.zeros(len(x) - len(z))])
    return z, lag, float(np.mean(np.abs(x) > lim)) * 100

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('src'); ap.add_argument('plan'); ap.add_argument('out')
    ap.add_argument('--strength', default='B'); ap.add_argument('--lufs', type=float, default=-16.0); ap.add_argument('--ceiling', type=float, default=-1.5)
    a = ap.parse_args()
    x = lab.load(a.src); plan = json.load(open(a.plan)); total = sum(q['frames'] for q in plan) / 30
    assert abs(len(x) / lab.SR - total) < 0.01, 'sound is %.3f s, plan is %.3f s' % (len(x) / lab.SR, total)
    cuts = blocks(plan, total); print('de-reverberation in %d blocks, split at' % (len(cuts) - 1), [round(c, 2) for c in cuts[1:-1]], flush=True)
    w = dereverb(x, cuts); np.save(a.out + '.wpe.npy', w.astype(np.float32))
    y = rest_of_chain(w, a.strength)
    tmp = a.out.replace('.wav', '')
    save_stereo(tmp + '_meas.wav', y * 0.5); I, _, _ = loudness(tmp + '_meas.wav'); I += 6.0206      # measured at half level so nothing clips in the file
    gain = a.lufs - I; y2 = y * 10 ** (gain / 20)
    peak = 20 * np.log10(np.abs(y2).max())
    z, lag, over = limit(y2, a.ceiling, tmp)
    save_stereo(a.out, z); I2, tp, lra = loudness(a.out)
    print('cleaned programme: %.2f LUFS -> gain %+.2f dB; peak before limiter %.2f dBFS, %.4f%% of samples over the ceiling; limiter delay removed: %d samples'
          % (I, gain, peak, over, lag))
    print('result: %.2f LUFS, true peak %.2f dBTP, loudness range %.1f LU, %d samples (%.3f s)' % (I2, tp, lra, len(z), len(z) / lab.SR))
