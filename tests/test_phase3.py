import io
import json
import shutil
import sys
import wave
from pathlib import Path
from urllib.error import HTTPError

import pytest
import app
import config
from modules import identify as ident
from modules.metadata import Analysis, Track
from tests.synth import mix, song


@pytest.fixture
def audio(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    monkeypatch.setattr(config, "TEMP_DIR", tmp_path)
    monkeypatch.setattr(config, "OUTPUT_DIR", tmp_path / "out")
    wav = tmp_path / "test.wav"
    mix(wav, [song(1, 20), song(2, 20)], gap=0)
    return wav


def test_real_fpcalc(audio):
    binary = shutil.which("fpcalc", path=str(Path(sys.executable).parent)) or shutil.which("fpcalc")
    if not binary:
        pytest.skip("fpcalc is not installed")
    with wave.open(str(audio), "rb") as source:
        first = ident.fingerprint(source, 0, 20, binary)
        second = ident.fingerprint(source, 20, 20, binary)
        assert first and second and first != second


@pytest.mark.parametrize("score,expected", [(0.91, "Song"), (0.2, "Unknown")])
def test_cache(audio, monkeypatch, score, expected):
    monkeypatch.setenv("ACOUSTID_API_KEY", "test")
    monkeypatch.setattr(ident.shutil, "which", lambda *a, **k: "fpcalc")
    monkeypatch.setattr(ident, "fingerprint", lambda *a: "fp")
    calls = []
    monkeypatch.setattr(ident.time, "sleep", calls.append)
    def response(url, data, timeout):
        assert b"duration=40" in data and b"fingerprint=fp" in data
        hit = dict(score=score, recordings=[dict(title="Song", artists=[dict(name="Band")])])
        return io.BytesIO(json.dumps(dict(status="ok", results=[hit])).encode())
    monkeypatch.setattr(ident, "urlopen", response)
    for _ in range(2):
        track = Track(0, "Track 01", end=40)
        ident.identify(audio, Analysis("test", 40, tracks=[track]), [])
        assert track.title == expected
        assert track.artist == ("Band" if score > 0.7 else "Unknown")
    assert calls == [0.4]


@pytest.mark.parametrize("status,body,expected", [
    (429, b"", "429"),
    (400, b'{"error":{"code":4,"message":"secret"}}', "application key"),
])
def test_http_stop(audio, monkeypatch, status, body, expected):
    monkeypatch.setenv("ACOUSTID_API_KEY", "test")
    monkeypatch.setattr(ident.shutil, "which", lambda *a, **k: "fpcalc")
    monkeypatch.setattr(ident, "fingerprint", lambda *a: "fp")
    def reject(*a, **kw):
        raise HTTPError("url", status, "error", {}, io.BytesIO(body))
    monkeypatch.setattr(ident, "urlopen", reject)
    result = Analysis("test", 40, tracks=[Track(0, "Track 01", end=20),
                                         Track(20, "Track 02", end=30), Track(30, "Track 03", end=40)])
    ident.identify(audio, result, [Track(2, "Intro", "Band"), Track(16, "Wrong")])
    assert [(t.start, t.title) for t in result.tracks] == [(0, "Intro"), (20, "Unknown"), (30, "Unknown")]
    assert len(result.warnings) == 2
    assert expected in result.warnings[-1] and "secret" not in result.warnings[-1]


def test_manual(audio, monkeypatch):
    monkeypatch.delenv("ACOUSTID_API_KEY", raising=False)
    text = audio.with_suffix(".txt")
    text.write_text("0:00 Intro\n0:20 End")
    monkeypatch.setattr(sys, "argv", ["app.py", "--file", str(audio), "--identify",
                                     "--tracklist", str(text), "--edit", "2", "Final", "Band"])
    monkeypatch.setattr(sys.stdout, "reconfigure", lambda **kw: None, raising=False)
    app.main()
    result = json.loads((config.OUTPUT_DIR / "test/metadata.json").read_text(encoding="utf8"))
    assert result["tracks"][1]["title"] == "Final"
    assert result["tracks"][1]["artist"] == "Band"
    assert result["tracks"][1]["start"] == 20


@pytest.mark.parametrize("manual,score,expected", [
    (False, 0.92, "applied"), (True, 0.98, "review"), (False, 0.78, "review")
])
def test_conflicting_title(manual, score, expected):
    track = Track(12, "Intro", end=200, confidence=0.51)
    ident.reconcile(track, [dict(title="Song", artist="Band", score=score)], manual)
    assert track.identification["status"] == expected
    assert track.identification["original"]["title"] == "Intro"
    assert (track.start, track.end, track.confidence) == (12, 200, 0.51)
    assert (track.title, track.artist) == (("Song", "Band") if expected == "applied" else ("Intro", "Unknown"))


def test_normalized_title_and_ambiguous_artist():
    track = Track(0, "Don't Stop!")
    hit = dict(title="Dont Stop", artist="Band", score=0.91)
    ident.reconcile(track, [hit, dict(hit, artist="Cover", score=0.88)])
    assert track.identification["status"] == "review" and track.artist == "Unknown"
    assert track.identification["alternatives"][0]["artist"] == "Cover"
    ident.reconcile(track, [hit], manual=True)
    assert track.title == "Don't Stop!" and track.artist == "Band"
    assert track.identification["status"] == "matched"
