# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — test_window                                       ║
# ║  « what the tester sees »                                        ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Spike 3 of sprint S2, thrown away in S6.                        ║
# ╚══════════════════════════════════════════════════════════════════╝
"""The window of the hardware test: the current step, the video and the results."""

from __future__ import annotations

import platform
import sys
import time
import traceback
from collections.abc import Callable
from contextlib import suppress
from datetime import datetime
from pathlib import Path

import av
import numpy as np
import pygame
from pad_input import PadEvent, PadReader
from player import Player
from PySide6.QtCore import QStandardPaths, Qt, QTimer, qVersion
from PySide6.QtGui import QCloseEvent, QGuiApplication, QImage, QPainter, QPaintEvent
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from steps import BackgroundStep, ButtonsStep, ConnectStep, CueStep, ReconnectStep, Step

TICK_MS = 4
N_LOG_LINES = 2000
SIZE, MARGIN = (900, 820), (40, 80)  # wanted size; room for title bar and panels
SIGNS = {True: "passed", False: "NOT passed"}


def is_in_front() -> bool:
    return QGuiApplication.applicationState() == Qt.ApplicationState.ApplicationActive


def copies_folder() -> Path:
    """Where a copy of every report goes by itself."""
    place = QStandardPaths.StandardLocation.AppLocalDataLocation
    return Path(QStandardPaths.writableLocation(place))


class VideoView(QWidget):
    """Paints the current picture as large as the widget allows."""

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(320, 180)
        self._image = QImage()

    def show_picture(self, picture: np.ndarray) -> None:
        height, width, _ = picture.shape
        self._picture = picture  # QImage does not keep the memory alive
        self._image = QImage(picture.data, width, height, 3 * width, QImage.Format.Format_RGB888)
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - name given by Qt
        painter = QPainter(self)
        size = self._image.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        area = self.rect()
        area.setSize(size)
        area.moveCenter(self.rect().center())
        painter.drawImage(area, self._image)


class TestWindow(QWidget):
    """Shows the current step and feeds it with events."""

    def __init__(self, player: Player, is_in_front: Callable[[], bool] = is_in_front) -> None:
        super().__init__()
        self.setWindowTitle("GameThogram hardware test")
        self.player, self.pads, self._is_in_front = player, PadReader(), is_in_front
        self.log: list[str] = []
        self._started = self._last_tick = time.perf_counter()
        self._longest_pause = self._longest_playing = 0.0
        self._passed: dict[int, Step] = {}  # the last pass of every step
        self._chosen: int | None = None  # the pad that answered
        self._shown: np.ndarray | None = None
        self._is_saved = True
        self.asks_at_the_end = True
        self._makers = (
            ConnectStep, ButtonsStep, lambda: ReconnectStep(lambda: bool(self.pads.names)),
            BackgroundStep, lambda: CueStep(self.player),
        )  # fmt: skip
        self.steps: list[Step] = [make() for make in self._makers]
        self.current = 0
        self._build()
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self.tick)
        QGuiApplication.instance().applicationStateChanged.connect(self.change_state)
        self._refresh()

    def _build(self) -> None:
        self.view, self._prompt = VideoView(), QLabel()
        self._pad_line, self._list = QLabel(), QLabel()
        self._prompt.setStyleSheet("font-size: 15pt; padding: 6px;")
        for label in (self._prompt, self._pad_line, self._list):
            label.setWordWrap(True)
        buttons = QHBoxLayout()
        for text, action in (
            ("No such button", self._skip_button),
            ("Step before", lambda: self._go_to(self.current - 1)),
            ("Repeat this step", lambda: self._go_to(self.current)),
            ("Next step", self._next),
            ("Save the report…", self._save),
        ):
            button = QPushButton(text)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.clicked.connect(action)
            buttons.addWidget(button)
        layout = QVBoxLayout(self)
        for part in (self._prompt, self.view, self._pad_line, self._list):
            layout.addWidget(part, 1 if part is self.view else 0)
        layout.addLayout(buttons)

    def start(self) -> None:
        free = self.screen().availableGeometry()
        self.resize(min(SIZE[0], free.width() - MARGIN[0]), min(SIZE[1], free.height() - MARGIN[1]))
        self.show()
        self._last_tick = time.perf_counter()
        self._timer.start(TICK_MS)

    # ── events ───────────────────────────────────────────────────────

    @property
    def step(self) -> Step | None:
        return self.steps[self.current] if self.current < len(self.steps) else None

    def tick(self) -> None:
        """Look at the pad and move the video on; a failure ends up in the report."""
        try:
            self._tick()
        except Exception:
            self._timer.stop()
            self.note(traceback.format_exc())
            self.keep_copy()
            self._prompt.setText(
                "The test program has failed. This is useful for us to know: please click "
                "“Save the report…” and send it."
            )

    def _tick(self) -> None:
        now = time.perf_counter()
        self._longest_pause = max(self._longest_pause, now - self._last_tick)
        if self.player.is_playing:
            self._longest_playing = max(self._longest_playing, now - self._last_tick)
        self._last_tick = now
        events = self.pads.poll()
        for event in events:
            self.take(event)
        self.player.tick()
        if isinstance(self.step, CueStep) and not self.step.result:
            self.step.check_end()
        if self.player.picture is not self._shown:
            self._shown = self.player.picture
            self.view.show_picture(self._shown)
        if events or (self.step is not None and self.step.is_passed):
            self._go_on_if_passed()

    def take(self, event: PadEvent) -> None:
        is_active, step = self._is_in_front(), self.step
        place = "" if is_active else " (window not in front)"
        self.note(f"{event.kind} {event.control} [{event.pad} {event.pad_id}]{place}")
        if step is None or step.result:
            return
        if step.takes_any_pad:
            if event.kind == "pressed":
                self._chosen = event.pad_id
        elif self._chosen not in (None, event.pad_id):
            return
        step.handle(event, is_active)
        if event.kind == "lost":
            self._chosen = None  # it comes back with another number

    def change_state(self, _state: Qt.ApplicationState | None = None) -> None:
        self.note(f"window in front: {self._is_in_front()}")
        if self.step is not None and not self.step.result:
            if self._is_in_front():
                self.step.come_back()
            else:
                self.step.leave()
        self._go_on_if_passed()

    def note(self, text: str) -> None:
        self.log.append(f"{time.perf_counter() - self._started:8.3f}  {text}")
        del self.log[:-N_LOG_LINES]

    # ── moving between steps ─────────────────────────────────────────

    def _go_on_if_passed(self) -> None:
        """A failed step stays, so that it can be repeated."""
        if self.step is not None and self.step.is_passed:
            self._leave_step()
        self._refresh()

    def _leave_step(self) -> None:
        self.note(f"step {self.current + 1}: {SIGNS[self.step.is_passed]}, {self.step.result}")
        if self.step.is_passed:
            self._passed[self.current] = self.step
        self.current += 1
        if self.step is not None and not self.step.result:
            self.steps[self.current] = self._makers[self.current]()
        self.keep_copy()

    def _go_to(self, number: int) -> None:
        self.current = max(0, min(number, len(self.steps) - 1))
        self.steps[self.current] = self._makers[self.current]()
        self.note(f"step {self.current + 1} starts again")
        self._refresh()

    def _next(self) -> None:
        if self.step is not None:
            if not self.step.result and self.current in self._passed:
                self.steps[self.current] = self._passed[self.current]  # looking back costs nothing
            elif not self.step.result:
                self.step.finish(False, "left out")
            self._leave_step()
        self._refresh()

    def _skip_button(self) -> None:
        if isinstance(self.step, ButtonsStep):
            self.step.skip_button()
        self._go_on_if_passed()

    # ── report ───────────────────────────────────────────────────────

    def _file_name(self) -> str:
        return f"GameThogram-test-{datetime.now():%Y-%m-%d-%H%M%S}.txt"

    def _save(self) -> None:
        place = QStandardPaths.StandardLocation.DesktopLocation
        proposal = Path(QStandardPaths.writableLocation(place)) / self._file_name()
        name, _ = QFileDialog.getSaveFileName(self, "Save the report", str(proposal))
        if not name:
            return
        try:
            self.write_report(Path(name))
        except OSError as exc:
            QMessageBox.warning(self, "Not saved", f"{exc}\nPlease choose another folder.")

    def write_report(self, path: Path) -> None:
        path.write_text(self.report(), encoding="utf-8")
        self._is_saved = True

    def keep_copy(self) -> None:
        """In case the tester forgets to save or the program is ended."""
        self._is_saved = False
        with suppress(OSError):
            copies_folder().mkdir(parents=True, exist_ok=True)
            copy = copies_folder() / "last-report.txt"
            copy.write_text(self.report(), encoding="utf-8")

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - name given by Qt
        buttons = QMessageBox.StandardButton
        if self.asks_at_the_end and not self._is_saved:
            choices = buttons.Save | buttons.Discard | buttons.Cancel
            answer = QMessageBox.question(self, "Report", "Save the report first?", choices)
            if answer == buttons.Save:
                self._save()
            if answer == buttons.Cancel or (answer == buttons.Save and not self._is_saved):
                event.ignore()
                return
        self._timer.stop()
        event.accept()

    def _refresh(self) -> None:
        if self.step is None:
            text = "All steps are done. Please save the report and send it back. Thank you!"
        elif self.step.result:
            text = (
                f"This step did not pass: {self.step.result}. Click “Repeat this step” to try "
                "again, or “Next step” to leave it like this."
            )
        else:
            text = self.step.prompt(self._is_in_front())
        self._prompt.setText(text)
        self._pad_line.setText("Connected: " + (", ".join(self.pads.names) or "no gamepad"))
        self._list.setText("\n".join(self._describe_steps()))

    def _describe_steps(self) -> list[str]:
        return [
            f"{n}. {step.title}: "
            + (f"{SIGNS[step.is_passed]}, {step.result}" if step.result else "open")
            for n, step in enumerate(self.steps, start=1)
        ]

    def report(self) -> str:
        screen = self.screen()
        facts = [
            f"system: {platform.platform()} {platform.machine()}",
            f"Qt {qVersion()} ({QGuiApplication.platformName()}), PyAV {av.__version__}, "
            f"pygame-ce {pygame.version.ver} (SDL {pygame.version.SDL})",
            f"screen: {screen.size().width()} x {screen.size().height()}, "
            f"scale {screen.devicePixelRatio()}, {screen.refreshRate():.0f} Hz",
            f"built program: {hasattr(sys, 'frozen')}",
            f"longest pause between two looks at the pad: {1000 * self._longest_pause:.0f} ms, "
            f"while the clip plays: {1000 * self._longest_playing:.0f} ms",
            *(f"device: {device}" for device in self.pads.devices),
        ]
        parts = ["GameThogram hardware test", *facts, "", *self._describe_steps(), "", *self.log]
        return "\n".join(parts) + "\n"
