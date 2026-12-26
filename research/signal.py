"""Inspect IR signal without matching identities or writing frames."""

import configparser
from collections import Counter
from pathlib import Path
import resource
import time
import cv2
import numpy as np
from iris.tracking import MODEL
from research.trial import quality


def stretch(gray):
    low, high = np.percentile(gray[::4, ::4], [2, 98])
    if high - low < 4:
        return None
    return np.clip(
        (gray.astype(np.float32) - low) * (255 / (high - low)), 0, 255
    ).astype(np.uint8)


def main():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    cfg = configparser.ConfigParser()
    cfg.read("/etc/howdy/config.ini")
    dev = Path(cfg["video"]["device_path"]).resolve(strict=True)
    if (
        Path("/sys/class/video4linux") / dev.name / "device/interface"
    ).read_text().strip() != "Integrated IR Camera":
        raise SystemExit("Expected IR camera")
    net = cv2.FaceDetectorYN.create(MODEL, "", (320, 192), 0.70, 0.3, 100)
    cv2.setNumThreads(2)
    gamma = np.uint8((np.arange(256) / 255.0) ** 0.38 * 255)
    clahe = cv2.createCLAHE(2.0, (8, 8))
    cap = cv2.VideoCapture(str(dev), cv2.CAP_V4L2)
    summary = Counter()
    spans = []
    start = time.monotonic()
    try:
        while time.monotonic() - start < 5:
            ok, frame = cap.read()
            if not ok:
                break
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            summary["frames"] += 1
            summary[
                quality(clahe.apply(gray), cfg.getfloat("video", "dark_threshold"))
            ] += 1
            small = cv2.resize(gray, (320, 192), interpolation=cv2.INTER_AREA)
            spans.append(np.percentile(small, [2, 50, 98]))
            for name, img in [
                ("raw", small),
                ("gamma", cv2.LUT(small, gamma)),
                ("stretch", stretch(small)),
            ]:
                if img is None:
                    continue
                faces = net.detect(cv2.cvtColor(img, cv2.COLOR_GRAY2BGR))[1]
                if faces is not None and len(faces) == 1:
                    summary[name] += 1
    finally:
        cap.release()
    if not spans:
        raise SystemExit("No frames")
    print("Median luminance percentiles (2, 50, 98)", np.median(spans, axis=0))
    print(
        "Frames",
        summary["frames"],
        "dark",
        summary["dark"],
        "below bin",
        summary["black"],
        "usable",
        summary["usable"],
    )
    print("Single-face hits", {k: summary[k] for k in ["raw", "gamma", "stretch"]})


if __name__ == "__main__":
    main()
