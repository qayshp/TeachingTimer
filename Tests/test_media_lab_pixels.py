# SPDX-License-Identifier: MPL-2.0
"""Exercise the macOS progress reader with generated geometric inputs only."""
import json
import math
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib


SOURCE = Path(__file__).resolve().parents[1] / "tools/media-lab/RingPixels.swift"
# width, height, center, centerline radius, number of sampled pixels
PROFILES = {
    "hub40": (482, 678, 241, 475.5, 34.5, 1514),
    "se40": (324, 394, 162, 344.5, 37.5, 1658),
    "se44": (368, 448, 184.5, 389, 42, 2104),
}


def png_chunk(name, data):
    return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))


def fixture(profile, degrees, button="pause", gap=False, tint=255):
    width, height, cx, cy, radius, _ = PROFILES[profile]
    stride = width * 3 + 1
    body = bytearray(height * stride)
    for y in range(int(cy) - 47, int(cy) + 48):
        for x in range(int(cx) - 47, int(cx) + 48):
            dx, dy = x + 0.5 - cx, y + 0.5 - cy
            angle = math.degrees(math.atan2(dx, -dy)) % 360
            lit = abs(math.hypot(dx, dy) - radius) <= 2.5 and angle < degrees
            if gap and 30 < angle < 60:
                lit = False
            bars = button == "pause" and abs(dy) < 11 and 3 < abs(dx) < 10
            triangle = button == "play" and -11 <= dx <= 14 and 2 * abs(dy) <= 14 - dx
            if lit or bars or triangle:
                i = stride * y + 1 + 3 * x
                body[i:i + 3] = bytes([255, 255, tint if lit else 255])
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", header) +
            png_chunk(b"IDAT", zlib.compress(body)) + png_chunk(b"IEND", b""))


@unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "Requires macOS ImageIO")
class RingPixelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.work = Path(temp.name)
        cls.binary = cls.work / "ring"
        subprocess.run(["swiftc", "-swift-version", "5", "-strict-concurrency=complete", "-warnings-as-errors",
                        "-O", SOURCE, "-o", cls.binary], check=True, timeout=120)

    def measure(self, profile, *frames, code=0):
        paths = [self.work / f"private-frame-{n}.png" for n in range(len(frames))]
        for path, content in zip(paths, frames):
            path.write_bytes(content)
        result = subprocess.run([self.binary, profile, *paths], timeout=20, capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result)
        self.assertNotIn("private-frame", result.stderr + result.stdout)
        if code:
            self.assertEqual(result.stdout, "")
            return
        rows = json.loads(result.stdout)
        self.assertEqual([r["index"] for r in rows], list(range(len(frames))))
        return rows

    def test_arc_and_button_are_independent_across_all_profiles(self):
        for p, (*_, count) in PROFILES.items():
            with self.subTest(profile=p):
                rows = self.measure(p, fixture(p, 38), fixture(p, 38, "play"), fixture(p, 24), fixture(p, 360))
                self.assertEqual([r["sampled"] for r in rows], [count] * 4)
                self.assertEqual([r["buttonShape"] for r in rows], ["pause-like", "play-like"] + ["pause-like"] * 2)
                self.assertNotIn("changed", rows[0])
                self.assertEqual(rows[1]["changed"], 0)
                self.assertEqual(rows[2]["changed"], rows[1]["bright"] - rows[2]["bright"])
                self.assertGreater(rows[2]["changed"], 0)
                for row, angle in zip(rows, [38, 38, 24, 360]):
                    self.assertAlmostEqual(row["clockwiseDegrees"], angle, delta=1)

    def test_missing_and_broken_arcs_do_not_imply_progress(self):
        p = "se40"
        rows = self.measure(p, fixture(p, 0, "none"), fixture(p, 90, gap=True),
                            fixture(p, 90, tint=150), fixture(p, 2))
        self.assertEqual(rows[0]["buttonShape"], "unknown")
        self.assertEqual(rows[0]["bright"], 0)
        self.assertGreater(rows[1]["bright"], 0)
        self.assertGreater(rows[2]["changed"], 0)
        self.assertEqual(rows[2]["bright"], 0)
        for row in rows:
            self.assertNotIn("clockwiseDegrees", row)

    def test_rejects_mixed_geometry_unknown_profile_and_partial_input(self):
        frame = fixture("se44", 120)
        self.measure("se44", frame, fixture("se40", 120), code=2)
        self.measure("se44", frame, b"broken", code=2)
        self.measure("se44", frame, code=2)
        self.measure("other", frame, frame, code=2)
