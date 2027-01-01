# Panduan CLI MusicSplitter

Ikuti [instalasi di README](../README.md), lalu jalankan perintah berikut dari folder proyek di PowerShell.

## Analisis dan ekspor

```powershell
$python = ".\venv\Scripts\python.exe"
& $python app.py --file "mix.mp3"
& $python export.py --file "mix.mp3" --metadata "output\mix\metadata.json" --format mp3 --bitrate 192
```

Gunakan sumber yang sama saat ekspor. Pilihan format lain adalah `wav` dan `flac`. Opsi `--fade` dan `--padding` berlaku di kedua ujung lagu dalam detik. Keduanya bernilai nol secara default.

Untuk YouTube, `--url` saja membaca chapter dan deskripsi. Tambahkan `--detect` untuk mengunduh audio sementara dan mendeteksi batas. Gunakan `--identify` jika [AcoustID sudah dikonfigurasi](../README.md).

```powershell
$url = Read-Host "URL YouTube"
& $python app.py --url $url --detect --identify
```

Jika lagu terlalu sering terpotong, naikkan `--threshold` dari 0.4 atau `--min-track` dari 60 detik. Turunkan jika banyak transisi terlewat. Gunakan `--help` pada setiap skrip untuk melihat semua opsi.

## Tracklist dan koreksi

Waktu dihitung dari awal kompilasi. Contoh TXT dengan urutan judul lalu artis.

```text
00:00 Judul A - Artis A
04:35 Judul B - Artis B
```

Untuk TXT dengan nama artis di depan, gunakan `--order artist-title`. CSV memakai urutan kolom tetap.

```csv
start,title,artist
00:00,Judul A,Artis A
04:35,Judul B,Artis B
```

Gunakan `--tracklist` untuk menetapkan batas atau tambahkan `--hybrid` untuk meminta saran koreksi.

```powershell
& $python app.py --file "mix.mp3" --tracklist "daftar.csv" --hybrid
$hasil = Read-Host "Jalur metadata.json yang tercetak di terminal"
& $python app.py --review $hasil
```

Dengarkan klip pratinjau di folder hasil. Jika lagu kedua memiliki usulan, terima dengan `--review $hasil --accept 2` atau kembalikan waktu awal dengan `--review $hasil --reject 2`. Keputusan disimpan di file yang sama. Gunakan `--metadata $hasil` saat ekspor.

## Pengujian

```powershell
& $python -m pytest -q
& $python app.py --file "mix.mp3" --truth "daftar.csv"
& $python benchmark.py "audio-mono.wav"
```

- `--truth` membandingkan batas terdeteksi dengan daftar acuan pada toleransi 3 dan 10 detik.
- Benchmark membutuhkan WAV mono 22.050 Hz. Pengukuran mencakup waktu deteksi dan RAM puncak proses Python dengan cache kosong dan terisi.
- Jika FFmpeg tidak ditemukan, isi `FFMPEG_DIR` di `.env` dengan folder yang berisi `ffmpeg.exe` dan `ffprobe.exe`.
