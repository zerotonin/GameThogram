# Trial programs of sprint S2

Thrown away in S6. Results: [docs/developer/spikes.md](../docs/developer/spikes.md).
The sheet for testers: [docs/testing/H1.md](../docs/testing/H1.md).

With Python 3.12, from the root of the repository:

```bash
pip install --group spike
export PYTHONPATH=scripts

# 1. Is every picture the right one, and how fast?
python scripts/make_test_videos.py /tmp/videos           # with --large: the large set
python spikes/measure_video.py /tmp/videos
python spikes/measure_video.py --hard /tmp/hard

# 2. and 3. The hardware test
mkdir -p spikes/clips && python scripts/cue_clip.py spikes/clips/cue_clip.mp4
python spikes/app.py
python spikes/app.py --self-test

# As a built program
pyinstaller spikes/spike.spec
python spikes/measure_build.py dist
```
