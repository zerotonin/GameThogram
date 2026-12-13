# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — test_cue_clip                                     ║
# ║  « a known answer must be right itself »                         ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  The clip and the check that the human gates rest on.            ║
# ╚══════════════════════════════════════════════════════════════════╝
"""The cue clip shows its squares where the answer says, and the check notices mistakes."""

from __future__ import annotations

import av
import numpy as np
import pytest

from cue_clip import (
    CUES,
    N_PICTURES,
    check_cues,
    draw_cue_picture,
    is_cue,
    read_cue_number,
    write_cue_clip,
)


def score(bouts) -> np.ndarray:
    scored = np.zeros(N_PICTURES, dtype=bool)
    for first, last in bouts:
        scored[first : last + 1] = True
    return scored


def late(n: int) -> list[tuple[int, int]]:
    return [(first + n, last + n) for first, last in CUES]


def test_answer_of_a_person_passes_and_gives_the_delay():
    result = check_cues(score(late(9)))
    assert result.is_passed
    assert "median delay 300 ms at the start and 300 ms at the end" in result.describe()


@pytest.mark.parametrize(
    ("bouts", "n_found", "n_extra", "is_passed"),
    [
        ([], 0, 0, False),
        (late(9)[2:], 8, 0, True),  # two missed: people do that
        (late(9)[3:], 7, 0, False),
        ([*late(9), (20, 25)], 10, 1, True),  # one press too many
        (late(25), 0, 10, False),  # far too late
        (late(16), 10, 0, False),  # every time half a second late: the computer is too slow
        ([(first - 1, last) for first, last in CUES], 0, 10, False),  # before the square appears
        ([(99, 110), (112, 143), *late(9)[1:]], 10, 1, True),  # broken in two
        ([(99, N_PICTURES - 1)], 0, 1, False),  # never let go
    ],
)
def test_mistakes_are_counted(bouts, n_found, n_extra, is_passed):
    result = check_cues(score(bouts))
    assert (result.n_found, result.n_extra) == (n_found, n_extra)
    assert result.is_passed == is_passed


def test_squares_leave_time_to_react():
    ends = [last for _, last in CUES]
    starts = [first for first, _ in CUES[1:]]
    assert min(b - a for a, b in zip(ends, starts, strict=False)) > 30
    assert CUES[-1][1] + 30 < N_PICTURES


def test_clip_shows_the_square_where_the_answer_says(tmp_path):
    path = tmp_path / "cue.mp4"
    write_cue_clip(path)
    with av.open(str(path)) as container:
        for number, frame in enumerate(container.decode(video=0)):
            picture = frame.to_ndarray(format="rgb24")
            red, _, blue = picture[picture.shape[0] // 2, picture.shape[1] // 2].astype(int)
            assert (red - blue > 100) == is_cue(number), number
            assert read_cue_number(picture) == number
    assert number == N_PICTURES - 1


def test_only_a_small_part_of_the_picture_flashes():
    """Large flashing areas can trigger seizures."""
    changes = np.abs(np.diff([draw_cue_picture(n).astype(int) for n in range(60)], axis=0))
    assert (changes.max(axis=-1) > 20).mean(axis=(1, 2)).max() < 0.1
