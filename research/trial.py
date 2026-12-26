"""Opt-in IR experiment. No PAM calls, account changes or raw data output."""

import argparse, configparser, json, os, pwd, resource, secrets, time
from collections import Counter
from pathlib import Path
import cv2
import numpy as np
from iris.tracking import MODEL


def quality(gray, limit):
    dark = float(np.mean(gray < 32) * 100)
    if dark == 100:
        return "black"
    if dark > limit:
        return "dark"
    return "usable"


def region(face, w, h):
    x, y, bw, bh = map(float, face[:4])
    if not np.isfinite([x, y, bw, bh]).all() or min(bw, bh) < 24:
        return None
    cx, cy = (x + bw * 0.5) * w / 320, (y + bh * 0.59) * h / 192
    r = (bw * w / 320 + bh * h / 192) * 0.25
    a, b = max(0, round(cx - r)), max(0, round(cy - r))
    c, d = min(w - 1, round(cx + r)), min(h - 1, round(cy + r))
    return (a, b, c, d) if a < c and b < d else None


def outcome(counts):
    if counts["matched"]:
        return "matched"
    if counts["encoded"]:
        return "no_match"
    if counts["usable"]:
        return "no_single_face"
    if counts["dark"]:
        return "dark"
    if counts["black"]:
        return "black"
    return "capture_error"


class Experiment:
    def __init__(self):
        import dlib

        self.dlib = dlib
        cfg = configparser.ConfigParser()
        cfg.read("/etc/howdy/config.ini")
        self.cfg = v = cfg["video"]
        if v.getint("rotate") or cfg.getboolean("core", "use_cnn"):
            raise SystemExit("Requires the unrotated IR reference setup.")
        dev = Path(v["device_path"]).resolve(strict=True)
        interface = Path("/sys/class/video4linux") / dev.name / "device/interface"
        if interface.read_text().strip() != "Integrated IR Camera":
            raise SystemExit("Unexpected camera")
        self.device = str(dev)
        user = pwd.getpwuid(os.getuid()).pw_name
        profiles = json.loads((Path("/etc/howdy/models") / (user + ".dat")).read_text())
        self.refs = np.array([row for p in profiles for row in p["data"]])
        if self.refs.ndim != 2 or self.refs.shape[1] != 128:
            raise SystemExit("Missing Howdy profiles")
        self.net = cv2.FaceDetectorYN.create(MODEL, "", (320, 192), 0.70, 0.3, 100)
        self.stock = dlib.get_frontal_face_detector()
        self.pose = dlib.shape_predictor(
            "/usr/share/dlib-data/shape_predictor_5_face_landmarks.dat"
        )
        self.encoder = dlib.face_recognition_model_v1(
            "/usr/share/dlib-data/dlib_face_recognition_resnet_model_v1.dat"
        )
        self.clahe = cv2.createCLAHE(2.0, (8, 8))

    def run(self, pump):
        counts = Counter()
        start = time.monotonic()
        cam = cv2.VideoCapture(self.device, cv2.CAP_V4L2)
        try:
            while time.monotonic() - start < self.cfg.getfloat("timeout"):
                pump()
                ok, image = cam.read()
                if not ok:
                    break
                gray = self.clahe.apply(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY))
                stage = quality(gray, self.cfg.getfloat("dark_threshold"))
                counts[stage] += 1
                if stage != "usable":
                    continue
                scale = self.cfg.getfloat("max_height") / image.shape[0] or 1
                image, gray = [
                    cv2.resize(
                        x, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA
                    )
                    for x in (image, gray)
                ]
                faces = self.net.detect(
                    cv2.resize(image, (320, 192), interpolation=cv2.INTER_AREA)
                )[1]
                if faces is None or not len(faces):
                    rects = self.stock(gray, 1)
                    if len(rects) != 1:
                        continue
                    rect = rects[0]
                    counts["fallback"] += 1
                elif len(faces) == 1:
                    box = region(faces[0], image.shape[1], image.shape[0])
                    if box is None:
                        continue
                    rect = self.dlib.rectangle(*box)
                    counts["yunet"] += 1
                else:
                    counts["multiple"] += 1
                    continue
                desc = self.encoder.compute_face_descriptor(
                    image, self.pose(image, rect), 1
                )
                counts["encoded"] += 1
                distance = np.linalg.norm(self.refs - np.array(desc), axis=1).min()
                if 0 < distance < self.cfg.getfloat("certainty") / 10:
                    counts["matched"] += 1
                    break
        finally:
            cam.release()
        return dict(
            result=outcome(counts),
            elapsed_ms=round(1000 * (time.monotonic() - start)),
            counts=dict(counts),
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first", choices=["dark", "light"], default="dark")
    parser.add_argument(
        "--pose",
        choices=["front", "left", "right", "up", "down", "near", "far"],
        default="front",
    )
    args = parser.parse_args()
    if os.geteuid() == 0:
        raise SystemExit("Run as your own desktop account")
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    from PySide6.QtWidgets import QApplication, QLabel
    from PySide6.QtCore import Qt

    app = QApplication([])
    cv2.setNumThreads(2)
    exp = Experiment()
    panel = QLabel()
    panel.setAlignment(Qt.AlignCenter)
    panel.setWindowTitle("IRIS • Evaluation")

    def pump():
        app.processEvents()
        if not panel.isVisible():
            raise SystemExit("Cancelled")

    def key(e):
        if e.key() == Qt.Key_Escape:
            panel.close()

    panel.keyPressEvent = key
    rows = []
    for mode in [args.first, "light" if args.first == "dark" else "dark"]:
        bg, fg = ("#eeeae2", "#222") if mode == "light" else ("#101012", "#aaa")
        panel.setStyleSheet(f"background:{bg};color:{fg};font-size:22px")
        panel.setText(
            "IRIS    /    " + args.pose.upper() + "\n\nHold still    ·    Esc to cancel"
        )
        panel.showFullScreen()
        end = time.monotonic() + 1.4
        while time.monotonic() < end:
            pump()
            time.sleep(0.025)
        rows.append(dict(screen=mode, **exp.run(pump)))
    panel.close()
    folder = Path.home() / ".local/state/iris/evaluation"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / (secrets.token_hex(8) + ".json")
    report = dict(pose=args.pose, attempts=rows)
    with os.fdopen(
        os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w"
    ) as fp:
        json.dump(report, fp)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
