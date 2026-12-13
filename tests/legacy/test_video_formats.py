"""What the old video reader does with each type of video.

The expected failures are the known faults. They are strict: a video that
starts to work is reported as well. Deleted together with pyvisor.
"""
from __future__ import annotations

from make_test_videos import SMALL_SET, read_number
from pims import UnknownFormatError
import pytest

from pyvisor.MediaHandler import MediaHandler

DOES_NOT_OPEN = {"h264.mkv", "vp9.webm", "h264.m4v", "mpeg2.mpg", "wmv2.wmv", "h264.flv"}
WRONG_PICTURES = {"h264.avi": 116, "mpeg4_sound.avi": 120, "changing_rate.mp4": 22}  # how many


def videos(known_to_fail: set[str], raises: type[Exception]) -> list:
    mark = pytest.mark.xfail(strict=True, raises=raises, reason="known fault of the old reader")
    return [pytest.param(spec, id=spec.name, marks=[mark] if spec.name in known_to_fail else [])
            for spec in SMALL_SET if raises is UnknownFormatError or spec.name not in DOES_NOT_OPEN]


@pytest.mark.parametrize("spec", videos(DOES_NOT_OPEN, UnknownFormatError))
def test_video_opens(spec, video_path):
    MediaHandler(str(video_path(spec)), "movie")


def read_all_numbers(spec, video_path) -> list[int]:
    movie = MediaHandler(str(video_path(spec)), "movie")
    return [read_number(movie.getFrame(i)) for i in range(movie.n_frames)]


@pytest.mark.parametrize("spec", videos(set(WRONG_PICTURES), AssertionError))
def test_every_picture_is_the_right_one(spec, video_path):
    assert read_all_numbers(spec, video_path) == list(range(spec.n_pictures))


@pytest.mark.parametrize("spec", [s for s in SMALL_SET if s.name in WRONG_PICTURES],
                         ids=lambda spec: spec.name)
def test_known_fault_is_not_getting_worse(spec, video_path):
    shown = read_all_numbers(spec, video_path)
    assert sum(number != i for i, number in enumerate(shown)) == WRONG_PICTURES[spec.name]


@pytest.mark.parametrize("spec", videos({"changing_rate.mp4"}, AssertionError))
def test_rate_is_the_one_of_the_video(spec, video_path):
    assert MediaHandler(str(video_path(spec)), "movie").fps == pytest.approx(float(spec.rate))


@pytest.mark.parametrize("spec", videos({"rotated.mp4"}, AssertionError))
def test_picture_is_upright(spec, video_path):
    movie = MediaHandler(str(video_path(spec)), "movie")
    is_turned = spec.rotation % 180 != 0
    assert movie.size == (spec.size[::-1] if is_turned else spec.size)
