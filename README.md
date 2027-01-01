# MusicSplitter

[English](#english) · [Bahasa Indonesia](#bahasa-indonesia) · [CLI](docs/CLI.md)

## English

Split an audio file, video or YouTube compilation into individual tracks. Review transitions in a local editor and export MP3, WAV or FLAC files. Processing runs on the CPU. Only use content you have permission to download and process.

### Windows setup

Install Git and Python 3.11 or newer. Add FFmpeg and ffprobe to PATH. For YouTube, install Deno too. Run these commands in PowerShell, adjusting `-3.11` to match your Python version.

```powershell
git clone https://github.com/Mahasinn/music-splitter.git
cd music-splitter
py -3.11 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe ui.py
```

Open the local URL printed in the terminal. Press `Ctrl+C` to stop the server. Run the last command again to reopen the editor.

### Split a compilation

1. Enter a YouTube URL or upload a file. Add an optional TXT or CSV tracklist under **Session, tracklist & detection**.
2. Choose a mode and click **Analyze audio**. **Automatic** prioritizes chapters or a tracklist, then recurring pauses. **Audio only** also detects changes without pauses. **Hybrid** checks chapters or a tracklist and keeps original timestamps until you click **Accept time**.
3. Select a row and click **Preview**. Double-click a cell to edit it. Use **Merge** for an extra cut or **Split** for a missed transition.
4. Choose a format and click **Export ZIP**. The export folder under `output/` contains the tracks, `tracklist.txt`, `metadata.json` and `tracks.zip`.

To resume later, click **Save** before closing the editor. Reopen the same source, load the saved session’s `metadata.json` under **Session, tracklist & detection** and click **Restore session**.

### Optional track identification

On Windows x64, run this command from the project folder after creating the virtual environment.

```powershell
.\venv\Scripts\python.exe setup_acoustid.py
```

The script verifies the SHA-256 checksum of [fpcalc 1.6.2](https://github.com/acoustid/chromaprint/releases/tag/v1.6.2), installs it in `venv\Scripts` and creates `.env` from `.env.example`. It preserves existing files. Look for `fpcalc ready`.

1. [Register an AcoustID application](https://acoustid.org/new-application) and copy the **Application API Key**. The User API Key serves a different purpose.
2. Paste the key after `ACOUSTID_API_KEY=` in the project’s `.env` file. Keep this file private.
3. Restart the editor and enable **Identify tracks with AcoustID** before analysis. `fpcalc` generates fingerprints locally. MusicSplitter sends fingerprints and durations to [AcoustID](https://acoustid.org/webservice). Review any suggested match and click **Accept title** if correct.

[CLI commands, tracklist formats and tests](docs/CLI.md)

## Bahasa Indonesia

Pisahkan kompilasi dari file audio, video, atau URL YouTube menjadi lagu individual. Tinjau transisi di editor lokal dan ekspor ke MP3, WAV, atau FLAC. Pemrosesan berjalan di CPU. Gunakan hanya konten yang boleh Anda unduh dan proses.

### Instalasi di Windows

Pasang Git dan Python 3.11 atau lebih baru. Tambahkan FFmpeg dan ffprobe ke PATH. Untuk YouTube, pasang juga Deno. Jalankan perintah berikut di PowerShell dan sesuaikan `-3.11` dengan versi Python Anda.

```powershell
git clone https://github.com/Mahasinn/music-splitter.git
cd music-splitter
py -3.11 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe ui.py
```

Buka alamat lokal yang muncul di terminal. Tekan `Ctrl+C` untuk menghentikan server. Jalankan kembali perintah terakhir untuk membuka editor.

### Pisahkan kompilasi

1. Masukkan URL YouTube atau unggah file. Jika punya tracklist TXT atau CSV, tambahkan melalui **Session, tracklist & detection**.
2. Pilih mode dan klik **Analyze audio**. **Automatic** mengutamakan chapter atau tracklist, lalu jeda berulang. **Audio only** juga mendeteksi perubahan tanpa jeda. **Hybrid** memeriksa chapter atau tracklist dan mempertahankan waktu asli sampai Anda memilih **Accept time**.
3. Pilih baris dan klik **Preview**. Klik dua kali sel untuk mengeditnya. Gunakan **Merge** jika satu lagu terpotong atau **Split** jika dua lagu menyatu.
4. Pilih format dan klik **Export ZIP**. Folder ekspor di `output/` berisi audio per lagu, `tracklist.txt`, `metadata.json`, dan `tracks.zip`.

Untuk melanjutkan nanti, klik **Save** sebelum menutup editor. Buka kembali sumber yang sama, unggah `metadata.json` dari sesi tersimpan melalui **Session, tracklist & detection**, lalu klik **Restore session**.

### Kenali judul dan artis (opsional)

Di Windows x64, jalankan perintah ini dari folder proyek setelah membuat virtual environment.

```powershell
.\venv\Scripts\python.exe setup_acoustid.py
```

Skrip memeriksa SHA-256 [fpcalc 1.6.2](https://github.com/acoustid/chromaprint/releases/tag/v1.6.2), memasangnya di `venv\Scripts`, dan membuat `.env` dari `.env.example`. File yang sudah ada tetap dipertahankan. Pastikan muncul pesan `fpcalc ready`.

1. [Daftarkan aplikasi di AcoustID](https://acoustid.org/new-application) dan salin **Application API Key**. User API Key memiliki fungsi berbeda.
2. Tempel kunci setelah `ACOUSTID_API_KEY=` di file `.env` dalam folder proyek. Jangan bagikan file ini.
3. Mulai ulang editor dan centang **Identify tracks with AcoustID** sebelum analisis. `fpcalc` membuat sidik jari audio secara lokal. MusicSplitter mengirim sidik jari dan durasi ke [AcoustID](https://acoustid.org/webservice). Periksa kandidat dan klik **Accept title** jika cocok.

[Panduan CLI, format tracklist, dan pengujian](docs/CLI.md) · [English](#english)
