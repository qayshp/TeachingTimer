# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Exercise the macOS reader with synthetic geometry only. No device operations."""
from pathlib import Path
import json
import math
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tools/native-volume-probe/VolumePixels.swift"
GEOMETRY = {
    "timer40": (324, 394, 162, 134, 1.0),
    "hubTimer40": (482, 678, 241, 280.7, 0.926),
    "hubProbe40": (600, 600, 300, 298, 0.926),
    "hubProbe40Compact": (482, 678, 241, 325, 0.926),
    "probe44": (368, 448, 184, 219, 1.0),
    "probe44Compact": (368, 448, 184, 212, 1.0),
}
GRAY = (164, 164, 164)
GREEN = (92, 211, 99)
BLUE = (3, 104, 174)
TRACK = (41, 41, 41)
BLACK = (0, 0, 0)


def chunk(name, data):
    return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))


def fixture(profile="timer40", level=25, color=GRAY, speaker=True, shift=0, width=2.5,
            cover=None, island=False, mixed=False, mirrored=False, muted=False, transparent=False):
    w, h, cx, cy, scale = GEOMETRY[profile]
    size = scale * (1.25 if color == GREEN else 1.0)
    cx += shift
    # An abstract speaker silhouette. The cone widens toward the right.
    channels = 4 if transparent else 3
    stride = w * channels + 1
    scanlines = bytearray(stride * h)
    for y in range(int(cy) - 60, int(cy) + 60):
        for x in range(int(cx) - 60, int(cx) + 60):
            dx = (x + 0.5 - cx) / size
            dy = (y + 0.5 - cy) / size
            radius = math.hypot(dx, dy)
            angle = math.degrees(math.atan2(-dx if mirrored else dx, -dy)) % 360
            value = BLACK
            sx = dx - (8 if muted else 0)
            if speaker and -19 <= sx < 1 and abs(dy) < max(7, 16 + sx):
                value = GREEN if color == GREEN else GRAY
            if abs(radius - 37.5) <= width:
                lit = angle < level * 3.6 or (level > 0 and angle >= 357)
                value = color if lit or (island and 220 < angle < 247) else TRACK
                if mixed and 40 < angle < 70:
                    value = BLUE
                if profile in ("timer40", "hubTimer40") and 107 < angle < 137:
                    value = BLACK
            if cover and cover[0] < angle < cover[1] and 23 < radius < 43:
                value = (255, 214, 0)
            i = stride * y + 1 + channels * x
            scanlines[i:i + 3] = bytes(value)
    header = struct.pack(">IIBBBBB", w, h, 8, 6 if transparent else 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(scanlines))
            + chunk(b"IEND", b""))


@unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "Requires macOS ImageIO")
class VolumePixelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.output = Path(directory.name)
        cls.tool = cls.output / "VolumePixels"
        subprocess.run(["swiftc", "-O", "-swift-version", "5", "-strict-concurrency=complete",
                        "-warnings-as-errors", SOURCE, "-o", cls.tool], check=True, timeout=120)

    def read(self, profile, *samples, code=1):
        paths = []
        for i, data in enumerate(samples):
            path = self.output / f"private-input-{i}.png"
            path.write_bytes(data)
            paths.append(path)
        proc = subprocess.run([self.tool, profile, *paths], capture_output=True, text=True, timeout=20)
        self.assertEqual(proc.returncode, code, proc)
        self.assertNotIn("private-input", proc.stdout + proc.stderr)
        rows = json.loads(proc.stdout)
        self.assertEqual([r["index"] for r in rows], list(range(len(paths))))
        for row in rows:
            self.assertEqual(row["status"] == "bounded", "arcLowerPercent" in row)
            self.assertEqual(row["status"] == "bounded", "arcUpperPercent" in row)
        return rows

    def test_distinguishes_quarter_from_nearly_full_at_each_geometry(self):
        for profile in GEOMETRY:
            with self.subTest(profile=profile):
                low, high = self.read(profile, fixture(profile), fixture(profile, 90), code=0)
                for row, expected in ((low, 25), (high, 90)):
                    self.assertEqual((row["status"], row["color"]), ("bounded", "gray"))
                    self.assertLessEqual(row["arcLowerPercent"], expected)
                    self.assertGreaterEqual(row["arcUpperPercent"], expected)
                self.assertLess(low["arcUpperPercent"], high["arcLowerPercent"])

    def test_original_and_hub_sweep_with_no_guesses_behind_refresh(self):
        levels = list(range(5, 100, 5))
        for profile in ("timer40", "hubTimer40"):
            with self.subTest(profile=profile):
                rows = self.read(profile, *(fixture(profile, p) for p in levels))
                for expected, row in zip(levels, rows):
                    if expected in (30, 35, 40):
                        self.assertEqual(row["status"], "obscured")
                    else:
                        self.assertEqual(row["status"], "bounded")
                        self.assertLessEqual(row["arcLowerPercent"], expected)
                        self.assertGreaterEqual(row["arcUpperPercent"], expected)

    def test_enlarged_green_and_blue_arcs(self):
        for profile in ("timer40", "hubTimer40", "hubProbe40", "hubProbe40Compact"):
            with self.subTest(profile=profile):
                green, blue = self.read(profile, fixture(profile, 16, GREEN), fixture(profile, 90, BLUE), code=0)
                self.assertEqual((green["color"], blue["color"]), ("green", "blue"))
                self.assertEqual((green["speakerColor"], blue["speakerColor"]), ("green", "gray"))
                self.assertLessEqual(green["arcUpperPercent"], 20)
                self.assertGreaterEqual(blue["arcLowerPercent"], 85)

    def test_track_solid_and_near_boundary_are_distinct(self):
        for profile in ("hubProbe40", "hubProbe40Compact"):
            with self.subTest(profile=profile):
                rows = self.read(profile, fixture(profile, 0, muted=True),
                                 fixture(profile, 100, BLUE), fixture(profile, 1))
                self.assertEqual([(r["status"], r["color"]) for r in rows],
                                 [("trackOnly", "track"), ("solid", "blue"), ("obscured", "gray")])
                self.assertEqual((rows[0]["speakerColor"], rows[0]["visibleBins"]), ("gray", 118))

    def test_compact_probe_has_no_timer_mask_and_needs_a_visible_endpoint(self):
        profile = "hubProbe40Compact"
        clear, hidden, unreadable = self.read(
            profile, fixture(profile, 35), fixture(profile, 35, cover=(105, 148)),
            fixture(profile, 0, muted=True, width=9))
        self.assertEqual(clear["status"], "bounded")
        self.assertLessEqual(clear["arcLowerPercent"], 35)
        self.assertGreaterEqual(clear["arcUpperPercent"], 35)
        self.assertEqual((hidden["status"], hidden["reason"]), ("obscured", "endpoint"))
        self.assertEqual((unreadable["status"], unreadable["reason"]), ("rejected", "ring"))

    def test_hands_and_refresh_button_can_hide_endpoint(self):
        rows = self.read("timer40", fixture(level=34), fixture(level=50, cover=(147, 216)),
                         fixture(level=90, cover=(0, 85)), fixture(cover=(200, 214)))
        self.assertEqual([r["status"] for r in rows], ["obscured"] * 3 + ["bounded"])
        self.assertEqual(rows[0]["reason"], "endpoint")
        self.assertEqual(rows[2]["reason"], "coverage")

    def test_disconnected_colors_and_wrong_direction(self):
        rows = self.read("timer40", fixture(mixed=True), fixture(island=True), fixture(mirrored=True))
        self.assertEqual([r["reason"] for r in rows],
                         ["inconsistent_color", "disconnected_arc", "disconnected_arc"])

    def test_bad_input_wrong_geometry_and_missing_speaker(self):
        rows = self.read("timer40", b"not a png", fixture("probe44"), fixture(speaker=False),
                         fixture(shift=6), fixture(width=9), fixture(transparent=True), fixture()[:120],
                         fixture(level=90, cover=(0, 97)))
        self.assertTrue(all(r["status"] == "rejected" for r in rows))
        self.assertEqual(rows[2]["reason"], "speaker")
        self.assertEqual(rows[4]["reason"], "ring")

    def test_wrong_profile_at_same_dimensions(self):
        for profile, other in (("probe44", "probe44Compact"), ("hubTimer40", "hubProbe40Compact"),
                               ("hubProbe40Compact", "hubTimer40")):
            with self.subTest(profile=profile):
                row, = self.read(profile, fixture(other))
                self.assertEqual(row["status"], "rejected")
        proc = subprocess.run([self.tool, "unknown", "irrelevant.png"], capture_output=True, timeout=10)
        self.assertEqual(proc.returncode, 2)
        self.assertFalse(proc.stdout)
