import argparse
import json
import re
import sys
from pathlib import Path
import config
from modules import audio_extractor, chapter_extractor, tracklist_parser, youtube
from modules.evaluation import evaluate
from modules.metadata import Analysis, format_time

def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="MusicSplitter - Phase 2")
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--url")
    source.add_argument("--file")
    p.add_argument("--tracklist", help="file TXT/CSV")
    p.add_argument("--order", choices=["title-artist", "artist-title"], default="title-artist")
    p.add_argument("--truth", help="tracklist pembanding (TXT/CSV) untuk mengukur akurasi deteksi")
    p.add_argument("--min-track", type=float, default=60, help="durasi lagu minimum (detik)")
    p.add_argument("--threshold", type=float, default=0.4, help="naikkan jika batas terlalu banyak")
    a = p.parse_args()
    try:
        if a.url:
            result = chapter_extractor.extract(youtube.fetch_info(a.url), a.order)
        else:
            result = Analysis(Path(a.file).stem, audio_extractor.probe(a.file))
        if a.tracklist:
            result.tracks, result.warnings = tracklist_parser.load_file(a.tracklist, result.duration, a.order)
            result.method = "manual"
        elif a.file:
            from modules.audio_detector import detect_tracks
            print("Menganalisis audio...")
            wav = audio_extractor.extract_audio(a.file, config.TEMP_DIR / "analysis.wav")
            result.tracks = detect_tracks(wav, result.duration, min_track=a.min_track, threshold=a.threshold)
            result.method = "audio"
            wav.unlink()
            if a.truth:
                truth, _ = tracklist_parser.load_file(a.truth, result.duration)
                m = evaluate([t.start for t in result.tracks[1:]], [t.start for t in truth if t.start > 0])
                print("Evaluasi (toleransi 3 dtk):", {k: v if v is None else round(v, 2) for k, v in m.items()})
    except (youtube.YouTubeError, audio_extractor.AudioError, OSError, UnicodeError) as error:
        sys.exit(f"ERROR: {error}")
    print(f"{result.name} | durasi {format_time(result.duration)} | metode {result.method}")
    for i, t in enumerate(result.tracks, 1):
        print(f"{i:02} {format_time(t.start)} - {format_time(t.end)}  {t.title} | {t.artist}" + (f" | {t.confidence:.0%}" if t.confidence else ""))
    for warning in result.warnings:
        print("PERINGATAN:", warning)
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", result.name)[:80].strip(" .") or "video"
    out = config.OUTPUT_DIR / name / "metadata.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    print("Tersimpan:", out)

if __name__ == "__main__":
    main()
