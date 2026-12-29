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


def interrupted():
    rows, base = [], 0

    def emit(at, name, **details):
        info = dict(launchID="test", launchElapsedSeconds=str(base + at), appState="active", phase="idle")
        rows.append(dict(event=name, details=dict(info, **details)))

    def focus(at, wants, selected=True, source="update", delayed=False, waiting=False):
        token, state = str(len(rows)), str(wants).lower()
        fields = dict(controlID="same", requestID=token, source=source, requestedFocus=state,
                      call="focus" if wants else "resignFocus", volumeRequestGeneration=str(i + 1 - waiting),
                      settlingSeconds="0.25" if delayed else "0.0", actualFocus="unobserved",
                      lastViewTimerPageSelected=str(selected).lower(), latestRequestID=token, latestRequestedFocus=state,
                      supersededRequest="false", controlDismantled="false")
        for name in selection.REQUESTS[:1] if delayed else selection.REQUESTS:
            emit(at, name, **fields)
        return fields

    emit(0, "app_launched")
    emit(0, "selection_test_begin", serial="test", cancellation="true")
    for i, dwell in enumerate((0, 100, 400, 400, 100)):
        base = i * 2
        source = "background_return" if i else "startup"
        if i:
            emit(0, "synthetic_revision", trial=str(i))
            focus(0, False, waiting=True)
        setup = dict(source=source, backgroundRevision=str(i), setupAttemptID=str(i + 1), settlingSeconds="1.0")
        emit(0, "volume_setup_scheduled", **setup)
        emit(1, "volume_setup_requested", **setup, controlReplaced="false", volumeRequestGeneration=str(i + 1))
        if not i:
            emit(1, "volume_control_created", controlID="same")
            focus(1, True)
        else:
            focus(1, False, source="refocus")
            pending = focus(1, True, source="refocus", delayed=True)
            emit(1.02, "synthetic_media", trial=str(i), dwellMS=str(dwell))
            emit(1.02, "page_selection_changed", selectedPage="nowPlaying", scenePhase="active")
            emit(1.02, "page_appeared", observedPage="nowPlaying")
            emit(1.02, "media_reload_requested", source="page_entry")
            away = focus(1.03, False, selected=False)
            timer = 1.02 + dwell / 1000
            emit(timer, "synthetic_timer", trial=str(i))
            emit(timer, "page_selection_changed", selectedPage="classProgress", scenePhase="active")
            emit(timer, "page_appeared", observedPage="classProgress")
            back = focus(timer + 0.01, True)
            latest = away if dwell == 400 else back
            pending.update(supersededRequest="true", secondsSinceRequest="0.26")
            for key in ("latestRequestID", "latestRequestedFocus", "lastViewTimerPageSelected"):
                pending[key] = latest[key]
            emit(1.26, "volume_focus_call_skipped", **pending)
        emit(timer + 0.02 if i else 1.01, "volume_setup_focus_returned", source=source,
             completion="focus_call_returned", volumeRequestGeneration=str(i + 1))
    emit(1.7, "selection_test_finished", serial="test")
    return sorted(rows, key=lambda e: float(e["details"]["launchElapsedSeconds"]))


class SelectionChecks(unittest.TestCase):
    def test_pending_return_before_and_after_deadline(self):
        rows = interrupted()
        with self.assertRaisesRegex(ValueError, "Wrong selection mode"):
            selection.analyze(rows, "test")
        report = selection.analyze(rows, "test", True)
        self.assertEqual((report["requests"], report["superseded"]), (21, 4))
        self.assertEqual([t["timerMinusDeadlineMS"] < 0 for t in report["trials"]], [True, False, False, True])

    def test_missed_deadline_fails_even_before_the_delayed_skip(self):
        rows = interrupted()
        for e in rows:
            t = float(e["details"]["launchElapsedSeconds"])
            if 3.11 < t < 3.25:
                e["details"]["launchElapsedSeconds"] = "3.255"
        with self.assertRaisesRegex(ValueError, "Missed cancellation window"):
            selection.analyze(rows, "test", True)

    def test_stale_invocation_rearming_and_wrong_skip_fail(self):
        for name, key, value in (("volume_focus_call_skipped", "latestRequestID", "other"),
                                 ("volume_focus_call_skipped", "supersededRequest", "false"),
                                 ("volume_focus_call_skipped", "secondsSinceRequest", "0.1"),
                                 ("volume_focus_call_skipped", "requestID", "unknown"),
                                 ("volume_focus_call_returned", "settlingSeconds", "0.25"),
                                 ("volume_setup_requested", "controlReplaced", "true"),
                                 ("synthetic_media", "dwellMS", "250"),
                                 ("volume_focus_call_skipped", "event", "volume_focus_call")):
            rows = interrupted()
            item = next(e for e in rows if e["event"] == name and float(e["details"]["launchElapsedSeconds"]) >= 3.1)
            (item if key == "event" else item["details"])[key] = value
            with self.subTest(event=name, key=key), self.assertRaises(ValueError):
                selection.analyze(rows, "test", True)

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
