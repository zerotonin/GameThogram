# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — video_source                                      ║
# ║  « the picture you ask for, or none »                            ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Spike 1 of sprint S2, thrown away in S6.                        ║
# ║  Opens at once, then counts every picture to be certain.         ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Exact access to the pictures of a video, read with PyAV.

Picture ``i`` is the ``i``-th picture of a complete forward decode. That
decode takes a while, so there are two steps:

1. **Opening** reads the packets without decoding them. If every picture has
   its own time stamp, this gives an index at once, and some jumps are tried.
   It is an assumption: a decoder may leave out a damaged picture, and then
   every later number would be wrong.
2. **Confirming** (:meth:`VideoSource.confirm`) decodes everything once. Its
   count is the truth. If the assumption was wrong, the index is replaced by
   one that counts from key pictures and knows a checksum of every picture.

Without usable time stamps opening does the complete decode itself. A video
that cannot be decoded to its end is refused with a :class:`RefusedError`.
"""

from __future__ import annotations

import os
import zlib
from bisect import bisect_right
from collections import OrderedDict
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

import av
import numpy as np
from av.stream import Disposition

N_CHECKED_KEYS = 4  # jumps that are compared with decoding from further back
N_KEPT_BEFORE = 30  # pictures kept before the one asked for: the next step back is instant
N_STRAY = 64  # pictures that may come before the right one after a jump
CACHE_BYTES = 256 * 2**20
MAX_DISPLAY = (1280, 720)
N_THREADS = 8  # every thread holds some pictures at full size
BY_STAMPS, BY_COUNTING = "time stamps", "counting"

Progress = Callable[[int], None]


class RefusedError(Exception):
    """The video cannot be read exactly; the text says why."""


@dataclass
class Index:
    """Where the pictures of a video are."""

    way: str
    stamps: list[int | None]  # of every picture in display order; when counting only a hint
    key_numbers: list[int]  # number of every picture that can be jumped to, 0 included
    key_stamps: list[int | None]  # what to ask for to jump there; None: the start of the file
    checksums: list[int] = field(default_factory=list)  # when counting

    def key_before(self, number: int) -> int:
        return bisect_right(self.key_numbers, number) - 1


@dataclass(frozen=True)
class Packet:
    """What the container says about one picture, without decoding it."""

    pts: int | None
    dts: int | None
    is_key: bool


class FrameCache:
    """Keeps the pictures used last, up to a number of bytes."""

    def __init__(self, limit: int = CACHE_BYTES) -> None:
        self._limit = limit
        self.clear()

    def clear(self) -> None:
        self._pictures: OrderedDict[int, np.ndarray] = OrderedDict()
        self._n_bytes = 0

    def get(self, number: int) -> np.ndarray | None:
        if number in self._pictures:
            self._pictures.move_to_end(number)
        return self._pictures.get(number)

    def put(self, number: int, picture: np.ndarray) -> None:
        if number in self._pictures:
            return
        self._pictures[number] = picture
        self._n_bytes += picture.nbytes
        while self._n_bytes > self._limit and len(self._pictures) > 1:
            _, oldest = self._pictures.popitem(last=False)
            self._n_bytes -= oldest.nbytes


class File:
    """The open file: gives packets and pictures, turns every failure into a refusal."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._open()

    def _open(self) -> None:
        try:
            self._container = av.open(str(self._path))
        except (av.FFmpegError, OSError) as exc:
            raise RefusedError("not a video that can be opened") from exc
        streams = [
            stream
            for stream in self._container.streams.video
            if not stream.disposition & Disposition.attached_pic  # the cover of a film
        ]
        if not streams:
            raise RefusedError("the file contains no video")
        self.stream = streams[0]
        self.stream.codec_context.thread_type = "AUTO"
        self.stream.codec_context.thread_count = min(N_THREADS, os.cpu_count() or 1)

    def close(self) -> None:
        self._container.close()

    def read_packets(self) -> list[Packet]:
        try:
            packets = [
                Packet(packet.pts, packet.dts, packet.is_keyframe)
                for packet in self._container.demux(self.stream)
                if packet.size and not packet.is_discard
            ]
        except av.FFmpegError as exc:
            raise RefusedError("the file is damaged") from exc
        if not packets:
            raise RefusedError("the video contains no pictures")
        return packets

    def decode_from(self, stamp: int | None) -> Iterator[av.VideoFrame]:
        """Decode from the key picture at or before *stamp*; None: from the start."""
        try:
            if stamp is None:
                self.close()  # some files cannot be wound back, so open again
                self._open()
            else:
                self._container.seek(stamp, stream=self.stream, backward=True)
            yield from self._container.decode(self.stream)
        except av.FFmpegError as exc:
            raise RefusedError("the video is damaged") from exc


class VideoSource:
    """One open video. ``frame(i)`` returns picture ``i`` at display size."""

    def __init__(self, path: Path) -> None:
        self._path, self._file = path, File(path)
        self._cache = FrameCache()
        self._decoder: Iterator[av.VideoFrame] | None = None
        self._next = 0  # number of the picture that the decoder gives next
        self._packets = self._file.read_packets()
        index = index_by_stamps(self._packets)
        self.is_confirmed = index is None or not self._are_jumps_right(index)
        self.index = index_by_counting(self._file, self._packets) if self.is_confirmed else index
        first = next(self._file.decode_from(None))
        self.rotation = int(first.rotation) % 360
        self.display_size = fit(self._upright_size(), MAX_DISPLAY)

    def confirm(self, progress: Progress = lambda _n: None) -> bool:
        """Decode everything; correct the index if needed. Returns whether it was right.

        Uses a file of its own, so that a program can do it in the background.
        """
        if self.is_confirmed:
            return True
        file = File(self._path)
        truth = index_by_counting(file, self._packets, progress)
        file.close()
        was_right = truth.stamps == self.index.stamps
        if not was_right:
            self.index = truth
            self.forget()
        self.is_confirmed = True
        return was_right

    @property
    def n_frames(self) -> int:
        return len(self.index.stamps)

    @property
    def rate(self) -> Fraction:
        """Pictures per second: the stated rate, or the mean one if it changes."""
        rate = self._file.stream.average_rate or self._file.stream.guessed_rate
        if not rate:
            raise RefusedError("the file states no frame rate")
        return Fraction(rate.numerator, rate.denominator)

    @property
    def has_changing_rate(self) -> bool | None:
        """Is any picture more than half a picture away from an even spacing?

        None: the time stamps are unusable, so nobody knows.
        """
        if None in self.index.stamps:
            return None
        stamps = np.asarray(self.index.stamps)
        if (np.diff(stamps) <= 0).any():
            return None
        if self.n_frames == 1:
            return False
        even = np.linspace(stamps[0], stamps[-1], self.n_frames)
        return bool(np.abs(stamps - even).max() > (even[1] - even[0]) / 2)

    def forget(self) -> None:
        """Empty the cache and lose the place."""
        self._decoder = None
        self._cache.clear()

    def close(self) -> None:
        self._decoder = None
        self._file.close()

    # ── pictures ─────────────────────────────────────────────────────

    def frame(self, number: int) -> np.ndarray:
        """Return picture *number* (rows first, RGB, upright, at display size)."""
        if not 0 <= number < self.n_frames:
            raise IndexError(f"picture {number} of {self.n_frames}")
        picture = self._cache.get(number)
        if picture is None:
            picture = self._decode_to(number)
        return picture

    def _decode_to(self, number: int) -> np.ndarray:
        key = self.index.key_before(number)
        is_ahead = self._decoder is not None and self._next <= number
        if not (is_ahead and self._next >= self.index.key_numbers[key]):
            self._jump(key)
        while True:
            current, frame = self._read_next()
            if current >= number - N_KEPT_BEFORE:
                self._cache.put(current, self._to_display(frame))
            if current == number:
                return self._cache.get(number)

    def _read_next(self) -> tuple[int, av.VideoFrame]:
        """Return the next picture and its number; check that it is that one."""
        number = self._next
        frame = next(self._decoder, None)
        if frame is None or not self._is_picture(frame, number):
            self._decoder = None
            raise RefusedError(f"picture {number} could not be found again")
        self._next = number + 1
        return number, frame

    def _is_picture(self, frame: av.VideoFrame, number: int) -> bool:
        if self.index.way == BY_STAMPS:
            return frame.pts == self.index.stamps[number]
        return checksum(frame) == self.index.checksums[number]

    def _jump(self, key: int) -> None:
        """Place the decoder so that key picture *key* comes next."""
        number = self.index.key_numbers[key]
        earlier = max(0, key - 1)  # some files land behind the place asked for
        for start in (key, earlier):
            n_before = number - self.index.key_numbers[start]
            frames = self._file.decode_from(self.index.key_stamps[start])
            if self._find(frames, number, n_before + N_STRAY):
                return
        if not self._find(self._file.decode_from(None), number, number + 1):
            raise RefusedError(f"picture {number} could not be found again")

    def _find(self, frames: Iterator[av.VideoFrame], number: int, n_tries: int) -> bool:
        for _, frame in zip(range(n_tries), frames, strict=False):
            if self._is_picture(frame, number):
                self._decoder, self._next = chain_first(frame, frames), number
                return True
        return False

    def _to_display(self, frame: av.VideoFrame) -> np.ndarray:
        width, height = self.display_size
        if self.rotation in (90, 270):
            width, height = height, width
        picture = frame.reformat(width, height, "rgb24").to_ndarray()
        return np.ascontiguousarray(np.rot90(picture, self.rotation // 90))

    def _upright_size(self) -> tuple[int, int]:
        context, shape = self._file.stream.codec_context, self._file.stream.sample_aspect_ratio
        width, height = round(context.width * float(shape or 1)), context.height
        return (height, width) if self.rotation in (90, 270) else (width, height)

    # ── trying the assumption at opening ─────────────────────────────

    def _are_jumps_right(self, index: Index) -> bool:
        """Compare some jumps with decoding from one key picture further back."""
        n_keys = len(index.key_numbers)
        chosen = sorted({round(k) for k in np.linspace(0, n_keys - 1, N_CHECKED_KEYS)})
        try:
            return all(self._is_jump_right(index, key) for key in chosen)
        except RefusedError:
            return False

    def _is_jump_right(self, index: Index, key: int) -> bool:
        first = index.key_numbers[key]
        end = [*index.key_numbers, len(index.stamps)][key + 1]
        expected = index.stamps[first:end]
        direct = self._stamps_and_sums(index.key_stamps[key], expected)
        if [stamp for stamp, _ in direct] != expected:
            return False
        return key == 0 or direct == self._stamps_and_sums(index.key_stamps[key - 1], expected)

    def _stamps_and_sums(self, start: int, expected: list[int]) -> list[tuple[int, int]]:
        """Decode from *start*; return the pictures within the range of *expected*."""
        found = []
        for frame in self._file.decode_from(start):
            if frame.pts is None or frame.pts > expected[-1]:
                break
            if frame.pts >= expected[0]:
                found.append((frame.pts, checksum(frame)))
        return found


def index_by_stamps(packets: list[Packet]) -> Index | None:
    """Return the index if every picture has its own time stamp."""
    stamps = [packet.pts for packet in packets]
    if None in stamps or len(set(stamps)) != len(stamps):
        return None
    stamps.sort()
    keys = sorted(packet.pts for packet in packets if packet.is_key)
    if not keys or keys[0] != stamps[0]:
        return None
    number = {stamp: i for i, stamp in enumerate(stamps)}
    return Index(BY_STAMPS, stamps, [number[key] for key in keys], keys)


def index_by_counting(
    file: File, packets: list[Packet], progress: Progress = lambda _n: None
) -> Index:
    """Decode everything once. Jumps go to key pictures if those are known for certain."""
    index = Index(BY_COUNTING, [], [0], [None], [])
    keys = []
    for number, frame in enumerate(file.decode_from(None)):
        if frame.key_frame:
            keys.append(number)
        index.stamps.append(frame.pts)
        index.checksums.append(checksum(frame))
        progress(number)
    if not index.stamps:
        raise RefusedError("the video contains no pictures that can be decoded")
    places = [packet.pts if packet.dts is None else packet.dts for packet in packets
              if packet.is_key]  # fmt: skip
    if len(keys) == len(places):
        later = [(n, place) for n, place in zip(keys, places, strict=True) if n > 0]
        index.key_numbers += [n for n, _ in later]
        index.key_stamps += [place for _, place in later]
    return index


def checksum(frame: av.VideoFrame) -> int:
    """Return a number that differs for different pictures (brightness, every fourth row)."""
    plane = frame.planes[0]
    if plane.line_size <= 0:  # stored bottom-up, as in uncompressed AVI
        return zlib.crc32(np.ascontiguousarray(frame.to_ndarray()[::4]))
    rows = np.frombuffer(plane, np.uint8).reshape(-1, plane.line_size)
    n_bytes = min(plane.line_size, plane.width * (frame.format.components[0].bits + 7 >> 3))
    return zlib.crc32(np.ascontiguousarray(rows[::4, :n_bytes]))  # without the padding


def chain_first(first: av.VideoFrame, rest: Iterator[av.VideoFrame]) -> Iterator[av.VideoFrame]:
    yield first
    yield from rest


def fit(size: tuple[int, int], limit: tuple[int, int]) -> tuple[int, int]:
    """Shrink *size* into *limit*, keeping its shape; never enlarge."""
    scale = min(1.0, limit[0] / size[0], limit[1] / size[1])
    return max(2, round(size[0] * scale)), max(2, round(size[1] * scale))
