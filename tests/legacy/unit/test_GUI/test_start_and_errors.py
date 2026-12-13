"""First start without settings, and what the user sees when something fails."""
from __future__ import annotations

import io
import os
import subprocess
from pathlib import Path
import sys
import threading

import pytest
from PyQt5.QtWidgets import QApplication, QFileDialog, QMessageBox

from pyvisor.GUI import error_report, self_test, tab_analysis
from pyvisor.GUI.error_report import LOG_NAME, ErrorReporter, write_log
from pyvisor.GUI.main_gui import MovScoreGUI


@pytest.fixture
def messages(monkeypatch):
    """Collect message boxes instead of opening them."""
    shown = []
    for kind in ("warning", "critical"):
        monkeypatch.setattr(QMessageBox, kind, lambda _parent, title, text, *_: shown.append(text))
    return shown


@pytest.fixture
def gui(qtbot, user_folder):
    assert not user_folder.exists()
    window = MovScoreGUI()
    yield window
    window.deleteLater()


# ─────────────────────────────────────────────────────────────────
#  Start and self-test
# ─────────────────────────────────────────────────────────────────

def test_first_start_loads_the_default_settings(gui):
    animals = gui.gui_data_interface.animals
    assert animals
    assert all(animal.behaviours for animal in animals.values())


def _with_source_path(environment: dict) -> dict:
    """The program's own packages for a child process: the checkout root and src/.

    pytest adds both to its own path; a child Python needs them in PYTHONPATH.
    """
    root = Path(__file__).resolve().parents[4]
    paths = [str(root), str(root / "src"), environment.get("PYTHONPATH", "")]
    return {**environment, "PYTHONPATH": os.pathsep.join(p for p in paths if p)}


def _start_with_self_test(user_folder) -> int:
    command = [sys.executable, "-m", "pyvisor.GUI.run_gui", "--self-test"]
    environment = _with_source_path({**os.environ, "GAMETHOGRAM_DATA_DIR": str(user_folder)})
    return subprocess.run(command, env=environment, timeout=60, check=False).returncode


def test_program_passes_its_self_test_in_an_empty_user_folder(user_folder):
    assert _start_with_self_test(user_folder) == 0
    assert "self-test passed" in (user_folder / LOG_NAME).read_text(encoding="utf-8")


def test_program_that_cannot_start_exits_with_an_error(user_folder):
    user_folder.mkdir()
    (user_folder / "guidefaults_animals.json").write_text("rubbish", encoding="utf-8")
    assert _start_with_self_test(user_folder) == 1
    assert "JSONDecodeError" in (user_folder / LOG_NAME).read_text(encoding="utf-8")


def test_start_does_not_search_the_fonts_of_the_computer(tmp_path):
    """On macOS that search has no time limit."""
    program = (
        "import pyvisor.GUI.run_gui, matplotlib\n"
        "from matplotlib.font_manager import fontManager\n"
        "own = matplotlib.get_data_path()\n"
        "assert fontManager.ttflist\n"
        "print([f.fname for f in fontManager.ttflist if not f.fname.startswith(own)])\n"
    )
    environment = {k: v for k, v in os.environ.items() if k != "MPL_IGNORE_SYSTEM_FONTS"}
    environment["MPLCONFIGDIR"] = str(tmp_path)  # no font list from an earlier start
    environment = _with_source_path(environment)
    result = subprocess.run([sys.executable, "-c", program], env=environment, timeout=60,
                            check=True, capture_output=True, text=True)
    assert result.stdout.splitlines()[-1] == "[]"


@pytest.mark.parametrize("broken", ["settings", "video"])
def test_self_test_notices_a_broken_part(gui, monkeypatch, broken):
    gui.show()
    if broken == "settings":
        gui.gui_data_interface.animals.clear()
    else:
        monkeypatch.setattr(self_test, "_write_video", lambda path: path.write_bytes(b"rubbish"))
    assert self_test.run_self_test(QApplication.instance(), gui) == 1


# ─────────────────────────────────────────────────────────────────
#  Opening a video
# ─────────────────────────────────────────────────────────────────

def test_file_that_cannot_be_opened_gives_advice_and_keeps_the_session(
        gui, messages, monkeypatch, tmp_path, user_folder):
    broken = tmp_path / "broken.mp4"
    broken.write_bytes(b"this is not a video")
    tab, previous = gui.tab_analysis, object()
    tab.manual_scorer = previous
    tab.media_file_name, tab.media_type = str(broken), "Movie"
    monkeypatch.setattr(tab, "checkingInputs", lambda: True)
    tab.runScorer()

    assert len(messages) == 1
    assert "broken.mp4 could not be opened" in messages[0]
    assert "convert it to MP4" in messages[0]
    assert "Traceback" not in messages[0]
    assert "Traceback" in (user_folder / LOG_NAME).read_text(encoding="utf-8")
    assert tab.manual_scorer is previous
    assert tab.media_file_name == ""


@pytest.mark.parametrize("name, n_warnings", [("clip.AVI", 1), ("clip.mp4", 0)])
def test_open_dialog_offers_what_opens_and_warns_on_avi(gui, messages, monkeypatch, name, n_warnings):
    filters = []
    monkeypatch.setattr(QFileDialog, "setNameFilters", lambda _self, names: filters.extend(names))
    monkeypatch.setattr(QFileDialog, "exec_", lambda _self: True)
    monkeypatch.setattr(QFileDialog, "selectedFiles", lambda _self: [f"/videos/{name}"])
    gui.tab_analysis.btn_movie.click()
    assert gui.tab_analysis.media_file_name == f"/videos/{name}"
    assert messages == [tab_analysis.AVI_WARNING] * n_warnings
    assert len(filters) == 1
    offered = filters[0][filters[0].index("(") + 1:-1].lower().split()
    assert set(offered) == {"*.mp4", "*.mov", "*.avi"}


def test_results_from_an_old_resume_file_use_the_rate_of_the_video(gui, make_scorer, monkeypatch):
    scorer = make_scorer()
    scorer.save_sidecar()
    monkeypatch.setattr(scorer, "get_data", lambda: False)  # no behaviours defined any more
    monkeypatch.setattr(gui.tab_results, "_draw_all", lambda: None)
    gui.gui_data_interface.manual_scorer = scorer
    scorer.movie._movie_fps = 50.0  # unlike the rate in the resume file
    gui.tab_results._on_refresh()
    assert gui.tab_results._result.fps == 50.0


# ─────────────────────────────────────────────────────────────────
#  Reporting errors
# ─────────────────────────────────────────────────────────────────

def test_error_in_another_thread_is_logged_and_shown(qtbot, messages, monkeypatch, user_folder):
    reporter = ErrorReporter()
    monkeypatch.setattr("sys.excepthook", None)
    monkeypatch.setattr(threading, "excepthook", None)
    reporter.install()

    def fail():
        raise ValueError("scorer stopped")

    thread = threading.Thread(target=fail)
    thread.start()
    thread.join()
    assert messages == []  # a window may only be opened by the main thread
    qtbot.waitUntil(lambda: len(messages) == 1)
    assert "scorer stopped" in messages[0]
    assert "scorer stopped" in (user_folder / LOG_NAME).read_text(encoding="utf-8")


def test_second_error_waits_while_a_message_is_open(qtbot, monkeypatch):
    reporter, shown = ErrorReporter(), []

    def open_box(_parent, _title, text):
        shown.append(text)
        reporter.report(ValueError("second"))

    monkeypatch.setattr(QMessageBox, "critical", open_box)
    reporter.report(ValueError("first"))
    assert len(shown) == 1


def test_log_survives_a_closed_terminal_and_stays_small(monkeypatch, user_folder):
    terminal = io.StringIO()
    terminal.close()
    monkeypatch.setattr("sys.stderr", terminal)
    monkeypatch.setattr(error_report, "MAX_LOG_BYTES", 10)
    write_log("first")
    write_log("second")
    text = (user_folder / LOG_NAME).read_text(encoding="utf-8")
    assert "second" in text
    assert "first" not in text


def test_log_that_cannot_be_written_is_said(monkeypatch, user_folder):
    (user_folder / LOG_NAME).mkdir(parents=True)  # a folder in its place
    assert "could not be written" in write_log("anything")
