import numpy as np
import soundfile as sf

SR = 22050

def song(seed, seconds, gain=0.3):
    rng = np.random.default_rng(seed)
    root = 110 * 2 ** (rng.integers(0, 12) / 12)
    harmonics = rng.random(int(rng.integers(2, 9)))
    beat = rng.uniform(0.3, 0.7)
    t = np.arange(int(seconds * SR)) / SR
    step = (t / (beat * 4)).astype(int) % 4
    freq = root * 2 ** (np.array([0, 5, 7, 3])[step] / 12)
    tone = sum(a * np.sin(2 * np.pi * freq * (k + 1) * t) for k, a in enumerate(harmonics))
    drum = rng.standard_normal(len(t)) * np.exp(-(t % beat) * rng.uniform(8, 40)) * rng.uniform(0.1, 0.5)
    y = tone / harmonics.sum() + drum
    return (gain * y / np.abs(y).max()).astype("float32")

def mix(path, parts, gap=0.0, fade=0.0):
    """Combine tracks and return the true boundaries in seconds."""
    out, truth = parts[0], []
    for part in parts[1:]:
        if gap:
            truth.append(len(out) / SR + gap)
            out = np.r_[out, np.zeros(int(gap * SR), "float32"), part]
        else:
            n = int(fade * SR)
            truth.append((len(out) - n / 2) / SR)
            ramp = np.linspace(0, 1, n, dtype="float32")
            out = np.r_[out[:len(out) - n], out[len(out) - n:] * (1 - ramp) + part[:n] * ramp, part[n:]]
    sf.write(path, out, SR)
    return truth
