"""The old program still writes the golden files, and reads its old resume files."""
from __future__ import annotations

import json
from pathlib import Path
import pickle
import shutil

import numpy as np
import pytest

from make_test_videos import VideoSpec, write_video
from tests.legacy_tools import golden
from tests.legacy_tools.replay import Session, open_scorer, replay

GOLDEN = Path(__file__).parents[1] / "fixtures" / "golden"
SESSIONS = sorted(path.parent.name for path in GOLDEN.glob("*/session.json"))
RESUME_FILES = sorted(path.relative_to(GOLDEN).as_posix() for path in GOLDEN.glob("*/resume_*.pkl"))


def load_pickle(path: Path):
    with path.open("rb") as handle:
        return pickle.load(handle)


def make_video(session: Session, folder: Path) -> Path:
    path = folder / golden.VIDEO_NAME
    write_video(VideoSpec(path.name, "mpeg4", session.rate, n_pictures=session.n_frames), path)
    return path


def test_there_are_six_sessions():
    assert SESSIONS == ["delete_and_ends", "one_sided_compatibility", "reopened",
                        "reverse_and_speed", "steps", "two_animals"]
    assert len(RESUME_FILES) == 6 + 3  # version 0.1.1 cannot score the last picture


@pytest.mark.parametrize("name", SESSIONS)
def test_old_program_still_writes_the_golden_files(name, tmp_path):
    golden.write_golden(Session.load(GOLDEN / name / "session.json"), tmp_path, "0.1.2")

    text = [(folder / golden.TEXT_EXPORT).read_text(encoding="utf-8")  # any line ending
            for folder in (tmp_path, GOLDEN / name)]
    assert text[0] == text[1]
    scores = load_pickle(tmp_path / golden.PICKLE_EXPORT)
    np.testing.assert_array_equal(scores, load_pickle(GOLDEN / name / golden.PICKLE_EXPORT))
    resume, expected = (load_pickle(folder / golden.resume_file_name("0.1.2"))
                        for folder in (tmp_path, GOLDEN / name))
    np.testing.assert_array_equal(resume.pop("data"), expected.pop("data"))
    assert resume == expected


@pytest.mark.parametrize("name", SESSIONS)
def test_numbers_of_the_results_tab(name, tmp_path):
    golden.write_golden(Session.load(GOLDEN / name / "session.json"), tmp_path, "0.1.2")
    new, expected = (json.loads((folder / golden.ANALYSIS).read_text(encoding="utf-8"))
                     for folder in (tmp_path, GOLDEN / name))
    assert_same(new, expected)


def assert_same(new, expected) -> None:
    """Compare nested lists and dictionaries; numbers may differ by rounding only."""
    if isinstance(expected, dict):
        assert list(new) == list(expected)
        for key in expected:
            assert_same(new[key], expected[key])
    elif isinstance(expected, list):
        assert len(new) == len(expected)
        for one, other in zip(new, expected):
            assert_same(one, other)
    else:
        assert new == (pytest.approx(expected, rel=1e-12) if isinstance(expected, float) else expected)


@pytest.mark.parametrize("resume_file", RESUME_FILES)
def test_golden_resume_file_is_restored(resume_file, tmp_path):
    folder = (GOLDEN / resume_file).parent
    session = Session.load(folder / "session.json")
    video = make_video(session, tmp_path)
    shutil.copy(GOLDEN / resume_file, f"{video}.pyvisor.pkl")
    expected = load_pickle(folder / golden.PICKLE_EXPORT)
    if "0.1.1" in resume_file:
        expected[-1] = 0  # that version had no row for the last picture
    np.testing.assert_array_equal(open_scorer(session, video).get_data(), expected)


# ─────────────────────────────────────────────────────────────────
#  The harness itself
# ─────────────────────────────────────────────────────────────────

def make_session(*actions: tuple[int, str]) -> Session:
    return Session("made_up", 120, 25, {"animal_0": {"rest": [], "walk": []}}, actions)


@pytest.mark.parametrize("action, problem", [
    ((7, "A0_walk"), "frame 7 is never shown"),
    ((0, "A0_fly"), "unknown action"),
])
def test_session_that_cannot_be_replayed_is_refused(action, problem, tmp_path):
    session = make_session(action)
    with pytest.raises(ValueError, match=problem):
        replay(session, make_video(session, tmp_path))


def test_replay_plays_every_picture_once(tmp_path):
    session = make_session((0, "toggleRunMov"), (3, "A0_walk"), (6, "A0_walk"), (9, "toggleRunMov"))
    scorer = replay(session, make_video(session, tmp_path))
    assert scorer.movie.frameNo == 9
    walk = scorer.get_data()[:, scorer.get_labels().index("animal_0 : walk")]
    assert list(np.flatnonzero(walk)) == [3, 4, 5, 6]
