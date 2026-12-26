"""Shared RGB presentation attack detection features. No identity descriptors."""

import cv2
import numpy as np
from iris.tracking import MODEL


def lut():
    mapping = np.full(256, 58, np.uint8)
    k = 0
    for x in range(256):
        rotated = ((x << 1) & 255) | (x >> 7)
        if (rotated ^ x).bit_count() <= 2:
            mapping[x] = k
            k += 1
    return mapping


UNIFORM = lut()


def texture(channel, step):
    h, w = channel.shape
    c = channel[step : h - step, step : w - step]
    code = np.zeros_like(c)
    for y, x in [(0, 0), (0, 1), (0, 2), (1, 2), (2, 2), (2, 1), (2, 0), (1, 0)]:
        yy, xx = y * step, x * step
        code = (code << 1) | (channel[yy : yy + c.shape[0], xx : xx + c.shape[1]] >= c)
    count = np.bincount(UNIFORM[code].ravel(), minlength=59)
    return np.sqrt(count / count.sum())


def features(face):
    face = cv2.resize(face, (112, 112), interpolation=cv2.INTER_AREA)
    y, cr, cb = cv2.split(cv2.cvtColor(face, cv2.COLOR_BGR2YCrCb))
    parts = [texture(c, s) for c in (y, cr, cb) for s in (1, 2, 4)]
    for c in (y, cr, cb):
        parts.append(
            np.asarray(
                [
                    np.mean(cv2.absdiff(c, cv2.GaussianBlur(c, (0, 0), s)))
                    for s in (0.7, 1.5, 3, 6)
                ]
            )
        )
    return np.concatenate(parts).astype(np.float32)


class Extractor:
    def __init__(self):
        self.net = cv2.FaceDetectorYN.create(MODEL, "", (320, 320), 0.70, 0.3, 100)

    def __call__(self, frame):
        h, w = frame.shape[:2]
        scale = 320 / max(h, w)
        small = cv2.resize(frame, (round(w * scale), round(h * scale)))
        img = np.zeros((320, 320, 3), np.uint8)
        img[: small.shape[0], : small.shape[1]] = small
        boxes = self.net.detect(img)[1]
        if boxes is None or len(boxes) != 1:
            return None
        x, y, bw, bh = boxes[0, :4] / scale
        if min(bw, bh) < 56:
            return None
        x1, y1 = max(0, round(x - 0.05 * bw)), max(0, round(y - 0.05 * bh))
        x2, y2 = min(w, round(x + 1.05 * bw)), min(h, round(y + 1.05 * bh))
        if min(x2 - x1, y2 - y1) < 56:
            return None
        return features(frame[y1:y2, x1:x2])
