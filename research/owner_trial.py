"""Single-participant RGB test. Keep references and results in memory."""

import argparse, json, os, resource, time
from pathlib import Path
import cv2
from research.verification import NAMES, Models


def evaluate_attempt(ref, probe, cuts):
    if probe is None:
        return None
    return {
        name: bool(
            float(ref[name][0].astype("float64") @ probe[name][0].astype("float64"))
            >= cuts[name]
        )
        for name in NAMES
    }


def run(models, cuts, first, media=False):
    from PySide6.QtWidgets import QApplication, QLabel
    from PySide6.QtCore import Qt

    app = QApplication([])
    panel = QLabel()
    panel.setAlignment(Qt.AlignCenter)
    panel.setWindowTitle("IRIS • Phase 4")
    panel.showFullScreen()

    advance = False

    def key(e):
        nonlocal advance
        if e.key() == Qt.Key_Space and not e.isAutoRepeat():
            advance = True
        if e.key() == Qt.Key_Escape:
            panel.close()

    panel.keyPressEvent = key

    def pump(text):
        panel.setText(text)
        app.processEvents()
        if not panel.isVisible():
            raise SystemExit("Cancelled")

    if (
        Path("/sys/class/video4linux/video0/device/interface").read_text().strip()
        != "Integrated Camera"
    ):
        raise SystemExit("Unexpected camera")
    cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 360)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    tones = {
        "reference": ("#34383a", "#fff"),
        "light": ("#edece7", "#111"),
        "dark": ("#101012", "#eee"),
    }
    order = [first, "dark" if first == "light" else "light"]
    poses = [
        "Look straight ahead",
        "Turn slightly left",
        "Turn slightly right",
        "Lift chin slightly",
        "Lower chin slightly",
    ]
    steps = [("reference", poses[0])] + [(mode, p) for mode in order for p in poses]
    if media:
        order = ["photo", "video"]
        tones.update({key: tones["reference"] for key in order})
        steps = [("reference", "Your live face only")] + [
            (key, f"Only your own {key} on the second device • {n + 1}/3")
            for key in order
            for n in range(3)
        ]
    reports = []
    try:
        for i, (mode, pose) in enumerate(steps):
            bg, fg = tones[mode]
            panel.setStyleSheet(f"background:{bg};color:{fg};font-size:26px")
            title = (
                f"IRIS    /    {i + 1} of {len(steps)}    /    {mode.upper()}\n\n{pose}"
            )
            if media and (i == 0 or mode != steps[i - 1][0]):
                advance = False
                until = time.monotonic() + 75
                while not advance:
                    pump(title + "\n\nPress SPACE when ready    ·    Esc to cancel")
                    if time.monotonic() > until:
                        raise SystemExit("Timed out")
                    time.sleep(0.03)
            start = time.monotonic()
            sample = None
            while time.monotonic() - start < 3.5:
                ready = time.monotonic() - start >= 2
                pump(
                    title
                    + ("\n\nHold still" if ready else "\n\nGet ready")
                    + "    ·    Esc to stop"
                )
                ok, frame = cap.read()
                if not ok:
                    raise SystemExit("Camera unavailable")
                if ready:
                    sample = models.sample(frame, i)
                    if sample is not None:
                        break
            if i == 0:
                if sample is None:
                    raise SystemExit(
                        "Reference unavailable. Retry alone with more light."
                    )
                ref = sample
            else:
                reports.append((mode, pose, evaluate_attempt(ref, sample, cuts)))
    finally:
        cap.release()
        panel.close()
    for mode in order:
        rows = [row for m, _, row in reports if mode == m and row is not None]
        print(mode, "scored", len(rows), "of", 3 if media else 5)
        for name in NAMES:
            print(name, "accepted", sum(r[name] for r in rows), "of", len(rows))
    print("Misses by prompt")
    for mode, pose, row in reports:
        if row is None:
            print(mode, pose, "No acquisition")
        elif not all(row.values()):
            print(mode, pose, [n for n in NAMES if not row[n]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera", action="store_true", required=True)
    parser.add_argument("--first", choices=["light", "dark"], default="dark")
    parser.add_argument(
        "--media",
        action="store_true",
        help="Isolated check using only your own photo and video",
    )
    args = parser.parse_args()
    if os.geteuid() == 0:
        raise SystemExit("Run without sudo")
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    cv2.setNumThreads(2)
    data = json.loads(Path(__file__).with_name("lfw-pilot.json").read_text())
    if data["protocol"] != "iris-lfw-v1":
        raise SystemExit("Unexpected protocol")
    run(
        Models(),
        {name: data["models"][name]["threshold"] for name in NAMES},
        args.first,
        args.media,
    )
