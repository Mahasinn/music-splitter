# MusicSplitter

Aplikasi Python untuk memecah kompilasi musik panjang menjadi lagu-lagu terpisah dan mengenali judulnya. Berjalan lokal, CPU saja. Target: Windows 11, Python 3.11, RAM 8 GB.

> **Status: Phase 2 dari 7.** Saat ini aplikasi hanya **membuat daftar lagu** (waktu mulai dan selesai) lewat command line. Aplikasi **belum memotong MP3**, belum mengenali lagu, dan belum punya antarmuka grafis.

## Fitur yang sudah ada
- Membaca metadata YouTube (chapter atau timestamp di deskripsi), tanpa mengunduh media.
- Membaca tracklist manual dari TXT atau CSV.
- Mendeteksi batas lagu dari file audio/video lokal.
- Mengukur akurasi deteksi (precision, recall, F1, selisih waktu).

## Instalasi (PowerShell)

1. Pasang program pendukung, lalu buka PowerShell baru:

       winget install Python.Python.3.11
       winget install Gyan.FFmpeg
       winget install DenoLand.Deno
       winget install Git.Git

2. Ambil kode (setelah repo berisi):

       git clone https://github.com/Mahasinn/music-splitter.git
       cd music-splitter

3. Buat virtual environment dan pasang dependensi:

       py -3.11 -m venv venv
       .\venv\Scripts\activate
       pip install -r requirements.txt
       copy .env.example .env

Jika `activate` ditolak, jalankan `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## Cara pakai

Aktifkan venv dulu (`.\venv\Scripts\activate`).

**Dari URL YouTube** (hanya daftar lagu dari chapter/deskripsi):

    py app.py --url "https://youtu.be/ID_VIDEO"

**Dari file lokal** (deteksi otomatis):

    py app.py --file "D:\musik\mix.mp3"

**Dengan tracklist sendiri** (menggantikan hasil otomatis):

    py app.py --file "mix.mp3" --tracklist daftar.txt

**Mengukur akurasi deteksi** (`daftar.txt` berisi timestamp yang benar):

    py app.py --file "mix.mp3" --truth daftar.txt

### Opsi

| Opsi | Default | Fungsi |
|---|---|---|
| `--url` / `--file` | wajib salah satu | Sumber input |
| `--tracklist` | - | File TXT/CSV berisi daftar lagu |
| `--order` | `title-artist` | Pakai `artist-title` jika formatnya "Artis - Judul" (tidak berlaku untuk CSV) |
| `--truth` | - | Pembanding untuk evaluasi (dengan `--file`, tanpa `--tracklist`) |
| `--min-track` | `60` | Durasi lagu minimum, dalam detik |
| `--threshold` | `0.4` | Naikkan jika batas terlalu banyak, turunkan jika ada yang terlewat |

### Format tracklist

TXT:

    00:00 - Judul A - Artis A
    04:35 - Judul B - Artis B
    1:02:03 Judul C

CSV:

    start,title,artist
    00:00,Judul A,Artis A
    04:35,Judul B,Artis B

## Hasil

Disimpan di `output\<nama>\metadata.json`: nama, durasi, metode (`chapters`, `description`, `manual`, `audio`, `none`), daftar lagu, dan peringatan. Nilai `confidence` adalah perkiraan heuristik, bukan probabilitas.

## Struktur proyek

    app.py                    command line
    config.py                 path dan pengaturan .env
    modules/
      youtube.py              validasi URL dan metadata
      chapter_extractor.py    chapter atau deskripsi
      tracklist_parser.py     timestamp, TXT, CSV
      audio_extractor.py      FFmpeg/ffprobe
      audio_detector.py       deteksi batas lagu
      evaluation.py           metrik akurasi
      metadata.py             struktur data
    tests/                    pengujian dan audio sintetis

## Pengujian

    py -m pytest -q

Tes deteksi memakai audio sintetis, jadi hasilnya lebih baik daripada pada musik asli.

## Masalah umum

| Gejala | Solusi |
|---|---|
| `ffmpeg tidak ditemukan` | Buka PowerShell baru, atau isi `FFMPEG_DIR` di `.env` |
| Video tidak dapat diakses | Cek URL dan internet, lalu `pip install -U "yt-dlp[default]"` |
| Tidak ada tracklist | Gunakan `--tracklist`, atau `--file` untuk deteksi otomatis |
| Batas lagu meleset | Atur `--threshold` dan `--min-track` |

## Rencana
- [x] Phase 1: fondasi dan parser tracklist
- [x] Phase 2: deteksi audio
- [ ] Phase 3: identifikasi lagu (Chromaprint, AcoustID)
- [ ] Phase 4: hybrid engine dan koreksi manual
- [ ] Phase 5: ekspor MP3/WAV/FLAC, metadata, ZIP
- [ ] Phase 6: antarmuka Gradio
- [ ] Phase 7: optimasi

## Catatan penggunaan
Proses hanya konten yang Anda miliki atau diizinkan. Jangan commit file `.env`.

## Deteksi audio dari URL
    py app.py --url "URL" --detect
Audio diunduh sementara ke temp/, dianalisis, lalu dihapus. Chapter/deskripsi (atau --truth) dipakai sebagai pembanding.
