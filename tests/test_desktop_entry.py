# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — test_desktop_entry                                ║
# ║  « the icon where GNOME looks for it »                           ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Entry and icon written, quoted, removed; errors that name the   ║
# ║  cause.                                                          ║
# ╚══════════════════════════════════════════════════════════════════╝
"""gamethogram-desktop-entry: files written where Wayland desktops look, and removed."""

from __future__ import annotations

import os
import sys
from pathlib import Path, PurePosixPath

import pytest

from gamethogram import desktop_entry
from gamethogram.constants import APP_ICON
from gamethogram.desktop_entry import EXIT_FAILURE, find_entry_files, main, quote_exec


@pytest.fixture
def data_home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setattr(desktop_entry.sys, "platform", "linux")
    launcher = tmp_path / "env bin" / "gamethogram"
    launcher.parent.mkdir()
    launcher.write_text("", encoding="utf-8")
    monkeypatch.setattr(desktop_entry.sys, "executable", str(launcher.with_name("python")))
    monkeypatch.setattr(desktop_entry.sys, "argv", [str(tmp_path / "elsewhere" / "pytest")])
    monkeypatch.setattr(desktop_entry.shutil, "which", lambda name: None)
    return tmp_path / "share"


def read_entry(path: Path) -> dict[str, str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return dict(line.split("=", 1) for line in lines if "=" in line)


def test_the_entry_starts_gamethogram_with_its_logo(data_home, capsys):
    assert main([]) == 0
    files = find_entry_files({"XDG_DATA_HOME": str(data_home)})
    entry = read_entry(files.entry)
    assert files.entry == data_home / "applications" / "gamethogram.desktop"
    launcher = Path(desktop_entry.sys.executable).with_name("gamethogram")
    assert entry["Exec"] == quote_exec(launcher)
    assert entry["Name"] == "GameThogram"
    assert Path(entry["Icon"]) == files.icon
    assert files.icon.read_bytes() == APP_ICON.read_bytes()
    assert entry["StartupWMClass"] == "gamethogram"
    assert "written" in capsys.readouterr().out


def test_the_icon_is_a_square_svg():
    text = APP_ICON.read_text(encoding="utf-8")
    assert text.startswith("<?xml") and "<svg" in text
    assert 'viewBox="0 0 1097 1097"' in text


def test_remove_deletes_both_files_and_says_when_there_is_nothing(data_home, capsys):
    main([])
    files = find_entry_files({"XDG_DATA_HOME": str(data_home)})
    assert main(["--remove"]) == 0
    assert not files.entry.exists() and not files.icon.exists()
    assert main(["--remove"]) == 0
    assert "Nothing to remove" in capsys.readouterr().out


def test_a_relative_data_home_falls_back_to_the_home_folder():
    files = find_entry_files({"XDG_DATA_HOME": "relative/share"})
    expected = Path.home() / ".local" / "share" / "applications" / "gamethogram.desktop"
    assert files.entry == expected


def test_spaces_quotes_dollars_and_backslashes_survive_the_quoting():
    assert quote_exec(PurePosixPath('/opt/a b/$x"')) == '"/opt/a b/\\\\$x\\\\""'
    # The spec writes one backslash inside a quoted argument as four.
    assert quote_exec(PurePosixPath("/opt/a\\b")) == '"/opt/a\\\\\\\\b"'
    assert quote_exec(PurePosixPath("/opt/a\nb")) == '"/opt/a\\nb"'


def test_a_user_install_finds_the_command_beside_this_one(data_home, monkeypatch, tmp_path):
    user_bin = tmp_path / "user bin"
    user_bin.mkdir()
    (user_bin / "gamethogram").write_text("", encoding="utf-8")
    monkeypatch.setattr(desktop_entry.sys, "argv", [str(user_bin / "gamethogram-desktop-entry")])
    monkeypatch.setattr(desktop_entry.sys, "executable", str(tmp_path / "system" / "python3"))
    assert desktop_entry.find_launcher() == user_bin / "gamethogram"


def test_a_percent_in_the_path_is_refused_with_the_reason(data_home, monkeypatch, tmp_path, capsys):
    odd = tmp_path / "100%" / "gamethogram"
    odd.parent.mkdir()
    odd.write_text("", encoding="utf-8")
    monkeypatch.setattr(desktop_entry.sys, "argv", [str(odd.with_name("x-desktop-entry"))])
    assert main([]) == EXIT_FAILURE
    assert "contains %" in capsys.readouterr().out
    assert not (data_home / "applications").exists()


def test_without_a_launcher_the_message_says_how_to_install(data_home, monkeypatch, capsys):
    monkeypatch.setattr(desktop_entry.sys, "executable", str(data_home / "nowhere" / "python"))
    assert main([]) == EXIT_FAILURE
    assert "pip install -e ." in capsys.readouterr().out


@pytest.mark.skipif(
    sys.platform == "win32" or os.geteuid() == 0, reason="POSIX permissions, not root"
)
def test_a_folder_that_cannot_be_written_is_named(data_home, capsys):
    data_home.mkdir()
    data_home.chmod(0o500)
    try:
        assert main([]) == EXIT_FAILURE
    finally:
        data_home.chmod(0o700)
    out = capsys.readouterr().out
    assert "could not be changed" in out and "applications" in out


@pytest.mark.parametrize("system", ["win32", "darwin"])
def test_windows_and_macos_need_no_entry(data_home, monkeypatch, capsys, system):
    monkeypatch.setattr(desktop_entry.sys, "platform", system)
    assert main([]) == 0
    assert not (data_home / "applications").exists()
    assert "Not needed" in capsys.readouterr().out


def test_a_failed_entry_leaves_no_icon_behind(data_home, capsys):
    files = find_entry_files({"XDG_DATA_HOME": str(data_home)})
    files.entry.mkdir(parents=True)  # a folder where the entry file should go
    assert main([]) == EXIT_FAILURE
    assert not files.icon.exists()
    assert "gamethogram.desktop could not be changed" in capsys.readouterr().out


def test_an_error_without_a_file_name_still_names_the_entry(tmp_path):
    files = find_entry_files({"XDG_DATA_HOME": str(tmp_path)})
    message = desktop_entry.describe_error(OSError("disk full"), files)
    assert str(files.entry) in message and "disk full" in message
