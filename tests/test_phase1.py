import shutil
import subprocess
import pytest
from modules import audio_extractor as audio, chapter_extractor, youtube
from modules.tracklist_parser import load_file, parse_text, parse_time

def starts(tracks):
    return [t.start for t in tracks]

def test_full_list():
    tracks, _ = parse_text("00:00 Track A - Artist A\n04:35 Track B - Artist B", 600)
    assert starts(tracks) == [0, 275]
    assert (tracks[0].title, tracks[0].artist, tracks[0].end, tracks[1].end) == ("Track A", "Artist A", 275, 600)

def test_inconsistent_formats():
    text = "1. [0:00] A\n(04:35) - B\n► 08:12 – 12:47 C\n1:02:03 | D"
    assert starts(parse_text(text)[0]) == [0, 275, 492, 3723]

def test_trailing_time():
    assert starts(parse_text("A - X 0:00\nB - Y 3:10")[0]) == [0, 190]

def test_context_filtering():
    text = "Live tiap hari jam 19:00 WIB\n00:00 A\n45:00 bagian favorit\n03:00 B\n06:00 C\n06:00 dobel\n99:00 luar"
    tracks, warnings = parse_text(text, 600)
    assert starts(tracks) == [0, 180, 360] and len(warnings) == 3

def test_no_timestamps_and_bad_time():
    assert parse_text("Tanpa daftar lagu")[0] == []
    with pytest.raises(ValueError):
        parse_time("1:75:00")

def test_csv(tmp_path):
    f = tmp_path / "t.csv"
    f.write_text('start,title,artist\n00:00,"Satu, Dua",X\n03:00,,\nabc,z,z\n', encoding="utf-8")
    tracks, warnings = load_file(f, 400)
    assert [(t.title, t.artist) for t in tracks] == [("Satu, Dua", "X"), ("Track 02", "Unknown")]
    assert len(warnings) == 1

def test_chapters_then_description():
    info = {"title": "v", "duration": 300, "description": "0:00 X\n1:00 Y",
            "chapters": [{"start_time": 0, "title": "<Untitled Chapter 1>"}, {"start_time": 100, "title": "B - C"}]}
    result = chapter_extractor.extract(info)
    assert result.method == "chapters" and result.tracks[0].title == "Track 01"
    info["chapters"] = None
    assert chapter_extractor.extract(info).method == "description"

def test_invalid_url():
    with pytest.raises(youtube.YouTubeError):
        youtube.validate_url("https://youtube.com.evil.test/watch?v=1")

@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg tidak ada")
def test_ffmpeg(tmp_path):
    src = tmp_path / "nada uji.mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=3", str(src)], check=True)
    assert abs(audio.probe(audio.extract_audio(src, tmp_path / "a.wav")) - 3) < 0.1
    bad = tmp_path / "rusak.mp3"
    bad.write_text("bukan audio")
    with pytest.raises(audio.AudioError):
        audio.probe(bad)
