import hashlib, os, sys, tempfile
from pathlib import Path

source = Path("/usr/lib/howdy/compare.py")
backup = Path("/var/backups/eye-howdy")
original = "b518ea3b1cc65c834e75a4ec0ad37e8ac5d2c284896b504e8b542eac8871d9c2"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def patch(data):
    if digest(data) != original:
        raise SystemExit("Unexpected Howdy version. No changes made.")
    code = Path(__file__).with_name("detector.py").read_bytes()
    updated = data.replace(
        b"def init_detector(lock):", code + b"\ndef init_detector(lock):", 1
    )
    updated = updated.replace(
        b"face_locations = face_detector(gsframe, 1)",
        b"face_locations = eye_locate(frame, gsframe)",
        1,
    )
    compile(updated, str(source), "exec")
    return updated


def replace(data):
    with tempfile.NamedTemporaryFile(dir=source.parent, delete=False) as fp:
        fp.write(data)
        fp.flush()
        os.fchmod(fp.fileno(), 0o444)
        os.fsync(fp.fileno())
    os.replace(fp.name, source)
    if source.read_bytes() != data:
        raise SystemExit("Verification failed")


if __name__ == "__main__":
    action = sys.argv[1]
    current = source.read_bytes()
    if action == "test":
        sys.path.insert(0, str(source.parent))
        sys.argv = [str(source), "iris_demo"]
        scope = dict(__name__="__main__", __file__=str(source))
        exec(compile(patch(current), str(source), "exec"), scope)
    elif action in ("install", "restore"):
        if os.geteuid() != 0 or source.is_symlink():
            raise SystemExit("Root required for deployment")
        saved = backup / "compare.py"
        stamp = backup / "installed.sha256"
        if action == "restore":
            old = saved.read_bytes()
            if digest(old) != original or digest(current) != stamp.read_text():
                raise SystemExit("Version mismatch. No changes made.")
            replace(old)
            print("Original Howdy detector restored")
        else:
            new = patch(current)
            backup.mkdir(mode=0o700, parents=True, exist_ok=True)
            saved.write_bytes(current)
            stamp.write_text(digest(new))
            replace(new)
            print("YuNet active for Howdy. PAM and identity matcher unchanged.")
