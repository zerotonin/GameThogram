import os
from pathlib import Path
import shutil
import sys
import tempfile

import pyvisor.GUI.start_setup  # noqa: F401  first: it prepares the imports below

from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QIcon

from gamethogram.constants import APP_NAME, WINDOWS_APP_ID

from pyvisor.GUI.error_report import ErrorReporter
from pyvisor.GUI.main_gui import MovScoreGUI
from pyvisor.GUI.self_test import run_self_test
from pyvisor.paths import ensure_tmp_icon_dir, ensure_user_data_dir
from pyvisor.resources import resource_path


def reset_directory(directory: Path) -> None:
    """Remove all contents from *directory* while keeping it available."""
    if directory.exists():
        shutil.rmtree(directory)
    directory.mkdir(parents=True, exist_ok=True)


def main():
    is_self_test = "--self-test" in sys.argv
    if is_self_test and "GAMETHOGRAM_DATA_DIR" not in os.environ:
        os.environ["GAMETHOGRAM_DATA_DIR"] = tempfile.mkdtemp(prefix="gamethogram-self-test-")

    set_windows_app_id()
    app = QApplication(sys.argv)
    reporter = ErrorReporter(show_messages=not is_self_test)
    reporter.install()
    try:
        code = _run(app, is_self_test)
    except Exception as exc:
        reporter.report(exc)
        code = 1
    sys.exit(code)


def set_windows_app_id() -> None:
    """Give GameThogram its own taskbar button and icon on Windows (before any window)."""
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(WINDOWS_APP_ID)


def configure_app(app: QApplication) -> None:
    """The icon as the system shows it: window, taskbar, dock.

    Wayland desktops take the taskbar icon from the desktop entry of this
    name (gamethogram-desktop-entry); X11, Windows and macOS use the window icon.
    """
    app.setDesktopFileName(APP_NAME)
    app.setWindowIcon(QIcon(str(resource_path('gamethogram_logo.png'))))


def _run(app: QApplication, is_self_test: bool) -> int:
    """Open the main window and return the exit code once it is closed."""
    ensure_user_data_dir()
    tmp_icon_dir = ensure_tmp_icon_dir()
    reset_directory(tmp_icon_dir)

    configure_app(app)

    # ── Global dark theme ────────────────────────────────────────
    app.setStyleSheet("""
        QWidget {
            background-color: #3c3f41;
            color: #d4d4d4;
            font-size: 12px;
        }
        QTabWidget::pane { border: 1px solid #555; }
        QTabBar::tab {
            background: #484b4d; color: #ccc;
            padding: 6px 14px; margin-right: 2px;
            border: 1px solid #555; border-bottom: none;
            border-top-left-radius: 4px; border-top-right-radius: 4px;
        }
        QTabBar::tab:selected {
            background: #3c3f41; color: #fff; font-weight: bold;
        }
        QPushButton {
            background: #505356; color: #e0e0e0;
            border: 1px solid #666; border-radius: 3px;
            padding: 4px 10px;
        }
        QPushButton:hover { background: #5a5d60; }
        QPushButton:pressed { background: #656870; }
        QComboBox {
            background: #505356; color: #e0e0e0;
            border: 1px solid #666; border-radius: 3px;
            padding: 3px 8px;
        }
        QComboBox QAbstractItemView {
            background: #484b4d; color: #e0e0e0;
            selection-background-color: #5a5d60;
        }
        QLabel { background: transparent; }
        QLineEdit {
            background: #484b4d; color: #e0e0e0;
            border: 1px solid #666; border-radius: 2px;
            padding: 2px 4px;
        }
        QCheckBox { background: transparent; spacing: 6px; color: #d4d4d4; }
        QCheckBox::indicator {
            width: 18px; height: 18px;
            border: 2px solid #888; border-radius: 3px;
            background: #555;
        }
        QCheckBox::indicator:unchecked:hover {
            border-color: #aaa;
            background: #606060;
        }
        QCheckBox::indicator:checked {
            background: #5a9bd5;
            border-color: #4a8bc5;
        }
        QCheckBox::indicator:checked:hover {
            background: #6aabee;
            border-color: #5a9bd5;
        }
        QSpinBox {
            background: #484b4d; color: #e0e0e0;
            border: 1px solid #666;
        }
        QGroupBox {
            border: 1px solid #666; border-radius: 4px;
            margin-top: 8px; padding-top: 14px;
            color: #ccc; font-weight: bold;
        }
        QGroupBox::title { subcontrol-origin: margin; left: 10px; }
        QScrollArea { border: none; background: transparent; }
        QFrame { border-color: #666; }
    """)

    def _cleanup_tmp_icons() -> None:
        reset_directory(tmp_icon_dir)

    app.aboutToQuit.connect(_cleanup_tmp_icons)

    gui = MovScoreGUI()
    gui.show()

    code = run_self_test(app, gui) if is_self_test else app.exec_()
    _cleanup_tmp_icons()
    return code


if __name__ == "__main__":
    main()
