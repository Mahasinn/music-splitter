from pathlib import Path
from urllib.parse import urlparse

HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be"}

class YouTubeError(Exception):
    pass

def validate_url(url):
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or parsed.hostname not in HOSTS:
        raise YouTubeError("URL YouTube tidak valid.")
    return url.strip()

def fetch_info(url):
    """Hanya metadata; tidak mengunduh media."""
    url = validate_url(url)
    try:
        import yt_dlp
    except ImportError as error:
        raise YouTubeError("yt-dlp belum terpasang: pip install -r requirements.txt") from error
    options = {"quiet": True, "skip_download": True, "noplaylist": True,
               "ignore_no_formats_error": True, "socket_timeout": 20}
    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=False)
    except yt_dlp.utils.DownloadError as error:
        raise YouTubeError(f"Video tidak dapat diakses (cek URL/koneksi): {error}") from error
    if not info or info.get("_type") == "playlist":
        raise YouTubeError("Metadata video tidak ditemukan.")
    return info

def download_audio(url, folder):
    """Unduh stream audio saja. Hanya untuk konten yang boleh Anda unduh."""
    url = validate_url(url)
    import yt_dlp
    folder.mkdir(parents=True, exist_ok=True)
    options = {"quiet": True, "noplaylist": True, "format": "bestaudio/best",
               "outtmpl": str(folder / "%(id)s.%(ext)s"), "socket_timeout": 20}
    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=True)
            return Path(ydl.prepare_filename(info))
    except yt_dlp.utils.DownloadError as error:
        raise YouTubeError(f"Audio gagal diunduh: {error}") from error
