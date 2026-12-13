# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — conftest                                          ║
# ║  « fixtures for the old and the new program »                    ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  The old program's own fixtures are in tests/legacy.             ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Shared fixtures: the small set of test videos, made once per test session."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from make_test_videos import SMALL_SET, VideoSpec, make_videos


@pytest.fixture(scope="session")
def video_path(tmp_path_factory: pytest.TempPathFactory) -> Callable[[VideoSpec], Path]:
    """Return a function from a video of the small set to its file.

    A test of a video that this PyAV cannot encode is skipped with the reason.
    """
    folder = tmp_path_factory.mktemp("videos")
    skipped = {spec.name: reason for spec, reason in make_videos(SMALL_SET, folder)}

    def _find(spec: VideoSpec) -> Path:
        if skipped[spec.name]:
            pytest.skip(skipped[spec.name])
        return folder / spec.name

    return _find
