"""PyInstaller recipe of the hardware test. Run: pyinstaller spikes/spike.spec"""

import sys
from pathlib import Path

HERE = Path(SPECPATH)
NAME = "GameThogram-Test"

analysis = Analysis(
    [str(HERE / "app.py")],
    pathex=[str(HERE), str(HERE.parent / "scripts")],
    datas=[(str(HERE / "clips"), "clips")],
    excludes=["tkinter", "PIL", "matplotlib"],
)
program = EXE(
    PYZ(analysis.pure),
    analysis.scripts,
    exclude_binaries=True,
    name=NAME,
    console=False,
    disable_windowed_traceback=True,  # no message box that nobody answers in CI
    upx=False,
)
folder = COLLECT(program, analysis.binaries, analysis.datas, name=NAME, upx=False)
if sys.platform == "darwin":
    BUNDLE(
        folder,
        name=f"{NAME}.app",
        bundle_identifier="org.gamethogram.test",
        info_plist={
            "NSHighResolutionCapable": True,
            # SDL may look for gamepads over Bluetooth; without this text macOS ends the program.
            "NSBluetoothAlwaysUsageDescription": "To find your gamepad.",
        },
    )
