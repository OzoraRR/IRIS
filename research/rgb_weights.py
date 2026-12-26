"""Fetch pinned, optional research weights after reviewing the model licenses."""

from pathlib import Path
import argparse
import hashlib
import shutil
import tempfile
import urllib.request
from research.rgb import WEIGHTS

URLS = {
    "ArcFace": "https://huggingface.co/ApacheOne/insightface/resolve/1daa6a3d93bd4fdbcd39e1f909a354cc06acb6e4/insightface/models/buffalo_l/w600k_r50.onnx",
    "AdaFace": "https://huggingface.co/globalnebula/adaface-ir50-ms1mv2-onnx/resolve/8633420cb7cd705ea1c5b4ae2f7f9964363a8cd1/adaface_ir50_ms1mv2.onnx",
}


def verify(path, expected):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--download",
        action="store_true",
        help="Download missing files from Hugging Face",
    )
    args = parser.parse_args()
    folder = Path.home() / ".cache/iris/models"
    folder.mkdir(parents=True, exist_ok=True)
    for name, (file, sha) in WEIGHTS.items():
        path = folder / file
        if not path.exists() and args.download:
            with tempfile.TemporaryDirectory(dir=folder) as stage:
                partial = Path(stage) / file
                with (
                    urllib.request.urlopen(URLS[name], timeout=90) as response,
                    partial.open("wb") as output,
                ):
                    shutil.copyfileobj(response, output)
                if not verify(partial, sha):
                    raise SystemExit(f"{name} digest mismatch")
                partial.replace(path)
        if not path.exists() or not verify(path, sha):
            raise SystemExit(f"{name} absent or incomplete")
        print(name, "verified")


if __name__ == "__main__":
    main()
