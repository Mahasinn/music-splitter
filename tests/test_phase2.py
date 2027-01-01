import numpy as np
import pytest
from modules.audio_detector import find_boundaries
from modules.evaluation import evaluate
from tests.synth import mix, song

@pytest.mark.parametrize("gap,fade", [(2, 0), (0, 0), (0, 6)], ids=["gap", "no_gap", "crossfade"])
def test_boundaries(tmp_path, gap, fade):
    scores = []
    for base in (0, 10, 20):
        wav = tmp_path / f"{base}.wav"
        truth = mix(wav, [song(base + i, 80) for i in range(4)], gap, fade)
        scores.append(evaluate([b[0] for b in find_boundaries(wav)], truth))
    mean = {k: np.mean([s[k] for s in scores if s[k] is not None]) for k in scores[0]}
    print({k: round(float(v), 2) for k, v in mean.items()})
    assert mean["f1"] >= 0.7

@pytest.mark.parametrize("gains", [(0.3, 0.3), (0.3, 0.05)], ids=["single_track", "volume_only"])
def test_no_false_boundary(tmp_path, gains):
    wav = tmp_path / "a.wav"
    mix(wav, [song(1, 90, g) for g in gains])
    assert find_boundaries(wav) == []

def test_metrics():
    m = evaluate([10, 50, 90], [11, 50], tolerance=3)
    assert m["recall"] == 1 and round(m["precision"], 2) == 0.67 and m["mean_error"] == 0.5

def test_url_detect(tmp_path, monkeypatch, capsys):
    import app, config
    from modules import youtube
    source = tmp_path / "download.wav"
    mix(source, [song(1, 80), song(2, 80)], gap=2)
    monkeypatch.setattr(config, "TEMP_DIR", tmp_path / "temp")
    monkeypatch.setattr(config, "OUTPUT_DIR", tmp_path / "out")
    monkeypatch.setattr(youtube, "fetch_info", lambda url: {
        "title": "v", "duration": 162, "description": "0:00 A\n1:22 B"})
    monkeypatch.setattr(youtube, "download_audio", lambda url, folder: source)
    monkeypatch.setattr("sys.argv", ["app.py", "--url", "https://youtu.be/x", "--detect"])
    monkeypatch.setattr("sys.stdout.reconfigure", lambda **kw: None, raising=False)
    app.main()
    assert "Evaluation" in capsys.readouterr().out and not source.exists()
