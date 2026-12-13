"""Start test of the built program: ``GameThogram --self-test``.

Run by the build workflow on every system, with an empty user folder, so
that a program that only starts on a developer's machine is never released.
"""
from __future__ import annotations

from fractions import Fraction
from pathlib import Path

import av
import numpy as np
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QApplication

from pyvisor.GUI.error_report import log_exception, write_log
from pyvisor.GUI.main_gui import MovScoreGUI
from pyvisor.MediaHandler import MediaHandler
from pyvisor.paths import settings_path
from pyvisor.resources import icon_categories

N_PICTURES = 12
TEST_RATE = Fraction(30000, 1001)


def run_self_test(app: QApplication, gui: MovScoreGUI) -> int:
    """Run the program as a user does, check it and return the exit code (0 is a pass).

    The checks wait for the event loop: on macOS, handling events before it
    runs can block for good when the program was started from a terminal.
    """
    QTimer.singleShot(0, lambda: app.exit(_check(gui)))
    return app.exec_()


def _check(gui: MovScoreGUI) -> int:
    try:
        _check_window(gui)
        _check_video()
    except Exception as exc:
        log_exception(exc)
        return 1
    write_log("self-test passed")
    return 0


def _check_window(gui: MovScoreGUI) -> None:
    _require(gui.isVisible(), "the main window is not visible")
    _require(gui.tabs.count() == 4, f"expected 4 tabs, found {gui.tabs.count()}")
    _require(bool(gui.gui_data_interface.animals), "no animals in the default settings")
    _require(bool(icon_categories()), "no icons found")


def _check_video() -> None:
    """Write a small MP4, open it as the scorer does and read its last picture."""
    path = settings_path("self_test.mp4")
    _write_video(path)
    movie = MediaHandler(str(path), "movie")
    last_picture = movie.getFrame(movie.length)
    _require(movie.n_frames == N_PICTURES, f"expected {N_PICTURES} pictures, found {movie.n_frames}")
    _require(abs(movie.fps - float(TEST_RATE)) < 1e-6, f"wrong frame rate: {movie.fps}")
    _require(last_picture.mean() > 127, "the last picture is not the last one written")


def _write_video(path: Path) -> None:
    """All pictures are black except the last, which is white."""
    with av.open(str(path), mode="w") as container:
        stream = container.add_stream("mpeg4", rate=TEST_RATE)
        stream.width, stream.height, stream.pix_fmt = 64, 48, "yuv420p"
        for i in range(N_PICTURES):
            grey = 255 if i == N_PICTURES - 1 else 0
            picture = np.full((48, 64, 3), grey, dtype=np.uint8)
            container.mux(stream.encode(av.VideoFrame.from_ndarray(picture, format="rgb24")))
        container.mux(stream.encode())


def _require(is_met: bool, problem: str) -> None:
    if not is_met:
        raise RuntimeError(f"self-test failed: {problem}")
