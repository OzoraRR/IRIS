"""Paired RGB/IR diagnostics. No identity matching or media export."""

import argparse
import configparser
import json
from pathlib import Path
import resource
import time

import cv2
import numpy as np

from iris.tracking import MODEL
from research.trial import quality


def summarize(rows):
    if not rows:
        raise ValueError("No frames captured")
    levels = np.median([r["levels"] for r in rows], axis=0)
    return dict(
        frames=len(rows),
        median=round(float(levels[1]), 1),
        contrast=round(
            float(np.median([r["levels"][2] - r["levels"][0] for r in rows])), 1
        ),
        **{
            key: sum(int(r[key]) for r in rows)
            for key in ("gate", "raw", "gamma", "clahe")
        },
    )


def inspect(frame, net, lut, enhance, threshold):
    if frame.shape != (360, 640, 3):
        raise ValueError(f"Expected 640x360 BGR, got {frame.shape}")
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    equalized = enhance.apply(gray)
    result = dict(
        levels=np.percentile(gray[::4, ::4], [2, 50, 98]),
        gate=quality(equalized, threshold) == "usable",
    )
    for label, image in (
        ("raw", gray),
        ("gamma", cv2.LUT(gray, lut)),
        ("clahe", equalized),
    ):
        img = cv2.resize(image, (320, 192), interpolation=cv2.INTER_AREA)
        faces = net.detect(cv2.cvtColor(img, cv2.COLOR_GRAY2BGR))[1]
        result[label] = faces is not None and len(faces) == 1
    return result


def capture(device, n, *args):
    cap = cv2.VideoCapture(str(device), cv2.CAP_V4L2)
    try:
        if not cap.isOpened():
            raise RuntimeError(f"Cannot open {device}")
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 360)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        rows = []
        start = time.monotonic()
        while len(rows) < n:
            ok, frame = cap.read()
            if not ok or time.monotonic() - start > 12:
                raise RuntimeError("Incomplete capture")
            if time.monotonic() - start >= 0.85:
                rows.append(inspect(frame, *args))
        return rows
    finally:
        cap.release()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first", choices=["rgb", "ir"], default="rgb")
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    cfg = configparser.ConfigParser()
    cfg.read("/etc/howdy/config.ini")
    path = cfg["video"]["device_path"]
    devices = {
        "ir": Path(path).resolve(strict=True),
        "rgb": Path(path.replace(":1.2-video-index0", ":1.0-video-index0")).resolve(
            strict=True
        ),
    }
    for key, expected in (("ir", "Integrated IR Camera"), ("rgb", "Integrated Camera")):
        name = Path("/sys/class/video4linux") / devices[key].name / "device/interface"
        if name.read_text().strip() != expected:
            raise SystemExit(f"Unexpected {key} device")
    cv2.setNumThreads(2)
    net = cv2.FaceDetectorYN.create(MODEL, "", (320, 192), 0.70, 0.3, 100)
    lut = np.uint8((np.arange(256) / 255.0) ** 0.38 * 255)
    enhance = cv2.createCLAHE(2.0, (8, 8))
    a = args.first
    b = "ir" if a == "rgb" else "rgb"
    all_rows = {"ir": [], "rgb": []}
    for key in [a, b, b, a]:
        rows = capture(
            devices[key], 24, net, lut, enhance, cfg.getfloat("video", "dark_threshold")
        )
        print(key, json.dumps(summarize(rows)), flush=True)
        all_rows[key].extend(rows)
    print(json.dumps({k: summarize(v) for k, v in all_rows.items()}))


if __name__ == "__main__":
    main()
