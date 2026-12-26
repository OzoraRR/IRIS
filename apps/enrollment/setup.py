"""Guided IR setup. Only Howdy writes to its model store."""

import configparser
import json
import math
import time
from pathlib import Path
from statistics import median

import cv2
import dlib
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W

HOME = Path.home()
MODEL = Path("/etc/howdy/models/iris_demo.dat")
CFG = configparser.ConfigParser()
CFG.read("/etc/howdy/config.ini")
DEVICE = Path(CFG.get("video", "device_path", fallback="/dev/iris-unconfigured"))
NETWORK = HOME / ".config/eye-lock/models/yunet.onnx"
POSES = {
    "Left": "Turn a little to your left",
    "Right": "Turn a little to your right",
    "Up": "Lift your chin slightly",
    "Down": "Lower your chin slightly",
    "Near": "Move a little closer",
    "Far": "Lean back slightly",
}


def profiles():
    data = json.loads(MODEL.read_text())
    if not data or not all(p["data"] for p in data):
        raise ValueError("Missing baseline")
    return {p["label"]: int(p["id"]) for p in data}


def pose_ok(name, point, baseline):
    x, y, size = point
    if name == "Center":
        return abs(x) < 0.21 and 0.18 < y < 0.85
    dx, dy, ratio = x - baseline[0], y - baseline[1], size / baseline[2]
    if name in ("Near", "Far"):
        return (
            abs(dx) < 0.13
            and abs(dy) < 0.15
            and (ratio > 1.14 if name == "Near" else ratio < 0.87)
        )
    if not 0.77 < ratio < 1.25:
        return False
    if name in ("Left", "Right"):
        return 0.09 < dx * (1 if name == "Left" else -1) < 0.43 and abs(dy) < 0.19
    return 0.075 < dy * (1 if name == "Down" else -1) < 0.36 and abs(dx) < 0.16


class Setup(W.QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Eye Lock Setup")
        self.setMinimumWidth(540)
        self.setStyleSheet("""
        QWidget {background:#0c0c0e;color:#eee;font:15px 'Fira Sans'}
        QLabel#title {font-size:32px;font-weight:500}
        QLabel#muted {color:#b1b1ba;font-size:13px}
        QPushButton,QComboBox {border:1px solid #444;border-radius:9px;padding:12px}
        QPushButton#start {background:#ededed;color:#121212}
        QPushButton:disabled,QPushButton#start:disabled {background:#242426;color:#aaa}
        QProgressBar {background:#27272a;border:0;border-radius:3px}
        QProgressBar::chunk {background:#eee;border-radius:3px}""")
        outer = W.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        panel = W.QWidget()
        panel.setFixedWidth(540)
        outer.addWidget(panel, 0, C.Qt.AlignCenter)
        box = W.QVBoxLayout(panel)
        box.setContentsMargins(30, 26, 30, 26)
        box.setSpacing(14)

        def label(text, name=""):
            widget = W.QLabel(text)
            widget.setObjectName(name)
            widget.setAlignment(C.Qt.AlignCenter)
            box.addWidget(widget)
            return widget

        label("E Y E   L O C K     /     I R   S E T U P", "muted")
        self.title = label("Face enrollment", "title")
        self.view = label("Camera off")
        self.view.setFixedSize(480, 266)
        box.setAlignment(self.view, C.Qt.AlignCenter)
        self.view.setStyleSheet("background:#000;border-radius:14px;color:#aaa")
        self.status = label("Only your face should be visible.", "muted")
        self.status.setWordWrap(True)
        self.progress = W.QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        box.addWidget(self.progress)
        self.light = W.QPushButton("Screen light")
        self.light.setCheckable(True)
        self.light.setStyleSheet("QPushButton:checked {background:#eee;color:#111}")
        self.light.toggled.connect(self.light_changed)
        self.choices = W.QComboBox()
        box.addWidget(self.choices)
        self.count = label("", "muted")
        row = W.QHBoxLayout()
        box.addLayout(row)
        self.stop = W.QPushButton("Close")
        self.start = W.QPushButton("Calibrate")
        self.start.setObjectName("start")
        row.addWidget(self.stop)
        row.addWidget(self.light)
        row.addWidget(self.start, 2)
        self.stop.clicked.connect(self.cancel)
        self.start.clicked.connect(self.begin)
        self.clock = C.QTimer(self)
        self.clock.timeout.connect(self.frame)
        self.proc = C.QProcess(self)
        self.proc.finished.connect(self.done)
        self.proc.errorOccurred.connect(self.process_error)
        self.camera = None
        self.baseline = None
        self.detector = None
        self.saving = False
        self.refresh()

    def light_changed(self, on):
        if on:
            self.normalStyle = self.styleSheet()
            self.setObjectName("lightbox")
            self.setStyleSheet(
                self.normalStyle + " QWidget#lightbox {background:#f4f1e9}"
            )
            self.showFullScreen()
        else:
            self.showNormal()
            self.setStyleSheet(self.normalStyle)

    def refresh(self):
        self.choices.clear()
        try:
            self.existing = profiles()
        except (OSError, ValueError, KeyError, TypeError):
            self.status.setText(
                "Cannot verify Howdy profiles. No enrollment performed."
            )
            self.start.setEnabled(False)
            return
        for name, desc in POSES.items():
            if "EyeLock-" + name not in self.existing:
                self.choices.addItem(desc, name)
        n = len(POSES) - self.choices.count()
        self.count.setText(
            f"{n} of 6 optional poses added    ·    {len(self.existing)} Howdy profiles"
        )
        self.start.setEnabled(bool(self.choices.count()))
        self.start.setText("Start pose" if self.baseline else "Calibrate")
        if not self.choices.count():
            self.title.setText("Enrollment complete")
        self.choices.setEnabled(bool(self.baseline))

    def begin(self):
        self.name = self.choices.currentData() if self.baseline else "Center"
        self.title.setText(POSES.get(self.name, "Look straight ahead"))
        self.status.setText(
            "Keep still. Calibration does not save a profile."
            if not self.baseline
            else "Hold the pose. Howdy will enroll it automatically."
        )
        self.start.setEnabled(False)
        self.choices.setEnabled(False)
        self.stop.setText("Cancel")
        try:
            interface = (
                Path("/sys/class/video4linux")
                / DEVICE.resolve().name
                / "device/interface"
            )
            if interface.read_text().strip() != "Integrated IR Camera":
                return self.reset("Expected the integrated IR camera.")
            if self.detector is None:
                self.detector = cv2.FaceDetectorYN.create(
                    str(NETWORK), "", (320, 192), 0.65, 0.3, 100
                )
                self.check = dlib.get_frontal_face_detector()
                self.clahe = cv2.createCLAHE(2.0, (8, 8))
            self.camera = cv2.VideoCapture(str(DEVICE), cv2.CAP_V4L2)
            self.camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            if not self.camera.isOpened():
                return self.reset("Camera unavailable. Close other camera apps.")
        except (OSError, cv2.error, RuntimeError):
            return self.reset("Check the IR camera and YuNet installation.")
        self.samples = []
        self.deadline = time.monotonic() + 35
        self.clock.start(55)

    def reset(self, text):
        self.clock.stop()
        if self.camera is not None:
            self.camera.release()
            self.camera = None
        self.view.setText("Camera off")
        self.status.setText(text)
        self.progress.setValue(0)
        self.stop.setText("Close")
        self.stop.setEnabled(True)
        self.title.setText("Face enrollment")
        self.refresh()

    def pause(self, msg):
        self.samples.clear()
        self.progress.setValue(0)
        self.status.setText(msg)

    def frame(self):
        if time.monotonic() > self.deadline:
            return self.reset("Timed out. Try again in better light.")
        try:
            ok, img = self.camera.read()
            if not ok:
                return self.reset("Camera unavailable. Retry.")
            gray = self.clahe.apply(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))
            mirror = cv2.flip(gray, 1)
            q = G.QImage(
                mirror.data,
                mirror.shape[1],
                mirror.shape[0],
                mirror.strides[0],
                G.QImage.Format_Grayscale8,
            )
            self.view.setPixmap(
                G.QPixmap.fromImage(q).scaled(
                    self.view.size(), C.Qt.KeepAspectRatio, C.Qt.SmoothTransformation
                )
            )
            if (gray < 32).mean() * 100 > CFG.getfloat("video", "dark_threshold"):
                return self.pause("Too dark. Add light or try Screen light.")
            small = cv2.resize(gray, (320, 192))
            faces = self.detector.detect(cv2.cvtColor(small, cv2.COLOR_GRAY2BGR))[1]
            if faces is None:
                return self.pause("Move into view and face the camera.")
            if len(faces) != 1:
                return self.reset("Multiple faces detected. Retry alone.")
            x, y, w, h, a, b, c, d, n, m, u, v, r, s = map(float, faces[0][:14])
            span = math.hypot(c - a, d - b)
            if (
                min(x, y, 320 - x - w, 192 - y - h) < 1
                or span < 22
                or abs(d - b) > 0.26 * span
                or v + s - b - d < 20
            ):
                return self.pause("Keep your whole face in view and your head level.")
            pos = ((n - (a + c) / 2) / span, (2 * m - b - d) / (v + s - b - d), span)
            if not pose_ok(self.name, pos, self.baseline):
                return self.pause("Adjust gently until the bar starts filling.")
            if self.samples and math.dist(pos[:2], self.samples[0][:2]) > 0.085:
                self.samples.clear()
            self.samples.append(pos)
            self.progress.setValue(min(100, len(self.samples) * 100 // 15))
            self.status.setText("Hold still…")
            if len(self.samples) < 15:
                return
            detected = self.check(gray, 1)
            if len(detected) != 1:
                return self.reset("Howdy needs one clear face. Try a smaller angle.")
            if self.name == "Center":
                self.baseline = tuple(map(median, zip(*self.samples)))
                return self.reset("Ready. Choose a pose, then press Start pose.")
            self.clock.stop()
            self.camera.release()
            self.camera = None
            self.view.setText("Keep holding this pose")
            self.status.setText("Howdy is taking a new IR sample…")
            self.saving = True
            self.stop.setEnabled(False)
            self.label = "EyeLock-" + self.name
            self.proc.start(
                "/usr/bin/sudo",
                ["-n", "/usr/bin/howdy", "-U", "iris_demo", "-y", "add", self.label],
            )
        except (cv2.error, RuntimeError, ValueError):
            self.reset("Camera processing failed. Retry.")

    def process_error(self, err):
        if err == C.QProcess.FailedToStart:
            self.saving = False
            self.reset("Cannot start Howdy. Reopen Setup from the launcher.")

    def done(self, code, status):
        self.saving = False
        output = bytes(self.proc.readAllStandardError()) + bytes(
            self.proc.readAllStandardOutput()
        )
        self.reset(
            "Capture failed. Retry with a smaller angle or relaunch to authorize."
        )
        if code == 0 and self.label in self.existing:
            self.status.setText(
                f"Saved {self.name} as Howdy profile #{self.existing[self.label]}."
            )
        elif b"sudo:" in output:
            self.status.setText("Admin authorization expired. Reopen Setup.")

    def cancel(self):
        if self.clock.isActive():
            self.reset("Cancelled. No profile added.")
        elif not self.saving:
            self.close()

    def closeEvent(self, event):
        if self.saving:
            event.ignore()
            return
        self.clock.stop()
        if self.camera is not None:
            self.camera.release()
        event.accept()


if __name__ == "__main__":
    cv2.setNumThreads(2)
    app = W.QApplication([])
    lock = C.QLockFile(
        str(Path("/run/user") / str(__import__("os").getuid()) / "eye-lock-setup.lock")
    )
    if not lock.tryLock(0):
        raise SystemExit("Setup is already open.")
    win = Setup()
    win.show()
    app.exec()
