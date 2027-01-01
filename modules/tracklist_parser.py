import csv
import re
from pathlib import Path
from .metadata import Track

TIME = r"(?<![\d:.])(?:\d{1,2}:)?\d{1,3}:[0-5]\d(?:\.\d+)?(?![\d:])"
STAMP = rf"[\[\(]?\s*({TIME})\s*[\]\)]?"
RANGE = rf"(?:\s*[-–—~]\s*[\[\(]?{TIME}[\]\)]?)?"
PREFIX = r"^\s*(?:(?:\d{1,3}[.)]|[-*•►▶♪🎵])\s*)?"
AT_START = re.compile(PREFIX + STAMP + RANGE + r"\s*[-–—|:.]?\s*(.*)$")
AT_END = re.compile(PREFIX + r"(.*?)\s*[-–—|:@]?\s*" + STAMP + r"\s*$")

def parse_time(text):
    text = text.strip()
    if not re.fullmatch(TIME, text):
        raise ValueError(f"Invalid timestamp: {text!r}")
    parts = [float(p) for p in text.split(":")]
    if len(parts) == 3 and parts[1] >= 60:
        raise ValueError(f"Invalid minutes: {text!r}")
    total = 0.0
    for part in parts:
        total = total * 60 + part
    return total

def split_title(text, order="title-artist"):
    parts = re.split(r"\s+[-–—]\s+", text.strip(), maxsplit=1)
    if len(parts) < 2:
        return parts[0], "Unknown"
    first, second = parts
    return (first, second) if order == "title-artist" else (second, first)

def _candidates(text):
    start, end = [], []
    for line in text.splitlines():
        for pattern, bucket, t, n in ((AT_START, start, 1, 2), (AT_END, end, 2, 1)):
            m = pattern.match(line)
            if m:
                try:
                    bucket.append((parse_time(m[t]), m[n].strip(), line.strip()))
                except ValueError:
                    pass
                break
    # Use the most common style in the list.
    return start if len(start) >= len(end) else end

def _longest_increasing(items):
    best = []
    for i, item in enumerate(items):
        prev = max((best[j] for j in range(i) if items[j][0] < item[0]), key=len, default=[])
        best.append(prev + [i])
    return max(best, key=len, default=[])

def build_tracks(rows, duration=None, order="title-artist"):
    """rows: (seconds, label, original_row). Return (tracks, warnings)."""
    warnings, valid = [], []
    for row in rows:
        if duration and row[0] >= duration:
            warnings.append(f"Skipped timestamp outside the duration: {row[2]}")
        else:
            valid.append(row)
    keep = set(_longest_increasing(valid))
    warnings += [f"Skipped duplicate or out-of-order timestamp: {r[2]}" for i, r in enumerate(valid) if i not in keep]
    tracks = []
    for i in sorted(keep):
        seconds, label, _ = valid[i]
        title, artist = split_title(label, order)
        tracks.append(Track(seconds, title or f"Track {len(tracks) + 1:02}", artist))
    for track, nxt in zip(tracks, tracks[1:]):
        track.end = nxt.start
    if tracks:
        tracks[-1].end = duration
    return tracks, warnings

def parse_text(text, duration=None, order="title-artist"):
    return build_tracks(_candidates(text), duration, order)

def load_file(path, duration=None, order="title-artist"):
    """Accept free-form TXT or CSV with start,title,artist columns and an optional header."""
    path = Path(path)
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() != ".csv":
        return parse_text(text, duration, order)
    rows, artists, warnings = [], {}, []
    for number, cells in enumerate(csv.reader(text.splitlines()), 1):
        if not cells or (number == 1 and cells[0].strip().lower() in ("start", "time", "timestamp")):
            continue
        try:
            seconds = parse_time(cells[0])
        except ValueError as error:
            warnings.append(f"Row {number}: {error}")
            continue
        rows.append((seconds, "", f"row {number}"))
        artists.setdefault(seconds, [c.strip() for c in cells[1:3]])
    tracks, more = build_tracks(rows, duration)
    for i, track in enumerate(tracks, 1):
        cells = artists[track.start] + ["", ""]
        track.title, track.artist = cells[0] or f"Track {i:02}", cells[1] or "Unknown"
    return tracks, warnings + more
