#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Export the original bare host and a matching silent Simulator exercise."""
import argparse
import hashlib
import io
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[2]
PLAYER = "ea9ccd71b8fd42e44068f903b8f18d7e2543d6c5"
HOST = "56229de9131ad47004f40571d2a925142edd92b0"
GUIDE_SHA256 = "a05de94116efc01ccb7087fd21a187f7c0fbb40fd1c8c2e9bc659f719941ec5b"
SOURCES = {
    "LICENSE": PLAYER,
    "tools/watch-audio-probe/Info.plist": PLAYER,
    "tools/watch-audio-probe/WatchAudioProbe.swift": PLAYER,
    "tools/watch-audio-probe/build.sh": PLAYER,
    "tools/watch-audio-probe/observe.py": PLAYER,
    "tools/watch-audio-probe/progress_analysis.py": PLAYER,
    "tools/watch-audio-probe/progress_log.py": PLAYER,
    "tools/now-playing-progress-probe/Info.plist": HOST,
    "tools/now-playing-progress-probe/NowPlayingProgressProbe.swift": HOST,
    "tools/now-playing-progress-probe/build.sh": HOST,
}


def archive_files():
    # A dirty research checkout can contain captures, personal data or new experiments.
    # Never walk its directories, follow Git replacement objects or use a local probe.
    guide = (ROOT / "tools/progress-reproducer/REPRODUCE.md").read_bytes()
    if hashlib.sha256(guide).hexdigest() != GUIDE_SHA256:
        raise ValueError("Review the changed reproduction guide before updating GUIDE_SHA256")
    files = {}
    for name, commit in SOURCES.items():
        blob = subprocess.run(["git", "--no-replace-objects", "cat-file", "blob", f"{commit}:{name}"],
                              cwd=ROOT, capture_output=True)
        if blob.returncode:
            raise ValueError(f"Need {name} at {commit} in local Git history")
        files[name] = blob.stdout
    files["README.md"] = guide + (
        f"\n## Source revisions\n\nSilent player, capture tools and license from `{PLAYER}`.\n"
        f"Bare SwiftUI host from `{HOST}`.\n"
    ).encode()
    files["SHA256SUMS"] = "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files.items())
    ).encode()
    return {"WatchProgress/" + name: data for name, data in files.items()}


def export(output):
    target = output.absolute()
    if target.suffix != ".zip" or target != target.resolve() or ROOT / "work" not in target.parents:
        raise ValueError("Choose a new .zip under this checkout's work/ without symlinks")
    files = archive_files()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in sorted(files.items()):
            # Fixed timestamps, permissions and order. No filesystem metadata.
            member = zipfile.ZipInfo(name)
            member.external_attr = 0o100644 << 16
            archive.writestr(member, data, compress_type=zipfile.ZIP_DEFLATED)
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with target.open("xb") as stream:
        stream.write(buffer.getvalue())
    with zipfile.ZipFile(target) as archive:
        if archive.namelist() != sorted(files) or any(archive.read(k) != v for k, v in files.items()):
            raise ValueError("Archive verification failed")
    return hashlib.sha256(target.read_bytes()).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        print(export(args.output), args.output)
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        parser.error(str(error))
