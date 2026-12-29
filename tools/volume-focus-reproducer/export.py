#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Reassemble the eight reviewed files of the December 19 Volume Focus sample."""
import argparse
import hashlib
import io
import os
from pathlib import Path
import subprocess
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REVISION = "bc111bba3a4c1a682b0a2171436c7da95b38713f"
MANIFEST_SHA256 = "1e0a19e95223f47944e32513e230c19c308ea1d7d8a2b848365a2bed6632c964"


def original(path):
    blob = subprocess.run(["git", "--no-replace-objects", "cat-file", "blob", f"{REVISION}:{path}"],
                          cwd=ROOT, capture_output=True, env={**os.environ, "GIT_NO_LAZY_FETCH": "1"})
    if blob.returncode:
        raise ValueError(f"Need {path} at {REVISION} in local Git history")
    return blob.stdout


def archive_files():
    # Keep the original notice, focus state and its following blank line.
    states = original("TeachingTimer/VolumeRefreshState.swift")
    focus = (states[:states.index(b"/// Tracks requests")] +
             states[states.index(b"/// A fresh request"):states.index(b"/// One staged setup")])
    source = HERE / "source"
    files = {
        "CompanionVolumeControl.swift": original("TeachingTimer/CompanionVolumeControl.swift"),
        "VolumeRefreshState.swift": focus,
        "LICENSE": original("LICENSE"),
        "FocusedVolumeApp.swift": (source / "FocusedVolumeApp.swift").read_bytes(),
        "VolumeControlDiagnostics.swift": (source / "VolumeControlDiagnostics.swift").read_bytes(),
        "Info.plist": (source / "Info.plist").read_bytes(),
        "FocusedVolume.xcodeproj/project.pbxproj": (source / "project.pbxproj").read_bytes(),
        "README.md": (HERE / "REPRODUCE.md").read_bytes(),
    }
    # Verify every name and byte before creating an output. Never walk a working directory.
    members = {"VolumeFocus/" + name: data for name, data in sorted(files.items())}
    manifest = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n"
                       for name, data in members.items()).encode()
    if hashlib.sha256(manifest).hexdigest() != MANIFEST_SHA256 or manifest != (HERE / "SHA256SUMS").read_bytes():
        raise ValueError("Sources or checksums differ from the reviewed Volume Focus sample")
    return members


def export(output):
    target = output.absolute()
    if target.suffix != ".zip" or target != target.resolve() or ROOT / "work" not in target.parents:
        raise ValueError("Choose a new .zip under this checkout's work/ without symlinks")
    files = archive_files()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in files.items():
            # Fixed order, mode and date. Store verbatim to avoid compression library differences.
            member = zipfile.ZipInfo(name)
            member.create_system = 3
            member.external_attr = 0o100644 << 16
            archive.writestr(member, data)
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with target.open("xb") as stream:
        stream.write(buffer.getvalue())
    with zipfile.ZipFile(target) as archive:
        if archive.namelist() != list(files) or any(archive.read(k) != v for k, v in files.items()):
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
