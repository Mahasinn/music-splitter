"""Ukur deteksi WAV mono dalam proses terpisah dengan cache terisolasi."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time


def peak_mib():
    if sys.platform == "win32":
        import ctypes as c
        class Counters(c.Structure):
            _fields_ = [("cb", c.c_ulong), ("faults", c.c_ulong),
                        ("peak", c.c_size_t), ("remaining", c.c_size_t * 7)]
        counters = Counters()
        if not c.windll.psapi.GetProcessMemoryInfo(c.c_void_p(-1), c.byref(counters), c.sizeof(counters)):
            raise c.WinError()
        return counters.peak / 1048576
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1048576 if sys.platform == "darwin" else 1024)


def measure(source, root):
    import config
    from modules.audio_detector import find_boundaries
    config.BASE_DIR = root
    start = time.perf_counter()
    marks = find_boundaries(source)
    print(json.dumps(dict(seconds=time.perf_counter()-start, peak=peak_mib(), marks=marks)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("wav", type=Path, help="WAV mono 22050 Hz")
    p.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    args = p.parse_args()
    if args.worker:
        measure(args.wav, args.worker)
        return
    import soundfile as sf
    info = sf.info(args.wav)
    if info.channels != 1 or info.samplerate != 22050:
        p.error("Gunakan WAV mono 22050 Hz.")
    print(f"Audio {info.duration:.2f} detik")
    with tempfile.TemporaryDirectory() as folder:
        runs = []
        for name in ("Cache kosong", "Cache tersedia"):
            cmd = [sys.executable, __file__, str(args.wav), "--worker", folder]
            run = json.loads(subprocess.check_output(cmd, env=dict(os.environ, OPENBLAS_NUM_THREADS="1")))
            runs.append(run["marks"])
            print(f"{name} | {len(run['marks'])} batas | {run['seconds']:.2f} dtk | {run['peak']:.1f} MiB")
        if runs[0] != runs[1]:
            sys.exit("Hasil deteksi berbeda.")


if __name__ == "__main__":
    main()
