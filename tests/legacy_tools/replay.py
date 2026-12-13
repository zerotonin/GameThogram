# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — legacy_tools.replay                               ║
# ║  « the old scorer without its window »                           ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Plays a list of (frame, action) through the old scoring classes ║
# ║  with a fake clock. Deleted together with pyvisor.               ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Replay a recorded list of actions through the scoring classes of ``pyvisor``.

The rules of a replay, which the new program has to follow as well:

1. The clock is the frame index. An action at frame 12 happens while picture
   12 is shown, before the next picture appears.
2. Actions at the same frame happen in the order of the list, one after the
   other. After each one the picture that is then shown is scored again.
3. While the video plays, the next picture appears as soon as no action is
   left for the current one. No picture is skipped.
4. The replay ends when the video stands still and no action is left.

Version 0.1.2 itself keeps these rules only on a fast computer and with one
key at a time. When one round of its loop takes longer than a picture, an
action at frame 12 scores from 13 on, and two keys pressed within one round
are scored once, after the second.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

from pyvisor.GUI.model.animal import Animal
from pyvisor.GUI.model.behaviour import Behaviour
from pyvisor.GUI.model.movie_bindings import MovieBindings
from pyvisor.manual_ethology_scorer_2 import ManualEthologyScorer2
from pyvisor.resources import icons_root

DEVICE = "Keyboard"
MAX_STEPS = 100_000  # a replay that never stands still is a mistake in the session


@dataclass(frozen=True)
class Session:
    """What is scored: the animals with their behaviours, the video and the actions."""

    name: str
    n_frames: int
    rate: Fraction
    animals: dict[str, dict[str, list[str]]]  # animal -> behaviour -> compatible behaviours
    actions: tuple[tuple[int, str], ...]
    actions_after_reopening: tuple[tuple[int, str], ...] = ()

    @staticmethod
    def load(path: Path) -> Session:
        content = json.loads(path.read_text(encoding="utf-8"))
        return Session(
            name=path.parent.name,
            n_frames=content["n_frames"],
            rate=Fraction(content["rate"]),
            animals=content["animals"],
            actions=tuple(map(tuple, content["actions"])),
            actions_after_reopening=tuple(map(tuple, content.get("actions_after_reopening", ()))),
        )


class FakeClock:
    """Stands in for ``pygame.time.get_ticks`` and moves only when told to."""

    def __init__(self) -> None:
        self.now_ms = 0.0

    def __call__(self) -> float:
        return self.now_ms

    def let_one_picture_pass(self, rate: float) -> None:
        self.now_ms += 1000 / rate + 1


def replay(session: Session, video: Path) -> ManualEthologyScorer2:
    """Return the scorer as it is after all actions of *session*; close it after use."""
    scorer = open_scorer(session, video)
    play(scorer, session.actions)
    if session.actions_after_reopening:
        scorer.save_sidecar()
        close_video(scorer)
        scorer = open_scorer(session, video)
        play(scorer, session.actions_after_reopening)
    return scorer


def play(scorer: ManualEthologyScorer2, actions: tuple[tuple[int, str], ...]) -> None:
    remaining = list(actions)
    with fake_clock() as clock:
        for _ in range(MAX_STEPS):
            if remaining and remaining[0][0] == scorer.movie.frameNo:
                send_action(scorer, remaining.pop(0)[1])
            elif scorer.movie._run_movie:
                clock.let_one_picture_pass(scorer.movie.fps)
            elif remaining:
                raise ValueError(f"frame {remaining[0][0]} is never shown")
            else:
                return
            show_and_score(scorer)
    raise RuntimeError("the video never stands still")


def close_video(scorer: ManualEthologyScorer2) -> None:
    """Let go of the file, which the old program never does; Windows needs it to delete it."""
    scorer.movie.media._container.close()


@contextmanager
def fake_clock() -> Iterator[FakeClock]:
    clock = FakeClock()
    with patch("pyvisor.MediaHandler.pygame.time.get_ticks", clock):
        yield clock


def open_scorer(session: Session, video: Path) -> ManualEthologyScorer2:
    animals = build_animals(session.animals)
    bindings = MovieBindings()
    for action in bindings.scorer_actions:
        bindings[action].key_bindings[DEVICE] = action
    scorer = ManualEthologyScorer2(animals, bindings, DEVICE, {"enabled": False, "directory": "."})
    scorer.load_movie(str(video), "Movie")
    return scorer


def build_animals(definition: dict[str, dict[str, list[str]]]) -> dict[int, Animal]:
    """Build the animals; every behaviour is bound to a key with its own label."""
    icon = str(sorted(icons_root().rglob("*.png"))[0])
    animals = {}
    for number, (name, behaviours) in enumerate(definition.items()):
        animal = Animal(number, name)
        for behaviour_name, compatible in {"delete": [], **behaviours}.items():
            behaviour = Behaviour(number, "#C0C0C0", icon, behaviour_name, list(compatible))
            behaviour.set_key_binding(DEVICE, behaviour.label)
            animal[behaviour.label] = behaviour
        animals[number] = animal
    return animals


def send_action(scorer: ManualEthologyScorer2, action: str) -> None:
    """Press the key of *action*; an unknown action is an error, not ignored."""
    control = scorer.user_input_control
    if action not in control._map_button_to_action:
        raise ValueError(f"unknown action {action!r}")
    control.handle_input(action)


def show_and_score(scorer: ManualEthologyScorer2) -> None:
    """One round of the scorer's loop, without drawing."""
    scorer.movie.get_frame()
    scorer.ethogram.apply_states_at_frame(scorer.movie.frameNo)
