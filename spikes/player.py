# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — player                                            ║
# ║  « every picture, in time or late »                              ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Playback for the spikes of sprint S2.                           ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Plays a numbered clip, never leaves out a picture and marks what is scored."""

from __future__ import annotations

import time
from collections.abc import Callable

import numpy as np
from video_source import VideoSource

from cue_clip import read_cue_number

MOST_AT_ONCE = 3  # pictures in one go when late; beyond that the clip slows down


class Player:
    """Call :meth:`tick` from a timer. *clock* gives the time in seconds."""

    def __init__(self, source: VideoSource, clock: Callable[[], float] = time.perf_counter) -> None:
        self._source, self._clock = source, clock
        self._period = float(1 / source.rate)
        self.rewind()

    def rewind(self) -> None:
        self.number = 0
        self.picture = self._source.frame(0)
        self.scored = np.zeros(self._source.n_frames, dtype=bool)
        self.n_wrong_numbers = 0
        self.is_playing = self.is_marking = False

    def play(self) -> None:
        self.is_playing = True
        self._started = self._due = self._clock()

    @property
    def is_at_end(self) -> bool:
        return self.number == self._source.n_frames - 1

    @property
    def measured_rate(self) -> float:
        return self.number / max(self._clock_at_end - self._started, 1e-9)

    def tick(self) -> None:
        if not self.is_playing:
            return
        for _ in range(MOST_AT_ONCE):
            if self.is_at_end or self._clock() < self._due + self._period:
                break
            self._due += self._period
            self._show_next()
        else:
            self._due = max(self._due, self._clock() - self._period)
        if self.is_at_end:
            self.is_playing, self._clock_at_end = False, self._clock()

    def _show_next(self) -> None:
        self.number += 1
        self.picture = self._source.frame(self.number)
        self.scored[self.number] = self.is_marking
        self.n_wrong_numbers += read_cue_number(self.picture) != self.number
