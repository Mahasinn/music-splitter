# MusicSplitter

Aplikasi Python untuk memecah kompilasi musik panjang menjadi lagu-lagu terpisah dan mengenali judulnya. Berjalan lokal, CPU saja. Target: Windows 11, Python 3.11, RAM 8 GB.

> **Phase 5 dari 7.** CLI membuat daftar lagu, mengenali rekaman, memberi saran koreksi waktu dan mengekspor audio per lagu. Antarmuka grafis belum tersedia.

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
- [x] Phase 3: identifikasi lagu (Chromaprint, AcoustID)
- [x] Phase 4: hybrid engine dan koreksi manual
- [x] Phase 5: ekspor MP3/WAV/FLAC, metadata, ZIP
- [ ] Phase 6: antarmuka Gradio
- [ ] Phase 7: optimasi

## Catatan penggunaan
Proses hanya konten yang Anda miliki atau diizinkan. Jangan commit file `.env`.

## Deteksi audio dari URL
    py app.py --url "URL" --detect
Audio diunduh sementara ke temp/, dianalisis, lalu dihapus. Chapter/deskripsi (atau --truth) dipakai sebagai pembanding.

### Uji Windows pada K-DST

Pada video U-89904KimI (64 menit 30 detik), 13 batas chapter menjadi pembanding. Kedua toleransi, 3 dan 10 detik, menghasilkan metrik yang sama.

| Threshold | Min-track (detik) | Batas terdeteksi | Precision | Recall | F1 | Rata-rata galat cocok (detik) |
|---|---|---|---|---|---|---|
| 0.4 | 60 | 37 | 0.35 | 1.00 | 0.52 | 0.58 |
| 0.5 | 150 | 16 | 0.81 | 1.00 | 0.90 | 0.58 |

Setelan kedua dipilih dari 24 kombinasi pada video yang sama. Hasil ini belum mengukur kinerja pada kompilasi lain. Untuk mengulangnya gunakan `--detect --threshold 0.5 --min-track 150`.

## Identifikasi dan koreksi manual

Pasang [fpcalc](https://github.com/acoustid/chromaprint/releases) di PATH atau di samping python.exe dalam venv. Isi ACOUSTID_API_KEY di .env dengan application key dari [AcoustID](https://acoustid.org/new-application).

    python app.py --file "mix.mp3" --identify
    python app.py --url "URL" --detect --identify --threshold 0.5 --min-track 150
    python app.py --file "mix.mp3" --tracklist daftar.csv --identify --edit 2 "Judul" "Artis"

Dengan --identify, URL mengunduh audio sementara. Jika ada chapter, gunakan --detect untuk mendeteksi ulang batas dan mencocokkan label dalam 3 detik. --tracklist mempertahankan batas manual. --truth hanya untuk evaluasi. --edit dapat diulang dan diterapkan terakhir sebelum menyimpan metadata.json.

Untuk melengkapi label kosong, aplikasi mengirim fingerprint maksimal 120 detik pertama tiap lagu dan durasi segmen ke AcoustID. Audio tetap lokal. Batas skor 0.7 bersifat sementara. Tanpa kecocokan, label kosong menjadi Unknown. Cache lokal berada di database/acoustid.sqlite. CLI menunggu 0.4 detik sebelum tiap permintaan dan menghentikan akses saat terjadi kesalahan HTTP. Jalankan satu proses identifikasi pada satu waktu. Ikuti [ketentuan AcoustID](https://acoustid.org/webservice) untuk penggunaan nonkomersial.

### Cara membaca hasil identifikasi

Kolom identification di metadata.json menyimpan label awal, kandidat, skor AcoustID dan alternatif yang perlu diperiksa. Skor AcoustID terpisah dari confidence batas lagu. Cache kandidat baru menggunakan tabel candidates karena cache lama tidak menyimpan skor.

- matched berarti judul cocok setelah normalisasi kapitalisasi, aksen, spasi dan tanda baca.
- applied berarti aplikasi mengisi judul kosong atau mengganti judul otomatis yang berbeda. Penggantian memerlukan skor minimal 0.85 dan nama artis. Judul manual tetap dipertahankan.
- review berarti perlu pemeriksaan manual, misalnya ketika dua pasangan judul dan artis berbeda memiliki selisih skor kurang dari 0.05. CLI menampilkan kandidat. Gunakan --edit untuk menetapkan pilihan (edited).
- no_match berarti tidak ada kandidat dengan judul dan skor minimal 0.7. Ambang ini bersifat heuristik.

Pada uji langsung K-DST di Windows dengan Python 3.14.2 dan fpcalc 1.6.2, 7 judul berubah, 1 judul cocok, 3 chapter perlu diperiksa dan 3 tanpa kandidat yang memenuhi ambang. Angka tersebut mengukur cakupan identifikasi pada satu video. Kebenaran setiap label belum diverifikasi secara independen.

## Phase 4 — Tinjau batas lagu

    python app.py --url "https://youtu.be/U-89904KimI" --hybrid --identify --threshold 0.5 --min-track 150
    python app.py --file "mix.mp3" --tracklist daftar.csv --hybrid

Gunakan chapter, deskripsi bertimestamp atau tracklist sebagai acuan. Batas audio terdekat dalam 10 detik dipasangkan satu kali. Waktu nol tetap. Skor deteksi bersifat heuristik. Tidak ada pergeseran otomatis. Tanpa kandidat, waktu asli tetap berlaku.

Setiap analisis membuat folder hybrid tersendiri. Salin jalur metadata.json dari baris terakhir ke variabel PowerShell berikut.

    $hasil = Read-Host "Lokasi metadata.json hybrid"
    python app.py --review "$hasil"

Dengarkan preview-NNN.wav di folder yang sama. Klip mencakup kedua titik dengan tambahan hingga lima detik pada tiap sisi. CLI menunjukkan posisi kedua titik di dalam klip. Nomor track dihitung mulai 1. Sebagai contoh, jika track 4 dan 5 memiliki usulan, terima usulan 4 dan tolak usulan 5 dengan perintah berikut.

    python app.py --review "$hasil" --accept 4 --reject 5

Keputusan disimpan di file yang sama secara offline. --accept memperbarui awal track dan akhir track sebelumnya. --reject mengembalikan waktu asli, termasuk setelah pernah diterima. Label dan skor identifikasi tetap berasal dari analisis awal. Parameter --edit juga tersedia saat meninjau. Status pending berarti belum diputuskan, aligned berarti waktu sudah sama.

## Phase 5 — Ekspor

Gunakan metadata.json dari hasil analisis atau tinjauan dan sumber yang sama persis. Program memeriksa durasi dengan toleransi dua detik. Dua sumber berbeda dengan durasi sama masih bisa tertukar.

    $hasil = Read-Host "Lokasi metadata.json"
    python export.py --file "mix.mp3" --metadata "$hasil" --format mp3 --bitrate 192
    python export.py --file "mix.mp3" --metadata "$hasil" --format flac
    python export.py --file "mix.mp3" --metadata "$hasil" --format wav --fade 0.2 --padding 0.5
    python export.py --url "URL" --metadata "$hasil"

Opsi URL mengunduh ulang audio sementara. Ekspor membaca audio sumber, bukan WAV analisis. Batas pending dan rejected tetap memakai waktu asli. Tinjau usulan sebelum ekspor jika diperlukan.

- MP3 memakai 44,1 kHz dan mendukung 128, 160, 192 (default), 224, 256 atau 320 kbps. WAV memakai PCM 16-bit. Konversi ke FLAC atau WAV tidak memulihkan detail yang hilang dari sumber.
- --padding menambahkan audio sumber di kedua sisi setiap track sehingga bisa menyertakan bagian lagu tetangga. --fade memberi fade-in dan fade-out setelah padding. Keduanya dalam detik dan default 0. Biarkan 0 jika sumber sudah memiliki fade yang diinginkan.
- Setiap ekspor membuat folder export-* baru di samping metadata masukan. Folder berisi audio bertag, tracklist.txt dengan timestamp kompilasi, metadata.json dengan batas ekspor dan tracks.zip berisi semuanya. Sediakan ruang untuk file dan arsip.
- Pada enam uji sintetis dengan lima lagu yang sama, fade-out akhir 3, 8 dan 15 detik dengan jeda 0 atau 2 detik menghasilkan 24 deteksi dari 24 transisi. Selisih maksimum 0,5 detik. Deteksi mencari awal lagu berikutnya dan tidak bisa menentukan apakah lagu sebelumnya dipotong oleh pembuat kompilasi.
