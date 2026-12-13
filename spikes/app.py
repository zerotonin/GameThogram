# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — app                                               ║
# ║  « the hardware test for people »                                ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Spike 3 of sprint S2: Qt, video and gamepad in one program.     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""GameThogram hardware test: gamepad, video and window on this computer.

Usage: GameThogram-Test              (leads through the steps of gate H1)
       GameThogram-Test --self-test [REPORT.txt]
                                     (simulated gamepad, exit code 0 or 1)
"""

from __future__ import annotations

import sys
import traceback
from pathlib import Path

from player import Player
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox
from scripted_tester import ScriptedTester
from test_window import TestWindow
from video_source import VideoSource


def find_clip() -> Path:
    """Return the cue clip: bundled, or next to this file after ``cue_clip.py`` wrote it."""
    return Path(__file__).resolve().parent / "clips" / "cue_clip.mp4"


def run_self_test(app: QApplication, report: Path | None) -> int:
    try:
        tester = ScriptedTester(VideoSource(find_clip()), report)
    except Exception:
        if report is not None:
            report.write_text(traceback.format_exc(), encoding="utf-8")
        raise
    QTimer.singleShot(0, tester.run)
    app.exec()
    return tester.exit_code


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("GameThogram-Test")
    _, *arguments = sys.argv
    if arguments[:1] == ["--self-test"]:
        return run_self_test(app, Path(arguments[1]) if arguments[1:] else None)
    try:
        window = TestWindow(Player(VideoSource(find_clip())))
        window.start()
    except Exception:
        text = f"Please send us a photo of this message.\n\n{traceback.format_exc()}"
        QMessageBox.critical(None, "The hardware test cannot start", text)
        return 1
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
