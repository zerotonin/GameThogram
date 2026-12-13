# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — legacy_tools.golden                               ║
# ║  « what the old program makes of three sessions »                ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Writes the files in tests/fixtures/golden with the old program. ║
# ║  The new program is later held against them.                     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Write the golden files with the code of ``pyvisor``.

Usage, from the repository root:
    PYTHONPATH=scripts python -m tests.legacy_tools.golden tests/fixtures/golden 0.1.2

The version only goes into the name of the resume file.

Existing files are kept; delete a file first to have it written again. The
files are data from then on: a difference is a finding, not a reason to
write them again.
"""

from __future__ import annotations

import json
import sys
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from make_test_videos import VideoSpec, write_video
from pyvisor.analysis.ethogram_analysis import AnalysisResult, analyse_ethogram

from .replay import Session, close_video, replay

VIDEO_NAME = "session.mp4"
TEXT_EXPORT = "export.txt"
PICKLE_EXPORT = "export.pkl"
ANALYSIS = "analysis.json"


def resume_file_name(version: str) -> str:
    return f"resume_{version}.pkl"


def write_golden(session: Session, folder: Path, version: str) -> None:
    """Replay *session* and write all that the old program writes about it."""
    folder = folder.resolve()
    with TemporaryDirectory() as scratch, chdir(scratch):  # no path of this computer in the files
        video = Path(VIDEO_NAME)
        write_video(
            VideoSpec(VIDEO_NAME, "mpeg4", session.rate, n_pictures=session.n_frames), video
        )
        scorer = replay(session, video)
        scorer.save_sidecar()
        save_new(folder / resume_file_name(version), Path(f"{VIDEO_NAME}.pyvisor.pkl").read_bytes())
        for name, mode in ((TEXT_EXPORT, "text"), (PICKLE_EXPORT, "pickle")):
            scorer.save_data(name, mode)
            save_new(folder / name, Path(name).read_bytes())
        close_video(scorer)
    result = analyse_ethogram(scorer.get_data(), scorer.get_labels(), scorer.movie._movie_fps)
    content = json.dumps(describe_analysis(result), indent=1) + "\n"
    save_new(folder / ANALYSIS, content.encode("utf-8"))


def save_new(path: Path, content: bytes) -> None:
    if not path.exists():
        path.write_bytes(content)


def describe_analysis(result: AnalysisResult) -> dict[str, Any]:
    """Return every number of the results tab as plain lists."""
    return {
        "labels": result.labels,
        "rate": result.fps,
        "n_frames": result.n_frames,
        "behaviours": {
            stats.label: {
                "percentage": float(stats.percentage),
                "mean_s": stats.bout_mean_s,
                "std_s": stats.bout_std_s,
                "frequency_hz": float(stats.frequency_hz),
                "bouts_start_and_duration_s": [list(map(float, b)) for b in stats.bout_intervals_s],
            }
            for stats in result.behaviour_stats
        },
        "transitions": {
            "all": describe_transitions(result.transition_labels, result.transition_matrix),
            **{
                t.title: describe_transitions(t.labels, t.matrix)
                for t in result.per_animal_transitions
            },
        },
    }


def describe_transitions(labels: list[str], matrix: Any) -> dict[str, Any]:
    return {"labels": labels, "probabilities": matrix.tolist()}


def main(argv: list[str]) -> int:
    folder, version = argv
    for path in sorted(Path(folder).glob("*/session.json")):
        write_golden(Session.load(path), path.parent, version)
        print(f"{path.parent.name}: {', '.join(sorted(p.name for p in path.parent.iterdir()))}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
