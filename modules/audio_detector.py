"""Deteksi batas lagu. Audio dibaca per blok agar hemat RAM."""
import librosa
import numpy as np
import soundfile as sf
from scipy.signal import find_peaks
from .score_cache import cached_scores
from .metadata import Track

STEP = 0.5    # detik per frame ringkasan
BLOCK = 120   # frame per blok (60 detik)
HOP = 512

def features(wav):
    """Per 0,5 detik: (MFCC+chroma, RMS dB, spectral flux)."""
    timbre, level, flux = [], [], []
    with sf.SoundFile(wav) as f:
        sr, size = f.samplerate, int(f.samplerate * STEP)
        for block in f.blocks(blocksize=size * BLOCK, dtype="float32"):
            if len(block) < size:
                break
            power = np.abs(librosa.stft(block, n_fft=2048, hop_length=HOP))
            np.square(power, out=power)
            mel = librosa.power_to_db(librosa.feature.melspectrogram(S=power, sr=sr), ref=1.0, top_db=None)
            mfcc = librosa.feature.mfcc(S=mel, n_mfcc=13)[1:]
            chroma = librosa.feature.chroma_stft(S=power, sr=sr, tuning=0.0)
            del power
            onset = np.r_[0, np.maximum(np.diff(mel, axis=1), 0).mean(axis=0)]
            for i in range(len(block) // size):
                a = i * size // HOP
                b = max(a + 1, (i + 1) * size // HOP)
                rms = np.sqrt(np.mean(block[i * size:(i + 1) * size] ** 2))
                timbre.append(np.r_[mfcc[:, a:b].mean(1) / 20, chroma[:, a:b].mean(1) * 2])
                level.append(20 * np.log10(rms + 1e-10))
                flux.append(onset[a:b].mean())
            del block, mel, mfcc, chroma, onset
    return np.array(timbre), np.array(level), np.array(flux)

def _silence_ends(level):
    """Indeks frame tempat audio kembali terdengar setelah jeda."""
    quiet = level < max(np.percentile(level, 75) - 35, -60)
    return [i for i in range(1, len(quiet)) if quiet[i - 1] and not quiet[i]]

def _scores(timbre, flux, win):
    change, jump = np.zeros(len(timbre)), np.zeros(len(timbre))
    scale = flux.std() + 1e-9
    for t in range(win, len(timbre) - win):
        a, b = timbre[t - win:t], timbre[t:t + win]
        between = np.linalg.norm(a.mean(0) - b.mean(0))
        within = (np.linalg.norm(a - a.mean(0), axis=1).mean() + np.linalg.norm(b - b.mean(0), axis=1).mean()) / 2
        change[t] = between / (between + within + 0.3)
        jump[t] = min(abs(flux[t - win:t].mean() - flux[t:t + win].mean()) / scale, 1)
    return change, jump

def _boundary_scores(wav, win):
    timbre, level, flux = features(wav)
    if len(timbre) <= 2 * win:
        return np.empty(0)
    change, jump = _scores(timbre, flux, win)
    score = 0.85 * change + 0.1 * jump
    for end in _silence_ends(level):
        if win <= end < len(score) - win:
            # Jeda saja tidak cukup; harus disertai perubahan karakter.
            near = change[max(end - 6, 0):end + 7].max()
            score[max(end - 12, 0):end + 13] *= 0.8  # batas digeser ke akhir jeda
            score[end] = min(near + 0.25, 1)
    return score


def _prefer_gaps(wav, marks):
    """Gunakan jeda berulang sebagai bukti tambahan, tanpa menebak jumlah lagu."""
    strong = [t for t, score in marks if score >= 0.65 and t >= 1]
    if len(strong) < 2:
        return marks
    gaps = []
    with sf.SoundFile(wav) as audio:
        sr = audio.samplerate
        duration = len(audio) / sr
        for t in strong:
            audio.seek(round(t * sr) - sr)
            before = audio.read(sr, dtype="float32")
            after = audio.read(sr, dtype="float32")
            # Satu detik hening (< -50 dBFS), diikuti musik (> -40 dBFS).
            if after.size and np.mean(before ** 2) < 1e-5 and np.mean(after ** 2) > 1e-4:
                gaps.append(t)
    if len(gaps) < 2:
        return marks
    edges = np.array([0, *gaps, duration])
    lengths = np.diff(edges)
    typical = np.median(lengths)
    # Pertahankan perubahan kuat atau bagian panjang yang mungkin berisi crossfade.
    return [(t, score) for t, score in marks
            if score >= 0.65 or lengths[np.searchsorted(edges, t) - 1] > 1.75 * typical]


def find_boundaries(wav, min_track=60, threshold=0.4, window=12, prefer_gaps=True):
    """Mengembalikan [(detik, confidence 0..1)]. Confidence bersifat heuristik."""
    win, gap = int(window / STEP), int(min_track / STEP)
    if win < 1 or gap < 1:
        raise ValueError("Durasi minimum dan jendela harus minimal 0,5 detik.")
    score = cached_scores(wav, win, lambda: _boundary_scores(wav, win))
    peaks, props = find_peaks(score, height=threshold, distance=gap)
    edge = gap // 2
    marks = [(float(p * STEP), round(float(h), 2))
             for p, h in zip(peaks, props["peak_heights"]) if edge <= p <= len(score) - edge]
    return _prefer_gaps(wav, marks) if prefer_gaps else marks

def detect_tracks(wav, duration, **options):
    marks = [(0.0, None)] + find_boundaries(wav, **options)
    ends = [m[0] for m in marks[1:]] + [duration]
    return [Track(start, f"Track {i:02}", end=end, confidence=conf)
            for i, ((start, conf), end) in enumerate(zip(marks, ends), 1)]
