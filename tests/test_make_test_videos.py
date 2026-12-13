# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — test_make_test_videos                             ║
# ║  « the videos are what they claim to be »                        ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Numbers, rates, sound, rotation and time stamps of the test set.║
# ╚══════════════════════════════════════════════════════════════════╝
"""The test videos are what they claim to be, otherwise no other test means anything."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction

import av
import numpy as np
import pytest

import make_test_videos
from make_test_videos import (
    LARGE_SET,
    N_BITS,
    SMALL_SET,
    VideoSpec,
    changing_time_ms,
    draw_picture,
    make_videos,
    read_number,
)

I_PICTURE, B_PICTURE = 1, 3


def decode(path) -> list[av.VideoFrame]:
    with av.open(str(path)) as container:
        return list(container.decode(video=0))


@pytest.mark.parametrize("spec", SMALL_SET, ids=lambda spec: spec.name)
def test_pictures_carry_their_own_number(spec, video_path):
    frames = decode(video_path(spec))
    numbers = [read_number(frame.to_ndarray(format="rgb24")) for frame in frames]
    assert numbers == list(range(spec.n_pictures))


@pytest.mark.parametrize("spec", SMALL_SET, ids=lambda spec: spec.name)
def test_video_has_the_properties_asked_for(spec, video_path):
    path = video_path(spec)
    with av.open(str(path)) as container:
        stream = container.streams.video[0]
        assert (stream.codec_context.width, stream.codec_context.height) == spec.size
        assert len(container.streams.audio) == (1 if spec.sound_codec else 0)
        if not spec.has_changing_rate:
            assert stream.average_rate == spec.rate
    frames = decode(path)
    assert {abs(frame.rotation) for frame in frames} == {spec.rotation}
    assert sum(frame.pict_type == I_PICTURE for frame in frames) >= 4
    assert any(frame.pict_type == B_PICTURE for frame in frames) == (
        spec.codec in ("libx264", "libx265")
    )


def test_changing_rate_is_in_the_time_stamps(video_path):
    spec = next(spec for spec in SMALL_SET if spec.has_changing_rate)
    frames = decode(video_path(spec))
    start = frames[0].time
    times = [round(1000 * (frame.time - start)) for frame in frames]
    assert times == [changing_time_ms(i) for i in range(spec.n_pictures)]
    assert set(np.diff(times)) == {20, 33, 60}


@pytest.mark.parametrize("number", [0, 1, 119, 2**N_BITS - 1])
@pytest.mark.parametrize("has_texture", [False, True])
def test_number_survives_drawing(number, has_texture):
    spec = VideoSpec("unused", "unused", has_texture=has_texture)
    assert read_number(draw_picture(number, spec)) == number


@pytest.mark.parametrize("spec", LARGE_SET, ids=lambda spec: spec.name)
def test_start_of_a_large_video(spec, tmp_path):
    short = replace(spec, n_pictures=10)
    (_, reason), *_ = make_videos([short], tmp_path)
    if reason:
        pytest.skip(reason)
    numbers = [read_number(f.to_ndarray(format="rgb24")) for f in decode(tmp_path / spec.name)]
    assert numbers == list(range(10))


def test_picture_without_a_number_is_noticed():
    with pytest.raises(ValueError, match="no readable frame number"):
        read_number(np.full((240, 320, 3), 128, dtype=np.uint8))


def test_number_that_does_not_fit_is_refused():
    with pytest.raises(ValueError, match="numbers up to"):
        draw_picture(2**N_BITS, VideoSpec("unused", "unused"))


def test_missing_encoder_is_reported_and_the_others_are_written(tmp_path):
    specs = [
        VideoSpec("missing.mp4", "no_such_codec", n_pictures=2),
        VideoSpec("written.mp4", "mpeg4", Fraction(25), n_pictures=2),
    ]
    reasons = {spec.name: reason for spec, reason in make_videos(specs, tmp_path)}
    assert "cannot encode no_such_codec" in reasons["missing.mp4"]
    assert reasons["written.mp4"] == ""
    assert [path.name for path in tmp_path.iterdir()] == ["written.mp4"]


def test_command_line_says_what_was_skipped(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(
        make_test_videos, "SMALL_SET", (VideoSpec("missing.mp4", "no_such_codec", n_pictures=2),)
    )
    assert make_test_videos.main([str(tmp_path)]) == 1
    assert "missing.mp4: SKIPPED" in capsys.readouterr().out
