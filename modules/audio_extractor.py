import json
import shutil
import subprocess
from pathlib import Path
import config

class AudioError(Exception):
    pass

def find_tool(name):
    path = shutil.which(name, path=config.FFMPEG_DIR)
    if not path:
        raise AudioError(f"{name} not found. Install FFmpeg or set FFMPEG_DIR in .env.")
    return path

def _run(args):
    result = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode:
        raise AudioError(result.stderr.strip()[-500:] or "FFmpeg failed.")
    return result.stdout

def probe(path):
    if not Path(path).is_file():
        raise AudioError(f"File not found: {path}")
    data = json.loads(_run([find_tool("ffprobe"), "-v", "error", "-of", "json",
                            "-show_format", "-show_streams", str(path)]))
    if not any(s.get("codec_type") == "audio" for s in data.get("streams", [])):
        raise AudioError("The file has no audio stream.")
    return float(data["format"]["duration"])

def extract_audio(source, target):
    """Stream audio through FFmpeg to create a mono WAV for analysis."""
    probe(source)
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    _run([find_tool("ffmpeg"), "-v", "error", "-nostdin", "-y", "-i", str(source), "-vn",
          "-ac", "1", "-ar", str(config.SAMPLE_RATE), "-c:a", "pcm_s16le", str(target)])
    return target
