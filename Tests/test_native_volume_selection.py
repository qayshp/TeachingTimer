# SPDX-License-Identifier: MPL-2.0
"""Synthetic journals for the production adapter in its separate selection host."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location(
    "volume_selection", Path(__file__).resolve().parents[1] / "tools/native-volume-probe/check_selection.py")
selection = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(selection)


def fixture(serial="synthetic"):
    events = []

    def emit(name, **details):
        events.append({"event": name, "details": {"launchID": serial, "launchElapsedSeconds": str(len(events)),
                                                   **details}})

    def callbacks(index, focus):
        state = "true" if focus else "false"
        for event in ("volume_focus_requested", "volume_focus_call", "volume_focus_call_returned"):
            emit(event, source="update", controlID="original", requestID=str(index), actualFocus="unobserved",
                 call="focus" if focus else "resignFocus", settlingSeconds="0.0",
                 requestedFocus=state, lastViewTimerPageSelected=state)

    emit("app_launched")
    emit("selection_test_begin", serial=serial)
    emit("volume_control_created", controlID="original")
    callbacks(0, True)
    for trial, dwell in enumerate([100, 200, 600, 1200] * 3, 1):
        emit("synthetic_media", trial=str(trial), dwellMS=str(dwell))
        emit("page_selection_changed", selectedPage="nowPlaying", scenePhase="active")
        emit("page_appeared", observedPage="nowPlaying")
        emit("media_reload_requested", source="page_entry")
        emit("page_appeared", observedPage="nowPlaying")
        callbacks(2 * trial - 1, False)
        emit("synthetic_timer", trial=str(trial))
        callbacks(2 * trial, True)
        emit("page_selection_changed", selectedPage="classProgress", scenePhase="active")
        emit("page_appeared", observedPage="classProgress")
    emit("selection_test_finished", serial=serial)
    return events


class SelectionChecks(unittest.TestCase):
    def test_fresh_run_ignores_previous_launch_and_allows_media_reload_appearances(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "journal.json"
            path.write_text(json.dumps(fixture("old") + fixture()))
            rows = selection.read_run(path, "synthetic", timeout=0)
            self.assertEqual(selection.read_run(path, "other", timeout=0), [])
        summary = selection.analyze(rows, "synthetic")
        self.assertEqual((summary["roundTrips"], summary["controls"], summary["requests"]), (12, 1, 25))
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            selection.current_run(rows + rows, "synthetic")

    def test_no_departure_or_return_requests_fails_even_with_page_appearances(self):
        journal = [e for e in fixture() if e["details"].get("requestID") not in ("23", "24")]
        with self.assertRaisesRegex(ValueError, "missing or extra focus callback"):
            selection.analyze(journal, "synthetic")

    def test_wrong_control_or_delay_stale_selection_and_mixed_requests_fail(self):
        for key, value in (("controlID", "new"), ("settlingSeconds", "0.25"), ("lastViewTimerPageSelected", "true"),
                           ("actualFocus", "true"), ("requestID", "0"), ("launchID", "other"),
                           ("launchElapsedSeconds", "nan")):
            with self.subTest(key=key):
                rows = fixture()
                row = next(e for e in rows if e["details"].get("requestID") == "1")
                row["details"][key] = value
                with self.assertRaises(ValueError):
                    selection.analyze(rows, "synthetic")

    def test_only_change_callback_phase_is_used_for_active_page_check(self):
        rows = fixture()
        for row in rows:
            if row["event"].startswith("synthetic_"):
                row["details"]["scenePhase"] = "inactive"
        selection.analyze(rows, "synthetic")
        next(e for e in rows if e["event"] == "page_selection_changed")["details"]["scenePhase"] = "inactive"
        with self.assertRaisesRegex(ValueError, "missing active page"):
            selection.analyze(rows, "synthetic")

    def test_incomplete_or_missing_comparisons_do_not_pass(self):
        for event in ("selection_test_finished", "page_selection_changed", "page_appeared", "media_reload_requested",
                      "volume_control_created", "synthetic_timer", "synthetic_media"):
            with self.subTest(missing=event):
                rows = [e for e in fixture() if e["event"] != event]
                with self.assertRaises(ValueError):
                    selection.analyze(rows, "synthetic")


if __name__ == "__main__":
    unittest.main()
