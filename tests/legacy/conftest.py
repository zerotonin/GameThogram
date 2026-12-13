"""Shared fixtures: an empty user folder for every test, a small video, a scorer."""
from __future__ import annotations

from fractions import Fraction
import os

# As on the CI machines, which have no screen.
os.environ.pop("DISPLAY", None)
os.environ.pop("WAYLAND_DISPLAY", None)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import av
import numpy as np
import pytest

from pyvisor.GUI.model.animal import Animal
from pyvisor.GUI.model.behaviour import Behaviour
from pyvisor.GUI.model.movie_bindings import MovieBindings
from pyvisor.manual_ethology_scorer_2 import ManualEthologyScorer2
from pyvisor.resources import icons_root

N_PICTURES = 40
RATE = Fraction(30000, 1001)  # not a whole number, so that rounding shows


@pytest.fixture(autouse=True)
def user_folder(tmp_path, monkeypatch):
    """Point the program at an empty folder; a test never sees real settings."""
    folder = tmp_path / "user"
    monkeypatch.setenv("GAMETHOGRAM_DATA_DIR", str(folder))
    return folder


def write_video(path, rate):
    """Write N_PICTURES pictures: the left half white, the right half ever brighter."""
    with av.open(str(path), mode="w") as container:
        stream = container.add_stream("mpeg4", rate=rate)
        stream.width, stream.height, stream.pix_fmt = 64, 48, "yuv420p"
        for i in range(N_PICTURES):
            picture = np.full((48, 64, 3), 3 * i, dtype=np.uint8)
            picture[:, :32] = 255
            container.mux(stream.encode(av.VideoFrame.from_ndarray(picture, format="rgb24")))
        container.mux(stream.encode())
    return path


@pytest.fixture
def video(tmp_path):
    return write_video(tmp_path / "clip.mp4", RATE)


@pytest.fixture
def make_scorer(video):
    """Return a function that opens the video in a new scorer with two behaviours."""
    def _make():
        animal = Animal(0, "animal_0")
        icon = str(sorted(icons_root().rglob("*.png"))[0])
        for name in ("rest", "walk"):
            behaviour = Behaviour(animal_number=0, name=name, icon_path=icon, color="#C0C0C0")
            animal[behaviour.label] = behaviour
        scorer = ManualEthologyScorer2({0: animal}, MovieBindings(), "Keyboard",
                                       autosave_settings={"enabled": False})
        scorer.load_movie(str(video), "Movie")
        return scorer
    return _make
