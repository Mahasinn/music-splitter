"""Logika editor sesi lokal. Setiap perubahan divalidasi sebelum disimpan."""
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
    """Buka salinan sesi tanpa mempercayai jalur file dari JSON."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        if not data.get("source_id"):
            raise ValueError("Metadata lama tanpa identitas sumber tidak dapat dipulihkan otomatis.")
        if data["source_id"] != source_id or abs(data["duration"] - duration) > 0.5:
            raise ValueError("Sumber berbeda dari sesi tersimpan. Pilih audio yang sama.")
        result = Analysis(data["name"], duration, data["method"], source_id=source_id)
        for i, row in enumerate(data["tracks"], 1):
            row.pop("export", None)
            track = Track(**row)
            if not all(isinstance(v, str) for v in (track.title, track.artist)):
                raise ValueError("Label lagu tidak valid.")
            c = track.correction
            if c is not None:
                if not all(0 <= c[k] < duration for k in ("original", "suggested")) or not 0 <= c["confidence"] <= 1:
                    raise ValueError("Usulan koreksi tidak valid.")
                if abs(c["original"]-c["suggested"]) > 10 or c["status"] not in {
                        "pending", "accepted", "rejected", "aligned", "edited"}:
                    raise ValueError("Status atau jarak koreksi tidak valid.")
                c.pop("preview", None)
                if c["status"] != "aligned":
                    c["preview"] = f"preview-{i:03}.wav"
                    c["preview_start"] = max(0, min(c["original"], c["suggested"]) - 5)
            result.tracks.append(track)
        if not result.tracks or not math.isfinite(duration):
            raise ValueError("Daftar lagu atau durasi tidak valid.")
        validate(result)
        return result
    except (TypeError, KeyError, AttributeError, json.JSONDecodeError) as error:
        raise ValueError("Metadata sesi rusak atau tidak lengkap.") from error


def analyze(url, file, listing, mode, identify, threshold, minimum, progress):
    url = url.strip()
    if bool(url) == bool(file):
        raise ValueError("Pilih satu sumber, URL YouTube atau file lokal.")
    config.TEMP_DIR.mkdir(exist_ok=True, parents=True)
    folder = Path(tempfile.mkdtemp(dir=config.TEMP_DIR, prefix="ui-"))
    try:
        progress(.05, desc="Membaca sumber")
        if url:
            info = youtube.fetch_info(url)
            result = chapter_extractor.extract(info)
            source_id = "youtube:" + info["id"]
            progress(.15, desc="Mengunduh audio")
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
            progress(.7, desc="Memulihkan sesi")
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
                raise ValueError("Tracklist tidak berisi waktu yang valid.")
            result.method = "manual"
        if mode == "Hybrid" and not result.tracks:
            raise ValueError("Hybrid memerlukan chapter atau tracklist TXT/CSV.")
        labels = result.tracks
        detect = mode == "Deteksi audio" or not labels
        if detect or identify or mode == "Hybrid":
            progress(.3, desc="Menyiapkan audio analisis")
            wav = audio.extract_audio(source, folder / "analysis.wav")
            if detect or mode == "Hybrid":
                from .audio_detector import detect_tracks, find_boundaries
                progress(.45, desc="Mendeteksi perubahan suara")
                if detect:
                    result.tracks = detect_tracks(wav, result.duration, threshold=threshold, min_track=minimum,
                                                  prefer_gaps=mode == "Otomatis")
                    result.method = "audio"
                    result.warnings = []
                else:
                    marks = find_boundaries(wav, threshold=threshold, min_track=minimum, prefer_gaps=False)
                    hybrid.suggest(wav, result.tracks, marks, dest)
            if identify:
                from .identify import identify as recognize
                progress(.78, desc="Mencocokkan fingerprint")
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
            raise ValueError(f"Periksa urutan dan durasi pada baris {i+1}.")


def candidates(track):
    info = track.identification or {}
    if not info.get("candidate"):
        return []
    return [info["candidate"], *info.get("alternatives", [])]


def decide_identity(track, number, action, choice):
    hits = candidates(track)
    if not hits:
        raise ValueError("Tidak ada kandidat AcoustID untuk lagu ini.")
    info = track.identification
    if action == "Terima judul":
        options = {f"{number}:{i}": hit for i, hit in enumerate(hits)}
        if choice not in options:
            raise ValueError("Pilih judul dan artis untuk lagu ini terlebih dahulu.")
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
        raise ValueError("Analisis sumber terlebih dahulu.")
    result = deepcopy(session.result)
    tracks = result.tracks
    if len(table) != len(tracks):
        raise ValueError("Gunakan tombol editor untuk mengubah jumlah lagu.")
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
        raise ValueError("Pilih nomor lagu dalam tabel.")
    t = tracks[i]
    if action in ("Tambah", "Pisah"):
        point = tracklist_parser.parse_time(position)
        if action == "Pisah" and not t.start < point < t.end:
            raise ValueError("Titik pisah harus berada di dalam lagu terpilih.")
        tracks.append(Track(point, "Unknown"))
        tracks.sort(key=lambda item: item.start)
        i = next(j for j, item in enumerate(tracks) if item.start == point)
    elif action in ("Hapus", "Gabung"):
        if len(tracks) == 1 or (action == "Gabung" and i == len(tracks)-1):
            raise ValueError("Tidak ada lagu berikutnya untuk digabung atau hanya tersisa satu lagu.")
        del tracks[i + int(action == "Gabung")]
        i = min(i, len(tracks)-1)
    elif action in ("Terima judul", "Tolak judul"):
        decide_identity(t, number, action, choice)
    elif action in ("Terima", "Tolak"):
        c = t.correction
        if not c or c["status"] == "aligned":
            raise ValueError("Lagu ini tidak memiliki usulan koreksi.")
        t.start = c["suggested" if action == "Terima" else "original"]
        c["status"] = "accepted" if action == "Terima" else "rejected"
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
