"""The window carries the logo and the name that Wayland desktops match against."""
from __future__ import annotations

import ctypes
from types import SimpleNamespace

from pyvisor.GUI import run_gui
from pyvisor.GUI.run_gui import configure_app, set_windows_app_id


def test_the_app_has_the_logo_and_its_desktop_name(qapp):
    configure_app(qapp)
    assert qapp.desktopFileName() == "gamethogram"
    assert not qapp.windowIcon().pixmap(16).isNull()
    assert not qapp.windowIcon().pixmap(256).isNull()


def test_windows_gets_an_app_id_and_other_systems_are_left_alone(monkeypatch):
    calls = []
    shell32 = SimpleNamespace(SetCurrentProcessExplicitAppUserModelID=calls.append)
    monkeypatch.setattr(ctypes, "windll", SimpleNamespace(shell32=shell32), raising=False)
    monkeypatch.setattr(run_gui.sys, "platform", "linux")
    set_windows_app_id()
    assert calls == []
    monkeypatch.setattr(run_gui.sys, "platform", "win32")
    set_windows_app_id()
    assert calls == ["nz.ac.otago.GameThogram"]
