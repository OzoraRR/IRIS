"""Standalone vision demo. No PAM, desktop session or enrollment required."""

import argparse
import math
import sys
import time
import cv2
import numpy as np
from .tracking import MODEL, detect, smooth


def draw(point, blink=0):
    img = np.full((320, 800, 3), 12, np.uint8)
    x, y = point
    pos = (int(400 + 110 * x), int(158 + 44 * y))
    cv2.ellipse(
        img, (400, 158), (193, 105), 0, 0, 360, (206, 215, 216), -1, cv2.LINE_AA
    )
    cv2.circle(img, pos, 84, (21, 24, 24), -1, cv2.LINE_AA)
    for i in range(144):
        a = i * math.pi / 72

        def ray(r):
            return (int(pos[0] + r * math.cos(a)), int(pos[1] + r * math.sin(a)))

        cv2.line(
            img,
            ray(47),
            ray(74 + int(5 * math.sin(13 * i))),
            (65, 72, 72),
            1,
            cv2.LINE_AA,
        )
    cv2.circle(img, pos, 47, (6, 6, 6), -1, cv2.LINE_AA)
    for dx, r in [(-22, 9), (-4, 4)]:
        cv2.circle(img, (pos[0] + dx, pos[1] - 26), r, (244, 248, 248), -1, cv2.LINE_AA)
    yy, xx = np.ogrid[:320, :800]
    lid = 1 - ((xx - 400) / 193) ** 2
    img[
        (lid < 0)
        | (yy < 158 - 105 * lid * (1 - blink))
        | (yy > 158 + 105 * lid * (1 - blink))
    ] = 12
    for i in [0, 1]:
        for j in [0, 1]:
            a, b = 214 + i * 372, 51 + j * 214
            cv2.line(img, (a, b), (a + 18 * (1 - 2 * i), b), (149, 227, 178), 2)
            cv2.line(img, (a, b), (a, b + 18 * (1 - 2 * j)), (149, 227, 178), 2)
    return img


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "--camera", type=int, help="Opt into live tracking using this device index"
    )
    p.add_argument(
        "--stream",
        action="store_true",
        help="Write synthetic BGR frames for documentation",
    )
    args = p.parse_args()
    if args.stream and args.camera is not None:
        p.error("Only synthetic motion can be exported")
    if args.stream:
        for i in range(96):
            a = math.tau * i / 96
            sys.stdout.buffer.write(
                draw(
                    (0.83 * math.sin(a), 0.42 * math.sin(2 * a)),
                    max(0, 1 - abs(i - 48) / 4),
                ).tobytes()
            )
        return
    camera = None
    try:
        if args.camera is not None:
            detector = cv2.FaceDetectorYN.create(MODEL, "", (320, 192), 0.65, 0.3, 100)
            camera = cv2.VideoCapture(args.camera)
            if not camera.isOpened():
                raise SystemExit("Cannot open camera")
        last = None
        while True:
            t = time.monotonic()
            if camera is None:
                pt = (0.83 * math.sin(t), 0.42 * math.sin(2 * t))
            else:
                ok, frame = camera.read()
                if not ok:
                    raise SystemExit("Camera stream ended")
                raw = detect(detector, frame, last, None)
                last = smooth(last, raw) if raw else None
                pt = (
                    (
                        math.tanh((0.5 - last[0]) * 4.15),
                        math.tanh((last[1] - 0.5) * 3.55),
                    )
                    if last
                    else (0, 0)
                )
            cv2.imshow("IRIS", draw(pt))
            if (
                cv2.waitKey(16) in (27, ord("q"))
                or cv2.getWindowProperty("IRIS", cv2.WND_PROP_VISIBLE) < 1
            ):
                break
    finally:
        if camera is not None:
            camera.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
