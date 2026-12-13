# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — virtual_pad                                       ║
# ║  « a gamepad made of software »                                  ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Spike 2 of sprint S2; the idea stays for the tests of S7.       ║
# ╚══════════════════════════════════════════════════════════════════╝
"""A simulated gamepad, made by SDL itself, for tests without hardware.

It goes through the same code of SDL as a real one, except for the driver of
the operating system. That part needs a person with a pad.
"""

from __future__ import annotations

import ctypes
from pathlib import Path

import pygame

KIND_GAMEPAD, N_AXES, N_BUTTONS, N_HATS = 1, 6, 15, 0
TRIGGER_LEFT, TRIGGER_RIGHT, RELEASED = 4, 5, -32_768
PLACES = (  # of the SDL library that pygame-ce brings along, per system
    "../pygame_ce.libs/libSDL2-2*.so*",
    "SDL2.dll",
    "../SDL2.dll",
    ".dylibs/libSDL2-2*.dylib",
    "../libSDL2-2*.dylib",
)


class VirtualPad:
    """Connected when made; needs a running :class:`pad_input.PadReader`."""

    def __init__(self) -> None:
        self._sdl = load_sdl()
        self._number = self._sdl.SDL_JoystickAttachVirtual(KIND_GAMEPAD, N_AXES, N_BUTTONS, N_HATS)
        if self._number < 0:
            raise RuntimeError("SDL cannot make a virtual gamepad")
        self._pad = ctypes.c_void_p(self._sdl.SDL_JoystickOpen(self._number))

        for axis in (TRIGGER_LEFT, TRIGGER_RIGHT):
            self.set_axis(axis, RELEASED)

    def set_button(self, button: int, is_down: bool) -> None:
        self._sdl.SDL_JoystickSetVirtualButton(self._pad, button, int(is_down))

    def set_axis(self, axis: int, value: int) -> None:
        self._sdl.SDL_JoystickSetVirtualAxis(self._pad, axis, value)

    def disconnect(self) -> None:
        self._sdl.SDL_JoystickDetachVirtual(self._number)


def load_sdl() -> ctypes.CDLL:
    """Return the copy of SDL that pygame has loaded, not another one."""
    folder = Path(pygame.__file__).parent
    found = [path for place in PLACES for path in sorted(folder.glob(place))]
    if not found:
        raise RuntimeError(f"no SDL library near {folder}")
    sdl = ctypes.CDLL(str(found[0].resolve()))
    sdl.SDL_JoystickOpen.restype = ctypes.c_void_p
    sdl.SDL_JoystickSetVirtualButton.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_uint8]
    sdl.SDL_JoystickSetVirtualAxis.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int16]
    return sdl
