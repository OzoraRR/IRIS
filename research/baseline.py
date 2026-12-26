"""Aggregate module outcomes without exporting journal text or account names."""

import argparse
from collections import Counter
from pathlib import Path
import re
import subprocess


def aggregate(lines):
    counts = {"sddm": Counter(), "eye-lock-face": Counter()}
    for line in lines:
        match = re.fullmatch(
            r"pam_howdy\((sddm|eye-lock-face):auth\): (.+)", line.strip()
        )
        if not match:
            continue
        service, outcome = match.groups()
        if outcome == "Login approved":
            label = "approved"
        elif outcome == "Failure, image too dark":
            label = "dark"
        elif outcome == "Failure, timeout reached":
            label = "timeout"
        elif outcome.startswith("Failure,"):
            label = "other_failure"
        else:
            continue
        counts[service][label] += 1
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--since", help="journalctl start time, defaults to installed compare.py mtime"
    )
    args = parser.parse_args()
    since = args.since or "@" + str(
        int(Path("/usr/lib/howdy/compare.py").stat().st_mtime)
    )
    result = subprocess.run(
        ["journalctl", "--since", since, "-g", "pam_howdy", "-o", "cat", "--no-pager"],
        check=True,
        text=True,
        capture_output=True,
    )
    print("Service          Total   Approved   Dark   Timeout   Other")
    for name, c in aggregate(result.stdout.splitlines()).items():
        print(
            f"{name:16} {sum(c.values()):5} {c['approved']:10} {c['dark']:6} {c['timeout']:9} {c['other_failure']:7}"
        )


if __name__ == "__main__":
    main()
