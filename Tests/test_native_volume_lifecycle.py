# SPDX-License-Identifier: MPL-2.0
"""Offline synthetic checks. These never launch a simulator or connect to a phone."""

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

MODULE_PATH = Path(__file__).resolve().parents[1] / "tools/native-volume-probe/run_lifecycle.py"
SPEC = importlib.util.spec_from_file_location("volume_lifecycle", MODULE_PATH)
lifecycle = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(lifecycle)

RUN = "11111111-1111-4111-8111-111111111111"
DEFAULT = ("retain", "isolated", "class-first")


def fixture(arm=DEFAULT):
    mode, host, order = arm
    events = []
    fields = {"mode": mode, "host": host, "order": order, "synthetic": "true",
              "actualFocus": "unobserved", "phoneVolume": "unobserved", "output": "unobserved",
              "class": "0", "setups": "0", "page": "0"}

    def emit(name, **details):
        events.append({"event": name, "runID": RUN, "sequence": len(events) + 1,
                       "uptime": len(events) / 4, "details": {**fields, **details}})

    def focus(refresh=False):
        request = dict(identity, token=str(len(events)), focused=str(fields["page"] == "0").lower(),
                       delay="0.25" if refresh else "0.0")
        if refresh:
            emit("resign_call", **request)
            emit("resign_returned", **request)
        for event in ("focus_requested", "focus_call", "focus_returned"):
            emit(event, **request)

    emit("launched")
    emit("page_appeared", observed="0")
    for number in ("1", "2"):
        if order == "setup-first":
            fields["setups"] = number
            emit("setup_marked")
        fields["class"] = number
        emit("class_started")
        if number == "1" or mode == "fresh-per-class":
            identity = {"controlID": "widget-" + number, "controlGeneration": number}
            emit("created", **identity)
            if number == "2":
                emit("dismantled", controlID="widget-1", controlGeneration="1")
            focus()
            if host == "timeline":
                emit("control_frame", **identity, frameEpoch="100")
                emit("control_frame", **identity, frameEpoch="101")
        emit("timeline_sample", frameEpoch=number)
        if order == "class-first":
            fields["setups"] = number
            emit("setup_marked")
        emit("refresh_requested", source="synthetic")
        focus(refresh=True)
        for page in ("1", "0"):
            fields["page"] = page
            emit("page_changed", selected=page)
            emit("page_disappeared", observed="0" if page == "1" else "1")
            emit("page_appeared", observed=page)
            focus()
        emit("refresh_requested", source="simulated_background_return")
        focus(refresh=True)
    emit("synthetic_finished")
    return events


class NativeVolumeChecks(unittest.TestCase):
    def test_matrix_preserves_controls_and_exercises_two_media_returns(self):
        self.assertEqual(len(set(lifecycle.ARMS)), 8)
        for arm in lifecycle.ARMS:
            with self.subTest(arm=arm):
                result = lifecycle.analyze(fixture(arm), arm, RUN)
                self.assertEqual(result["controlCount"], 1 if arm[0] == "retain" else 2)
                self.assertEqual(len(result["pageReturnToCallReturnMS"]), 2)

    def test_rejects_false_observations_mixed_runs_and_lost_boundaries(self):
        for key, value in (("actualFocus", "true"), ("phoneVolume", "0.2"), ("synthetic", "false"),
                           ("host", "timeline"), ("order", "setup-first")):
            with self.subTest(key=key):
                events = fixture()
                events[4]["details"][key] = value
                with self.assertRaises(ValueError):
                    lifecycle.analyze(events, DEFAULT, RUN)
        for key, value in (("runID", "old"), ("sequence", 0), ("uptime", -1), ("uptime", float("nan"))):
            with self.subTest(key=key):
                events = fixture()
                events[3][key] = value
                with self.assertRaises(ValueError):
                    lifecycle.analyze(events, DEFAULT, RUN)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            lifecycle.analyze(fixture()[:-1], DEFAULT, RUN)

    def test_wrong_identity_missing_media_call_and_delayed_media_return_fail(self):
        arm = ("fresh-per-class", "timeline", "setup-first")
        for key, value in (("controlID", "widget-1"), ("delay", "0.25"), ("token", "stale"),
                           ("focused", "false"), ("controlGeneration", "1")):
            with self.subTest(key=key):
                events = fixture(arm)
                callback = [e for e in events if e["event"] == "focus_returned"][-2]
                callback["details"][key] = value
                with self.assertRaisesRegex(ValueError, "wrong control"):
                    lifecycle.analyze(events, arm, RUN)
        for name in ("setup_marked", "created", "focus_call", "dismantled", "control_frame", "timeline_sample",
                     "page_appeared", "page_disappeared"):
            with self.subTest(missing=name):
                events = fixture(arm)
                next(e for e in events if e["event"] == name)["event"] = "appeared"
                with self.assertRaises(ValueError):
                    lifecycle.analyze(events, arm, RUN)

    def test_old_view_argument_is_reported_and_does_not_excuse_missing_requests(self):
        events = fixture()
        entry = next(e for e in events if e["event"] == "page_changed")
        fields = dict(entry["details"], renderedPage="0")
        events.insert(entry["sequence"], dict(entry, event="selection_mismatch", details=fields))
        for index, event in enumerate(events, 1):
            event["sequence"] = index
        self.assertEqual(lifecycle.analyze(events, DEFAULT, RUN)["stalePageArguments"], 1)
        for event in events[entry["sequence"]:]:
            if event["event"] == "focus_requested":
                event["event"] = "skipped"
                break
        with self.assertRaisesRegex(ValueError, "missing or reordered"):
            lifecycle.analyze(events, DEFAULT, RUN)

    def test_dismantle_must_precede_the_next_control_call_and_refresh_must_settle(self):
        arm = ("fresh-per-class", "isolated", "class-first")
        events = fixture(arm)
        removal = next(e for e in events if e["event"] == "dismantled")
        events.remove(removal)
        events.insert(-1, removal)
        for index, event in enumerate(events, 1):
            event["sequence"] = index
            event["uptime"] = index / 4
        with self.assertRaisesRegex(ValueError, "old control"):
            lifecycle.analyze(events, arm, RUN)
        events = fixture()
        first_refresh = next(e for e in events if e["event"] == "focus_call" and e["details"]["delay"] == "0.25")
        first_refresh["uptime"] -= 0.20
        with self.assertRaisesRegex(ValueError, "did not settle"):
            lifecycle.analyze(events, DEFAULT, RUN)

    def test_identify_requires_one_booted_watch_simulator_before_accessing_app(self):
        watch = "com.apple.CoreSimulator.SimRuntime.watchOS-27-3"
        for runtime, state, selector in ((watch, "Shutdown", "A"), (watch, "Booted", "booted"),
                                         ("com.apple.CoreSimulator.SimRuntime.iOS-27-3", "Booted", "A")):
            inventory = {"devices": {runtime: [{"udid": "A", "state": state}]}}
            with patch.object(lifecycle, "simctl", return_value=json.dumps(inventory)) as simctl:
                with self.assertRaises(ValueError):
                    lifecycle.identify(selector)
                simctl.assert_called_once_with("list", "devices", "available", "-j")

    def test_previous_completed_journal_is_never_scored_for_new_run(self):
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder) / "Documents"
            data.mkdir()
            (data / "VolumeProbe.json").write_text(json.dumps(fixture()))
            capture = Path(folder) / "capture.json"
            with patch.object(lifecycle, "simctl", side_effect=["launched", folder]), \
                    patch.object(lifecycle.time, "monotonic", side_effect=[0, 1, 26]), \
                    patch.object(lifecycle.time, "sleep"):
                with self.assertRaisesRegex(ValueError, "no matching run"):
                    lifecycle.collect("SIM", DEFAULT, capture)
            self.assertEqual(json.loads(capture.read_text()), [])


if __name__ == "__main__":
    unittest.main()
