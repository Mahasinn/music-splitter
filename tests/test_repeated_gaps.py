import numpy as np
import soundfile as sf
from modules import audio_detector as detector


def test_repeated_pauses(tmp_path, monkeypatch):
    path = tmp_path / "mix.wav"
    sr = 22050
    samples = np.full(sr * 60, .1, dtype="float32")
    scores = np.zeros(120)
    scores[[10,30,44,60,70,90,105]] = [.46,.78,.61,.93,.48,.95,.56]
    monkeypatch.setattr(detector, "cached_scores", lambda *args: scores)
    for t in (15,30,45):
        samples[(t-2)*sr:t*sr] = 0
    sf.write(path, samples, sr)
    marks = detector.find_boundaries(path, min_track=5)
    assert [p for p,_ in marks] == [15,30,45]
    assert len(detector.find_boundaries(path, min_track=5, prefer_gaps=False)) == 7
    assert len(detector.find_boundaries(path, min_track=5, threshold=.9)) == 2
    samples[:40*sr] = .1
    sf.write(path, samples, sr)
    assert len(detector.find_boundaries(path, min_track=5)) == 7


def test_keep_possible_crossfade_in_long_section(tmp_path):
    path = tmp_path / "mixed.wav"
    samples = np.full(8000 * 50, .1, dtype="float32")
    for t in (10,20):
        samples[(t-2)*8000:t*8000] = 0
    sf.write(path, samples, 8000)
    marks = [(5,.5),(10,.75),(20,.85),(35,.54)]
    assert detector._prefer_gaps(path, marks) == marks[1:]
