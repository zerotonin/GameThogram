# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — test_file_audit                                   ║
# ║  « the gate must bite »                                          ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Private paths, private names and stray data files.              ║
# ╚══════════════════════════════════════════════════════════════════╝
"""The file audit finds private paths, private names and stray data, and nothing else."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

import file_audit

HOME_PATH = "/ho" + "me/someone/videos/trial.mp4"  # split, so that the audit passes this file


@pytest.fixture
def repository(tmp_path):
    """A small copy of a repository without git, with the real patterns."""
    (tmp_path / "scripts").mkdir()
    for name in (file_audit.PATTERNS, file_audit.ALLOWED):
        shutil.copy(Path(__file__).parents[1] / name, tmp_path / name)
    (tmp_path / "clean.py").write_text("print('hello')\n", encoding="utf-8")
    return tmp_path


def audit(repository) -> int:
    return file_audit.main([str(repository)])


def test_clean_repository_passes(repository):
    assert audit(repository) == 0


BACKSLASH = chr(92)
MACHINE_PATHS = [
    HOME_PATH,
    "/Us" + "ers/someone/x",
    "~" + "/Notes/plan.md",
    "D" + ":/data/x",
    "D" + f":{BACKSLASH}data",
    "D" + f":{BACKSLASH}{BACKSLASH}data",
    f"{BACKSLASH}{BACKSLASH}server{BACKSLASH}share",
]


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16"])
@pytest.mark.parametrize("line", MACHINE_PATHS)
def test_machine_path_is_found_with_its_line(repository, capsys, line, encoding):
    (repository / "notes.md").write_text(f"fine\n{line}\n", encoding=encoding)
    assert audit(repository) == 1
    assert "notes.md:2" in capsys.readouterr().out


def test_path_inside_a_binary_file_is_found(repository, capsys):
    (repository / "icon.png").write_bytes(b"\x89PNG\x00\x01" + HOME_PATH.encode() + b"\x00\xff")
    assert audit(repository) == 1
    assert "icon.png" in capsys.readouterr().out


def test_random_bytes_of_a_picture_are_no_path(repository):
    (repository / "icon.png").write_bytes(b"\x89PNG\x00\x8e~" + b"/\x03\x00\xb9~" + b"/\x22\x0e")
    assert audit(repository) == 0


def test_allowed_text_does_not_hide_a_path_next_to_it(repository):
    allowed = "~" + "/Library"
    (repository / "a.md").write_text(allowed, encoding="utf-8")
    assert audit(repository) == 0
    (repository / "a.md").write_text(f"{allowed} and {HOME_PATH}", encoding="utf-8")
    assert audit(repository) == 1


def test_private_name_is_found_and_its_list_is_not_reported(repository):
    (repository / file_audit.PRIVATE).write_text("Bluebell Farm\n", encoding="utf-8")
    assert audit(repository) == 0
    (repository / "a.md").write_text("recorded at Bluebell Farm", encoding="utf-8")
    assert audit(repository) == 1


def test_private_name_in_a_file_name_is_found(repository):
    (repository / file_audit.PRIVATE).write_text("Bluebell\n", encoding="utf-8")
    (repository / "Bluebell_pen_3.md").write_text("fine", encoding="utf-8")
    assert audit(repository) == 1


def test_missing_list_is_an_error_and_a_missing_private_list_is_said(repository, capsys):
    assert audit(repository) == 0
    assert "private names are not checked" in capsys.readouterr().out
    (repository / file_audit.PATTERNS).unlink()
    with pytest.raises(FileNotFoundError):
        audit(repository)


def test_empty_line_in_a_pattern_file_is_an_error(repository):
    (repository / file_audit.PRIVATE).write_text("Bluebell Farm\n\n", encoding="utf-8")
    with pytest.raises(ValueError, match="empty line"):
        audit(repository)


@pytest.mark.parametrize(
    ("name", "exit_code"),
    [
        ("scores.csv", 1),
        ("data/Trial.MP4", 1),
        ("data/trial.mts", 1),
        ("labels.csv.gz", 1),
        ("scores.pickle", 1),
        ("tests/fixtures/golden/scores.pkl", 0),
        ("validation/manifest.template.csv", 0),
        ("validation/manifest.csv", 1),
    ],
)
def test_data_files_belong_into_their_folders(repository, name, exit_code):
    path = repository / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"1,2")
    assert audit(repository) == exit_code


def test_in_git_new_files_count_and_ignored_ones_do_not(repository):
    subprocess.run(["git", "init", "-q", str(repository)], check=True)
    (repository / ".gitignore").write_text("build\n", encoding="utf-8")
    (repository / "build").mkdir()
    (repository / "build" / "log.txt").write_text(HOME_PATH, encoding="utf-8")
    assert audit(repository) == 0
    (repository / "new.txt").write_text(HOME_PATH, encoding="utf-8")
    assert audit(repository) == 1
