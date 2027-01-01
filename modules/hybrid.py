"""Audio-based timing suggestions and offline review."""
import json
import math
import tempfile
import wave
from pathlib import Path

from .metadata import Analysis, Track


def suggest(wav, tracks, marks, folder, radius=10):
    """Assign each detected boundary to at most one track."""
    folder.mkdir(parents=True, exist_ok=True)
    pairs = sorted((abs(t.start - pos), -score, i, pos)
                   for i, t in enumerate(tracks) if t.start > 0
                   for pos, score in marks
                   if abs(t.start - pos) <= radius
                   and (tracks[i-1].start if i else 0) < pos < t.end)
    used = set()
    with wave.open(str(wav), "rb") as source:
        rate = source.getframerate()
        for _, negative_score, i, pos in pairs:
            track = tracks[i]
            if track.correction or pos in used:
                continue
            used.add(pos)
            if track.start == pos:
                track.correction = dict(original=pos, suggested=pos, confidence=-negative_score,
                                        status="aligned")
                continue
            start = max(0, min(track.start, pos) - 5)
            stop = max(track.start, pos) + 5
            name = f"preview-{i+1:03}.wav"
            source.setpos(round(start * rate))
            with wave.open(str(folder / name), "wb") as dest:
                dest.setparams(source.getparams())
                dest.writeframes(source.readframes(round((stop - start) * rate)))
            track.correction = dict(original=track.start, suggested=pos,
                                    confidence=-negative_score, status="pending",
                                    preview=name, preview_start=start)


def review(path, accept, reject):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("method") != "hybrid":
        raise ValueError("Select a metadata.json file generated with --hybrid.")
    try:
        data["tracks"] = [Track(**t) for t in data["tracks"]]
        result = Analysis(**data)
        if not result.tracks or not math.isfinite(result.duration):
            raise ValueError("Invalid duration or tracklist.")
        for track in result.tracks:
            if not math.isfinite(track.start):
                raise ValueError("Invalid start time.")
            if track.correction is not None:
                change = track.correction
                if change["status"] not in {"pending", "aligned", "accepted", "rejected"}:
                    raise ValueError("Invalid correction status.")
                if not all(math.isfinite(change[k]) for k in ("original", "suggested", "confidence")):
                    raise ValueError("Invalid correction value.")
    except (KeyError, TypeError) as error:
        raise ValueError("Hybrid metadata is incomplete or damaged.") from error
    if set(accept) & set(reject):
        raise ValueError("Cannot accept and reject the same track.")
    for number in set(accept + reject):
        if not 1 <= number <= len(result.tracks):
            raise ValueError(f"Track number {number} is out of range.")
        track = result.tracks[number - 1]
        change = track.correction
        if not change or change["status"] == "aligned":
            raise ValueError(f"Track {number} has no timing suggestion.")
        approved = number in accept
        change["status"] = "accepted" if approved else "rejected"
        track.start = change["suggested" if approved else "original"]
    for i, track in enumerate(result.tracks):
        track.end = result.tracks[i+1].start if i+1 < len(result.tracks) else result.duration
        if not math.isfinite(track.start) or not 0 <= track.start < track.end:
            raise ValueError("The correction would put tracks out of order.")
    return result


def save(result, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        json.dump(result.to_dict(), f, ensure_ascii=False, indent=2)
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
