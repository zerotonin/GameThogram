# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — constants                                         ║
# ║  « names, colours and files that more than one module needs »    ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  The program's name as the system sees it (command, desktop      ║
# ║  entry, settings folder), its icon, and the brand colours of     ║
# ║  the logo. Numbers of the scorer join in S3.                     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Shared names, paths and colours of the new program."""

from __future__ import annotations

from pathlib import Path
from typing import Final

APP_NAME: Final = "gamethogram"  # the command, the desktop entry and the settings folder
APP_TITLE: Final = "GameThogram"  # how people read it
# Windows groups taskbar buttons and picks the icon by this id (set before the first window).
WINDOWS_APP_ID: Final = "nz.ac.otago.GameThogram"

RESOURCE_DIR: Final = Path(__file__).resolve().parent / "resources"
# The square app icon: window, taskbar, desktop entry, favicon of the documentation.
APP_ICON: Final = RESOURCE_DIR / "icons" / "gamethogram.svg"

# Brand colours of the logo: orange is the one accent of the window, the dark
# ground carries the start page and the timeline. Behaviours keep the Wong palette.
BRAND_ORANGE: Final = "#fa5b33"
BRAND_DARK: Final = "#171a20"
