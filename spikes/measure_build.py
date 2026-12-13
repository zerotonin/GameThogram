# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — measure_build                                     ║
# ║  « does the built program work, and how big is it »              ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Spike 3 of sprint S2; its ideas go into the self-test of S8.    ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Run the self-test of the built program; tell its size and how fast it starts.

Usage: python spikes/measure_build.py DIST_FOLDER
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

NAME = "GameThogram-Test"
PLACES = {
    "win32": f"{NAME}/{NAME}.exe",
    "darwin": f"{NAME}.app/Contents/MacOS/{NAME}",
    "linux": f"{NAME}/{NAME}",
}
TIME_LIMIT_S = 180
N_RUNS = 2  # the first start reads everything from the disk


def main(dist: Path) -> int:
    program = (dist / PLACES[sys.platform]).resolve()
    folder = dist / Path(PLACES[sys.platform]).parts[0]
    files = [path for path in folder.rglob("*") if path.is_file() and not path.is_symlink()]
    print(f"size on disk: {sum(path.stat().st_size for path in files) / 1e6:.0f} MB")
    for run in range(1, N_RUNS + 1):
        report = (dist / f"self-test-{run}.txt").resolve()
        environment = os.environ | {"GAMETHOGRAM_TEST_STARTED_AT": str(time.time())}
        code = subprocess.run(
            [str(program), "--self-test", str(report)],
            env=environment,
            timeout=TIME_LIMIT_S,
            check=False,
        ).returncode
        text = report.read_text(encoding="utf-8") if report.exists() else "no report was written"
        print(f"\n== run {run}, exit code {code}\n{text}", flush=True)
        if code != 0:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
