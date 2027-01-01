from pathlib import Path
import json
import numpy as np
import pytest

import config
from modules import audio_detector as detector, score_cache, editor
from tests.synth import song, mix


def test_score_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    source = tmp_path / "input.wav"
    source.write_bytes(b"source")
    calls = []
    def compute(wav, win):
        calls.append(win)
        values = np.zeros(300)
        values[110] = .52
        return values
    monkeypatch.setattr(detector, "_boundary_scores", compute)
    assert detector.find_boundaries(source) == [(55, .52)]
    assert detector.find_boundaries(source, threshold=.6, min_track=30) == []
    assert calls == [24]
    path, = (tmp_path/"database/scores").glob("*.bin")
    path.write_bytes(b"damaged")
    assert detector.find_boundaries(source) == [(55, .52)]
    detector.find_boundaries(source, window=10)
    source.write_bytes(b"changed")
    detector.find_boundaries(source)
    assert calls == [24,24,20,24]


def test_eviction(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    monkeypatch.setattr(score_cache, "MAX_BYTES", 130)
    path = tmp_path / "sample"
    for i in range(4):
        path.write_bytes(bytes(i))
        score_cache.cached_scores(path, 24, lambda: np.arange(10, dtype=float))
    assert sum(p.stat().st_size for p in (tmp_path/"database/scores").glob("*.bin")) <= 130


def test_recovery(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "OUTPUT_DIR", tmp_path/"out")
    monkeypatch.setattr(config, "TEMP_DIR", tmp_path/"temp")
    source = tmp_path/"music.wav"
    mix(source, [song(0,10),song(1,10)])
    listing = tmp_path/"list.txt"
    listing.write_text("0:00 A\n0:10 B")
    def load(path):
        return editor.analyze("",source,path,"Automatic",False,.4,60,lambda *a,**kw:None)
    first = load(listing)
    first.result.tracks[1].correction = dict(original=10,suggested=11,status="pending",
                                             confidence=.51,preview="../wrong.wav",preview_start=5)
    table = editor.rows(first.result)
    table[1][1:] = ["New","Artist"]
    editor.edit(first,table,2,"Accept")
    original = first.metadata.read_bytes()
    editor.cleanup(first)
    second = load(first.metadata)
    assert second.metadata != first.metadata
    assert second.result.tracks[0].end == 11
    assert second.result.tracks[1].title == "New"
    clip = Path(editor.preview(second,2))
    assert clip.is_file() and clip.parent == second.metadata.parent
    assert editor.preview(second,2) == str(clip)
    editor.edit(second,editor.rows(second.result),2,"Reject")
    assert second.result.tracks[0].end == 10
    assert first.metadata.read_bytes() == original
    editor.cleanup(second)
    mix(source,[song(2,10),song(3,10)])
    with pytest.raises(ValueError,match="Source mismatch"):
        load(first.metadata)
    assert not list(config.TEMP_DIR.glob("ui-*"))


@pytest.mark.parametrize("raw", ["{", "[]", '{"source_id":"abc","duration":5,"tracks":[]}'])
def test_invalid_session(tmp_path,raw):
    path = tmp_path/"bad.json"
    path.write_text(raw)
    with pytest.raises(ValueError):
        editor.restore(path,"abc",5)
