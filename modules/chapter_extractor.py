from .metadata import Analysis
from .tracklist_parser import build_tracks, parse_text

def extract(info, order="title-artist"):
    """Prioritas: chapter metadata, lalu timestamp di deskripsi."""
    duration = info.get("duration")
    result = Analysis(info.get("title") or "video", duration)
    rows = []
    for i, ch in enumerate(info.get("chapters") or [], 1):
        title = (ch.get("title") or "").strip()
        if not title or title.startswith("<Untitled"):
            title = f"Track {i:02}"
        rows.append((float(ch["start_time"]), title, f"chapter {i}: {title}"))
    for method, parsed in (
        ("chapters", build_tracks(rows, duration, order)),
        ("description", parse_text(info.get("description") or "", duration, order)),
    ):
        tracks, warnings = parsed
        if len(tracks) >= 2:
            result.method, result.tracks, result.warnings = method, tracks, warnings
            return result
    result.warnings.append("Tidak ada tracklist (minimal 2 timestamp). Gunakan --tracklist atau tunggu Phase 2.")
    return result
