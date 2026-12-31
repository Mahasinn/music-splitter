from dataclasses import dataclass, field, asdict

@dataclass
class Track:
    start: float
    title: str
    artist: str = "Unknown"
    end: float | None = None
    confidence: float | None = None
    identification: dict | None = None
    correction: dict | None = None

@dataclass
class Analysis:
    name: str
    duration: float | None
    method: str = "none"  # chapters | description | manual | none
    tracks: list[Track] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    source_id: str | None = None

    def to_dict(self):
        return asdict(self)

def format_time(seconds):
    if seconds is None:
        return "?"
    h, rest = divmod(int(seconds), 3600)
    m, s = divmod(rest, 60)
    return f"{h:02}:{m:02}:{s:02}"
