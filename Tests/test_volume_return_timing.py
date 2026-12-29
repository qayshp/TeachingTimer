# SPDX-License-Identifier: MPL-2.0
"""Synthetic app journals only. No Watch, Simulator or private capture is required."""
from datetime import date
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOL = Path(__file__).resolve().parents[1] / "tools/native-volume-probe/return_timing.py"
SPEC = importlib.util.spec_from_file_location("return_timing", TOOL)
timing = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(timing)


def event(t, name, scene="active", **fields):
    details = dict(launchID="private-launch", launchElapsedSeconds=str(t), sceneState=scene,
                   appState="active", **fields)
    return dict(timestamp="2001-01-02T01:00:00Z", event=name, details=details)


def pair():
    first = event(0, timing.SCENE, previousSceneState="background", selectedPage="classProgress")
    inactive = event(.05, timing.SCENE, "inactive", previousSceneState="active")
    second = event(.4, timing.SCENE, previousSceneState="inactive")
    focus = dict(call="focus", requestedFocus="true", controlID="private-control", requestID="private-id",
                 latestRequestID="private-id", supersededRequest="false", settlingSeconds="0.25")
    rows = [first, event(.06, timing.CANCEL, "inactive", source="background_return"),
            event(.15, "volume_focus_requested", "inactive", secondsSinceRequest="0", **focus),
            event(.401, "volume_focus_call", secondsSinceRequest="0.251", **focus),
            event(.405, "volume_focus_call_returned", secondsSinceRequest="0.255", **focus)]
    return rows, [inactive, second]


class TimingTests(unittest.TestCase):
    def test_request_inside_window_call_outside_and_pacific_date(self):
        runtime, interface = pair()
        runtime.append(event(.02, "volume_focus_requested", call="resignFocus", requestedFocus="false"))
        report = timing.analyze(runtime, interface, date(2001, 1, 1))
        self.assertEqual(report["windows"], [{"page": "classProgress", "inactiveMs": 50, "secondActiveMs": 400,
                                             "cancelMs": [60], "focus": [["request", 150, "inactive"]]}])
        self.assertEqual(report["states"]["request"], {"inactive/active": 1})
        self.assertEqual(report["states"]["return"], {"active/active": 1})
        self.assertEqual(report["delayedReturns"], 1)
        self.assertEqual(report["dayFocus"][-1]["sinceActivationMs"], 405)
        self.assertEqual(report["dayFocus"][-1]["sinceRequestMs"], 255)
        self.assertNotIn("private-", json.dumps(report))
        self.assertEqual(timing.analyze(runtime, interface, date(2001, 1, 2))["dayFocus"], [])

    def test_actual_inactive_call_and_return_are_counted(self):
        runtime, interface = pair()
        interface[-1]["details"]["launchElapsedSeconds"] = "0.41"
        for item in runtime[-2:]:
            item["details"].update(sceneState="inactive", appState="inactive")
        result = timing.analyze(runtime, interface)
        self.assertEqual(result["states"]["call"], {"inactive/inactive": 1})
        self.assertEqual(result["windows"][0]["focus"][-1], ["return", 405, "inactive"])

    def test_superseded_sheet_request_has_no_call(self):
        runtime, interface = pair()
        runtime.pop(-2)
        runtime[-1]["event"] = "volume_focus_call_skipped"
        runtime[-1]["details"].update(supersededRequest="true", latestRequestID="later",
                                      lastViewClassSheetRequested="true")
        result = timing.analyze(runtime, interface)
        self.assertEqual(result["supersededWithSheet"], 1)
        self.assertEqual(result["states"]["call"], {})
        self.assertEqual(result["delayedReturns"], 0)

    def test_no_join_through_background_or_across_launches(self):
        runtime, interface = pair()
        runtime = [runtime[0], event(.2, timing.SCENE, "background", previousSceneState="inactive")]
        interface = interface[:1]
        other, more = pair()
        for row in other + more:
            row["details"]["launchID"] = "new"
        result = timing.analyze(runtime + other, interface + more)
        self.assertEqual((result["excluded"], len(result["windows"])), (1, 1))
        self.assertEqual(timing.analyze(runtime[:1], interface)["excluded"], 1)

    def test_reject_tied_or_nonfinite_time_bad_scene_and_broken_request(self):
        for index, key, value in [(3, "launchElapsedSeconds", "0.4"), (1, "launchElapsedSeconds", "nan"),
                                  (4, "sceneState", "inactive"), (3, "controlID", "different"),
                                  (4, "requestID", "different"), (3, "secondsSinceRequest", "0.23")]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                runtime, interface = pair()
                runtime[index]["details"][key] = value
                timing.analyze(runtime, interface)
        runtime, interface = pair()
        for inputs in ((runtime[:-1], interface), (runtime, []), (runtime, interface[1:]), (interface, runtime)):
            with self.assertRaises(ValueError):
                timing.analyze(*inputs)

    def test_cli_error_keeps_input_paths_and_data_private(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "private-input.json"
            path.write_text("private-sample")
            result = subprocess.run([sys.executable, TOOL, path, path], capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 2)
            self.assertFalse(result.stdout)
            self.assertNotIn(b"private-", result.stderr)
