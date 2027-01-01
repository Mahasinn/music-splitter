"""Validate local session edits before saving."""
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
import json
import math
import shutil
import tempfile
import uuid

import config
from . import audio_extractor as audio, chapter_extractor, hybrid, tracklist_parser, youtube
from .exporter import timestamp, safe_name
from .metadata import Analysis, Track
from .score_cache import digest


@dataclass
class Session:
    folder: Path
    source: Path
    metadata: Path
    result: Analysis


def cleanup(session):
    if session and session.folder.parent == config.TEMP_DIR and session.folder.name.startswith("ui-"):
        shutil.rmtree(session.folder, ignore_errors=True)


def restore(path, source_id, duration):
    """Restore a copy of a session without trusting file paths in JSON."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        if not data.get("source_id"):
            raise ValueError("Cannot restore older metadata without a source ID.")
        if data["source_id"] != source_id or abs(data["duration"] - duration) > 0.5:
            raise ValueError("Source mismatch. Select the same audio as the saved session.")
        result = Analysis(data["name"], duration, data["method"], source_id=source_id)
        for i, row in enumerate(data["tracks"], 1):
            row.pop("export", None)
            track = Track(**row)
            if not all(isinstance(v, str) for v in (track.title, track.artist)):
                raise ValueError("Invalid track label.")
            c = track.correction
            if c is not None:
                if not all(0 <= c[k] < duration for k in ("original", "suggested")) or not 0 <= c["confidence"] <= 1:
                    raise ValueError("Invalid timing suggestion.")
                if abs(c["original"]-c["suggested"]) > 10 or c["status"] not in {
                        "pending", "accepted", "rejected", "aligned", "edited"}:
                    raise ValueError("Invalid correction status or offset.")
                c.pop("preview", None)
                if c["status"] != "aligned":
                    c["preview"] = f"preview-{i:03}.wav"
                    c["preview_start"] = max(0, min(c["original"], c["suggested"]) - 5)
            result.tracks.append(track)
        if not result.tracks or not math.isfinite(duration):
            raise ValueError("Invalid tracklist or duration.")
        validate(result)
        return result
    except (TypeError, KeyError, AttributeError, json.JSONDecodeError) as error:
        raise ValueError("Session metadata is damaged or incomplete.") from error


def analyze(url, file, listing, mode, identify, threshold, minimum, progress):
    url = url.strip()
    if bool(url) == bool(file):
        raise ValueError("Choose one source, either a YouTube URL or a local file.")
    config.TEMP_DIR.mkdir(exist_ok=True, parents=True)
    folder = Path(tempfile.mkdtemp(dir=config.TEMP_DIR, prefix="ui-"))
    try:
        progress(.05, desc="Reading source")
        if url:
            info = youtube.fetch_info(url)
            result = chapter_extractor.extract(info)
            source_id = "youtube:" + info["id"]
            progress(.15, desc="Downloading audio")
            source = youtube.download_audio(url, folder)
        else:
            source = folder / ("source" + Path(file).suffix)
            shutil.copyfile(file, source)
            result = Analysis(Path(file).stem, None)
            source_id = "sha256:" + digest(source)
        result.duration = audio.probe(source)
        result.source_id = source_id
        dest = config.OUTPUT_DIR / safe_name(result.name[:65]) / ("ui-" + uuid.uuid4().hex[:10])
        if listing and Path(listing).suffix.lower() == ".json":
            progress(.7, desc="Restoring session")
            result = restore(listing, source_id, result.duration)
            session = Session(folder, source, dest / "metadata.json", result)
            hybrid.save(result, session.metadata)
            return session
        result.tracks = [t for t in result.tracks if t.start < result.duration]
        if result.tracks:
            result.tracks[-1].end = result.duration
        if listing:
            result.tracks, result.warnings = tracklist_parser.load_file(listing, result.duration)
            if not result.tracks:
                raise ValueError("The tracklist contains no valid timestamps.")
            result.method = "manual"
        if mode == "Hybrid" and not result.tracks:
            raise ValueError("Hybrid requires chapters or a TXT/CSV tracklist.")
        labels = result.tracks
        detect = mode == "Audio only" or not labels
        if detect or identify or mode == "Hybrid":
            progress(.3, desc="Preparing audio for analysis")
            wav = audio.extract_audio(source, folder / "analysis.wav")
            if detect or mode == "Hybrid":
                from .audio_detector import detect_tracks, find_boundaries
                progress(.45, desc="Detecting changes in the audio")
                if detect:
                    result.tracks = detect_tracks(wav, result.duration, threshold=threshold, min_track=minimum,
                                                  prefer_gaps=mode == "Automatic")
                    result.method = "audio"
                    result.warnings = []
                else:
                    marks = find_boundaries(wav, threshold=threshold, min_track=minimum, prefer_gaps=False)
                    hybrid.suggest(wav, result.tracks, marks, dest)
            if identify:
                from .identify import identify as recognize
                progress(.78, desc="Matching fingerprints")
                recognize(wav, result, labels)
            if mode == "Hybrid":
                result.method = "hybrid"
            wav.unlink()
        session = Session(folder, source, dest / "metadata.json", result)
        hybrid.save(result, session.metadata)
        return session
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise


def rows(result):
    return [[timestamp(t.start), t.title, t.artist] for t in result.tracks]


def validate(result):
    for i, t in enumerate(result.tracks):
        t.end = result.tracks[i+1].start if i+1 < len(result.tracks) else result.duration
        if not 0 <= t.start < t.end <= result.duration:
            raise ValueError(f"Check the order and duration in row {i+1}.")


def candidates(track):
    info = track.identification or {}
    if not info.get("candidate"):
        return []
    return [info["candidate"], *info.get("alternatives", [])]


def decide_identity(track, number, action, choice):
    hits = candidates(track)
    if not hits:
        raise ValueError("No AcoustID matches for this track.")
    info = track.identification
    if action == "Accept title":
        options = {f"{number}:{i}": hit for i, hit in enumerate(hits)}
        if choice not in options:
            raise ValueError("Choose a title and artist for this track first.")
        hit = options[choice]
        if info["status"] not in ("accepted", "applied", "matched"):
            info["before_choice"] = dict(title=track.title, artist=track.artist)
        track.title, track.artist = hit["title"], hit["artist"]
        info.update(status="accepted", selected=hits.index(hit))
    else:
        if info["status"] in ("accepted", "applied", "matched"):
            previous = info.get("before_choice", info["original"])
            track.title, track.artist = previous["title"], previous["artist"]
        info.pop("selected", None)
        info["status"] = "rejected"


def edit(session, table, number, action, position="", choice=None):
    if not session:
        raise ValueError("Analyze a source first.")
    result = deepcopy(session.result)
    tracks = result.tracks
    if len(table) != len(tracks):
        raise ValueError("Use the editor buttons to change the number of tracks.")
    for t, (start, title, artist) in zip(tracks, table):
        start = tracklist_parser.parse_time(str(start))
        if start != t.start and t.correction:
            t.correction["status"] = "edited"
        t.start = start
        names = (str(title or "").strip() or "Unknown", str(artist or "").strip() or "Unknown")
        if names != (t.title, t.artist) and t.identification:
            t.identification["status"] = "edited"
            t.identification.pop("selected", None)
        t.title, t.artist = names
    validate(result)
    i = int(number or 0) - 1
    if not 0 <= i < len(tracks):
        raise ValueError("Select a track number from the table.")
    t = tracks[i]
    if action in ("Add", "Split"):
        point = tracklist_parser.parse_time(position)
        if action == "Split" and not t.start < point < t.end:
            raise ValueError("The split point must be inside the selected track.")
        tracks.append(Track(point, "Unknown"))
        tracks.sort(key=lambda item: item.start)
        i = next(j for j, item in enumerate(tracks) if item.start == point)
    elif action in ("Delete", "Merge"):
        if len(tracks) == 1 or (action == "Merge" and i == len(tracks)-1):
            raise ValueError("Cannot merge without a following track or delete the only remaining track.")
        del tracks[i + int(action == "Merge")]
        i = min(i, len(tracks)-1)
    elif action in ("Accept title", "Reject title"):
        decide_identity(t, number, action, choice)
    elif action in ("Accept", "Reject"):
        c = t.correction
        if not c or c["status"] == "aligned":
            raise ValueError("This track has no timing suggestion.")
        t.start = c["suggested" if action == "Accept" else "original"]
        c["status"] = "accepted" if action == "Accept" else "rejected"
    validate(result)
    hybrid.save(result, session.metadata)
    session.result = result
    return i + 1


def preview(session, number):
    t = session.result.tracks[number-1]
    c = t.correction or {}
    start, length = max(0, t.start-5), 12
    path = session.folder / f"preview-{start:.3f}.wav"
    if c.get("preview") and c["status"] != "edited":
        path = session.metadata.parent / c["preview"]
        start = c["preview_start"]
        length = max(c["original"], c["suggested"]) + 5 - start
    if path.is_file():
        return str(path)
    temp = path.with_suffix(".part.wav")
    audio._run([audio.find_tool("ffmpeg"), "-v", "error", "-nostdin", "-ss",
                str(start), "-i", str(session.source), "-t", str(length),
                "-vn", "-ac", "1", "-ar", "22050", "-y", str(temp)])
    temp.replace(path)
    return str(path)
