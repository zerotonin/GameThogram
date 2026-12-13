# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — scripted_tester                                   ║
# ║  « a tester who never gets tired »                               ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  The self-test of the spike, also inside the built program.      ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Goes through the hardware test with a simulated gamepad.

Uses the real window, the real clip and SDL. Simulated are the pad, whether
the window is in front (a test computer may have no desktop) and, for most of
the clip, the clock, so that 36 seconds pass quickly. The first seconds run
once in real time. Pictures are taken from the painted window.
"""

from __future__ import annotations

import os
import time
import traceback
from collections.abc import Callable
from pathlib import Path

from player import Player
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
from steps import BUTTONS, MARK_BUTTON
from test_window import TestWindow
from video_source import VideoSource
from virtual_pad import RELEASED, TRIGGER_LEFT, TRIGGER_RIGHT, VirtualPad

from cue_clip import CUES, ORANGE, RATE, check_cues, is_cue

NAME = "Virtual Controller"  # given by SDL
REACTION = 8  # pictures
PRESSED = 32_767
# Written out on purpose: the numbers SDL documents, not the names our own code makes of them.
NUMBERS = {
    "a": 0, "b": 1, "x": 2, "y": 3, "back": 4, "start": 6, "leftshoulder": 9,
    "rightshoulder": 10, "dpad_up": 11, "dpad_down": 12, "dpad_left": 13, "dpad_right": 14,
}  # fmt: skip
TRIGGERS = {"lefttrigger": TRIGGER_LEFT, "righttrigger": TRIGGER_RIGHT}
N_TRIES = 200
REAL_TIME_MS = 2000
SLOWEST, FASTEST = 0.5, 1.2  # share of the right speed on a busy test computer
COLOUR_TOLERANCE = 40
STARTED_AT = "GAMETHOGRAM_TEST_STARTED_AT"  # set by measure_build.py


class FailedError(Exception):
    """Something is not as it should be."""


class ScriptedTester:
    """Does what the prompts ask for."""

    def __init__(self, source: VideoSource, report: Path | None) -> None:
        self._source, self._report = source, report
        self._time, self._is_in_front = 0.0, True
        self._facts: list[str] = []
        self.exit_code = 1

    def run(self) -> None:
        """Run inside the event loop of Qt and end it."""
        try:
            self._play_in_real_time()
            self._go_through_the_steps()
            self._check_report()
            self._tell("\n".join([self._window.report(), *self._facts, "self-test passed\n"]))
            self.exit_code = 0
        except Exception:  # the event loop must end whatever happens
            self._tell(f"{traceback.format_exc()}\nself-test FAILED\n")
        finally:
            QApplication.quit()

    def _tell(self, text: str) -> None:
        """Print; a built program on Windows has nowhere to print to, hence the file."""
        print(text)
        if self._report is not None:
            self._report.write_text(text, encoding="utf-8")

    def _require(self, is_right: bool, what: str) -> None:
        if not is_right:
            raise FailedError(f"{what}\n{self._window.report()}")

    def _open(self, player: Player) -> TestWindow:
        self._window = TestWindow(player, lambda: self._is_in_front)
        self._window.asks_at_the_end = False  # nobody is there to answer
        return self._window

    # ── the parts ────────────────────────────────────────────────────

    def _play_in_real_time(self) -> None:
        """The timer of the window runs, the clip keeps its speed."""
        window = self._open(Player(self._source))
        window.start()
        QApplication.processEvents()
        shown_at = time.time()
        self._facts.append(
            f"first window after {shown_at - float(os.environ.get(STARTED_AT, 'nan')):.1f} s"
        )
        window.player.play()
        loop = QEventLoop()
        QTimer.singleShot(REAL_TIME_MS, loop.quit)
        loop.exec()
        share = window.player.number / (REAL_TIME_MS / 1000 * float(RATE))
        self._facts.append(f"real time: {100 * share:.0f} % of the right speed")
        self._require(SLOWEST < share < FASTEST, self._facts[-1])
        window.close()
        window.pads.close()

    def _go_through_the_steps(self) -> None:
        player = Player(self._source, clock=lambda: self._time)
        window = self._open(player)
        window.show()
        pad = self._connect()
        self._press(pad, MARK_BUTTON)
        for name in BUTTONS:
            self._press(pad, name)
        pad.disconnect()
        self._wait_for(lambda: NAME not in window.pads.names)
        pad = self._connect()
        self._press(pad, MARK_BUTTON)
        self._move_window(is_in_front=False)
        self._press(pad, MARK_BUTTON)
        self._move_window(is_in_front=True)
        self._press(pad, MARK_BUTTON)
        self._leave_the_clip(pad)
        self._score_the_clip(pad)
        pad.disconnect()
        self._require(all(step.is_passed for step in window.steps), "a step did not pass")
        delays = check_cues(player.scored).start_delays
        self._require(set(delays) == {float(REACTION / RATE)}, f"wrong delays: {delays}")

    def _leave_the_clip(self, pad: VirtualPad) -> None:
        """Nothing is scored behind another window."""
        self._press(pad, MARK_BUTTON)
        self._require(self._window.player.is_playing, "the clip does not start")
        self._move_window(is_in_front=False)
        self._press(pad, MARK_BUTTON)
        is_still = not self._window.player.is_playing and not self._window.player.scored.any()
        self._require(is_still, "the clip goes on behind another window")
        self._move_window(is_in_front=True)

    def _score_the_clip(self, pad: VirtualPad) -> None:
        player = self._window.player
        self._press(pad, MARK_BUTTON)
        while player.is_playing:
            following = player.number + 1
            wanted = any(a + REACTION <= following <= b + REACTION for a, b in CUES)
            if wanted != player.is_marking:
                pad.set_button(NUMBERS[MARK_BUTTON], wanted)
                self._wait_for(lambda w=wanted: player.is_marking == w)
            self._time += float(1 / RATE) * 1.0001
            self._tick()
            if player.number % 50 == 0:
                self._check_painted(player.number)

    def _check_painted(self, number: int) -> None:
        """Is the orange square on the painted window exactly when it should be?"""
        image = self._window.view.grab().toImage()
        colour = image.pixelColor(image.width() // 2, image.height() // 2)
        found = (colour.red(), colour.green(), colour.blue())
        is_orange = all(abs(a - b) < COLOUR_TOLERANCE for a, b in zip(found, ORANGE, strict=True))
        self._require(is_orange == is_cue(number), f"picture {number} is painted as {found}")

    def _check_report(self) -> None:
        folder = self._report.parent if self._report else Path.cwd()
        path = folder / "report-written-by-the-self-test.txt"
        self._window.write_report(path)
        text = path.read_text(encoding="utf-8").split("\n\n")[1]  # without the log
        path.unlink()
        self._require(text.count(": passed, ") == len(self._window.steps), "the report is wrong")

    # ── hands ────────────────────────────────────────────────────────

    def _connect(self) -> VirtualPad:
        pad = VirtualPad()
        self._wait_for(lambda: NAME in self._window.pads.names)
        return pad

    def _move_window(self, is_in_front: bool) -> None:
        self._is_in_front = is_in_front
        self._window.change_state()

    def _press(self, pad: VirtualPad, name: str) -> None:
        for kind in ("pressed", "released"):
            n_before = len(self._window.log)
            if name in TRIGGERS:
                pad.set_axis(TRIGGERS[name], PRESSED if kind == "pressed" else RELEASED)
            else:
                pad.set_button(NUMBERS[name], kind == "pressed")
            expected = f"{kind} {name} [{NAME}"
            self._wait_for(lambda n=n_before, e=expected: any(e in x for x in self._window.log[n:]))

    def _wait_for(self, condition: Callable[[], bool]) -> None:
        for _ in range(N_TRIES):
            self._tick()
            if condition():
                return
        self._require(False, "an event did not arrive")

    def _tick(self) -> None:
        self._window.tick()
        QApplication.processEvents()
