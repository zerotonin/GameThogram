# Fixtures

Everything here is synthetic. Files in this folder are data: a test that
disagrees with them is a finding, not a reason to write them again.

## golden

Six scoring sessions and what the old program (`pyvisor`) made of them.

| File | Content |
|---|---|
| `session.json` | animals, behaviours, number of pictures, rate, and the list of `[frame, action]`, in one case a second list for after the file was closed and opened again. The rules of a replay are in `tests/legacy_tools/replay.py`. |
| `export.txt`, `export.pkl` | the score table, one row per picture, as version 0.1.2 exports it |
| `analysis.json` | every number of the results tab |
| `resume_0.1.2.pkl` | the resume file of version 0.1.2 |
| `resume_0.1.1.pkl` | the resume file of version 0.1.1 for the same session: one row fewer and always 25 pictures per second, whatever the video says. Missing where the session scores the last picture by a step, which that version cannot save, and for `one_sided_compatibility` and `reopened`. |

The old program's habits are in these files, right or wrong:

- `steps`: a step of 10 frames with a behaviour switched on scores only the
  frame it lands on and leaves a gap of nine. This is to change on purpose.
- `one_sided_compatibility`: when the settings allow rest with groom but not
  groom with rest, both can be switched on, and then nothing is scored. The
  program keeps the lists symmetric; only an edited settings file does this.
- The files follow the rules of a replay. On a slow computer version 0.1.2
  can score an action one picture later (see `replay.py`).
