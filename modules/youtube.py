from pathlib import Path
from urllib.parse import urlparse

HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be"}

class YouTubeError(Exception):
    pass

def validate_url(url):
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or parsed.hostname not in HOSTS:
        raise YouTubeError("Invalid YouTube URL.")
    return url.strip()

def fetch_info(url):
    """Read metadata without downloading media."""
    url = validate_url(url)
    try:
        import yt_dlp
    except ImportError as error:
        raise YouTubeError("Install yt-dlp with pip install -r requirements.txt") from error
    options = {"quiet": True, "skip_download": True, "noplaylist": True,
               "ignore_no_formats_error": True, "socket_timeout": 20}
    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=False)
    except yt_dlp.utils.DownloadError as error:
        raise YouTubeError(f"Cannot access video. Check the URL and connection: {error}") from error
    if not info or info.get("_type") == "playlist":
        raise YouTubeError("Video metadata not found.")
    return info

def download_audio(url, folder):
    """Download only the audio stream for authorized content."""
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
        raise YouTubeError(f"Audio download failed: {error}") from error
