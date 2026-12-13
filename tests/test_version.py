# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — test_version                                      ║
# ║  « the citable archive knows its version »                       ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Zenodo and GitHub pack the source without its git history.      ║
# ╚══════════════════════════════════════════════════════════════════╝
"""The version is right in a git checkout and in a source archive."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
FILES = ("pyproject.toml", ".gitattributes", ".git_archival.txt")


def read_version(folder: Path) -> str:
    command = [sys.executable, "-m", "setuptools_scm"]
    result = subprocess.run(command, cwd=folder, capture_output=True, text=True, check=True)
    return result.stdout.strip()


@pytest.fixture
def tagged_checkout(tmp_path):
    """A small git repository with our version settings and the tag v9.8.7."""
    folder = tmp_path / "checkout"
    (folder / "pyvisor").mkdir(parents=True)
    for name in FILES:
        shutil.copy(ROOT / name, folder / name)
    (folder / ".gitignore").write_text("pyvisor/_version.py\n", encoding="utf-8")
    who = ["-c", "user.name=Test", "-c", "user.email=test@example.org", "-c", "tag.gpgsign=false"]
    for command in (
        ["init", "-q"],
        ["add", "."],
        [*who, "-c", "commit.gpgsign=false", "commit", "-q", "-m", "first"],
        [*who, "tag", "-a", "v9.8.7", "-m", "release"],
    ):
        subprocess.run(["git", "-C", str(folder), *command], check=True)
    return folder


def test_checkout_on_a_tag(tagged_checkout):
    assert read_version(tagged_checkout) == "9.8.7"


def test_source_archive_of_a_tag(tagged_checkout, tmp_path):
    archive = tmp_path / "source.zip"
    subprocess.run(
        ["git", "-C", str(tagged_checkout), "archive", "-o", str(archive), "v9.8.7"], check=True
    )
    shutil.unpack_archive(archive, tmp_path / "unpacked")
    (tmp_path / "unpacked" / "pyvisor").mkdir(exist_ok=True)
    assert read_version(tmp_path / "unpacked") == "9.8.7"


def test_copy_without_any_git_information_still_installs(tmp_path):
    (tmp_path / "pyvisor").mkdir()
    shutil.copy(ROOT / "pyproject.toml", tmp_path)
    assert read_version(tmp_path) == "0+unknown"
