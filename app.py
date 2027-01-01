import argparse
import wave
import re
import sys
import sqlite3
import tempfile
from pathlib import Path
import config
from modules import audio_extractor, chapter_extractor, tracklist_parser, youtube, hybrid
from modules.evaluation import evaluate
from modules.metadata import Analysis, format_time

def analyze(a, result, detect, folder, out):
    """Ganti daftar track dengan hasil deteksi audio, lalu evaluasi."""
    from modules.audio_detector import detect_tracks
    labels = reference = result.tracks
    if a.truth:
        reference, _ = tracklist_parser.load_file(a.truth, result.duration, a.order)
    downloaded, wav = None, folder / "analysis.wav"
    try:
        if a.url:
            print("Mengunduh audio...")
            downloaded = youtube.download_audio(a.url, folder)
        print("Menganalisis audio...")
        audio_extractor.extract_audio(downloaded or a.file, wav)
        if a.hybrid:
            from modules.audio_detector import find_boundaries
            if result.duration is None:
                result.duration = result.tracks[-1].end = audio_extractor.probe(wav)
            marks = find_boundaries(wav, min_track=a.min_track, threshold=a.threshold, prefer_gaps=False)
            hybrid.suggest(wav, result.tracks, marks, out.parent)
        elif detect:
            result.tracks = detect_tracks(wav, result.duration or audio_extractor.probe(wav),
                                          min_track=a.min_track, threshold=a.threshold)
            result.method, result.warnings = "audio", []
        if a.identify:
            from modules.identify import identify
            identify(wav, result, labels)
        if a.hybrid:
            result.method = "hybrid"
    finally:
        wav.unlink(missing_ok=True)
        if downloaded:
            downloaded.unlink(missing_ok=True)
    if not detect:
        return
    truth = [t.start for t in reference if t.start > 0]
    if truth:
        for tolerance in (3, 10):
            m = evaluate([t.start for t in result.tracks[1:]], truth, tolerance)
            print(f"Evaluasi (toleransi {tolerance} dtk):",
                  {k: v if v is None else round(v, 2) for k, v in m.items()})

def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="MusicSplitter — Analisis audio dan tinjau batas lagu")
    p.add_argument("--hybrid", action="store_true", help="usulkan koreksi chapter atau tracklist")
    p.add_argument("--accept", nargs="+", type=int, default=[], metavar="N")
    p.add_argument("--reject", nargs="+", type=int, default=[], metavar="N")
    p.add_argument("--identify", action="store_true", help="kenali lagu dengan tracklist dan AcoustID")
    p.add_argument("--edit", nargs=3, action="append", metavar=("N", "JUDUL", "ARTIS"),
                   help="ubah judul dan artis track nomor N, mulai 1")
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--url")
    source.add_argument("--file")
    source.add_argument("--review", type=Path, help="tinjau metadata.json hybrid secara offline")
    p.add_argument("--tracklist", help="file TXT/CSV")
    p.add_argument("--order", choices=["title-artist", "artist-title"], default="title-artist")
    p.add_argument("--truth", help="tracklist pembanding (TXT/CSV) untuk mengukur akurasi deteksi")
    p.add_argument("--min-track", type=float, default=60, help="durasi lagu minimum (detik)")
    p.add_argument("--threshold", type=float, default=0.4, help="naikkan jika batas terlalu banyak")
    p.add_argument("--detect", action="store_true", help="dengan --url: unduh audio lalu deteksi dari suara")
    a = p.parse_args()
    if a.review and (a.hybrid or a.tracklist or a.detect or a.truth or a.identify):
        p.error("--review hanya untuk keputusan dan edit offline")
    if not a.review and (a.accept or a.reject):
        p.error("--accept dan --reject memerlukan --review")
    if a.hybrid and (a.detect or a.truth):
        p.error("Gunakan --hybrid terpisah dari --detect dan --truth")
    try:
        if a.review:
            result = hybrid.review(a.review, a.accept, a.reject)
        elif a.url:
            result = chapter_extractor.extract(youtube.fetch_info(a.url), a.order)
        else:
            result = Analysis(Path(a.file).stem, audio_extractor.probe(a.file))
        if a.tracklist:
            result.tracks, result.warnings = tracklist_parser.load_file(a.tracklist, result.duration, a.order)
            result.method = "manual"
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", result.name)[:80].strip(" .") or "video"
        out = a.review or config.OUTPUT_DIR / name / "metadata.json"
        if a.hybrid:
            if not result.tracks:
                p.error("--hybrid memerlukan chapter, deskripsi bertimestamp atau --tracklist")
            out.parent.mkdir(parents=True, exist_ok=True)
            out = Path(tempfile.mkdtemp(prefix="hybrid-", dir=out.parent)) / "metadata.json"
        detect = not a.hybrid and not a.tracklist and bool(a.file or a.detect or a.truth or (a.identify and not result.tracks))
        if detect or a.identify or a.hybrid:
            config.TEMP_DIR.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=config.TEMP_DIR) as folder:
                analyze(a, result, detect, Path(folder), out)
        for number, title, artist in a.edit or []:
            index = int(number) - 1
            if not 0 <= index < len(result.tracks):
                p.error("Nomor track di luar daftar")
            track = result.tracks[index]
            track.title, track.artist = title.strip() or "Unknown", artist.strip() or "Unknown"
            if track.identification:
                track.identification["status"] = "edited"
        if not a.review or a.accept or a.reject or a.edit:
            hybrid.save(result, out)
    except (youtube.YouTubeError, audio_extractor.AudioError, OSError, ValueError, sqlite3.Error, wave.Error) as error:
        sys.exit(f"ERROR: {error}")
    print(f"{result.name} | durasi {format_time(result.duration)} | metode {result.method}")
    for i, t in enumerate(result.tracks, 1):
        print(f"{i:02} {format_time(t.start)} - {format_time(t.end)}  {t.title} | {t.artist}" + (f" | {t.confidence:.0%}" if t.confidence else ""))
        c = t.correction
        if c and c.get("preview"):
            print(f"   {c['status']} | asli {c['original']:g} s | saran {c['suggested']:g} s | skor {c['confidence']:.2f}")
            print(f"   {c['preview']} | posisi dalam klip {c['original']-c['preview_start']:g} s → {c['suggested']-c['preview_start']:g} s")
        info = t.identification
        if info and info["status"] == "review":
            for hit in [info["candidate"], *info.get("alternatives", [])]:
                print(f"   Periksa: {hit['title']} | {hit['artist']} (skor {hit['score']:.3f})")
        elif info and info["status"] == "applied" and info["original"]["title"] != "Unknown":
            print(f"   Judul awal: {info['original']['title']}")
    for warning in result.warnings:
        print("PERINGATAN:", warning)
    print("Tersimpan:", out)

if __name__ == "__main__":
    main()
