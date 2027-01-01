import json
import zipfile
import pytest
import config
from modules import editor, exporter
from tests.synth import song, mix


@pytest.fixture
def session(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "OUTPUT_DIR", tmp_path / "output")
    monkeypatch.setattr(config, "TEMP_DIR", tmp_path / "temp")
    wav = tmp_path / "source.wav"
    mix(wav, [song(0, 10), song(1, 10)])
    listing = tmp_path / "tracks.txt"
    listing.write_text("0:00 Intro\n0:10 End")
    s = editor.analyze("", wav, listing, "Otomatis", False, .4, 60, lambda *a, **kw: None)
    yield s
    editor.cleanup(s)
    assert not s.folder.exists() and s.metadata.exists() and wav.exists()


def test_editor(session):
    table = editor.rows(session.result)
    table[0][1:] = ["Judul", "Band"]
    assert editor.edit(session, table, 1, "Pisah", "0:05") == 2
    assert session.result.tracks[0].end == 5
    editor.edit(session, editor.rows(session.result), 1, "Gabung")
    assert session.result.tracks[0].end == 10
    editor.edit(session, editor.rows(session.result), 1, "Tambah", "0:12.5")
    editor.edit(session, editor.rows(session.result), 3, "Hapus")
    assert json.loads(session.metadata.read_text())["tracks"][0]["artist"] == "Band"
    assert editor.audio.probe(editor.preview(session, 2)) == pytest.approx(12, abs=.01)
    folder = exporter.export(session.source, session.metadata)
    with zipfile.ZipFile(folder / "tracks.zip") as z:
        assert "01 - Band - Judul.mp3" in z.namelist()


def test_invalid_edit(session):
    before = session.metadata.read_bytes()
    for op, n, pos in [("Pisah",1,"0:15"), ("Gabung",2,""), ("Tambah",2,"0:10"), ("Terima",1,"")]:
        with pytest.raises(ValueError):
            editor.edit(session, editor.rows(session.result), n, op, pos)
    assert session.metadata.read_bytes() == before
    assert len(session.result.tracks) == 2


def test_hybrid_edit(session):
    session.result.tracks[1].correction = dict(original=10, suggested=12, status="pending", confidence=.42)
    editor.edit(session, editor.rows(session.result), 2, "Terima")
    assert session.result.tracks[0].end == 12
    editor.edit(session, editor.rows(session.result), 2, "Tolak")
    assert session.result.tracks[0].end == 10


def test_studio_controls(session):
    import ui
    ui.build()
    view = ui.view(session, 1)
    assert len(view) == 11 and not view[4]["interactive"]
    assert "row_limits" not in view[1]
    session.result.tracks[1].correction = dict(original=10, suggested=12, status="pending", confidence=.42)
    detail, accept, reject = ui.refresh(session, 2)
    assert "12 dtk" in detail and accept["interactive"] and reject["interactive"]
    assert not ui.refresh(session, 1)[1]["interactive"]


def test_candidate_review(session):
    import ui
    track = session.result.tracks[0]
    track.identification = dict(
        status="review", original=dict(title=track.title, artist=track.artist),
        candidate=dict(title="First", artist="Band", score=.98),
        alternatives=[dict(title="Second", artist="Other", score=.98)])
    suggestions = ui.selection_view(session, 1)
    assert suggestions[-1]["visible"] and suggestions[-2]["value"] is None
    assert not suggestions[1]["visible"]
    assert not ui.selection_view(session, 2)[-1]["visible"]
    for bad in (None, "2:1", "1:7"):
        with pytest.raises(ValueError):
            editor.edit(session, editor.rows(session.result), 1, "Terima judul", choice=bad)
    editor.edit(session, editor.rows(session.result), 1, "Terima judul", choice="1:1")
    saved = json.loads(session.metadata.read_text(encoding="utf8"))["tracks"][0]
    assert (saved["title"],saved["artist"],saved["start"],saved["end"]) == ("Second","Other",0,10)
    assert ui.selection_view(session,1)[-2]["value"] == "1:1"
    editor.edit(session, editor.rows(session.result), 1, "Tolak judul")
    assert editor.rows(session.result)[0][1:] == [track.title,track.artist]
    assert session.result.tracks[0].identification["status"] == "rejected"


def test_title_preserves_manual_and_time(session):
    t = session.result.tracks[1]
    t.correction = dict(original=10, suggested=12, status="pending", confidence=.42)
    t.identification = dict(original=dict(title="End",artist="Unknown"),status="review",
                            candidate=dict(title="Track",artist="Artist",score=.85))
    table = editor.rows(session.result)
    table[1][1] = "Manual"
    editor.edit(session,table,2,"Terima judul",choice="2:0")
    editor.edit(session,editor.rows(session.result),2,"Terima")
    editor.edit(session,editor.rows(session.result),2,"Tolak judul")
    assert session.result.tracks[1].title == "Manual"
    assert session.result.tracks[1].start == 12
