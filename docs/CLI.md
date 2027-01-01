# MusicSplitter CLI

Follow the [Windows setup guide](../README.md#windows-setup). Run these commands in PowerShell from the project folder.

## Analyze and export

```powershell
$python = ".\venv\Scripts\python.exe"
& $python app.py --file "mix.mp3"
$metadata = Read-Host "Path to metadata.json printed by the analysis"
& $python export.py --file "mix.mp3" --metadata $metadata --format mp3 --bitrate 192
```

Use the same source for export. You can also choose `wav` or `flac`. Both `--fade` and `--padding` apply to each end of a track in seconds and default to zero.

For YouTube, `--url` alone reads chapters and the description. Add `--detect` to download temporary audio for detection. Use `--identify` after [setting up AcoustID](../README.md#optional-track-identification).

```powershell
$url = Read-Host "YouTube URL"
& $python app.py --url $url --detect --identify
```

For too many cuts, raise `--threshold` above 0.4 or `--min-track` above 60 seconds. Lower them for missed transitions. Run each script with `--help` for all options.

## Tracklists and corrections

Count timestamps from the start of the compilation. TXT uses title then artist by default.

```text
00:00 Title A - Artist A
04:35 Title B - Artist B
```

Use `--order artist-title` for artist-first TXT files. CSV uses a fixed column order.

```csv
start,title,artist
00:00,Title A,Artist A
04:35,Title B,Artist B
```

Use `--tracklist` to set boundaries. Add `--hybrid` to request timing suggestions.

```powershell
& $python app.py --file "mix.mp3" --tracklist "tracks.csv" --hybrid
$metadata = Read-Host "Path to metadata.json printed by the analysis"
& $python app.py --review $metadata
```

Listen to the previews in the output folder. For a suggestion on track 2, use `--review $metadata --accept 2` to apply it or `--review $metadata --reject 2` to restore the original time. Decisions update the same file. Pass `--metadata $metadata` when exporting.

## Testing

```powershell
& $python -m pytest -q
& $python app.py --file "mix.mp3" --truth "tracks.csv"
& $python benchmark.py "audio-mono.wav"
```

- `--truth` compares detected boundaries with a reference tracklist at 3- and 10-second tolerances.
- The benchmark requires a 22,050 Hz mono WAV. It measures detection time and peak Python process memory with cold and warm caches.
- If FFmpeg is missing, set `FFMPEG_DIR` in `.env` to the folder containing `ffmpeg.exe` and `ffprobe.exe`.
