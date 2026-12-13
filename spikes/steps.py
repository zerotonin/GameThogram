# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — steps                                             ║
# ║  « one instruction at a time »                                   ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  The steps of gate H1, for the spikes of sprint S2.              ║
# ╚══════════════════════════════════════════════════════════════════╝
"""The steps of the hardware test, without any window.

Each step shows a sentence, listens to the gamepad and knows its result. The
window passes on only the events of the chosen gamepad, the one that answered
in the first step; some programs make a second, simulated pad out of it.
"""

from __future__ import annotations

from collections.abc import Callable

from pad_input import PadEvent
from player import Player

from cue_clip import RATE, check_cues

BUTTONS = {
    "a": "the BOTTOM one of the four round buttons",
    "b": "the RIGHT one of the four round buttons",
    "x": "the LEFT one of the four round buttons",
    "y": "the TOP one of the four round buttons",
    "dpad_up": "UP on the cross",
    "dpad_down": "DOWN on the cross",
    "dpad_left": "LEFT on the cross",
    "dpad_right": "RIGHT on the cross",
    "leftshoulder": "the UPPER button at the LEFT shoulder (L1, LB or L)",
    "rightshoulder": "the UPPER button at the RIGHT shoulder (R1, RB or R)",
    "lefttrigger": "the LOWER button at the LEFT shoulder (L2, LT or ZL)",
    "righttrigger": "the LOWER button at the RIGHT shoulder (R2, RT or ZR)",
    "start": (
        "the small button RIGHT of the middle: Menu (three lines) on Xbox and Stadia, "
        "OPTIONS on PlayStation, + on Switch"
    ),
    "back": (
        "the small button LEFT of the middle: View (two squares) on Xbox, CREATE or SHARE on "
        "PlayStation, - on Switch, three dots on Stadia"
    ),
}
ROUND_BUTTONS = ("a", "b", "x", "y")
N_BACKGROUND_PRESSES = 3
LOWEST_SPEED = 0.95  # of the rate of the clip


class Step:
    """One thing to do. ``result`` is empty until it is done."""

    title = ""
    takes_any_pad = False

    def __init__(self) -> None:
        self.result = ""
        self.is_passed = False

    def prompt(self, is_active: bool) -> str:
        raise NotImplementedError

    def handle(self, event: PadEvent, is_active: bool) -> None:
        """Take one event; *is_active*: the program's window is in front."""

    def leave(self) -> None:
        """The window is no longer in front."""

    def come_back(self) -> None:
        """The window is in front again."""

    def finish(self, is_passed: bool, result: str) -> None:
        self.is_passed, self.result = is_passed, result


class ConnectStep(Step):
    title = "Gamepad is recognised"
    takes_any_pad = True

    def __init__(self) -> None:
        super().__init__()
        self._unknown: list[str] = []

    def prompt(self, is_active: bool) -> str:
        text = "Connect your gamepad and switch it on. Then press any button on it."
        if self._unknown:
            text += f" (Also found, but not known as a gamepad: {', '.join(self._unknown)}.)"
        return text

    def handle(self, event: PadEvent, is_active: bool) -> None:
        if event.kind == "unknown pad":
            self._unknown.append(event.pad)
        elif event.kind == "pressed" and is_active:
            self.finish(True, event.pad)


class ButtonsStep(Step):
    """A wrong button gets a second chance; the same answer twice counts."""

    title = "Buttons have the right names"

    def __init__(self) -> None:
        super().__init__()
        self._left = list(BUTTONS)
        self._wrong: list[str] = []
        self._missing: list[str] = []
        self._last_wrong = ""

    def prompt(self, is_active: bool) -> str:
        wanted = self._left[0] if self._left else "a"
        number = len(BUTTONS) - len(self._left) + 1
        text = f"Button {number} of {len(BUTTONS)}. Press {BUTTONS[wanted]}."
        if self._last_wrong:
            text = f"That arrived as “{self._last_wrong}”. Please try again. {text}"
        return text

    def handle(self, event: PadEvent, is_active: bool) -> None:
        if event.kind != "pressed" or not is_active or not self._left:
            return
        wanted = self._left[0]
        if event.control not in (wanted, self._last_wrong):
            self._last_wrong = event.control
            return
        if event.control != wanted:
            self._wrong.append(f"{wanted} arrives as {event.control}")
        self._go_on()

    def skip_button(self) -> None:
        """The pad has no such button."""
        if self._left:
            self._missing.append(self._left[0])
            self._go_on()

    def _go_on(self) -> None:
        del self._left[0]
        self._last_wrong = ""
        if self._left:
            return
        n_right = len(BUTTONS) - len(self._wrong) - len(self._missing)
        parts = [f"{n_right} of {len(BUTTONS)} right", *self._wrong]
        if self._missing:
            parts.append(f"not on this gamepad: {', '.join(self._missing)}")
        self.finish(n_right > 0 and not self._wrong, "; ".join(parts))


class ReconnectStep(Step):
    title = "Gamepad can be lost and come back"
    takes_any_pad = True

    def __init__(self, is_connected: Callable[[], bool]) -> None:
        super().__init__()
        self._is_connected = is_connected
        self._was_lost = not is_connected()

    def prompt(self, is_active: bool) -> str:
        if not self._was_lost:
            return (
                "Pull out the cable of the gamepad, or switch the gamepad off if it is "
                "wireless. This can take some seconds to show."
            )
        if not self._is_connected():
            return "The gamepad is gone, as it should be. Now connect it again."
        return "It is back. Press any button on it."

    def handle(self, event: PadEvent, is_active: bool) -> None:
        if event.kind == "lost":
            self._was_lost = True
        elif event.kind == "pressed" and self._was_lost and is_active:
            self.finish(True, f"it was lost and came back as {event.pad}")


class BackgroundStep(Step):
    title = "Gamepad is ignored behind another window"

    def __init__(self) -> None:
        super().__init__()
        self._n_ignored = 0
        self._was_away = False

    def prompt(self, is_active: bool) -> str:
        presses = f"any round button {N_BACKGROUND_PRESSES} times"
        if not is_active:
            return (
                f"This window is now behind. Press {presses}. "
                f"Arrived so far: {self._n_ignored}. Then click on this window again, "
                "also if nothing arrives."
            )
        if not self._was_away:
            return (
                "Put this window beside another one, for example your web browser. Click on the "
                f"other window and press there {presses}. Then click on this window again."
            )
        return (
            "Nothing arrived from there. Did you press? Then press any round button once more, "
            "now in this window. If you did not press, click “Repeat this step”."
        )

    def leave(self) -> None:
        self._was_away = True

    def come_back(self) -> None:
        if self._n_ignored:
            self.finish(True, f"{self._n_ignored} presses arrived from behind; they were ignored")

    def handle(self, event: PadEvent, is_active: bool) -> None:
        if event.kind != "pressed":
            return
        if not is_active:
            self._n_ignored += 1
        elif self._was_away:
            self.finish(True, "NO presses arrived from behind")


class CueStep(Step):
    title = "Video plays and scores are right"

    def __init__(self, player: Player) -> None:
        super().__init__()
        self._player = player
        self._start_again()

    def prompt(self, is_active: bool) -> str:
        if self._player.is_playing:
            return "HOLD a round button while the orange square shows."
        return (
            "A clip of 36 seconds. HOLD any of the four round buttons for as long as an orange "
            "square shows, let go when it disappears. Press one of them now to start."
        )

    def handle(self, event: PadEvent, is_active: bool) -> None:
        if event.kind == "lost":
            self._start_again()
        if event.control not in ROUND_BUTTONS or not is_active:
            return
        if event.kind == "pressed":
            self._held.add(event.control)
        else:
            self._held.discard(event.control)
        if self._player.is_playing:
            self._player.is_marking = bool(self._held)
        elif event.kind == "pressed":
            self._is_ready = True
        elif self._is_ready:
            self._player.play()

    def leave(self) -> None:
        self._start_again()

    def _start_again(self) -> None:
        self._is_ready = False  # the button of the step before may still be down
        self._held: set[str] = set()
        self._player.rewind()

    def check_end(self) -> None:
        """Call after the player has moved on."""
        if not self._player.is_at_end:
            return
        cues = check_cues(self._player.scored)
        share = self._player.measured_rate / float(RATE)
        n_wrong = self._player.n_wrong_numbers
        self.finish(
            cues.is_passed and n_wrong == 0 and share >= LOWEST_SPEED,
            f"{cues.describe()}; played at {100 * share:.0f} % of its speed; "
            f"{n_wrong} wrong pictures",
        )
