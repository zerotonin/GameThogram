# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — hard_videos                                       ║
# ║  « what real life does to video files »                          ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Spike 1 of sprint S2: cut, damaged and badly written files.     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Videos as they come from cameras, cutting programs and full memory cards.

Made from the small set without encoding again. For each one the spike must
give the pictures of a plain forward decode, or refuse.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import av
import numpy as np

from make_test_videos import H264, VideoSpec, write_video

OPEN_GOP = VideoSpec(
    "open.mkv", "libx264", options=(*H264[:-1], ("x264-params", "b-adapt=0:open-gop=1"), H264[-1])
)  # every key picture but the first has pictures before it that need the part before
CLOSED = VideoSpec("closed.mkv", "libx264", options=H264)
SIMPLE = VideoSpec("simple.mp4", "mpeg4")
DENSE = VideoSpec("dense.mkv", "libx264", options=(("bf", "0"), ("g", "10")), n_pictures=300)
RAW = VideoSpec("raw.avi", "rawvideo")

Change = Callable[[int, av.Packet], bool]  # (number in the file, packet) -> keep it?


def make_hard_videos(folder: Path) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    for spec in (OPEN_GOP, CLOSED, SIMPLE, DENSE, RAW):
        write_video(spec, folder / spec.name)
    open_gop, closed, simple, dense, raw = (
        folder / spec.name for spec in (OPEN_GOP, CLOSED, SIMPLE, DENSE, RAW)
    )
    return [
        open_gop,
        copy_video(open_gop, folder / "cut_at_open_key.mkv", starts_at_key(1)),
        copy_video(closed, folder / "cut_between_keys.mkv", lambda n, _packet: n >= 10),  # noqa: PLR2004
        copy_video(closed, folder / "one_lost_packet.mkv", lambda n, _packet: n != 50),  # noqa: PLR2004
        copy_video(dense, folder / "lost_key_picture.mkv", lambda n, _packet: n != 50),  # noqa: PLR2004
        copy_video(simple, folder / "cut_before_key.mp4", lambda n, _packet: n >= 5),  # noqa: PLR2004
        raw,
        copy_video(closed, folder / "double_time_stamp.mkv", double_stamp),
        copy_video(closed, folder / "no_time_stamps.h264", lambda _n, _packet: True),
        shorten(closed, folder / "truncated.mkv"),
        shorten(simple, folder / "truncated.mp4"),
        damage(simple, folder / "damaged.mp4"),
        write_text(folder / "text.mp4"),
    ]


def starts_at_key(number: int) -> Change:
    n_keys = 0

    def keep(_n: int, packet: av.Packet) -> bool:
        nonlocal n_keys
        n_keys += packet.is_keyframe
        return n_keys > number

    return keep


def double_stamp(n: int, packet: av.Packet) -> bool:
    if n == 60:  # noqa: PLR2004
        packet.pts = packet.pts - round(1 / 30 / packet.time_base)
    return True


def copy_video(source: Path, target: Path, change: Change) -> Path:
    """Copy the packets that *change* keeps, as a cutting program does."""
    with av.open(str(source)) as old, av.open(str(target), "w") as new:
        stream = new.add_stream_from_template(old.streams.video[0])
        packets = (packet for packet in old.demux(video=0) if packet.size)
        for n, packet in enumerate(packets):
            if change(n, packet):
                packet.stream = stream
                new.mux(packet)
    return target


def shorten(source: Path, target: Path) -> Path:
    content = source.read_bytes()
    target.write_bytes(content[: len(content) * 6 // 10])
    return target


def damage(source: Path, target: Path) -> Path:
    """Overwrite a piece in the middle, as a bad memory card does."""
    content = bytearray(source.read_bytes())
    middle = len(content) // 2
    content[middle : middle + 2000] = np.random.default_rng(1).bytes(2000)
    target.write_bytes(content)
    return target


def write_text(target: Path) -> Path:
    target.write_text("This is not a video.\n" * 100, encoding="utf-8")
    return target
