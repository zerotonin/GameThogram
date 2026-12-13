"""pyVISOR — Desktop toolkit for manual ethology scoring.

This package provides a PyQt5-based GUI for annotating animal
behaviours in video recordings using gamepads or keyboards,
with built-in analysis and export capabilities.
"""
from __future__ import annotations

try:
    from pyvisor._version import __version__  # written when the program is built or installed
except ImportError:
    __version__ = "unknown (source folder, not installed)"

__all__ = ["__version__"]
