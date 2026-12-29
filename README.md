# MusicSplitter (Phase 2)

## Instalasi (Windows 11, PowerShell)
    winget install Python.Python.3.11
    winget install Gyan.FFmpeg
    winget install DenoLand.Deno    # dibutuhkan yt-dlp untuk YouTube
    # buka PowerShell baru, masuk ke folder proyek
    py -3.11 -m venv .venv
    .\.venv\Scripts\python -m pip install -r requirements.txt
    copy .env.example .env

## Menjalankan
    .\.venv\Scripts\python app.py --url "https://youtu.be/ID_VIDEO"
    .\.venv\Scripts\python app.py --file "mix.mp4" --tracklist daftar.txt
    .\.venv\Scripts\python -m pytest -q

Default urutan "Judul - Artis". Untuk "Artis - Judul" pakai --order artist-title.
Gunakan hanya konten yang Anda miliki atau diizinkan.

## Deteksi audio (Phase 2)
    python app.py --file mix.mp3 --min-track 90 --threshold 0.45
    python app.py --file mix.mp3 --truth daftar.txt   # ukur precision/recall/F1
