# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — file_audit                                        ║
# ║  « no private paths, no stray data »                             ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Gate script: machine paths and private names in the text of     ║
# ║  the repository's files, and data files outside their folders.   ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Check every file of the repository; works in a copy without git as well.

Usage:
    python scripts/file_audit.py [FOLDER]

``path_audit_patterns.txt``  one regular expression per line: what must not appear.
``path_audit_allow.txt``     texts that may appear although a pattern matches them.
``path_audit_local.txt``     private names, not tracked, same form as the patterns.
"""

from __future__ import annotations

import codecs
import os
import re
import subprocess
import sys
from collections.abc import Iterator
from fnmatch import fnmatch
from pathlib import Path

PATTERNS = "scripts/path_audit_patterns.txt"
ALLOWED = "scripts/path_audit_allow.txt"
PRIVATE = "scripts/path_audit_local.txt"

DATA_FILES = [
    "*.csv",
    "*.tsv",
    "*.db",
    "*.sqlite",
    "*.sqlite3",
    "*.parquet",
    "*.feather",
    "*.pkl",
    "*.pickle",
    "*.npy",
    "*.npz",
    "*.mat",
    "*.xls",
    "*.xlsx",
    "*.h5",
    "*.hdf5",
    "*.pt",
    "*.pth",
    "*.onnx",
    "*.gz",
    "*.zip",
    "*.tar",
    "*.7z",
    "*.mp4",
    "*.mov",
    "*.mkv",
    "*.webm",
    "*.m4v",
    "*.mpg",
    "*.mpeg",
    "*.mts",
    "*.m2ts",
    "*.wmv",
    "*.flv",
    "*.avi",
    "*.seq",
    "*.h264",
]
DATA_FOLDERS = (
    "tests/fixtures/*",
    "src/gamethogram/resources/*",
    "validation/manifest.template.csv",
    "pyvisor/GUI/*",  # until pyvisor is deleted
)
READABLE = re.compile(rb"[\x20-\x7e]{8,}")  # shorter pieces are mostly compressed data
NOT_IN_A_COPY = frozenset(
    [
        "build",
        "dist",
        "_build",
        "__pycache__",
        ".git",
        ".venv",
        "venv",
        ".idea",
        ".vscode",
        ".pytest_cache",
        ".ruff_cache",
        ".import_linter_cache",
    ]
)


def list_files(root: Path) -> list[str]:
    """Tracked and new files in a git checkout, every file elsewhere; with forward slashes."""
    command = ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others"]
    git = subprocess.run([*command, "--exclude-standard"], capture_output=True, check=False)
    if (root / ".git").exists() and git.returncode == 0:
        names = git.stdout.decode("utf-8").split("\0")
        return sorted({name for name in names if name and (root / name).is_file()})
    return sorted(walk_copy(root))


def walk_copy(root: Path) -> Iterator[str]:
    for folder, subfolders, names in os.walk(root):
        subfolders[:] = [
            name for name in subfolders if name not in NOT_IN_A_COPY and ".egg-info" not in name
        ]
        for name in names:
            yield (Path(folder) / name).relative_to(root).as_posix()


def read_patterns(path: Path) -> list[re.Pattern[str]]:
    """Read one expression per line; an empty line would match everything and is an error."""
    lines = path.read_text(encoding="utf-8").splitlines()
    if any(not line.strip() for line in lines):
        raise ValueError(f"{path.name} has an empty line, which would match everything")
    return [re.compile(line) for line in lines]


def find_paths(root: Path, files: list[str]) -> list[str]:
    """Return one finding per line that still matches after the allowed texts are taken out."""
    patterns = read_patterns(root / PATTERNS)
    if (root / PRIVATE).exists():
        patterns += read_patterns(root / PRIVATE)
    else:
        print(f"note: no {PRIVATE} here, so private names are not checked")
    allowed = read_patterns(root / ALLOWED)
    findings = []
    for name in sorted(set(files) - {PATTERNS, ALLOWED, PRIVATE}):
        # Line 0 is the name of the file itself.
        for number, line in enumerate([name, *read_lines(root / name)]):
            rest = line
            for expression in allowed:
                rest = expression.sub("", rest)
            if any(pattern.search(rest) for pattern in patterns):
                findings.append(f"{name}:{number}: {line.strip()[:120]!r}")
    return findings


def read_lines(path: Path) -> list[str]:
    """Return the lines of a text file, or the readable pieces of a binary one."""
    content = path.read_bytes()
    if content.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return content.decode("utf-16", errors="replace").splitlines()
    if b"\0" in content:
        return [piece.decode("ascii") for piece in READABLE.findall(content)]
    return content.decode("utf-8", errors="replace").splitlines()


def find_data_files(files: list[str]) -> list[str]:
    return [
        name
        for name in files
        if any(fnmatch(name.lower(), pattern) for pattern in DATA_FILES)
        and not any(fnmatch(name, folder) for folder in DATA_FOLDERS)
    ]


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    root = Path(arguments[0]) if arguments else Path(__file__).resolve().parents[1]
    files = list_files(root)
    problems = {
        "machine path or private name": find_paths(root, files),
        "data file outside the folders for data": find_data_files(files),
    }
    for problem, findings in problems.items():
        for finding in findings:
            print(f"{problem}: {finding}")
    print(f"{len(files)} files checked")
    return 1 if any(problems.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
