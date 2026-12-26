"""Monitor only our own QuickShell child. Exit 42 means PAM released the lock."""

import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time


def supervise(command, runtime, timeout=15):
    with tempfile.TemporaryDirectory(prefix="eye-lock-", dir=runtime) as folder:
        beat = Path(folder) / "heartbeat"
        request = Path(runtime) / "eye-lock-recover"
        request.unlink(missing_ok=True)
        beat.touch()
        child = subprocess.Popen(
            command,
            start_new_session=True,
            env=dict(os.environ, EYE_HEARTBEAT=str(beat)),
        )
        last = tick = time.monotonic()
        stamp = beat.stat().st_mtime_ns
        while True:
            try:
                return child.wait(timeout=1)
            except subprocess.TimeoutExpired:
                pass
            now = time.monotonic()
            current = beat.stat().st_mtime_ns
            # Allow time to recover if the user slice was frozen for sleep.
            if current != stamp or now - tick > 3:
                last = now
            tick, stamp = now, current
            manual = request.exists()
            if manual or now - last > timeout:
                print(
                    "Manual recovery" if manual else "UI heartbeat timed out",
                    flush=True,
                )
                request.unlink(missing_ok=True)
                if child.poll() is None:
                    # A dead client leaves the Wayland session locked. Hyprlock
                    # takes over via Hyprland's allow_session_lock_restore.
                    try:
                        os.killpg(child.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                return child.wait()


if __name__ == "__main__":
    sys.exit(supervise(sys.argv[1:], os.environ["XDG_RUNTIME_DIR"]))
