"""Export tracks individually using the boundaries in the saved metadata."""
import json
import math
import re
import tempfile
import zipfile
from pathlib import Path

from mutagen.flac import FLAC
from mutagen.id3 import TIT2, TPE1, TALB, TRCK
from mutagen.mp3 import MP3
from mutagen.wave import WAVE

from .audio_extractor import find_tool, probe, _run, AudioError

BITRATES = (128, 160, 192, 224, 256, 320)


def safe_name(value):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value).strip(" .") or "Unknown"
    if re.fullmatch(r"CON|PRN|AUX|NUL|(?:COM|LPT)[1-9¹²³]", name.split(".")[0].rstrip(), re.I):
        name = "_" + name
    return name


def tag(path, title, artist, album, number):
    if path.suffix == ".flac":
        audio = FLAC(path)
        for key, value in zip(("title", "artist", "album", "tracknumber"), (title, artist, album, str(number))):
            audio[key] = value
    else:
        audio = MP3(path) if path.suffix == ".mp3" else WAVE(path)
        if audio.tags is None:
            audio.add_tags()
        for frame, value in zip((TIT2, TPE1, TALB, TRCK), (title, artist, album, str(number))):
            audio.tags.add(frame(encoding=3, text=[value]))
    audio.save()


def timestamp(seconds):
    minutes, ms = divmod(round(seconds * 1000), 60000)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{ms//1000:02}.{ms%1000:03}"


def export(source, metadata, fmt="mp3", bitrate=192, fade=0, padding=0, progress=None):
    if fmt not in ("mp3", "wav", "flac") or bitrate not in BITRATES:
        raise ValueError("Unsupported format or bitrate.")
    if not all(math.isfinite(v) and v >= 0 for v in (fade, padding)):
        raise ValueError("Fade and padding must be nonnegative values in seconds.")
    metadata = Path(metadata).resolve()
    data = json.loads(metadata.read_text(encoding="utf8"))
    tracks = data["tracks"]
    duration = probe(source)
    if not tracks or abs((data.get("duration") or duration) - duration) > 2:
        raise ValueError("The tracklist is empty or the source duration differs from the metadata.")
    previous = 0
    for track in tracks:
        start, end = track["start"], track["end"]
        if not previous <= start < min(end, duration) or not end <= duration + 2:
            raise ValueError("Invalid or overlapping track boundaries.")
        previous = end
    codec = {"mp3": ["-c:a", "libmp3lame", "-ar", "44100", "-b:a", f"{bitrate}k"],
             "wav": ["-c:a", "pcm_s16le"], "flac": ["-c:a", "flac"]}[fmt]
    ffmpeg = find_tool("ffmpeg")
    with tempfile.TemporaryDirectory(dir=metadata.parent, prefix=".render-") as work:
        folder = Path(work)
        lines = []
        for i, track in enumerate(tracks, 1):
            if progress is not None:
                progress(.03 + .92 * (i-1) / len(tracks), desc=f"Exporting track {i} of {len(tracks)}")
            start = max(0, track["start"] - padding)
            end = min(duration, track["end"] + padding)
            length = end - start
            title, artist = track["title"], track["artist"]
            label = safe_name(f"{artist} - {title}")
            limit = min(100, 240 - len(str(folder)) - 14)
            if limit < 1:
                raise ValueError("The export path is too long for Windows.")
            label = label.encode("utf-16-le")[:limit*2].decode("utf-16-le", "ignore").rstrip(" .")
            path = folder / f"{i:02} - {label}.{fmt}"
            print(f"Export {i}/{len(tracks)}  {path.name}")
            filters = f"atrim=duration={length:.6f},asetpts=PTS-STARTPTS"
            if fade:
                f = min(fade, length / 2)
                filters += f",afade=t=in:d={f:.6f},afade=t=out:st={length-f:.6f}:d={f:.6f}"
            _run([ffmpeg, "-nostdin", "-v", "error", "-ss", str(start), "-i", str(source),
                  "-map", "0:a:0", "-map_metadata", "-1", "-map_chapters", "-1",
                  "-af", filters, *codec, str(path)])
            if abs(probe(path) - length) > 0.15:
                raise AudioError(f"Unexpected output duration for track {i}.")
            tag(path, title, artist, data["name"], i)
            track["export"] = dict(file=path.name, start=start, end=end)
            lines.append(f"{timestamp(track['start'])} {title} - {artist}")
        data["export"] = dict(format=fmt, bitrate=bitrate if fmt=="mp3" else None,
                              fade=fade, padding=padding)
        (folder / "tracklist.txt").write_text("\n".join(lines)+"\n", encoding="utf8")
        (folder / "metadata.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
        files = sorted(folder.iterdir())
        if progress is not None:
            progress(.95, desc="Creating ZIP archive")
        with zipfile.ZipFile(folder / "tracks.zip", "w") as archive:
            for file in files:
                archive.write(file, file.name)
        target = folder.with_name("export-" + folder.name.removeprefix(".render-"))
        folder.rename(target)
    return target
