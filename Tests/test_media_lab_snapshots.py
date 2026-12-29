# SPDX-License-Identifier: MPL-2.0
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


HERE = Path(__file__).resolve().parents[1] / "tools/media-lab"
spec = importlib.util.spec_from_file_location("media_snapshots", HERE / "snapshots.py")
snapshots = importlib.util.module_from_spec(spec)
spec.loader.exec_module(snapshots)


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)
        self.folder = self.out / "attachments"
        self.folder.mkdir()
        self.manifest = []
        for index in range(2):
            for tag, ext in [("screen", "png"), ("values", "json")]:
                name = f"sample-{index}-{tag}_0.{ext}"
                (self.folder / name).write_text(json.dumps({
                    "index": index, "started": index + 1, "read": index + 1.01, "ended": index + 1.1,
                    "rows": [
                        {"numericValue": "67%", "label": "play", "hasOtherValue": False},
                        {"numericValue": "private", "label": "other", "hasOtherValue": False},
                    ],
                }))
                self.manifest.append(dict(deviceId="SIM", isAssociatedWithFailure=False,
                                          suggestedHumanReadableName=name, exportedFileName=name))

    def read(self):
        payload = [{"attachments": list(reversed(self.manifest))}]
        (self.folder / "manifest.json").write_text(json.dumps(payload))
        return snapshots.summarize(self.folder, "SIM", 2)

    def test_device_limited_to_booted_watch_sim(self):
        for platform, state, available, n in (("iOS", "Booted", True, 1), ("watchOS", "Shutdown", True, 1),
                                              ("watchOS", "Booted", False, 1), ("watchOS", "Booted", True, 2),
                                              ("watchOS", "Booted", True, 0)):
            devices = [{"udid": "SIM", "state": state, "isAvailable": available}] * n
            with self.assertRaises(ValueError):
                snapshots.preflight("SIM", {"devices": {f"runtime.{platform}-27": devices}})
        snapshots.preflight("SIM", {"devices": {"runtime.watchOS-27": [{
            "udid": "SIM", "state": "Booted", "isAvailable": True,
        }]}})

    def test_collectable_pairs_preserve_order_and_exclude_unrelated_values(self):
        report = self.read()
        self.assertEqual([r["index"] for r in report], [0, 1])
        self.assertEqual(report[1]["buttonValues"], ["67%"])
        self.assertNotIn("private", json.dumps(report))

    def test_missing_duplicate_and_wrong_source(self):
        original = self.manifest.copy()
        for altered in [original[:-1], original + [original[0]],
                        [dict(original[0], deviceId="other")] + original[1:],
                        [dict(original[0], isAssociatedWithFailure=True)] + original[1:],
                        [dict(original[0], exportedFileName="../outside.png")] + original[1:]]:
            self.manifest = altered
            with self.assertRaises(ValueError):
                self.read()

    def test_timestamp_overlap_rejected(self):
        second = self.folder / "sample-1-values_0.json"
        obj = json.loads(second.read_text())
        obj["started"] = 1.05
        second.write_text(json.dumps(obj))
        with self.assertRaises(ValueError):
            self.read()

    def test_clone_cannot_point_to_regular_ui_tests(self):
        project = snapshots.test_project(self.out)
        text = (project / "project.pbxproj").read_text()
        self.assertIn("SUPPORTED_PLATFORMS = watchsimulator", text)
        self.assertIn("MediaSnapshots.swift", text)
        self.assertNotIn("WatchFaceChecks.swift", text)
        self.assertIn("teachingtimer.mediasnapshots", text)
