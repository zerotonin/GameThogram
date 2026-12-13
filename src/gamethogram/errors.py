# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — errors                                            ║
# ║  « what the program says when it cannot go on »                  ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  One base class. Its message is written for the person at the    ║
# ║  computer: it names the file or the setting and the cause, and   ║
# ║  it is shown without a traceback.                                ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Errors meant to be read by the person using the program."""

from __future__ import annotations


class GameThogramError(Exception):
    """An error with a message that names the cause; shown as is, never as a traceback."""
