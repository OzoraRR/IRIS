"""Local RGB verification pilot. Never call PAM or export images or vectors."""

import argparse, hashlib, json, os, resource, time
from pathlib import Path
import cv2
import numpy as np
from iris.tracking import MODEL
from research.trial import region

WEIGHTS = {
    "ArcFace": (
        "arcface.onnx",
        "4c06341c33c2ca1f86781dab0e829f88ad5b64be9fba56e56bc9ebdefc619e43",
    ),
    "AdaFace": (
        "adaface.onnx",
        "a3c1b24e4271c98526d7b840c9d18e57ee281c6782675ace3e09e79dcedd98e8",
    ),
}
TARGET = np.float32(
    [
        [38.2946, 51.6963],
        [73.5318, 51.5014],
        [56.0252, 71.7366],
        [41.5493, 92.3655],
        [70.7299, 92.2041],
    ]
)
POSES = [
    ("reference", "Look straight ahead"),
    ("left", "Turn slightly to your left"),
    ("right", "Turn slightly to your right"),
    ("up", "Lift your chin slightly"),
    ("down", "Lower your chin slightly"),
    ("far", "Lean back a little"),
    ("near", "Move a little closer"),
    ("front", "Look straight ahead again"),
]


def normalize(v):
    n = np.linalg.norm(v)
    if not np.isfinite(n) or n < 1e-8:
        raise ValueError("Invalid descriptor")
    return v / n


def align(frame, points):
    matrix, _ = cv2.estimateAffinePartial2D(
        np.float32(points), TARGET, method=cv2.LMEDS
    )
    if matrix is None or not np.isfinite(matrix).all():
        raise ValueError("Invalid landmarks")
    return cv2.warpAffine(frame, matrix, (112, 112))


def prepare(crop, name):
    image = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB) if name == "ArcFace" else crop
    return np.ascontiguousarray(
        ((image.astype(np.float32) - 127.5) / 127.5).transpose(2, 0, 1)[None]
    )


class Models:
    def __init__(self):
        import dlib, onnxruntime as ort

        self.dlib = dlib
        self.det = cv2.FaceDetectorYN.create(MODEL, "", (320, 192), 0.70, 0.3, 100)
        self.pose = dlib.shape_predictor(
            "/usr/share/dlib-data/shape_predictor_5_face_landmarks.dat"
        )
        self.resnet = dlib.face_recognition_model_v1(
            "/usr/share/dlib-data/dlib_face_recognition_resnet_model_v1.dat"
        )
        self.sessions = {}
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 3
        opts.inter_op_num_threads = 1
        opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
        for name, (filename, digest) in WEIGHTS.items():
            path = Path.home() / ".cache/iris/models" / filename
            with path.open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                    raise ValueError(f"Unexpected weights for {name}")
            self.sessions[name] = ort.InferenceSession(
                str(path), sess_options=opts, providers=["CPUExecutionProvider"]
            )

    def encode(self, name, frame, rect, points):
        if name == "Dlib":
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            shape = self.pose(rgb, self.dlib.rectangle(*rect))
            result = np.asarray(self.resnet.compute_face_descriptor(rgb, shape, 1))
        else:
            inp = prepare(align(frame, points), name)
            model = self.sessions[name]
            result = model.run(None, {model.get_inputs()[0].name: inp})[0].reshape(-1)
        if result.size != (128 if name == "Dlib" else 512):
            raise ValueError("Unexpected output size")
        return normalize(result)

    def sample(self, frame, index, *, skip_multiple=False):
        h, w = frame.shape[:2]
        faces = self.det.detect(
            cv2.resize(frame, (320, 192), interpolation=cv2.INTER_AREA)
        )[1]
        if faces is None or len(faces) == 0:
            return None
        if len(faces) > 1:
            if skip_multiple:
                return None
            raise SystemExit("Multiple faces detected. Retry alone.")
        rect = region(faces[0], w, h)
        if rect is None:
            return None
        points = faces[0][4:14].reshape(5, 2) * [w / 320, h / 192]
        names = ["Dlib", "ArcFace", "AdaFace"]
        shift = index % 3
        result = {}
        for name in names[shift:] + names[:shift]:
            start = time.perf_counter()
            vec = self.encode(name, frame, rect, points)
            result[name] = (vec, 1000 * (time.perf_counter() - start))
        return result


def metrics(scores, ms):
    if not scores:
        return {"samples": 0}
    return dict(
        samples=len(scores),
        cosine_p10=round(float(np.percentile(scores, 10)), 3),
        cosine_median=round(float(np.median(scores)), 3),
        median_ms=round(float(np.median(ms)), 1),
        p95_ms=round(float(np.percentile(ms, 95)), 1),
    )


def run(models):
    from PySide6.QtWidgets import QApplication, QLabel
    from PySide6.QtCore import Qt

    app = QApplication([])
    panel = QLabel()
    panel.setWindowTitle("IRIS • RGB evaluation")
    panel.setAlignment(Qt.AlignCenter)
    panel.setStyleSheet("background:#202326;color:#f2f4f3;font:28px sans-serif")
    panel.showFullScreen()

    def key(e):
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
        raise SystemExit("Expected integrated RGB camera")
    cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 360)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    totals = {k: ([], []) for k in ["Dlib", *WEIGHTS]}
    report = {}
    try:
        for step, (pose, hint) in enumerate(POSES):
            title = f"IRIS   /   {step + 1} of {len(POSES)}\n\n{hint}"
            start = time.monotonic()
            samples = []
            while len(samples) < 5 and time.monotonic() - start < 4.7:
                waiting = time.monotonic() - start < 1.6
                pump(
                    title
                    + (
                        "\n\nGet ready"
                        if waiting
                        else f"\n\nHold still   {len(samples)}/5"
                    )
                    + "\n\nEsc to stop"
                )
                ok, frame = cap.read()
                if not ok:
                    raise SystemExit("Camera unavailable")
                if waiting:
                    continue
                sample = models.sample(frame, step * 5 + len(samples))
                if sample:
                    samples.append(sample)
                time.sleep(0.065)
            if step == 0:
                if len(samples) < 5:
                    raise SystemExit(
                        "Reference incomplete. Add light or face the camera."
                    )
                refs = {
                    name: normalize(np.mean([s[name][0] for s in samples], axis=0))
                    for name in totals
                }
                continue
            report[pose] = {}
            for name, (scores, times) in totals.items():
                values = [float(s[name][0] @ refs[name]) for s in samples]
                durations = [s[name][1] for s in samples]
                scores.extend(values)
                times.extend(durations)
                report[pose][name] = metrics(values, durations)
    finally:
        cap.release()
        panel.close()
    print(json.dumps(report))
    print(json.dumps({k: metrics(*v) for k, v in totals.items()}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--camera", action="store_true", help="Opt in to a local RGB test"
    )
    args = parser.parse_args()
    if os.geteuid() == 0:
        raise SystemExit("Use a non-root desktop account")
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    cv2.setNumThreads(2)
    models = Models()
    if args.camera:
        run(models)
    else:
        for name in ["Dlib", *models.sessions]:
            print(
                name,
                models.encode(
                    name,
                    np.full((112, 112, 3), 128, np.uint8),
                    (8, 8, 104, 104),
                    TARGET,
                ).shape,
            )
