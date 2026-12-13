# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — measure_video                                     ║
# ║  « right first, then fast »                                      ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Spike 1 of sprint S2: the table in docs/developer/spikes.md.    ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Measure the video spike: is every picture the right one, and how fast is it?

Usage: python spikes/measure_video.py FOLDER [NAME ...]
       python spikes/measure_video.py --hard FOLDER

FOLDER holds the test videos (``python scripts/make_test_videos.py FOLDER``);
``--hard`` writes the difficult ones there first. Prints a Markdown table.
Exits with 1 if a picture is wrong or a video of the normal sets is refused.
"""

from __future__ import annotations

import gc
import random
import statistics
import sys
import threading
import time
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

import av
import numpy as np
from hard_videos import make_hard_videos
from video_source import RefusedError, VideoSource

from make_test_videos import LARGE_SET, SMALL_SET, read_number

N_RANDOM = 200
N_PLAYED = 300
COLUMNS = (
    "video", "way", "pictures", "right", "opening (s)", "confirming (s)",
    "jump median / worst (ms)", "play (pictures/s)", "backwards (pictures/s)", "memory (MB)",
)  # fmt: skip


@dataclass
class Row:
    """The measurements of one video."""

    source: VideoSource
    opening_s: float
    confirming_s: float = 0.0
    n_right: int = 0
    n_asked: int = 0
    jumps_ms: tuple[float, float] = (0.0, 0.0)
    play_rate: float = 0.0
    backwards_rate: float = 0.0
    peak_mb: float = 0.0


def measure(path: Path) -> Row:
    with PeakMemory() as memory:
        start = time.perf_counter()
        source = VideoSource(path)
        source.frame(0)
        row = Row(source, time.perf_counter() - start)
        row.confirming_s = seconds(source.confirm)
        check_numbers(row)
        row.jumps_ms = time_jumps(source)
        row.play_rate = time_run(source, +1)
        row.backwards_rate = time_run(source, -1)
        source.close()
    row.peak_mb = memory.peak_mb
    return row


def check_numbers(row: Row) -> None:
    """Ask for every picture of a short video, or for a sample, in random order."""
    n = row.source.n_frames
    numbers = list(range(n))
    if n > 2 * N_RANDOM:
        numbers = [0, 1, 2, n - 3, n - 2, n - 1, *random.Random(1).sample(numbers, N_RANDOM)]
    random.Random(2).shuffle(numbers)
    row.n_asked = len(numbers)
    turns = row.source.rotation // 90  # the number is written in the picture before it is turned
    row.n_right = sum(read_number(np.rot90(row.source.frame(i), -turns)) == i for i in numbers)


def time_jumps(source: VideoSource) -> tuple[float, float]:
    """Return the median and the worst time of jumps that no cache helps."""
    times = []
    for number in random.Random(3).sample(range(source.n_frames), 50):
        source.forget()
        times.append(1000 * seconds(lambda n=number: source.frame(n)))
    return statistics.median(times), max(times)


def time_run(source: VideoSource, direction: int) -> float:
    """Return how many pictures per second come one after the other."""
    n = min(N_PLAYED, source.n_frames)
    first = (source.n_frames - n) // 2
    numbers = range(first, first + n)[::direction]
    source.forget()

    def run() -> None:
        for number in numbers:
            source.frame(number)  # not kept, or the list would count as memory of the source

    return n / seconds(run)


def seconds(action: Callable[[], object]) -> float:
    start = time.perf_counter()
    action()
    return time.perf_counter() - start


class PeakMemory:
    """Notes how much the memory of the process grows (Linux; 0 elsewhere)."""

    def __enter__(self) -> PeakMemory:
        gc.collect()
        self._before = self._highest = resident_mb()
        self._is_over = threading.Event()
        self._thread = threading.Thread(target=self._watch)
        self._thread.start()
        return self

    def __exit__(self, *_exc: object) -> None:
        self._is_over.set()
        self._thread.join()

    def _watch(self) -> None:
        while not self._is_over.wait(0.02):
            self._highest = max(self._highest, resident_mb())

    @property
    def peak_mb(self) -> float:
        return self._highest - self._before


def resident_mb() -> float:
    with suppress(OSError):
        status = Path("/proc/self/status").read_text(encoding="utf-8")
        return int(status.split("VmRSS:")[1].split()[0]) / 1024
    return 0.0


def compare_hard_videos(folder: Path) -> int:
    """Each hard video gives the pictures of a plain decode or is refused."""
    n_bad = 0
    print_row(("video", "plain decode", "spike", "right"))
    print_row(["---"] * 4)
    for path in make_hard_videos(folder):
        expected, problem = decode_plainly(path)
        plain = f"{len(expected)} pictures{problem}"
        try:
            source = VideoSource(path)
            note = "" if source.confirm() else ", corrected by confirming"
            numbers = random.Random(4).sample(range(source.n_frames), source.n_frames)
            found = {i: source.frame(i) for i in numbers}
        except RefusedError as exc:
            print_row([path.name, plain, f"refused: {exc}", ""])
            continue
        n_right = sum(np.array_equal(found.get(i), one) for i, one in enumerate(expected))
        is_good = n_right == len(expected) == source.n_frames
        n_bad += not is_good
        way = f"{source.index.way}, {source.n_frames} pictures{note}"
        print_row([path.name, plain, way, f"{n_right} of {len(expected)}"])
    print(f"\n{n_bad} videos read wrongly")
    return 1 if n_bad else 0


def decode_plainly(path: Path) -> tuple[list[np.ndarray], str]:
    """Return all pictures from first to last, and what went wrong on the way."""
    pictures = []
    try:
        with av.open(str(path)) as container:
            for frame in container.decode(video=0):
                pictures.append(frame.reformat(format="rgb24").to_ndarray())
    except av.FFmpegError as exc:
        return pictures, f", then: {type(exc).__name__}"
    return pictures, ""


def describe(name: str, row: Row) -> list[str]:
    way = row.source.index.way + (", changing rate" if row.source.has_changing_rate else "")
    return [
        name, way, str(row.source.n_frames), f"{row.n_right} of {row.n_asked}",
        f"{row.opening_s:.2f}", f"{row.confirming_s:.2f}",
        f"{row.jumps_ms[0]:.0f} / {row.jumps_ms[1]:.0f}",
        f"{row.play_rate:.0f}", f"{row.backwards_rate:.0f}", f"{row.peak_mb:.0f}",
    ]  # fmt: skip


def print_row(cells: list[str] | tuple[str, ...]) -> None:
    print("| " + " | ".join(cells) + " |", flush=True)


def main(arguments: list[str]) -> int:
    if arguments[0] == "--hard":
        return compare_hard_videos(Path(arguments[1]))
    folder, names = Path(arguments[0]), arguments[1:]
    specs = [spec for spec in SMALL_SET + LARGE_SET if (folder / spec.name).exists()]
    n_bad = 0
    print_row(COLUMNS)
    print_row(["---"] * len(COLUMNS))
    for spec in specs:
        if names and spec.name not in names:
            continue
        try:
            row = measure(folder / spec.name)
        except RefusedError as exc:
            print_row([spec.name, f"refused: {exc}", *[""] * (len(COLUMNS) - 2)])
            n_bad += 1
            continue
        print_row(describe(spec.name, row))
        n_bad += row.n_right != row.n_asked or row.source.n_frames != spec.n_pictures
    print(f"\n{n_bad} videos with a wrong picture, a wrong length or refused")
    return 1 if n_bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
