"""Use the pinned color JPEG subset only, without extracting images to disk."""

import argparse, hashlib, re, tarfile
from pathlib import Path
import cv2
import numpy as np
from .features import Extractor

SHA = "76139d96360767adfecc1a8c01c062af14da664f665ba13ba5ce78111d0d9ec9"
CLASSES = {
    "live": ("1", "2", "HR_1"),
    "warped": ("3", "4", "HR_2"),
    "cut": ("5", "6", "HR_3"),
    "video": ("7", "8", "HR_4"),
}


def parse(path):
    m = re.fullmatch(
        r"\./(train|test)_img/\1_img/color/(\d+)_(\w+)\.avi_(\d+)_(real|fake)\.jpg",
        path,
    )
    if not m:
        raise ValueError(path)
    part, person, clip, index, label = m.groups()
    group = next(k for k, v in CLASSES.items() if clip in v)
    if (label == "real") != (group == "live"):
        raise ValueError("Unexpected label")
    split = (
        "test"
        if part == "test"
        else ("validation" if int(person) % 4 == 0 else "train")
    )
    return split, f"{part}/{person}", clip, group


def build(path):
    with path.open("rb") as fp:
        if hashlib.file_digest(fp, "sha256").hexdigest() != SHA:
            raise ValueError("Unexpected archive")
    detector = Extractor()
    seen = {}
    rows = []
    vectors = []
    with tarfile.open(path, "r|gz") as arc:
        for member in arc:
            if (
                not member.isfile()
                or "/color/" not in member.name
                or not member.name.endswith(".jpg")
            ):
                continue
            row = parse(member.name)
            with arc.extractfile(member) as fp:
                data = fp.read()
            img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
            key = hashlib.sha256(img.tobytes()).digest()
            if seen.setdefault(key, row[0]) != row[0]:
                raise ValueError("Duplicate image across splits")
            feature = detector(img)
            rows.append(row)
            vectors.append(feature)
    if len(rows) != 4063:
        raise ValueError("Incomplete corpus")
    dim = next(v.size for v in vectors if v is not None)
    return np.array(rows), np.stack(
        [v if v is not None else np.full(dim, np.nan) for v in vectors]
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("archive", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    cv2.setNumThreads(2)
    meta, x = build(args.archive)
    for split in np.unique(meta[:, 0]):
        m = meta[:, 0] == split
        print(split, len(set(meta[m, 1])), m.sum(), np.isfinite(x[m, 0]).sum())
    np.savez_compressed(args.output, meta=meta, x=x)
