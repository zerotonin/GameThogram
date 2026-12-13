# Results of the trial programs (sprint S2)

Three questions had to be answered before the new program is written: can
every picture of a video be found exactly, can a gamepad be read next to a Qt
window, and does all of it survive packing into one download? The programs
are in `spikes/` and are deleted in S6. All numbers below were measured on
one computer: a Linux laptop with an Intel i7-12700H (20 threads) and an SSD.
**Windows and macOS have their own numbers in the log of the CI workflow
"Spikes"; gamepads there are tested by people at gate H1.**

## 1. Video

PyAV 19.1 without PIMS. Picture `i` is the `i`-th picture of a complete
forward decode. **Only such a decode can tell which pictures there are**: a
decoder may leave out damaged ones without a word. So there are two steps.

1. **Opening** reads the packets without decoding them. If every picture has
   its own time stamp, the video can be used at once. Four jumps are compared
   with decoding from one key picture further back.
2. **Confirming** decodes everything once and compares the count and all time
   stamps. If they differ, the index is replaced by the true one.

The index is one of two kinds:

- **Time stamps:** a jump goes to the key picture before the one wanted and
  decodes until the right time stamp comes up.
- **Counting:** time stamps are missing, doubled or in the wrong order, or
  confirming found a difference. Jumps count from a key picture, and a
  checksum confirms each picture. Without usable time stamps, opening itself
  has to do the complete decode.

Every picture is compared with the index when it is decoded. One that does
not fit is never shown: the program stops with a message instead. Between
opening and confirming this is not enough, because the index itself may be
wrong. `lost_key_picture.mkv` below is such a video.

### Small set (320 x 240, 120 pictures, every picture checked)

| video | way | pictures | right | opening (s) | confirming (s) | jump median / worst (ms) | play (pictures/s) | backwards (pictures/s) | memory (MB) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| h264.mp4 | time stamps | 120 | 120 of 120 | 0.06 | 0.02 | 2 / 5 | 11098 | 9424 | 53 |
| h265.mp4 | time stamps | 120 | 120 of 120 | 0.05 | 0.01 | 3 / 5 | 8074 | 7522 | 35 |
| mpeg4.mp4 | time stamps | 120 | 120 of 120 | 0.02 | 0.01 | 1 / 2 | 15897 | 13026 | 5 |
| h264.mov | time stamps | 120 | 120 of 120 | 0.04 | 0.02 | 2 / 5 | 11279 | 7820 | 35 |
| mjpeg.mov | time stamps | 120 | 120 of 120 | 0.02 | 0.01 | 0 / 1 | 4128 | 4677 | 3 |
| h264.mkv | time stamps | 120 | 120 of 120 | 0.05 | 0.01 | 2 / 5 | 14352 | 12276 | 3 |
| vp9.webm | time stamps | 120 | 120 of 120 | 0.03 | 0.01 | 1 / 4 | 18225 | 13116 | 4 |
| h264.m4v | time stamps | 120 | 120 of 120 | 0.03 | 0.01 | 2 / 5 | 16023 | 12383 | 1 |
| mpeg2.mpg | counting | 120 | 120 of 120 | 0.02 | 0.00 | 1 / 3 | 8264 | 7275 | 3 |
| wmv2.wmv | time stamps | 120 | 120 of 120 | 0.03 | 0.01 | 3 / 7 | 6154 | 4064 | 3 |
| h264.flv | time stamps | 120 | 120 of 120 | 0.02 | 0.01 | 2 / 5 | 13310 | 12065 | 3 |
| mpeg4.avi | time stamps | 120 | 120 of 120 | 0.02 | 0.01 | 1 / 3 | 17966 | 12178 | 2 |
| mjpeg.avi | time stamps | 120 | 120 of 120 | 0.01 | 0.01 | 0 / 1 | 4878 | 3742 | 2 |
| h264.avi | counting | 120 | 120 of 120 | 0.04 | 0.00 | 2 / 5 | 8720 | 7359 | 2 |
| mpeg4_sound.avi | time stamps, changing rate | 120 | 120 of 120 | 0.03 | 0.01 | 1 / 3 | 16717 | 12084 | 3 |
| h264_sound.mp4 | time stamps | 120 | 120 of 120 | 0.04 | 0.01 | 2 / 5 | 14008 | 11633 | 2 |
| changing_rate.mp4 | time stamps, changing rate | 120 | 120 of 120 | 0.02 | 0.01 | 2 / 5 | 16003 | 12357 | 1 |
| rotated.mp4 | time stamps | 120 | 120 of 120 | 0.04 | 0.01 | 12 / 20 | 1595 | 1538 | 0 |

### Large set (206 to 300 pictures checked; a key picture only every 250)

| video | way | pictures | right | opening (s) | confirming (s) | jump median / worst (ms) | play (pictures/s) | backwards (pictures/s) | memory (MB) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ten_minutes_720p.mp4 | time stamps | 18000 | 206 of 206 | 0.95 | 4.88 | 45 / 75 | 1948 | 705 | 470 |
| textured_1080p.mp4 | time stamps | 1800 | 206 of 206 | 1.28 | 1.04 | 86 / 152 | 626 | 309 | 459 |
| h265_4k.mp4 | time stamps | 300 | 300 of 300 | 1.41 | 0.67 | 234 / 483 | 310 | 103 | 535 |

"Memory" is the growth of the whole process. The pictures themselves are
limited to 256 MB; the rest belongs to the decoder. Eight decoding threads
instead of one per processor core cost little speed and save up to 450 MB.

### Damaged, cut and badly written files

Each must give the pictures of a plain decode or be refused.

| video | plain decode | spike | right |
| --- | --- | --- | --- |
| open.mkv | 120 pictures | time stamps, 120 pictures | 120 of 120 |
| cut_at_open_key.mkv | 90 pictures | counting, 90 pictures | 90 of 90 |
| cut_between_keys.mkv | 90 pictures | counting, 90 pictures | 90 of 90 |
| one_lost_packet.mkv | 119 pictures | time stamps, 119 pictures | 119 of 119 |
| lost_key_picture.mkv | 291 pictures | counting, 291 pictures, corrected by confirming | 291 of 291 |
| cut_before_key.mp4 | 115 pictures | counting, 115 pictures | 115 of 115 |
| raw.avi | 120 pictures | time stamps, 120 pictures | 120 of 120 |
| double_time_stamp.mkv | 120 pictures | counting, 120 pictures | 120 of 120 |
| no_time_stamps.h264 | 120 pictures | counting, 120 pictures | 120 of 120 |
| truncated.mkv | 67 pictures | time stamps, 67 pictures | 67 of 67 |
| truncated.mp4 | 0 pictures, then: InvalidDataError | refused: not a video that can be opened |  |
| damaged.mp4 | 62 pictures, then: InvalidDataError | refused: the video is damaged |  |
| text.mp4 | 0 pictures, then: InvalidDataError | refused: not a video that can be opened |  |

### Real recordings

Seven files that happened to be on the computer (H.264 and MPEG-4 in MP4 and
AVI, 480 x 352 to 2704 x 1520): all compared pictures were the same as in a
plain decode. The most demanding one, 2704 x 1520 at 59.94 pictures per
second and 82 s long, took 6 s to open, 8.6 s for a full decode and 340 ms
(worst 690 ms) for a jump. MPEG-4 in AVI needed the counting way.

### What S3 has to know

- **Nothing may be scored as final before the video is confirmed.** Confirm
  in the background with a second open file, keep the result in the index
  file, and tell the user if the numbers changed. It ran between 9 and 150
  times faster than the video plays.
- H.264 in AVI gives time stamps in the wrong order (1, 3, 4, 2). Only
  decoding shows it.
- Camcorder files (`.ts`, `.m2ts`, `.mts`, `.mpg`) mostly need the counting
  way, so opening them the first time takes a complete decode: 5 s for ten
  minutes of simple 720p, about a minute for ten minutes of 2.7K (estimated). This needs
  a progress bar.
- Opening reads the whole file once. On a slow network drive that takes as
  long as copying the file. The index must be kept (§5.2 of the plan).
- In a damaged file the number of a picture is right, but the damaged part of
  the picture can look different after a jump than in a complete decode.
- Where damage starts and how many pictures survive can depend on the number
  of decoding threads. Keep that number fixed, or note it in the index file.
- A cover picture inside a film is a video stream of its own; skip it.
- A video that starts in the middle (cut without encoding again) works in the
  counting way.
- A rotated video is shown upright; the direction was compared with GStreamer.
- Rate: "changing" means that a picture is more than half a picture away from
  an even spacing. MPEG-4 in AVI with sound has one such gap at the start.
  With unusable time stamps the answer is "unknown", not "no".

Besides the files above, about 260 deliberately awkward ones were compared
with a plain decode in three orders of access (many codecs and containers, edit
lists, open GOPs, cuts, random damage). No picture had a wrong number. Of the
120 randomly damaged files 27 were refused at once, and in 7 more some pictures
could not be found again after a jump and were refused with a message.

### Proposed targets (to be confirmed)

| | up to 1080p | 2.7K and 4K |
|---|---|---|
| Jump, median / worst | 150 / 300 ms | 400 / 800 ms |
| Opening a 10-minute file from an SSD, time stamps usable | 5 s | 15 s |
| Opening it the first time otherwise, and confirming | 30 s | 90 s |
| Playing backwards | twice the rate of the video | the rate of the video |
| Memory of the video part | 600 MB | 1 GB |

## 2. Gamepad

pygame-ce 2.5.8 (SDL 2.32.10), read from a timer of the Qt program.

| Question | Linux | Windows | macOS |
|---|---|---|---|
| Works without an SDL window | yes, with SDL's `dummy` video driver | simulated pad: CI; real pad: H1 | simulated pad: CI; real pad: H1 |
| Standard names for the buttons | yes: simulated pad; a real Stadia pad is recognised and has a button table | H1 | H1 |
| Connecting and losing a pad while running | yes, simulated pad; a real pad: H1 | H1 | H1 |
| Events while another window is in front | arrive; the Qt program ignores them | H1 | H1 |
| Longest pause between two looks at the pad while a video plays | 29 ms | - | - |

- Without a window of its own SDL does not know what is in front. The program
  has to ignore the pad itself while its window is not in front.
  `SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS` is set to be safe; on Linux the
  events arrived without it too.
- SDL catches Ctrl+C and the request to end. `SDL_NO_SIGNAL_HANDLERS=1` is
  needed, or a hanging program cannot be ended in the normal way.
- Other devices (receivers, pedals, some mice) can appear as unknown
  joysticks. They must not disturb. Steam and similar programs make a second,
  simulated pad out of a real one, so listen to one chosen pad only.
- `SDL_GAMECONTROLLER_USE_BUTTON_LABELS=0` makes "a" the bottom button on
  every pad, also on Nintendo pads.
- The two triggers are axes. They become buttons with two limits, so that
  they do not flicker.
- SDL releases all held buttons by itself when a pad is lost.
- SDL can simulate a pad inside the program. The tests of S7 can use that on
  every system without hardware. It does not test the drivers.
- PySDL2, the fallback, is not needed.

## 3. Window and built program

One Qt window (PySide6 6.12.1) shows the video, reads the pad and leads a
tester through the steps of gate H1.

| | Linux | Windows | macOS |
|---|---|---|---|
| Self-test of the built program | passed | CI | CI |
| Download / on disk | 129 / 371 MB | CI | CI |
| First window after | 0.5 s | CI | CI |
| Clip at normal speed on a real desktop (Wayland) | 100 % | H1 | H1 |

The largest parts are PyAV with its encoders (110 MB) and Qt (105 MB, of which
30 MB are language tables). The real program adds Matplotlib.

## The cue clip

`scripts/cue_clip.py` writes a clip of 36 seconds in which an orange square
appears ten times, and checks what somebody scored on it. It stays for the
later gates and the self-test. Its picture numbers are in a thin strip: in a
first version they covered two thirds of the picture and flashed 15 times a
second, which is unpleasant and can harm people with epilepsy.
