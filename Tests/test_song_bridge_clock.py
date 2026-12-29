# SPDX-License-Identifier: MPL-2.0

import json
from pathlib import Path
import shutil
import subprocess
import sys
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
                "-strict-concurrency=complete", "-Onone", "-D", "SONG_BRIDGE_DIAGNOSTICS",
                PROBE.parents[1] / "TeachingTimer" / "SongTiming.swift", "SongClock.swift", "ClockChecks.swift",
                "-o", executable,
            ], cwd=PROBE, check=True, timeout=120)
            subprocess.run([executable], check=True, timeout=10)
            pair = json.loads(subprocess.check_output([executable, "--emit-fixture"], timeout=10))
            for role, rows in pair.items():
                for row in rows:
                    self.assertFalse({"seconds", "lastTen", "timing", "sampledAt", "position",
                                      "duration", "id", "uid"}.intersection(row))
                (Path(output) / role).write_text("".join(json.dumps(row) + "\n" for row in rows))
            summary = subprocess.check_output([
                sys.executable, PROBE / "analyze.py", "--watch", "watch", "--phone", "phone",
                "--require-estimates", "music",
            ], cwd=output, timeout=10, text=True)
            self.assertNotIn(pair["watch"][0]["launch"], summary)
            result = json.loads(summary)
            self.assertEqual(result["matchingRepliesByPhase"], {"active": 2, "background": 2})
            self.assertEqual(result["estimatePhases"], {"active": 1, "background": 1})
            self.assertEqual(result["matchedEstimates"], {"music": {"active": 1, "background": 1}})
            self.assertEqual(result["silentEstimates"], 0)
