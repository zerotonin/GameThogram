"""Marks for faults of the old program that are not repaired any more."""

from __future__ import annotations

import sys

import pytest

not_on_windows = pytest.mark.xfail(
    sys.platform == "win32",
    strict=True,
    raises=AssertionError,
    reason="icon paths are not portable on Windows",
)
