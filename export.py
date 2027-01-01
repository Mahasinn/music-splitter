"""Ekspor metadata MusicSplitter dari file lokal atau URL."""
import argparse
import sys
import tempfile
from pathlib import Path
from mutagen import MutagenError
import config
from modules import youtube, audio_extractor
from modules.exporter import BITRATES, export


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="MusicSplitter — Ekspor lagu dari metadata.json")
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--file", type=Path)
    src.add_argument("--url")
    p.add_argument("--metadata", type=Path, required=True)
    p.add_argument("--format", choices=["mp3", "wav", "flac"], default="mp3")
    p.add_argument("--bitrate", type=int, choices=BITRATES, default=192)
    p.add_argument("--fade", type=float, default=0, help="detik fade masuk dan keluar")
    p.add_argument("--padding", type=float, default=0, help="detik tambahan di kedua sisi")
    a = p.parse_args()
    if not a.metadata.is_file():
        p.error("metadata.json tidak ditemukan")
    try:
        config.TEMP_DIR.mkdir(exist_ok=True, parents=True)
        with tempfile.TemporaryDirectory(dir=config.TEMP_DIR) as folder:
            source = a.file or youtube.download_audio(a.url, Path(folder))
            out = export(source, a.metadata, a.format, a.bitrate, a.fade, a.padding)
        print("Tersimpan:", out)
    except (OSError, ValueError, KeyError, TypeError, MutagenError,
            youtube.YouTubeError, audio_extractor.AudioError) as error:
        sys.exit(f"ERROR: {error}")


if __name__ == "__main__":
    main()
