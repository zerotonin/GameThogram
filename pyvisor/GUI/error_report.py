"""Last line of defence: log an unexpected error and tell the user about it.

Without this, an error in the installed program ends it without a word,
because there is no terminal to print to.
"""
from __future__ import annotations

from contextlib import suppress
from datetime import datetime
import platform
import sys
import threading
import traceback

from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtWidgets import QMessageBox

from pyvisor import __version__
from pyvisor.paths import settings_path

LOG_NAME = "gamethogram.log"
MAX_LOG_BYTES = 1_000_000


def write_log(text: str) -> str:
    """Append *text* to the log file and return a sentence saying where it is.

    Never raises: a full disk must not hide the error being reported.
    """
    stamp = datetime.now().isoformat(timespec="seconds")
    entry = f"{stamp}  GameThogram {__version__}  {platform.platform()}\n{text}\n\n"
    with suppress(OSError, ValueError, AttributeError):  # closed, broken or no terminal
        sys.stderr.write(entry)
    try:
        path = settings_path(LOG_NAME)
        is_full = path.exists() and path.stat().st_size > MAX_LOG_BYTES
        with path.open("w" if is_full else "a", encoding="utf-8") as handle:
            handle.write(entry)
    except OSError as exc:
        return f"The details could not be written to a file ({exc})."
    return f"The details are in this file:\n{path}"


def log_exception(exc: BaseException) -> str:
    """Write the traceback of *exc* to the log; return where it is."""
    return write_log("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))


class ErrorReporter(QObject):
    """Logs every uncaught error and shows one message at a time.

    The scorer runs in its own thread; the signal carries its errors to
    the main thread, the only one that may open a window.
    """

    _message_ready = pyqtSignal(str)

    def __init__(self, show_messages: bool = True):
        super().__init__()
        self._is_showing = False
        if show_messages:
            self._message_ready.connect(self._show)

    def install(self) -> None:
        """Receive uncaught errors from the main thread and from all others."""
        sys.excepthook = lambda _type, exc, _traceback: self.report(exc)
        threading.excepthook = lambda args: self.report(args.exc_value)

    def report(self, exc: BaseException | None) -> None:
        """Log *exc* and queue a message for the user."""
        if exc is None or isinstance(exc, (KeyboardInterrupt, SystemExit)):
            return
        where = log_exception(exc)
        self._message_ready.emit(
            "GameThogram ran into a problem and could not finish the last step.\n\n"
            f"{type(exc).__name__}: {exc}\n\n{where}\n\n"
            "Please save your work and restart the program. If it happens again, "
            "send that file to the developers.")

    def _show(self, message: str) -> None:
        if self._is_showing:
            return
        self._is_showing = True
        try:
            QMessageBox.critical(None, "GameThogram: unexpected problem", message)
        finally:
            self._is_showing = False
