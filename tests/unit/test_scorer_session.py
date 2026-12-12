"""Scores survive the last picture, a restart and an error."""
from __future__ import annotations

import pickle

import numpy as np
import pytest

from conftest import N_PICTURES

LABELS = ["animal_0 : rest", "animal_0 : walk"]


def _score(scorer, label, frame):
    scorer.ethogram.toggle_state(label)
    scorer.ethogram.apply_states_at_frame(frame)


def _write_resume_file(video, data):
    session = {"data": data, "labels": LABELS, "n_frames": len(data), "fps": 25}
    with open(str(video) + ".pyvisor.pkl", "wb") as handle:
        pickle.dump(session, handle)


def test_last_picture_can_be_scored_saved_and_restored(make_scorer):
    scorer = make_scorer()
    scorer.movie.set_current_frame_delta(N_PICTURES * 2)  # as far as a user can step
    _score(scorer, "A0_walk", scorer.movie.frameNo)
    assert scorer.get_data().shape == (N_PICTURES, 2)
    scorer.save_sidecar()

    restored = make_scorer().get_data()
    assert restored[-1].tolist() == [0, 1]
    assert restored.sum() == 1


def test_resume_file_of_version_0_1_1_is_restored(make_scorer, video):
    old = np.zeros((N_PICTURES - 1, 2), dtype=int)
    old[3, 0] = old[-1, 1] = 1
    _write_resume_file(video, old)
    restored = make_scorer().get_data()
    assert np.array_equal(restored[:-1], old)
    assert not restored[-1].any()


def test_resume_file_of_another_video_is_ignored(make_scorer, video):
    _write_resume_file(video, np.ones((N_PICTURES - 2, 2), dtype=int))
    assert make_scorer().get_data().sum() == 0


def test_scores_are_saved_when_the_scorer_fails(make_scorer, monkeypatch):
    scorer = make_scorer()
    _score(scorer, "A0_rest", 7)

    def fail():
        raise RuntimeError("no more pictures")

    monkeypatch.setattr(scorer, "_loop", fail)
    with pytest.raises(RuntimeError, match="no more pictures"):
        scorer.go()
    assert make_scorer().get_data()[7].tolist() == [1, 0]
    assert not hasattr(scorer, "screen")  # tells the main window that export is not possible
