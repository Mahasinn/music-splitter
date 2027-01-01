"""Identify mono WAV segments while preserving track boundaries."""
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import wave
import unicodedata
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

import config


def fingerprint(source, start, duration, executable):
    with tempfile.TemporaryDirectory(dir=config.TEMP_DIR) as folder:
        clip = Path(folder) / "clip.wav"
        rate = source.getframerate()
        source.setpos(round(start * rate))
        with wave.open(str(clip), "wb") as dest:
            dest.setparams(source.getparams())
            dest.writeframes(source.readframes(round(min(duration, 120) * rate)))
        run = subprocess.run([executable, "-json", str(clip)], capture_output=True, timeout=45)
        if run.returncode:
            raise ValueError("fpcalc could not read the segment")
        return json.loads(run.stdout)["fingerprint"]


def normalize(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if c.isalnum())


def reconcile(track, candidates, manual=False):
    """Keep title and artist pairs together and distinguish match scores from boundary scores."""
    original = dict(title=track.title, artist=track.artist)
    info = track.identification = dict(original=original, status="no_match")
    if not candidates:
        return
    top = candidates[0]
    info.update(candidate=top, status="review")
    title, artist = top["title"], top["artist"]
    same = normalize(track.title) == normalize(title)
    artist_known = track.artist != "Unknown"
    if artist_known and normalize(track.artist) != normalize(artist):
        return
    seen = {(normalize(title), normalize(artist))}
    alternatives = []
    for other in candidates[1:]:
        pair = normalize(other["title"]), normalize(other["artist"])
        if pair not in seen and other["score"] > top["score"] - 0.05:
            alternatives.append(other)
            seen.add(pair)
    if alternatives:
        info["alternatives"] = alternatives
        return
    if track.title != "Unknown" and not same:
        if manual or top["score"] < 0.85 or artist == "Unknown":
            return
    if not same:
        track.title = title
    if not artist_known:
        track.artist = artist
    info["status"] = "matched" if same else "applied"


def lookup(db, key, duration, fp):
    row = db.execute("SELECT result FROM candidates WHERE duration=? AND fp=?",
                     (duration, fp)).fetchone()
    if row:
        return json.loads(row[0])
    body = urlencode(dict(client=key, duration=duration, fingerprint=fp,
                          meta="recordings", format="json")).encode()
    time.sleep(0.4)
    with urlopen("https://api.acoustid.org/v2/lookup", data=body, timeout=15) as response:
        data = json.load(response)
    if data.get("status") != "ok":
        raise ValueError("AcoustID rejected the request")
    results = data["results"]
    candidates = []
    for hit in results:
        for rec in hit.get("recordings", []):
            if rec.get("title") and hit["score"] >= 0.7:
                artists = ", ".join(a["name"] for a in rec.get("artists", []) if a.get("name"))
                candidates.append(dict(title=rec["title"], artist=artists or "Unknown", score=hit["score"]))
    candidates.sort(key=lambda item: item["score"], reverse=True)
    db.execute("INSERT OR REPLACE INTO candidates VALUES (?,?,?)", (duration, fp, json.dumps(candidates)))
    db.commit()
    return candidates


def identify(wav, result, references):
    key = os.getenv("ACOUSTID_API_KEY", "").strip()
    binary = shutil.which("fpcalc", path=str(Path(sys.executable).parent)) or shutil.which("fpcalc")
    online = bool(key and binary)
    if not online:
        result.warnings.append("AcoustID disabled. Check ACOUSTID_API_KEY and fpcalc.")
    folder = config.BASE_DIR / "database"
    folder.mkdir(exist_ok=True)
    db = sqlite3.connect(folder / "acoustid.sqlite")
    try:
        db.execute("CREATE TABLE IF NOT EXISTS candidates(duration INTEGER, fp TEXT, result TEXT, PRIMARY KEY(duration,fp))")
        with wave.open(str(wav), "rb") as source:
            for i, track in enumerate(result.tracks, 1):
                near = [r for r in references if abs(r.start - track.start) <= 3]
                ref = min(near, key=lambda r: abs(r.start - track.start), default=track)
                if re.fullmatch(r"Track \d+", track.title):
                    track.title = "Unknown" if re.fullmatch(r"Track \d+", ref.title) else ref.title
                if track.artist == "Unknown":
                    track.artist = ref.artist
                if not online or "Unknown" not in (track.title, track.artist):
                    continue
                end = track.end if track.end is not None else source.getnframes()/source.getframerate()
                duration = end - track.start
                try:
                    fp = fingerprint(source, track.start, duration, binary)
                    match = lookup(db, key, round(duration), fp)
                except (OSError, ValueError, KeyError, wave.Error, subprocess.TimeoutExpired) as error:
                    result.warnings.append(f"Track {i}: identification failed ({type(error).__name__}).")
                    if isinstance(error, HTTPError):
                        online = False
                        reason = f"HTTP {error.code}"
                        if error.code == 400:
                            try:
                                if json.loads(error.read(8192))["error"]["code"] == 4:
                                    reason += ", invalid ACOUSTID_API_KEY. Set your application key in .env"
                            except (OSError, ValueError, KeyError, TypeError):
                                pass
                        result.warnings.append(f"AcoustID stopped ({reason}).")
                    continue
                reconcile(track, match, manual=result.method == "manual")
    finally:
        db.close()
