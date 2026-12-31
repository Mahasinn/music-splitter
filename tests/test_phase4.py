import json
import sys
import wave

import pytest
import app
import config
from modules import hybrid, audio_detector
from modules.metadata import Track
from tests.synth import mix, song


def test_hybrid_cli(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "OUTPUT_DIR", tmp_path / "out")
    monkeypatch.setattr(config, "TEMP_DIR", tmp_path / "temp")
    monkeypatch.setattr(sys.stdout, "reconfigure", lambda **kw: None, raising=False)
    wav = tmp_path / "mix.wav"
    mix(wav, [song(1, 20), song(2, 20)], gap=0)
    txt = tmp_path / "list.txt"
    txt.write_text("0:00 A\n0:15 B\n0:30 C")
    monkeypatch.setattr(audio_detector, "find_boundaries", lambda *a, **k: [(16.5, .41), (29, .99)])
    def run(*args):
        monkeypatch.setattr(sys, "argv", ["app.py", *map(str, args)])
        app.main()
    run("--file", wav, "--hybrid", "--tracklist", txt)
    path, = config.OUTPUT_DIR.rglob("metadata.json")
    def read():
        return json.loads(path.read_text(encoding="utf8"))["tracks"]
    tracks = read()
    assert [t["start"] for t in tracks] == [0, 15, 30]
    assert tracks[1]["correction"]["confidence"] == .41
    with wave.open(str(path.parent / tracks[1]["correction"]["preview"])) as clip:
        assert clip.getnframes() / clip.getframerate() == 11.5
    wav.unlink()
    run("--review", path, "--accept", 2, "--reject", 3)
    a,b,c = read()
    assert a["end"] == b["start"] == 16.5
    assert b["end"] == c["start"] == 30
    assert c["correction"]["status"] == "rejected"
    assert b["correction"]["original"] == 15
    before = path.read_bytes()
    for args in [("--accept", 1), ("--accept", 4), ("--accept", 2, "--reject", 2)]:
        with pytest.raises(SystemExit):
            run("--review", path, *args)
        assert path.read_bytes() == before
    run("--review", path, "--reject", 2)
    assert read()[0]["end"] == read()[1]["start"] == 15


def test_unique_nearest(tmp_path):
    wav = tmp_path / "mix.wav"
    mix(wav, [song(1, 20), song(2, 20)], gap=0)
    tracks = [Track(t, "A", end=e) for t,e in [(0,10),(10,14),(14,30),(30,40)]]
    hybrid.suggest(wav, tracks, [(13,.6), (30,.8)], tmp_path)
    assert tracks[0].correction is tracks[1].correction is None
    assert tracks[2].correction["suggested"] == 13
    assert tracks[3].correction["status"] == "aligned"
    assert len(list(tmp_path.glob("preview-*.wav"))) == 1
