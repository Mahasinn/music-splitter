"""Cache detection scores locally without audio copies or pickle objects."""
import hashlib
import os
from pathlib import Path
import tempfile

import numpy as np
import config

MAX_BYTES = 32 * 1024 * 1024


def digest(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def cached_scores(wav, win, compute):
    # Increment the version when feature extraction or scoring changes.
    folder = config.BASE_DIR / "database" / "scores"
    path = folder / f"v1-{win}-{digest(wav)}.bin"
    try:
        if path.stat().st_size <= MAX_BYTES:
            blob = path.read_bytes()
            payload = memoryview(blob)[32:]
            if hashlib.sha256(payload).digest() == blob[:32]:
                values = np.frombuffer(payload, dtype="<f8")
                if np.isfinite(values).all():
                    path.touch()
                    return values
    except (OSError, ValueError):
        pass
    values = compute()
    if values.nbytes + 32 > MAX_BYTES:
        return values
    try:
        folder.mkdir(exist_ok=True, parents=True)
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as f:
            temp = Path(f.name)
            payload = values.astype("<f8", copy=False).tobytes()
            f.write(hashlib.sha256(payload).digest())
            f.write(payload)
        try:
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)
        size = 0
        for item in sorted(folder.glob("v*-*.bin"), key=lambda p: p.stat().st_mtime_ns, reverse=True):
            size += item.stat().st_size
            if size > MAX_BYTES:
                item.unlink(missing_ok=True)
    except OSError:
        pass  # Continue detection if the directory is read-only or the disk is full.
    return values
