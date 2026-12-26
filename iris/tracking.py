"""Eye Lock visual feedback only. No identity checks or saved images."""

import json
import math
import os
import subprocess
import sys
import time

import cv2
import numpy as np
from pathlib import Path

IR = os.environ.get("IRIS_IR", "/dev/video2")
RGB = os.environ.get("IRIS_RGB", "/dev/video0")
MODEL = str(Path(__file__).with_name("models") / "yunet.onnx")


def awake():
    try:
        lid = Path("/proc/acpi/button/lid/LID0/state")
        if lid.exists() and "closed" in lid.read_text():
            return False
        data = subprocess.check_output(
            ["/usr/bin/hyprctl", "-j", "monitors"], timeout=1, stderr=subprocess.DEVNULL
        )
        return any(m.get("dpmsStatus", False) for m in json.loads(data))
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def smooth(previous, point):
    if previous is None:
        return point
    # A small dead zone absorbs landmark noise. Increase gain smoothly
    # for intentional motion and leave velocity damping to the renderer.
    dx, dy = point[0] - previous[0], point[1] - previous[1]
    dist = math.hypot(dx, dy)
    if dist <= 0.0035:
        return previous
    gain = (0.26 + 0.64 * min(1.0, dist / 0.042)) * (1.0 - 0.0035 / dist)
    return previous[0] + dx * gain, previous[1] + dy * gain


def detect(detector, frame, previous, gamma):
    # Only the preview uses this lightweight detector. No images leave memory.
    image = cv2.resize(frame, (320, 192), interpolation=cv2.INTER_AREA)
    if gamma is not None:
        image = cv2.LUT(image, gamma)
    faces = detector.detect(image)[1]
    if faces is None:
        return None

    def score(face):
        x, y, w, h = face[:4]
        if previous is None:
            return w * h
        dx = (x + w * 0.5) / 320 - previous[0]
        dy = (y + h * 0.5) / 192 - previous[1]
        return w * h / (1.0 + 22.0 * (dx * dx + dy * dy))

    x, y, w, h, lx, ly, rx, ry, nx, ny = max(faces, key=score)[:10]
    return (
        float((0.35 * (x + w * 0.5) + 0.225 * (lx + rx) + 0.2 * nx) / 320),
        float((0.35 * (y + h * 0.5) + 0.15 * (ly + ry) + 0.35 * ny) / 192),
    )


def main():
    cv2.setNumThreads(2)
    cv2.ocl.setUseOpenCL(False)
    detector = cv2.FaceDetectorYN.create(MODEL, "", (320, 192), 0.65, 0.3, 100)
    brighten = np.uint8((np.arange(256) / 255.0) ** 0.38 * 255)
    parent = os.getppid()
    device = IR
    camera = None
    next_check = 0.0
    try:
        while parent == os.getppid() and parent != 1:
            now = time.monotonic()
            if now >= next_check:
                if not awake():
                    if camera is not None:
                        camera.release()
                        camera = None
                    device = IR
                    time.sleep(1)
                    continue
                next_check = now + 1.5
            if camera is None:
                camera = cv2.VideoCapture(device, cv2.CAP_V4L2)
                camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                if device == RGB:
                    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 360)
                last = None
                opened = last_seen = time.monotonic()
                hits = 0
                low_light = 0
            ok, frame = camera.read()
            now = time.monotonic()
            point = None
            if ok:
                gamma = brighten if device == IR and cv2.mean(frame)[0] < 50 else None
                low_light = low_light + 1 if gamma is not None else 0
                point = detect(detector, frame, last, gamma)
            # Retain a successful fallback until DPMS off or the next lock.
            # Never open the two camera streams at the same time.
            if not ok or (
                device == IR
                and (
                    now - last_seen > 0.45
                    or low_light >= 8
                    or (now - opened > 0.85 and hits < 4)
                )
            ):
                camera.release()
                camera = None
                if device == RGB:
                    time.sleep(1)
                device = RGB if device == IR else IR
                continue
            if point is None:
                if now - last_seen > 0.85:
                    last = None
                    time.sleep(0.05)
                continue
            hits += 1
            last_seen = now
            last = smooth(last, point)
            x = math.tanh((0.5 - last[0]) * 4.15)
            y = math.tanh((last[1] - 0.5) * 3.55)
            print(f"{x:.4f} {y:.4f}", flush=True)
    finally:
        if camera is not None:
            camera.release()


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        sys.exit(0)
