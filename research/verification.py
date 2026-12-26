"""Offline verification using a pinned LFW subset. No camera or PAM calls."""

import argparse
import hashlib
import json
from pathlib import Path
import random
import resource
import tarfile
import cv2
import numpy as np
from research.rgb import Models, WEIGHTS

SHA = "055f7d9c632d7370e6fb4afc7468d40f970c34a80d4c6f50ffec63f5a8d536c0"
NAMES = ("Dlib", *WEIGHTS)
SEED = 2404
SIZE = 64
TARGET = 0.01


def checked(values):
    scores = np.asarray(values, dtype=np.float64)
    if scores.ndim != 1 or not len(scores) or not np.isfinite(scores).all():
        raise ValueError("Expected nonempty finite scores")
    return scores


def calibrate(nonmatch, target=TARGET):
    if not 0 <= target < 1:
        raise ValueError("Invalid target")
    a = np.sort(checked(nonmatch))[::-1]
    allowed = int(len(a) * target)
    return float(np.nextafter(a[allowed], np.inf))


def eer(genuine, nonmatch):
    pos, neg = np.sort(checked(genuine)), np.sort(checked(nonmatch))
    cuts = np.r_[np.unique(np.r_[pos, neg]), np.inf]
    fmr = 1 - np.searchsorted(neg, cuts) / len(neg)
    fnmr = np.searchsorted(pos, cuts) / len(pos)
    diff = fmr - fnmr
    i = int(np.flatnonzero(diff <= 0)[0])
    t = diff[i - 1] / (diff[i - 1] - diff[i])
    return float(fmr[i - 1] + t * (fmr[i] - fmr[i - 1]))


def rates(genuine, nonmatch, cut):
    pos, neg = checked(genuine), checked(nonmatch)
    if not np.isfinite(cut):
        raise ValueError("Invalid cut")
    fa = int(np.sum(neg >= cut))
    fr = int(np.sum(pos < cut))
    return dict(
        genuine=len(pos),
        nonmatch=len(neg),
        false_matches=fa,
        false_nonmatches=fr,
        fmr=fa / len(neg),
        fnmr=fr / len(pos),
        balanced_accuracy=1 - (fa / len(neg) + fr / len(pos)) / 2,
        eer=eer(pos, neg),
    )


def scores(pairs):
    if len(pairs) < 2:
        raise ValueError("Insufficient usable identities")
    ref, probe = np.asarray(pairs, dtype=np.float64).transpose(1, 0, 2)
    matrix = ref @ probe.T
    return matrix.diagonal(), matrix[~np.eye(len(matrix), dtype=bool)]


def select(files):
    groups = {}
    for file in sorted(files):
        if file.endswith(".jpg"):
            groups.setdefault(file.rsplit("/", 1)[0], []).append(file)
    rng = random.Random(SEED)
    keys = rng.sample([k for k, v in groups.items() if len(v) >= 2], SIZE * 2)
    pairs = [rng.sample(groups[k], 2) for k in keys]
    return pairs[:SIZE], pairs[SIZE:]


def load_images(path):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != SHA:
            raise ValueError("LFW checksum mismatch")
    with tarfile.open(path, "r:gz") as archive:
        groups = select(archive.getnames())
        required = {file for group in groups for pair in group for file in pair}
        # Read selected JPEGs in archive order. Never extract paths to disk.
        data = {}
        for member in archive.getmembers():
            if member.name in required and member.isfile():
                with archive.extractfile(member) as f:
                    data[member.name] = f.read()
    return [[tuple(data[f] for f in pair) for pair in group] for group in groups]


def evaluate(groups):
    cv2.setNumThreads(2)
    models = Models()
    output = {
        "protocol": "iris-lfw-v1",
        "seed": SEED,
        "target_fmr": TARGET,
        "planned_per_split": SIZE,
        "models": {},
    }
    timings = {k: [] for k in NAMES}
    for stage, group in zip(("calibration", "test"), groups):
        vectors = {k: [] for k in NAMES}
        for i, pair in enumerate(group):
            samples = []
            for j, img in enumerate(pair):
                raw = cv2.imdecode(np.frombuffer(img, dtype=np.uint8), cv2.IMREAD_COLOR)
                if raw is None:
                    raise ValueError("JPEG decode failed")
                sample = models.sample(raw, 2 * i + j, skip_multiple=True)
                if sample is None:
                    break
                samples.append(sample)
            if len(samples) == 2:
                for name in NAMES:
                    vectors[name].append([s[name][0] for s in samples])
                    if stage == "test":
                        timings[name].extend(s[name][1] for s in samples)
            if (i + 1) % 16 == 0:
                print(stage, i + 1, flush=True)
        for name, pairs in vectors.items():
            pos, neg = scores(pairs)
            if stage == "calibration":
                cut = calibrate(neg)
                output["models"][name] = {
                    "threshold": cut,
                    "calibration_identities": len(pairs),
                    "calibration_fmr": rates(pos, neg, cut)["fmr"],
                }
            else:
                m = output["models"][name]
                m.update(rates(pos, neg, m["threshold"]))
                m["median_ms"] = float(np.median(timings[name]))
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    results = evaluate(load_images(args.archive))
    report = json.dumps(results, indent=2, allow_nan=False)
    print(report)
    if args.report:
        args.report.write_text(report + "\n")
