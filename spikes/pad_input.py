# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — pad_input                                         ║
# ║  « any gamepad, by the names printed on it »                     ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Spike 2 of sprint S2, thrown away in S6.                        ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Reads gamepads through SDL without an SDL window, next to a Qt program.

SDL needs its video part for events, so it gets the one that draws nothing.
It then does not know which window is in front, so it is told to let all
events through. Ignoring them is the task of the Qt program, which knows
whether its window is active.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass

# SDL reads these when it starts.
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS"] = "1"
os.environ["SDL_GAMECONTROLLER_USE_BUTTON_LABELS"] = "0"  # "a" is the bottom one on every pad
os.environ["SDL_NO_SIGNAL_HANDLERS"] = "1"  # or the program cannot be ended from outside
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
if sys.platform == "win32":
    os.environ["SDL_JOYSTICK_THREAD"] = "1"  # there is no SDL window that is told of new pads

import pygame
from pygame._sdl2 import controller

PREFIX = "CONTROLLER_BUTTON_"
BUTTON_NAMES = {
    getattr(pygame, name): name.removeprefix(PREFIX).lower()
    for name in dir(pygame)
    if name.startswith(PREFIX) and not name.endswith(("INVALID", "MAX"))
}
BUTTON_NAMES |= {15: "extra", 16: "paddle1", 17: "paddle2", 18: "paddle3", 19: "paddle4"}
TRIGGER_NAMES = {
    pygame.CONTROLLER_AXIS_TRIGGERLEFT: "lefttrigger",
    pygame.CONTROLLER_AXIS_TRIGGERRIGHT: "righttrigger",
}
PRESSED_AT, RELEASED_AT = 22_000, 12_000  # of 32,767; two limits, so that it does not flicker


@dataclass(frozen=True)
class PadEvent:
    """``kind`` is connected, unknown pad, lost, pressed or released."""

    kind: str
    pad: str
    pad_id: int
    control: str = ""


class PadReader:
    """Call :meth:`poll` from a timer of the main thread."""

    def __init__(self) -> None:
        pygame.display.init()
        pygame.joystick.init()
        controller.init()
        self._pads: dict[int, controller.Controller] = {}
        self.devices: list[str] = []  # everything ever connected, for the report
        self._held_triggers: set[tuple[int, int]] = set()
        self._handlers = {
            pygame.JOYDEVICEADDED: self._connect,
            pygame.CONTROLLERDEVICEREMOVED: self._lose,
            pygame.CONTROLLERBUTTONDOWN: self._press,
            pygame.CONTROLLERBUTTONUP: self._press,
            pygame.CONTROLLERAXISMOTION: self._move,
        }

    @property
    def names(self) -> list[str]:
        return [pad.name for pad in self._pads.values()]

    def poll(self) -> list[PadEvent]:
        """Return what happened since the last call."""
        found = []
        for event in pygame.event.get():
            handler = self._handlers.get(event.type)
            result = handler(event) if handler else None
            if result is not None:
                found.append(result)
        return found

    def close(self) -> None:
        self._pads.clear()
        pygame.quit()

    def _connect(self, event: pygame.event.Event) -> PadEvent | None:
        number = event.device_index
        is_known = controller.is_controller(number)
        joystick = pygame.joystick.Joystick(number)
        instance = joystick.get_instance_id()
        if instance in self._pads:
            return None
        self.devices.append(
            f"{joystick.get_name()}, id {joystick.get_guid()}, "
            f"{joystick.get_numbuttons()} buttons, {joystick.get_numaxes()} axes, "
            f"{joystick.get_numhats()} hats, gamepad: {is_known}"
        )
        if not is_known:
            return PadEvent("unknown pad", joystick.get_name(), instance)
        pad = controller.Controller(number)
        self._pads[instance] = pad  # SDL sends events only while somebody holds the pad
        return PadEvent("connected", pad.name, instance)

    def _lose(self, event: pygame.event.Event) -> PadEvent | None:
        pad = self._pads.pop(event.instance_id, None)
        self._held_triggers = {held for held in self._held_triggers if held[0] != event.instance_id}
        return PadEvent("lost", pad.name, event.instance_id) if pad else None

    def _press(self, event: pygame.event.Event) -> PadEvent | None:
        if event.instance_id not in self._pads:
            return None
        kind = "pressed" if event.type == pygame.CONTROLLERBUTTONDOWN else "released"
        name = BUTTON_NAMES.get(event.button, f"button {event.button}")
        return PadEvent(kind, self._pads[event.instance_id].name, event.instance_id, name)

    def _move(self, event: pygame.event.Event) -> PadEvent | None:
        """Turn the triggers into buttons; the sticks are not used."""
        if event.axis not in TRIGGER_NAMES or event.instance_id not in self._pads:
            return None
        held = (event.instance_id, event.axis)
        if event.value >= PRESSED_AT and held not in self._held_triggers:
            self._held_triggers.add(held)
            kind = "pressed"
        elif event.value <= RELEASED_AT and held in self._held_triggers:
            self._held_triggers.remove(held)
            kind = "released"
        else:
            return None
        return PadEvent(
            kind, self._pads[event.instance_id].name, event.instance_id, TRIGGER_NAMES[event.axis]
        )
