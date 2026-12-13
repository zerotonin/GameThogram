# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — make_test_videos                                  ║
# ║  « every picture knows its own number »                          ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Writes synthetic videos in many containers, codecs and rates.   ║
# ║  The frame number is in the picture, so a wrong one is noticed.  ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Make the test videos. Nothing here comes from a real recording.

Usage:
    python scripts/make_test_videos.py FOLDER            (small set, 120 pictures each)
    python scripts/make_test_videos.py FOLDER --large    (long and large files, minutes)
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

import av
import numpy as np

N_PICTURES = 120
NTSC = Fraction(30000, 1001)  # the exact rate behind "29.97"
SOUND_RATE = 48_000
MILLISECOND = Fraction(1, 1000)

# The number: 16 bits in two rows of blocks, below them the same bits inverted.
MARKER_COLUMNS = 8
MARKER_ROWS = 4
N_BITS = MARKER_COLUMNS * MARKER_ROWS // 2
MARKER_SHARE = 2 / 3  # of the picture height; below it something moves
DARK, LIGHT = 30, 225

B_FRAMES = (("bf", "2"), ("x264-params", "b-adapt=0"))
KEYFRAMES = ("g", "30")  # several in each small video: a jump has to find the right one
H264 = (*B_FRAMES, KEYFRAMES)
QUIET_X265 = ("x265-params", "log-level=error")


@dataclass(frozen=True)
class VideoSpec:
    """What one test video contains."""

    name: str
    codec: str
    rate: Fraction = Fraction(30)
    size: tuple[int, int] = (320, 240)
    n_pictures: int = N_PICTURES
    options: tuple[tuple[str, str], ...] = ()
    sound_codec: str | None = None
    has_changing_rate: bool = False
    rotation: int = 0
    has_texture: bool = False


SMALL_SET = (
    VideoSpec("h264.mp4", "libx264", NTSC, options=H264),
    VideoSpec(
        "h265.mp4",
        "libx265",
        Fraction(25),
        options=(QUIET_X265, KEYFRAMES),
    ),
    VideoSpec("mpeg4.mp4", "mpeg4"),
    VideoSpec("h264.mov", "libx264", Fraction(50), options=H264),
    VideoSpec("mjpeg.mov", "mjpeg"),
    VideoSpec("h264.mkv", "libx264", options=H264),
    VideoSpec("vp9.webm", "libvpx-vp9", Fraction(25), options=(KEYFRAMES,)),
    VideoSpec("h264.m4v", "libx264", options=H264),
    VideoSpec("mpeg2.mpg", "mpeg2video", Fraction(25)),
    VideoSpec("wmv2.wmv", "wmv2"),
    VideoSpec("h264.flv", "libx264", options=H264),
    VideoSpec("mpeg4.avi", "mpeg4", NTSC),
    VideoSpec("mjpeg.avi", "mjpeg", Fraction(25)),
    VideoSpec("h264.avi", "libx264", options=H264),
    VideoSpec("mpeg4_sound.avi", "mpeg4", sound_codec="libmp3lame"),
    VideoSpec("h264_sound.mp4", "libx264", options=H264, sound_codec="aac"),
    VideoSpec("changing_rate.mp4", "libx264", options=H264, has_changing_rate=True),
    VideoSpec("rotated.mp4", "libx264", options=H264, rotation=90),
)

# Flat pictures decode about ten times faster than real video, hence the texture.
LARGE_SET = (
    VideoSpec("ten_minutes_720p.mp4", "libx264", size=(1280, 720), n_pictures=18_000,
              options=B_FRAMES, has_texture=True),
    VideoSpec("textured_1080p.mp4", "libx264", size=(1920, 1080), n_pictures=1_800,
              options=B_FRAMES, has_texture=True),
    VideoSpec("h265_4k.mp4", "libx265", size=(3840, 2160), n_pictures=300,
              options=(QUIET_X265, ("preset", "ultrafast")),
              has_texture=True),
)  # fmt: skip


class CannotEncodeError(Exception):
    """The installed PyAV has no encoder for this video."""


def make_videos(specs: Iterable[VideoSpec], folder: Path) -> Iterator[tuple[VideoSpec, str]]:
    """Write the videos; yield each spec with ``""`` or the reason why it was skipped."""
    folder.mkdir(parents=True, exist_ok=True)
    for spec in specs:
        try:
            write_video(spec, folder / spec.name)
        except CannotEncodeError as exc:
            yield spec, str(exc)
        else:
            yield spec, ""


def write_video(spec: VideoSpec, path: Path) -> None:
    for codec in filter(None, (spec.codec, spec.sound_codec)):
        require_encoder(codec)
    with av.open(str(path), mode="w") as container:
        stream = add_video_stream(container, spec)
        sound = (
            container.add_stream(spec.sound_codec, rate=SOUND_RATE) if spec.sound_codec else None
        )
        for index in range(spec.n_pictures):
            frame = av.VideoFrame.from_ndarray(draw_picture(index, spec), format="rgb24")
            if spec.has_changing_rate:
                frame.time_base, frame.pts = MILLISECOND, changing_time_ms(index)
            container.mux(stream.encode(frame))
        container.mux(stream.encode())
        if sound is not None:
            write_sound(container, sound, spec)


def require_encoder(codec: str) -> None:
    try:
        av.Codec(codec, "w")
    except av.codec.codec.UnknownCodecError as exc:
        raise CannotEncodeError(f"this PyAV cannot encode {codec}") from exc


def add_video_stream(container: av.container.OutputContainer, spec: VideoSpec) -> av.VideoStream:
    stream = container.add_stream(spec.codec, rate=spec.rate, options=dict(spec.options))
    stream.codec_context.width, stream.codec_context.height = spec.size
    stream.codec_context.pix_fmt = "yuvj420p" if spec.codec == "mjpeg" else "yuv420p"
    if spec.has_changing_rate:
        stream.codec_context.time_base = MILLISECOND
    if spec.rotation:
        stream.set_display_rotation(spec.rotation)
    return stream


def changing_time_ms(index: int) -> int:
    """Time of a picture when they are 20, 33 and 60 ms apart in turn, as from a phone."""
    steps = (20, 33, 60)
    return index // 3 * sum(steps) + sum(steps[: index % 3])


def write_sound(
    container: av.container.OutputContainer, stream: av.AudioStream, spec: VideoSpec
) -> None:
    """Add a quiet tone as long as the pictures."""
    n_samples = int(spec.n_pictures / spec.rate * SOUND_RATE)
    tone = 0.1 * np.sin(2 * np.pi * 440 * np.arange(n_samples) / SOUND_RATE)
    for start in range(0, n_samples, SOUND_RATE):
        part = tone[start : start + SOUND_RATE].astype(np.float32)
        frame = av.AudioFrame.from_ndarray(part[np.newaxis, :], format="fltp", layout="mono")
        frame.sample_rate, frame.pts = SOUND_RATE, start
        container.mux(stream.encode(frame))
    container.mux(stream.encode())


def draw_picture(index: int, spec: VideoSpec) -> np.ndarray:
    """Return picture *index* (rows first, RGB) with its number and something that moves."""
    width, height = spec.size
    picture = draw_texture(index, spec.size) if spec.has_texture else np.full((height, width), 128)
    blocks = np.where(encode_number(index), LIGHT, DARK)
    for (row, column), grey in np.ndenumerate(blocks):
        rows, columns = marker_block(row, column, spec.size)
        picture[rows, columns] = grey
    left = index * 4 % (width - width // 10)
    picture[height * 5 // 6 :, left : left + width // 10] = LIGHT
    return np.repeat(picture[:, :, np.newaxis], 3, axis=2).astype(np.uint8)


def draw_texture(index: int, size: tuple[int, int]) -> np.ndarray:
    """Fixed noise that slides, so that the decoder has real work."""
    width, height = size
    noise = np.random.default_rng(0).integers(60, 200, size=(height // 4, width // 4))
    return np.roll(np.kron(noise, np.ones((4, 4), dtype=int)), (index, 2 * index), axis=(0, 1))


def encode_number(number: int) -> np.ndarray:
    if not 0 <= number < 2**N_BITS:
        raise ValueError(f"the marker holds numbers up to {2**N_BITS - 1}, not {number}")
    bits = (number >> np.arange(N_BITS)) & 1
    return np.concatenate([bits, 1 - bits]).astype(bool).reshape(MARKER_ROWS, MARKER_COLUMNS)


def marker_block(row: int, column: int, size: tuple[int, int]) -> tuple[slice, slice]:
    width, height = size
    block_width = width // MARKER_COLUMNS
    block_height = int(height * MARKER_SHARE) // MARKER_ROWS
    return (
        slice(row * block_height, (row + 1) * block_height),
        slice(column * block_width, (column + 1) * block_width),
    )


def read_number(picture: np.ndarray) -> int:
    """Return the frame number in a decoded picture; raise ValueError if there is none."""
    grey = np.atleast_3d(np.asarray(picture, dtype=float)).mean(axis=2)
    size = (grey.shape[1], grey.shape[0])
    marker = np.zeros((MARKER_ROWS, MARKER_COLUMNS), dtype=bool)
    for row, column in np.ndindex(marker.shape):
        block = grey[marker_block(row, column, size)]
        margin_rows, margin_columns = block.shape[0] // 4, block.shape[1] // 4
        centre = block[margin_rows:-margin_rows, margin_columns:-margin_columns]
        marker[row, column] = centre.mean() > (DARK + LIGHT) / 2
    bits, inverse = marker.reshape(2, N_BITS)
    if np.any(bits == inverse):
        raise ValueError("no readable frame number in this picture")
    return int(np.sum(bits * 2 ** np.arange(N_BITS)))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Make the synthetic test videos.")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--large", action="store_true", help="the long and large files instead")
    args = parser.parse_args(argv)
    n_skipped = 0
    for spec, reason in make_videos(LARGE_SET if args.large else SMALL_SET, args.folder):
        print(f"{spec.name}: {'SKIPPED, ' + reason if reason else 'written'}")
        n_skipped += bool(reason)
    return 1 if n_skipped else 0


if __name__ == "__main__":
    sys.exit(main())
