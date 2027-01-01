import json
import zipfile
import numpy as np
import pytest
import soundfile as sf
from mutagen import File
from modules.exporter import export, safe_name
from modules.tracklist_parser import load_file


@pytest.fixture
def inputs(tmp_path):
    wav = tmp_path / "source.wav"
    tone = 0.4*np.sin(np.arange(44100*6)*2*np.pi*440/44100)
    sf.write(wav, np.column_stack((tone, -tone)), 44100)
    meta = tmp_path / "metadata.json"
    meta.write_text(json.dumps(dict(name="Album", duration=6, tracks=[
        dict(start=0,end=2.5,title="A/B?",artist="Band"),
        dict(start=2.5,end=6,title="B",artist="Band")])))
    return wav, meta


@pytest.mark.parametrize("fmt,rate", [("mp3",128),("mp3",320),("flac",192),("wav",192)])
def test_export(inputs, fmt, rate):
    wav, meta = inputs
    original = meta.read_bytes()
    out = export(wav, meta, fmt, rate, fade=.3, padding=.25)
    assert meta.read_bytes() == original
    files = sorted(out.glob("*."+fmt))
    assert len(files) == 2 and "A_B_" in files[0].name
    for i, (path, seconds) in enumerate(zip(files, [2.75,3.75])):
        audio = File(path)
        assert audio.info.channels == 2
        assert abs(audio.info.length - seconds) < .1
        assert str(audio["artist"][0] if fmt=="flac" else audio["TPE1"]) == "Band"
        assert str(audio["tracknumber"][0] if fmt=="flac" else audio["TRCK"]) == str(i+1)
        if fmt == "mp3":
            assert abs(audio.info.bitrate-rate*1000) < 3000
        y,sr = sf.read(path)
        assert np.max(abs(y[:400])) < .05 and np.max(abs(y[-400:])) < .05
        assert np.max(abs(y[sr:sr+400])) > .3
    with zipfile.ZipFile(out/"tracks.zip") as z:
        assert z.testzip() is None
        assert set(z.namelist()) == {"tracklist.txt","metadata.json",*(p.name for p in files)}
    assert load_file(out/"tracklist.txt")[0][1].start == 2.5
    assert json.loads((out/"metadata.json").read_text())["tracks"][1]["export"]["start"] == 2.25


def test_progress_with_empty_gradio_iterator(inputs):
    events = []

    class Progress:
        def __len__(self):
            return 0

        def __call__(self, fraction, desc):
            events.append((fraction, desc))

    export(*inputs, progress=Progress())
    assert [desc for _, desc in events] == [
        "Exporting track 1 of 2", "Exporting track 2 of 2", "Creating ZIP archive"]
    assert 0 < events[0][0] < events[1][0] < events[2][0] < 1


def test_invalid(inputs):
    assert safe_name("CON.txt") == "_CON.txt"
    with pytest.raises(ValueError):
        export(*inputs, fade=-1)
    with pytest.raises(ValueError):
        export(*inputs, padding=float("nan"))
