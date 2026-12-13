# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — cue_clip                                          ║
# ║  « press when the square shows »                                 ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  For the tests with people (gates H1 to H4) and the self-test.   ║
# ╚══════════════════════════════════════════════════════════════════╝
"""A clip with a known answer, and the check of what somebody scored on it.

An orange square appears ten times. The tester holds a button while it shows.
The check compares the scores with the known answer: every appearance found,
started and ended within the time a person needs to react, nothing else
scored. The median delay tells how well pad, program and screen work together.

Usage: python scripts/cue_clip.py FILE.mp4
"""

from __future__ import annotations

import statistics
import sys
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

import av
import numpy as np

from make_test_videos import VideoSpec, draw_picture, read_number

RATE = Fraction(30)
SIZE = (640, 360)
N_PICTURES = 1080  # 36 s
# First and last picture of every appearance; uneven, so that nobody presses in rhythm.
CUES = (
    (90, 134), (190, 219), (265, 339), (390, 414), (480, 539),
    (575, 604), (668, 757), (800, 829), (866, 910), (985, 1029),
)  # fmt: skip
STRIP_HEIGHT, LINE_HEIGHT, SQUARE_SIDE = 48, 6, 160
GREY, WHITE, ORANGE = 60, 255, (230, 159, 0)
# A person needs 0.2 to 0.4 s. More at one square is a slip, at most squares a slow computer.
LONGEST_DELAY_S, LONGEST_MEDIAN_S = 0.8, 0.5
LEAST_FOUND = 8  # the test is about the program; people let go too early now and then
H264 = {"bf": "2", "g": "60"}
STRIP = VideoSpec("strip", "", size=(SIZE[0], STRIP_HEIGHT))


@dataclass(frozen=True)
class CueResult:
    """What the comparison found; times in seconds."""

    n_found: int
    n_extra: int
    start_delays: tuple[float, ...]
    end_delays: tuple[float, ...]

    @property
    def is_passed(self) -> bool:
        return self.n_found >= LEAST_FOUND and max(self.medians) <= LONGEST_MEDIAN_S

    @property
    def medians(self) -> tuple[float, float]:
        """Of the delays at the start and at the end; needs at least one square found."""
        return statistics.median(self.start_delays), statistics.median(self.end_delays)

    def describe(self) -> str:
        text = f"{self.n_found} of {len(CUES)} squares scored, {self.n_extra} marks too many"
        if not self.start_delays:
            return text
        start, end = (1000 * median for median in self.medians)
        worst = 1000 * max(self.start_delays + self.end_delays)
        return (
            f"{text}, median delay {start:.0f} ms at the start and {end:.0f} ms at the end, "
            f"longest {worst:.0f} ms"
        )


def check_cues(scored: np.ndarray) -> CueResult:
    """Compare *scored* (one truth value per picture) with the known answer."""
    bouts = find_bouts(scored)
    longest = round(LONGEST_DELAY_S * RATE)
    matches = []
    for cue in CUES:
        near = [b for b in bouts if all(0 <= b[i] - cue[i] <= longest for i in (0, 1))]
        if near:
            matches.append((cue, near[0]))
    return CueResult(
        n_found=len(matches),
        n_extra=len(bouts) - len(matches),
        start_delays=tuple(float((bout[0] - cue[0]) / RATE) for cue, bout in matches),
        end_delays=tuple(float((bout[1] - cue[1]) / RATE) for cue, bout in matches),
    )


def find_bouts(scored: np.ndarray) -> list[tuple[int, int]]:
    """Return the first and the last picture of every unbroken run."""
    edges = np.diff(np.concatenate([[0], np.asarray(scored, dtype=int), [0]]))
    starts, ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1) - 1
    return [(int(a), int(b)) for a, b in zip(starts, ends, strict=True)]


def is_cue(number: int) -> bool:
    return any(first <= number <= last for first, last in CUES)


def draw_cue_picture(number: int) -> np.ndarray:
    """Return a grey picture with its number, a progress line and perhaps the square.

    The number is kept to a thin strip: its blocks change with every picture,
    and large flashing areas are unpleasant and can harm sensitive people.
    """
    width, height = SIZE
    picture = np.full((height, width, 3), GREY, dtype=np.uint8)
    picture[:STRIP_HEIGHT] = draw_picture(number, STRIP)
    picture[-LINE_HEIGHT:, : round(width * (number + 1) / N_PICTURES)] = WHITE
    if is_cue(number):
        top, left = (height - SQUARE_SIDE) // 2, (width - SQUARE_SIDE) // 2
        picture[top : top + SQUARE_SIDE, left : left + SQUARE_SIDE] = ORANGE
    return picture


def read_cue_number(picture: np.ndarray) -> int:
    """Return the number of a picture of the clip at its original size."""
    return read_number(picture[:STRIP_HEIGHT])


def write_cue_clip(path: Path) -> None:
    with av.open(str(path), mode="w") as container:
        stream = container.add_stream("libx264", rate=RATE, options=H264)
        stream.codec_context.width, stream.codec_context.height = SIZE
        stream.codec_context.pix_fmt = "yuv420p"
        for number in range(N_PICTURES):
            frame = av.VideoFrame.from_ndarray(draw_cue_picture(number), format="rgb24")
            container.mux(stream.encode(frame))
        container.mux(stream.encode())


if __name__ == "__main__":
    write_cue_clip(Path(sys.argv[1]))
