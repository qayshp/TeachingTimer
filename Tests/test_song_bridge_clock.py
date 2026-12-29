# SPDX-License-Identifier: MPL-2.0

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


PROBE = Path(__file__).resolve().parents[1] / "tools" / "song-bridge"


class SongClockChecks(unittest.TestCase):
    @unittest.skipUnless(shutil.which("swiftc"), "Swift compiler unavailable")
    def test_clock(self):
        with tempfile.TemporaryDirectory() as output:
            executable = Path(output) / "clock"
            subprocess.run([
                "swiftc", "-warnings-as-errors", "-swift-version", "5",
                "-strict-concurrency=complete", "-Onone", "SongClock.swift", "ClockChecks.swift",
                "-o", executable,
            ], cwd=PROBE, check=True, timeout=120)
            subprocess.run([executable], check=True, timeout=10)
