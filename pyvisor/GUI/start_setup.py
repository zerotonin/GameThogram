"""What must happen before the other modules are imported; import this one first."""
from __future__ import annotations

import faulthandler
import os
import sys

SELF_TEST_LIMIT_S = 120

# Matplotlib looks for the fonts of the computer when it is imported: in the
# built program at every start, and on macOS without a time limit. The plots
# only use the font that comes with Matplotlib.
os.environ.setdefault("MPL_IGNORE_SYSTEM_FONTS", "1")

# A self-test that hangs says where, also when it hangs in an import.
if "--self-test" in sys.argv and sys.stderr is not None:
    faulthandler.dump_traceback_later(SELF_TEST_LIMIT_S, exit=True)
