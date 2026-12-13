"""Benchmark plan loading: cold import time of ``garminworkouts.models.settings`` and warm ``settings()`` time.

Usage:
    python scripts/bench_settings.py [GLOB] [--window]

GLOB defaults to ``trainingplans/Running/Napier/Half/Advanced/*/*.yaml``. With ``--window`` the import-command
window ``[today - 1 day, today + 14 days]`` is applied.
"""
import argparse
import glob
import os
import subprocess
import sys
import time
from datetime import date, timedelta
from types import SimpleNamespace

DEFAULT_GLOB = 'trainingplans/Running/Napier/Half/Advanced/*/*.yaml'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cold_import_seconds() -> float:
    code = 'import time; t=time.perf_counter(); import garminworkouts.models.settings; ' \
           'print(time.perf_counter()-t)'
    out = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, check=True, cwd=ROOT)
    return float(out.stdout.strip().splitlines()[-1])


def warm_settings_seconds(pattern: str, windowed: bool, repeats: int = 3) -> tuple[float, int]:
    sys.path.insert(0, ROOT)
    from garminworkouts.models.settings import settings
    args = SimpleNamespace(trainingplan=pattern)
    window = (date.today() - timedelta(days=1), date.today() + timedelta(days=14)) if windowed else None
    kwargs = {'window': window} if windowed else {}
    settings(args, **kwargs)  # warm-up (filesystem cache, lazy imports)
    best = float('inf')
    count = 0
    for _ in range(repeats):
        t = time.perf_counter()
        workouts, notes, events, _ = settings(args, **kwargs)
        best = min(best, time.perf_counter() - t)
        count = len(workouts) + len(notes) + len(events)
    return best, count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('glob', nargs='?', default=DEFAULT_GLOB)
    parser.add_argument('--window', action='store_true', help='apply the import-command date window')
    ns = parser.parse_args()
    os.chdir(ROOT)
    files = len(glob.glob(ns.glob))
    print(f'plan files: {files}')
    print(f'cold import of garminworkouts.models.settings: {cold_import_seconds():.2f} s')
    seconds, count = warm_settings_seconds(ns.glob, ns.window)
    print(f'warm settings() ({"windowed" if ns.window else "full"}): {seconds:.2f} s, {count} items')


if __name__ == '__main__':
    main()
