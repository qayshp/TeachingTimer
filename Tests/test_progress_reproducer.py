# SPDX-License-Identifier: MPL-2.0
"""Offline checks of the exact source package and extracted comparison plan."""
import hashlib
import importlib.util
import json
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("progress_export", ROOT / "tools/progress-reproducer/export.py")
pack = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pack)
AUDIO = "tools/watch-audio-probe/"
HOST = "tools/now-playing-progress-probe/"


class ReproducerTests(unittest.TestCase):
    def setUp(self):
        work = ROOT / "work"
        work.mkdir(exist_ok=True)
        temporary = tempfile.TemporaryDirectory(dir=work)
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.zip = self.folder / "WatchProgress.zip"

    def test_original_sources_checksums_and_extracted_plan(self):
        for revision in (pack.HOST, pack.PLAYER):
            if subprocess.run(["git", "cat-file", "-e", revision], cwd=ROOT, capture_output=True).returncode:
                self.skipTest(f"Historical fixture revision {revision} unavailable in this checkout")
        (self.folder / "private.log").write_text("private")
        digest = pack.export(self.zip)
        self.assertEqual(digest, hashlib.sha256(self.zip.read_bytes()).hexdigest())
        self.assertEqual(pack.export(self.folder / "second.zip"), digest)
        files = {"LICENSE", "README.md", "SHA256SUMS", HOST + "NowPlayingProgressProbe.swift",
                 AUDIO + "WatchAudioProbe.swift", AUDIO + "observe.py", AUDIO + "progress_analysis.py",
                 AUDIO + "progress_log.py", AUDIO + "Info.plist", HOST + "Info.plist",
                 AUDIO + "build.sh", HOST + "build.sh"}
        with zipfile.ZipFile(self.zip) as archive:
            self.assertEqual(archive.namelist(), sorted("WatchProgress/" + name for name in files))
            archive.extractall(self.folder)
        root = self.folder / "WatchProgress"
        sums = (root / "SHA256SUMS").read_text()
        self.assertEqual(sums, "".join(f"{hashlib.sha256((root / name).read_bytes()).hexdigest()}  {name}\n"
                                       for name in sorted(files - {"SHA256SUMS"})))
        host = (root / HOST / "NowPlayingProgressProbe.swift").read_text()
        self.assertEqual(host.count("NowPlayingView()"), 1)
        self.assertNotIn("ProcessInfo", host)
        for revision in (pack.HOST, pack.PLAYER):
            self.assertIn(revision, (root / "README.md").read_text())
        for name in files:
            self.assertNotIn("/Users/", (root / name).read_text())

        # Run the bundled script with no Xcode tools on PATH, outside the source tree's tools/.
        subprocess.run([sys.executable, AUDIO + "observe.py", "--simulator", "PLAN_ONLY", "--output", "work/plan",
                        "--round-trip", "--host", "system", "--arm", "baseline", "--explicit-playback-state"],
                       cwd=root, env={"PATH": ""}, check=True, capture_output=True)
        plan = json.loads((root / "work/plan/manifest.json").read_bytes())
        source, bare = (plistlib.loads((root / name / "Info.plist").read_bytes()) for name in (AUDIO, HOST))
        self.assertEqual(plan["sourceBundle"], source["CFBundleIdentifier"])
        self.assertEqual(plan["roundTrip"], ["com.apple.NanoNowPlaying", bare["CFBundleIdentifier"],
                                             "com.apple.NanoNowPlaying"])
        self.assertEqual(plan["sourceFlags"], ["--autoplay", "--progress-arm", "baseline",
                                              "--playback-limit-seconds", "96", "--explicit-playback-state"])
        self.assertEqual(plan["targets"], [4, 14, 27, 35, 45, 58, 66, 76, 89])
        self.assertFalse(plan["executeRequested"])
        self.assertEqual(plan["frames"], [])
        self.assertEqual(source["CFBundleVersion"], "9")
        for host, bundle in (("system", "com.apple.NanoNowPlaying"), ("bare", bare["CFBundleIdentifier"])):
            subprocess.run([sys.executable, AUDIO + "observe.py", "--simulator", "PLAN_ONLY",
                            "--host", host, "--arm", "fast", "--late-entry", "--explicit-playback-state",
                            "--output", "work/speed-" + host], cwd=root, env={"PATH": ""}, check=True,
                           capture_output=True)
            rate = json.loads((root / "work" / ("speed-" + host) / "manifest.json").read_bytes())
            self.assertEqual(rate["hostBundle"], bundle)
            self.assertEqual(rate["targets"], [17, 22, 27, 35, 46, 58])
            self.assertEqual(rate["sourceFlags"], ["--autoplay", "--progress-arm", "fast",
                                                  "--playback-limit-seconds", "65", "--explicit-playback-state"])
            self.assertFalse(rate["executeRequested"])

    def test_reject_unreviewed_guide_and_missing_history_before_writing(self):
        with patch.object(pack, "GUIDE_SHA256", "other"), self.assertRaisesRegex(ValueError, "guide"):
            pack.export(self.zip)
        with patch.object(pack, "SOURCES", {"LICENSE": "0" * 40}), self.assertRaisesRegex(ValueError, "history"):
            pack.export(self.zip)
        self.assertFalse(self.zip.exists())

    def test_confine_archive_and_do_not_overwrite(self):
        alias = self.folder / "alias"
        alias.symlink_to(self.folder, target_is_directory=True)
        for invalid in (ROOT / "out.zip", alias / "file.zip", self.folder / "wrong.txt"):
            with self.subTest(path=invalid), self.assertRaises(ValueError):
                pack.export(invalid)
        self.zip.write_bytes(b"preserve")
        with patch.object(pack, "archive_files", return_value={}), self.assertRaises(FileExistsError):
            pack.export(self.zip)
        self.assertEqual(self.zip.read_bytes(), b"preserve")
