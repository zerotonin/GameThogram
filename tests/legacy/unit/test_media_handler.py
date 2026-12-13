"""Frame rate, picture count and playback of a video file."""
from __future__ import annotations

import pims
import pytest

from conftest import N_PICTURES, RATE, write_video
from pyvisor import MediaHandler as media_handler
from pyvisor.MediaHandler import MediaHandler


def test_rate_and_time_follow_the_video(video):
    movie = MediaHandler(str(video), "movie")
    assert movie.fps == pytest.approx(float(RATE))
    movie.getFrame(30)
    assert movie.get_time() == pytest.approx(1.001)


def test_rate_is_read_from_the_file_when_the_reader_has_none(video, monkeypatch):
    monkeypatch.setattr(media_handler.pims, "open", pims.PyAVReaderIndexed)
    assert MediaHandler(str(video), "movie").fps == pytest.approx(float(RATE))


def test_every_picture_is_counted(video):
    movie = MediaHandler(str(video), "movie")
    assert movie.n_frames == N_PICTURES
    assert movie.length == N_PICTURES - 1


def test_playback_runs_to_the_last_picture(video):
    movie = MediaHandler(str(video), "movie")
    movie.toggle_play()
    for _ in range(N_PICTURES + 5):
        movie.t_last_frame_drawn = -1e9  # the next picture is always due
        movie.get_frame()
    assert movie.frameNo == N_PICTURES - 1
    assert not movie._run_movie


@pytest.mark.parametrize("rate", [1, 30, 240])
def test_faster_is_never_slower(tmp_path, rate):
    movie = MediaHandler(str(write_video(tmp_path / "clip.mp4", rate)), "movie")
    movie.increase_fps()
    assert movie.fps >= rate
    movie.fps = movie._movie_fps
    movie.decrease_fps()
    assert movie.fps <= rate
