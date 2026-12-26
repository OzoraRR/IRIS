"""SDDM X11 adapter for the existing in-memory YuNet tracker."""

import os
import runpy
import subprocess
from pathlib import Path


def awake():
    try:
        lid = Path("/proc/acpi/button/lid/LID0/state")
        if lid.exists() and "closed" in lid.read_text():
            return False
        out = subprocess.check_output(
            ["/usr/bin/xset", "q"], timeout=1, env=dict(os.environ, LC_ALL="C")
        )
        return not any(
            s in out
            for s in (
                b"Monitor is Off",
                b"Monitor is in Standby",
                b"Monitor is in Suspend",
            )
        )
    except (OSError, subprocess.SubprocessError):
        return False


if __name__ == "__main__":
    tracker = runpy.run_path(str(Path(__file__).with_name("track.py")))
    tracker["main"].__globals__["awake"] = awake
    tracker["main"]()
