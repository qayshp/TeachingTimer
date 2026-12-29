# SPDX-License-Identifier: MPL-2.0

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
FACE = ROOT / "tools" / "song-bridge" / "face"


class SongFaceChecks(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "Requires CoreGraphics")
    def test_placement(self):
        with tempfile.TemporaryDirectory() as output:
            executable = Path(output) / "face"
            subprocess.run([
                "swiftc", "-O", "-warnings-as-errors", "-swift-version", "5",
                ROOT / "TeachingTimer" / "ClockGeometry.swift",
                ROOT / "TeachingTimer" / "TimerFaceLayout.swift",
                ROOT / "TeachingTimer" / "SongTiming.swift", FACE / "Replay.swift",
                ROOT / "TeachingTimer" / "SongPosition.swift", FACE / "PositionChecks.swift", "-o", executable,
            ], check=True, timeout=120)
            subprocess.run([executable], check=True, timeout=30)
