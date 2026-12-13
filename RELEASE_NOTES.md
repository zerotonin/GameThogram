Hot-fix release. Please update every computer you score on: version 0.1.1 and earlier can fail to start, show the video mirrored and report wrong times.

**Update all computers first.** If you score a video with this version and then open it in 0.1.1 or earlier, the old program replaces your scores with an empty file.

### Fixed

- **The program starts on a computer that has never run it.** The default settings were missing from the download.
- **The video is no longer mirrored.** Before, left and right were swapped in the scorer window and in exported overlay pictures and movies. See "Data scored with an earlier version" below.
- **Times and durations use the frame rate of the video.** Before, every video was treated as 25 frames per second.
- **Scoring the last picture no longer breaks saving.** The score table now also has a row for the last picture, so exported tables are one row longer than before.
- **Exporting an overlay picture or movie no longer changes the scores.** Before, every behaviour that was switched on during the export was written into the exported frames, and the scorer could stop without saving. The movie now also contains its last two pictures and runs at the rate of the video.
- **Scores are saved next to the video even when the scorer stops because of an error.**
- **Unexpected errors show a message** and are written to `gamethogram.log` in the settings folder. Before, the program closed without a word.
- **The open dialog offers only the video types that open:** MP4, MOV and AVI. Convert other types to MP4 (H.264).

### Changed

- Running from source now needs Python 3.11 or later. The downloads are not affected.

### Data scored with an earlier version

- Your scores are kept. Resume files next to your videos are still read.
- **Left and right:** if you scored a side (a left turn, the right wing), you saw the mirrored video, and the sides are swapped in those scores. Behaviours without a side are not affected.
- **Times:** if your video does not run at 25 frames per second, earlier times and durations are wrong. To correct them, open the video in this version and repeat the analysis.
- **Overlay export:** if you exported an overlay picture or movie while a behaviour was switched on, check the scores of that session.

### Known problems

- On macOS, nobody has tested scoring yet. The scorer window may not work there.
- Video inside an AVI file can be shown one or two frames away from its frame number. The program warns when you open an AVI file.
- Videos with a changing frame rate, as many phones record them, can skip or repeat single pictures. Convert them to a constant frame rate first.
- If the folder of the video is write-protected, the scores are not saved there and no message appears. Export your data before you close the program, or copy the video to your own folder first.
- Autosave writes every 5 minutes, and its files do not say which video they belong to.
- Two people who score the same video from the same folder share one resume file. Give each person their own copy of the video.
- Large videos need a lot of memory: a full HD video can need 12 GB after about a minute of playing. Jumping in long videos is slow. A smaller copy of the video helps with both.
- The downloads are not signed. Windows shows a warning at the first start. On macOS 15 and later, open System Settings, Privacy & Security, and choose "Open Anyway".
- A gamepad must be plugged in before the program starts.
