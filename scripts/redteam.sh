#!/usr/bin/env bash
# The gate: the automated checks of every sprint. CI runs it on three systems.
# Usage: bash scripts/redteam.sh            (all checks, tests of the new code)
#        bash scripts/redteam.sh --legacy   (tests of the old program, pyvisor)
# The two need different environments and never run in the same process.
set -euo pipefail
cd "$(dirname "$0")/.."

step() { printf '\n== %s\n' "$1"; }

case "${1:-}" in
    "") ;;
    --legacy)
        step "tests of the old program"
        export QT_QPA_PLATFORM=offscreen SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
        python -m pytest tests/legacy
        printf '\ngate passed (old program)\n'
        exit 0
        ;;
    *)
        echo "unknown option: $1" >&2
        exit 2
        ;;
esac

# The old program is linted by its own rules and checked no further.

step "ruff lint"
python -m ruff check .

step "ruff format"
python -m ruff format --check .

step "module size, function size, UTF-8 text I/O"
python scripts/lean_check.py src scripts spikes tests

step "import contracts"
(cd src && lint-imports --no-cache ../pyproject.toml)

step "dead code"
python -m vulture

step "private paths and data files"
python scripts/file_audit.py

step "tests of the new code"
python -m pytest tests --ignore=tests/legacy

printf '\ngate passed\n'
