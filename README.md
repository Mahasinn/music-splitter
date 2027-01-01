# MusicSplitter

Pisahkan kompilasi dari file audio, video, atau URL YouTube menjadi lagu individual. Tinjau batas lagu di editor lokal, lalu ekspor ke MP3, WAV, atau FLAC. Pemrosesan berjalan di CPU.

## Mulai di Windows

Siapkan Python 3.11 atau lebih baru, Git, serta FFmpeg dan ffprobe di PATH. Untuk YouTube, pasang juga Deno. Gunakan hanya konten yang boleh Anda unduh dan proses.

Jalankan di PowerShell untuk instalasi pertama.

```powershell
git clone https://github.com/Mahasinn/music-splitter.git
cd music-splitter
py -3.11 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

Sesuaikan `-3.11` dengan versi Python yang terpasang. Untuk membuka editor, jalankan dari folder proyek.

```powershell
.\venv\Scripts\python.exe ui.py
```

Buka alamat lokal yang tercetak di terminal. Tekan `Ctrl+C` untuk menghentikan server.

## Pisahkan lagu

1. Masukkan URL YouTube atau unggah file. Jika punya daftar lagu, tambahkan TXT atau CSV di **Sesi, tracklist & deteksi**.
2. Pilih metode dan klik **Analisis audio**. Mulai dengan **Otomatis** jika ragu.
3. Pilih baris dan klik **Dengarkan** untuk memeriksa transisi. Klik dua kali sel untuk mengedit. Gunakan **Gabung** jika satu lagu terpotong atau **Pisah** jika dua lagu menyatu.
4. Pilih format dan klik **Ekspor ZIP**. Folder `output/` menyimpan audio per lagu, `tracklist.txt`, `metadata.json`, dan `tracks.zip`.

| Metode | Kapan digunakan |
| --- | --- |
| Otomatis | Mengutamakan daftar lagu atau chapter. Jika tidak tersedia, deteksi audio memprioritaskan jeda berulang. |
| Deteksi audio | Untuk kompilasi tanpa jeda atau saat ingin memeriksa perubahan musik di luar chapter. |
| Hybrid | Untuk memeriksa batas dari daftar lagu atau chapter. Waktu asli tetap dipakai sampai Anda memilih **Terima waktu**. |

**Melanjutkan sesi** — Klik **Simpan** sebelum menutup tab. Buka kembali sumber yang sama, unggah `metadata.json` dari sesi editor melalui **Sesi, tracklist & deteksi**, lalu klik **Pulihkan sesi**.

## Kenali judul dan artis (opsional)

Pasang [fpcalc](https://github.com/acoustid/chromaprint/releases) di PATH atau `venv\Scripts\`. Jika belum ada `.env`, salin `.env.example` menjadi `.env`. Isi `ACOUSTID_API_KEY` dengan [application key AcoustID](https://acoustid.org/new-application), lalu jalankan ulang editor. Jangan bagikan `.env`.

Centang **Kenali lagu dengan AcoustID** sebelum analisis. Aplikasi mengirim fingerprint dan durasi lagu ke [AcoustID](https://acoustid.org/webservice). Jika judul masih `Unknown`, pilih kandidat yang sesuai lalu klik **Terima judul**. Keputusan ini tidak mengubah waktu lagu.

[Panduan CLI, format tracklist, dan pengujian](docs/CLI.md)
