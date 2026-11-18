"""Voice clean-up in two strengths. A: lighter de-reverb. B: stronger de-reverb, plus quieter gaps.
Around it, the same in both: a rumble filter and a small low-mid cut."""
import numpy as np, lab
from scipy.signal import butter, sosfiltfilt, stft
from pedalboard import Pedalboard, HighpassFilter, PeakFilter, Compressor, NoiseGate

f32 = lambda v: v.astype(np.float32)[None, :]

def leveler(x, max_gain=4.0, win=0.4, amount=0.6):
    """Rides the level phrase by phrase (400 ms view), so quiet lines come up and loud ones down without changing the tone."""
    sos = butter(2, [150, 4000], 'bandpass', fs=lab.SR, output='sos'); xb = sosfiltfilt(sos, x)
    hop = int(lab.SR * 0.01); n = len(x) // hop
    p = (xb[:n * hop].reshape(n, hop) ** 2).mean(axis=1)
    k = int(win / 0.01); L = 10 * np.log10(np.convolve(p, np.ones(k) / k, mode='same') + 1e-12)
    active = L > np.percentile(L, 90) - 18
    g = np.clip((np.median(L[active]) - L) * amount, -max_gain, max_gain)
    last = 0.0
    for i in range(n):                                   # hold the gain through pauses instead of pumping the room up
        if active[i]: last = g[i]
        else: g[i] = last
    k2 = 30; g = np.convolve(np.pad(g, k2, mode='edge'), np.ones(k2) / k2, mode='same')[k2:-k2]
    gs = np.interp(np.arange(len(x)), np.arange(n) * hop + hop / 2, g)
    return x * 10 ** (gs / 20)

def clean(x, strength):
    w = lab.wpe_dereverb(x, taps=20, delay=3, iterations=3)
    y = lab.suppress_late(w, t60=0.5, floor_db=-10, over=1.0) if strength == 'A' else lab.suppress_late(w, t60=0.6, floor_db=-18, over=1.5)
    chain = [HighpassFilter(80), PeakFilter(300, gain_db=-2.0, q=1.0)]
    if strength == 'B': chain.append(NoiseGate(threshold_db=-45, ratio=2.0, attack_ms=2, release_ms=140))
    y = Pedalboard(chain)(f32(y), lab.SR)[0].astype(np.float64)
    # No compressor and no leveller: in tests each lifted the 4-16 kHz range by 3-5 dB (sharper s sounds), which can't be judged
    # without listening, and the takes are already even (0.8 dB spread between phrases).
    return y

def speech_rms_db(x):
    db, _ = lab.env_db(x); act = db > np.percentile(db, 90) - 20
    return 10 * np.log10(np.mean(10 ** (db[act] / 10)))

def match(x, ref_db):
    """Plain gain so the speech sits at the same level as the reference. Peaks are caught later, in the final loudness pass."""
    return x * 10 ** ((ref_db - speech_rms_db(x)) / 20)

def speech_bands(x):
    """Level per octave, counted only while speech is present."""
    f, _, Z = stft(x, lab.SR, nperseg=4096, noverlap=2048)
    P = np.abs(Z) ** 2; tot = 10 * np.log10(P.sum(axis=0) + 1e-20); act = tot > np.percentile(tot, 90) - 20
    p = P[:, act].mean(axis=1)
    bands = [(60, 120), (120, 250), (250, 500), (500, 1000), (1000, 2000), (2000, 4000), (4000, 8000), (8000, 16000)]
    return bands, np.array([10 * np.log10(p[(f >= a) & (f < b)].sum() + 1e-20) for a, b in bands])

def phrase_spread(x):
    """How much the level differs from one 3-second stretch of speech to the next (standard deviation, dB)."""
    db, hop = lab.env_db(x); n = int(3 / hop); thr = np.percentile(db, 90) - 20; lv = []
    for i in range(0, len(db) - n, n):
        s = db[i:i + n]; a = s[s > thr]
        if len(a) > n * 0.3: lv.append(10 * np.log10(np.mean(10 ** (a / 10))))
    return float(np.std(lv))

if __name__ == '__main__':
    import sys, time
    secs = float(sys.argv[1]) if len(sys.argv) > 1 else 75
    x = lab.load('full_raw.wav')[:int(lab.SR * secs)]
    ref = speech_rms_db(x)
    lab.report('untreated', x); print('   level spread between phrases %.2f dB' % phrase_spread(x))
    b0 = speech_bands(x)[1]
    for s in 'AB':
        t = time.time(); y = match(clean(x, s), ref)
        lab.report('version ' + s, y)
        bands, b1 = speech_bands(y)
        print('   tone change while speaking, by octave (dB):', ' '.join('%d:%+.1f' % (a, v) for (a, _), v in zip(bands, b1 - b0)),
              '| phrase spread %.2f dB | peak %.1f dBFS | %.0fs' % (phrase_spread(y), 20 * np.log10(np.abs(y).max()), time.time() - t))
        lab.save('v%s_%ds.wav' % (s, secs), y * 0.7)
    lab.save('v0_%ds.wav' % secs, x * 0.7)
