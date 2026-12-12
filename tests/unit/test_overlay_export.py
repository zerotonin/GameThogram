"""Overlay export: right pictures, right rate, and it leaves the session alone."""
from __future__ import annotations

import threading

import av
import numpy as np
from PIL import Image
import pygame
import pytest

from conftest import N_PICTURES, RATE


@pytest.fixture
def scorer(make_scorer):
    """A scorer with an open window, at frame 5, where 'walk' is on and recorded."""
    scorer = make_scorer()
    scorer._adjust_window_size()
    scorer._show_overlay = False
    scorer.movie.getFrame(5)
    scorer.ethogram.toggle_state("A0_walk")
    scorer.ethogram.apply_states_at_frame(5)
    return scorer


def _is_lock_free(lock) -> bool:
    """Try the lock from another thread; the owner could always take it again."""
    results = []

    def _try():
        results.append(lock.acquire(blocking=False))
        if results[0]:
            lock.release()

    thread = threading.Thread(target=_try)
    thread.start()
    thread.join()
    return results[0]


@pytest.mark.parametrize("export", ["picture", "mp4", "png"])
def test_export_changes_neither_scores_nor_position(scorer, tmp_path, export):
    before = scorer.get_data()
    if export == "picture":
        scorer.dio.saveOverlayImage(str(tmp_path / "frame.png"), 20)
    else:
        scorer.dio.saveOverlayMovie(tmp_path, "out", export)
    assert np.array_equal(scorer.get_data(), before)
    assert scorer.movie.frameNo == 5
    assert scorer.ethogram.current_states[0] == ["A0_walk"]


def test_exported_picture_shows_recorded_behaviours_only(scorer, tmp_path):
    scorer.dio.saveOverlayImage(str(tmp_path / "on.png"), 20)
    scorer.ethogram.clear_states()
    scorer.dio.saveOverlayImage(str(tmp_path / "off.png"), 20)
    assert np.array_equal(Image.open(tmp_path / "on.png"), Image.open(tmp_path / "off.png"))


def test_movie_has_every_picture_at_the_video_rate(scorer, tmp_path):
    scorer.dio.saveOverlayMovie(tmp_path, "out", "mp4")
    with av.open(str(tmp_path / "out.mp4")) as container:
        stream = container.streams.video[0]
        assert sum(1 for _ in container.decode(stream)) == N_PICTURES
        assert stream.average_rate == RATE


def test_image_sequence_has_every_picture(scorer, tmp_path):
    scorer.dio.saveOverlayMovie(tmp_path, "out", "png")
    assert len(list(tmp_path.glob("out_*.png"))) == N_PICTURES


def test_picture_is_not_mirrored(scorer, tmp_path):
    """The left half of the test video is white."""
    scorer.refresh_media()
    scorer.dio.saveOverlayImage(str(tmp_path / "frame.png"), 5)
    on_screen = pygame.surfarray.array3d(scorer.screen).swapaxes(0, 1)
    for picture in (on_screen, np.asarray(Image.open(tmp_path / "frame.png"))):
        x, y = scorer.movie_window_offset, 144 + 5
        assert picture[y, x + 10].min() > 200
        assert picture[y, x + 50].max() < 60


def test_scorer_and_export_never_draw_at_the_same_time(scorer, monkeypatch, tmp_path):
    lock_was_free = []
    draw_icons = scorer._update_icons

    def spy():
        lock_was_free.append(_is_lock_free(scorer.ethogram.lock))
        draw_icons()

    monkeypatch.setattr(scorer, "_update_icons", spy)
    monkeypatch.setattr(scorer, "_update_text", spy)  # outside the lock that icons take
    scorer.user_input_control._map_button_to_action["x"] = (
        lambda: lock_was_free.append(_is_lock_free(scorer.ethogram.lock)))
    scorer.user_input_control.handle_input("x")
    scorer.refresh_media()
    with scorer.dio._scorer_on_hold(scorer):
        lock_was_free.append(_is_lock_free(scorer.ethogram.lock))
    assert lock_was_free == [False] * 4
    assert _is_lock_free(scorer.ethogram.lock)
