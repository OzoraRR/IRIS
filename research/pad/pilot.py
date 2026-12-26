"""Guided offline PAD check. Does not identify people or grant access."""

import argparse, os, resource, time
from pathlib import Path
import cv2
import numpy as np
from .features import Extractor
from .model import load, predict


def decision(values, cut):
    if len(values) != 7:
        return "unscored"
    return "live" if float(np.median(values)) >= cut else "attack"


def run(media):
    from PySide6.QtWidgets import QApplication, QLabel
    from PySide6.QtCore import Qt

    if (
        Path("/sys/class/video4linux/video0/device/interface").read_text().strip()
        != "Integrated Camera"
    ):
        raise SystemExit("Expected integrated RGB camera")
    model = load()
    extractor = Extractor()
    app = QApplication([])
    panel = QLabel()
    panel.setWindowTitle("IRIS • Liveness research")
    panel.setStyleSheet("background:#171b1e;color:#f2f5f3;font-size:25px")
    panel.setAlignment(Qt.AlignCenter)
    advance = False

    def key(e):
        nonlocal advance
        if e.key() == Qt.Key_Escape:
            panel.close()
        elif e.key() == Qt.Key_Space and not e.isAutoRepeat():
            advance = True

    panel.keyPressEvent = key
    panel.showFullScreen()

    def pump(text):
        panel.setText(text + "\n\nEsc to stop")
        app.processEvents()
        if not panel.isVisible():
            raise SystemExit("Cancelled")

    modes = [("live", "Your live face only")]
    if media:
        modes.extend(
            [
                ("photo", "Only your own photo on a second device"),
                ("video", "Only your own video on a second device"),
            ]
        )
    for mode, prompt in modes:
        title = "IRIS    /    " + mode.upper() + "\n\n" + prompt
        advance = False
        deadline = time.monotonic() + 90
        while not advance:
            pump(title + "\n\nPress SPACE when ready")
            if time.monotonic() > deadline:
                raise SystemExit("Timed out")
            time.sleep(0.03)
        cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
        try:
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 360)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            for attempt in range(3):
                scores = []
                start = time.monotonic()
                next_frame = start + 1
                while len(scores) < 7 and time.monotonic() - start < 4.5:
                    pump(
                        title
                        + f"\n\nTrial {attempt + 1} / 3     ·     Samples {len(scores)} / 7"
                    )
                    ok, frame = cap.read()
                    if not ok:
                        raise SystemExit("Camera unavailable")
                    if time.monotonic() < next_frame:
                        continue
                    next_frame = time.monotonic() + 0.15
                    vec = extractor(frame)
                    if vec is not None:
                        scores.append(float(predict(vec[None], model)[0]))
                print(
                    mode, attempt + 1, decision(scores, float(model["cut"])), flush=True
                )
        finally:
            cap.release()
    panel.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--camera", action="store_true", required=True)
    p.add_argument(
        "--media",
        action="store_true",
        help="Include separate photo and video prompts for your own media",
    )
    args = p.parse_args()
    if os.geteuid() == 0:
        raise SystemExit("Run without sudo")
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    cv2.setNumThreads(2)
    run(args.media)
