"""Room-sound measurements and clean-up steps for the voice track (all offline, numpy/scipy)."""
import numpy as np
from scipy.io import wavfile
from scipy.signal import stft, istft, butter, sosfiltfilt

SR = 48000

def load(path):
    sr, x = wavfile.read(path); assert sr == SR
    x = x.astype(np.float64) / 32768.0
    return x if x.ndim == 1 else x.mean(axis=1)

def save(path, x):
    wavfile.write(path, SR, (np.clip(x, -1, 1) * 32767).astype(np.int16))

def env_db(x, hop=0.005, win=0.010):
    n, w = int(SR * hop), int(SR * win)
    m = (len(x) - w) // n
    idx = np.arange(m)[:, None] * n + np.arange(w)[None, :]
    return 10 * np.log10((x[idx] ** 2).mean(axis=1) + 1e-12), hop

def decay_stats(x):
    """After each place where speech stops, how fast does the level fall?  Returns per-offset decay times and tail levels."""
    db, hop = env_db(x)
    sp = np.percentile(db, 90)                      # speech level
    lo = np.percentile(db, 5)                       # room floor
    k = lambda s: int(s / hop)
    t60, tail, when = [], [], []
    i = k(0.3)
    while i < len(db) - k(0.6):
        pre = db[i - k(0.08):i].mean()
        # an offset: loud just before, and at least 25 dB lower somewhere in the next 0.5 s, with no new speech for 0.3 s
        if pre > sp - 8 and db[i:i + k(0.30)].max() < pre - 3 and db[i + k(0.15):i + k(0.30)].mean() < pre - 22:
            seg = db[i:i + k(0.45)]
            a = np.argmax(seg < pre - 5); b = np.argmax(seg < pre - 25)
            if b > a + 2:
                t = np.arange(a, b) * hop; slope = np.polyfit(t, seg[a:b], 1)[0]         # dB per second
                if slope < -20:
                    t60.append(-60 / slope); when.append(i * hop)
                    tail.append(db[i + k(0.08):i + k(0.25)].mean() - pre)                 # level 80-250 ms after the stop, relative to speech
            i += k(0.35)
        else:
            i += 1
    return np.array(t60), np.array(tail), np.array(when), sp, lo

def report(name, x):
    t60, tail, when, sp, lo = decay_stats(x)
    q = np.percentile(t60, [25, 50]) if len(t60) else [np.nan, np.nan]
    print('%-26s stops found %3d | decay time: quickest quarter %.2fs, median %.2fs | level 80-250 ms after a stop: %.1f dB below speech | floor %.0f dB, speech %.0f dB'
          % (name, len(t60), q[0], q[1], -np.median(tail) if len(tail) else np.nan, lo, sp))
    return dict(n=len(t60), t60_q25=float(q[0]), t60_med=float(q[1]), tail=float(np.median(tail)) if len(tail) else None)

def band_levels(x):
    f, _, Z = stft(x, SR, nperseg=4096, noverlap=2048)
    p = (np.abs(Z) ** 2).mean(axis=1)
    bands = [(60, 120), (120, 250), (250, 500), (500, 1000), (1000, 2000), (2000, 4000), (4000, 8000), (8000, 16000)]
    lv = [10 * np.log10(p[(f >= a) & (f < b)].sum() + 1e-20) for a, b in bands]
    return bands, np.array(lv) - max(lv)

if __name__ == '__main__':
    x = load('full_raw.wav')
    print('length %.1fs' % (len(x) / SR))
    report('cut 1 audio (untreated)', x)
    bands, lv = band_levels(x)
    print('spectrum by octave, relative to the strongest band:', ' '.join('%d-%d:%+.0f' % (a, b, v) for (a, b), v in zip(bands, lv)))


# ------------------------------------------------------------------ clean-up steps
def wpe_dereverb(x, taps=20, delay=3, iterations=3, nper=2048, hop=512):
    """Weighted prediction error de-reverberation: predicts the late echo of each frequency from its own past and removes it."""
    from nara_wpe.wpe import wpe
    from nara_wpe.utils import stft as nstft, istft as nistft
    Y = nstft(x[None, :], size=nper, shift=hop).transpose(2, 0, 1)          # (freq, channel, time)
    Z = wpe(Y, taps=taps, delay=delay, iterations=iterations, statistics_mode='full').transpose(1, 2, 0)
    z = nistft(Z, size=nper, shift=hop)[0]
    out = np.zeros_like(x); n = min(len(x), len(z)); out[:n] = z[:n]
    return out

def suppress_late(x, t60=0.5, delay=0.05, floor_db=-10.0, over=1.0, nper=2048, hop=512):
    """Late-reverb suppression (Lebart): the room's tail at each frequency is estimated from the level 50 ms earlier and turned down."""
    f, _, Z = stft(x, SR, nperseg=nper, noverlap=nper - hop, window='hann', boundary='zeros', padded=True)
    P = np.abs(Z) ** 2
    a = np.exp(-hop / SR / 0.025)
    S = np.empty_like(P); S[:, 0] = P[:, 0]
    for k in range(1, P.shape[1]): S[:, k] = a * S[:, k - 1] + (1 - a) * P[:, k]
    nd = max(1, int(round(delay * SR / hop)))
    delta = 3 * np.log(10) / t60
    R = np.zeros_like(S); R[:, nd:] = np.exp(-2 * delta * nd * hop / SR) * S[:, :-nd]
    gmin = 10 ** (floor_db / 20)
    G = np.sqrt(np.maximum(1 - over * R / (S + 1e-12), gmin ** 2))
    # smooth the gain a little in frequency and time so it does not chatter
    G = (G + np.roll(G, 1, axis=0) + np.roll(G, -1, axis=0)) / 3
    b = np.exp(-hop / SR / 0.020)
    for k in range(1, G.shape[1]): G[:, k] = np.maximum(G[:, k], b * G[:, k - 1] + (1 - b) * G[:, k])   # opens at once for a new sound, closes smoothly
    _, y = istft(G * Z, SR, nperseg=nper, noverlap=nper - hop, window='hann', boundary=True)
    out = np.zeros_like(x); n = min(len(x), len(y)); out[:n] = y[:n]
    return out
