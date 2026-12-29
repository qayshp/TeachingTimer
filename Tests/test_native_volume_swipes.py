# SPDX-License-Identifier: MPL-2.0
"""Synthetic launch journals for the ProductionFocus XCTest."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/native-volume-probe"))
from check_swipes import check


def fixture(launch="new"):
    rows = []

    def emit(event, **details):
        rows.append(dict(event=event, details=dict(launchID=launch, launchElapsedSeconds=str(len(rows)),
                                                  sceneState="active", phase="idle", **details)))

    def callbacks(focus, gen, sheet=False, timer=True, refresh=False):
        token = str(len(rows))
        for event in ("volume_focus_requested", "volume_focus_call", "volume_focus_call_returned"):
            emit(event, controlID="same", requestID=token, latestRequestID=token, supersededRequest="false",
                 requestedFocus=str(focus).lower(), call="focus" if focus else "resignFocus",
                 source="refocus" if refresh else "update", volumeRequestGeneration=str(gen),
                 settlingSeconds="0.25" if refresh and focus else "0.0", secondsSinceRequest="0.26",
                 lastViewTimerPageSelected=str(timer).lower(), lastViewClassSheetRequested=str(sheet).lower(),
                 lastViewClassRecoveryNotice="false", lastViewLuminanceReduced="false", actualFocus="unobserved")

    def draft(gen):
        for opened in (True, False):
            callbacks(not opened, gen, sheet=opened)
            emit("class_sheet_state_changed", lastViewClassSheetRequested=str(opened).lower())

    emit("app_launched")
    emit("volume_setup_scheduled", source="startup", backgroundRevision="0")
    emit("volume_setup_requested", source="startup", backgroundRevision="0", volumeRequestGeneration="1")
    emit("volume_control_created", controlID="same", origin="companion")
    callbacks(True, 1)
    emit("volume_setup_focus_returned", source="startup", actualFocus="unobserved")
    draft(1)
    timer, media = "classProgress", "nowPlaying"
    for generation in (1, 2):
        if generation == 2:
            emit("volume_refresh_requested", source="timer_tap", controlReplaced="false", volumeRequestGeneration="2")
            callbacks(False, 2, refresh=True)
            callbacks(True, 2, refresh=True)
            emit("volume_refresh_completed", source="timer_tap", completion="focus_call_returned",
                 actualFocus="unobserved", audioRecovery="unobserved", volumeRequestGeneration="2")
        for page in (media, timer) * 3:
            emit("page_appeared", observedPage=page)
            emit("page_selection_changed", selectedPage=page, previousPage=media if page == timer else timer,
                 scenePhase="active", luminanceReduced="false")
            if page == media:
                emit("media_reload_requested", source="page_entry")
            callbacks(page == timer, generation, timer=page == timer)
    draft(2)
    return rows


class SwipeChecks(unittest.TestCase):
    def test_complete_launch_with_and_without_previous_journal(self):
        before, after = fixture("earlier"), fixture()
        self.assertEqual(check(before + after, before), check(after))
        result = check(after)
        self.assertEqual((result["requests"], result["mediaRoundTrips"], result["classDismissals"]), (19, 6, 2))
        self.assertEqual(result["actualFocus"], "unobserved")

    def test_prior_launch_or_unrelated_change(self):
        rows = fixture()
        for captured, before in ((rows + rows, []), (rows + rows, rows), (rows, fixture("other")), (rows[:-1], [])):
            with self.assertRaises(ValueError):
                check(captured, before)

    def test_missing_events_or_control_changes(self):
        for event in ("page_selection_changed", "media_reload_requested", "volume_refresh_completed",
                      "volume_focus_call", "class_sheet_state_changed", "page_appeared"):
            with self.subTest(event=event), self.assertRaises(ValueError):
                check([r for r in fixture() if r["event"] != event])
        for key, value in (("controlID", "new"), ("requestID", "unexpected"), ("settlingSeconds", "0.25"),
                           ("lastViewClassRecoveryNotice", "true"), ("lastViewClassSheetRequested", "true"),
                           ("lastViewTimerPageSelected", "false"), ("volumeRequestGeneration", "2")):
            rows = fixture()
            next(r for r in rows if r["event"] == "volume_focus_call")["details"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                check(rows)

    def test_skipped_or_early_manual_call(self):
        for skipped in (False, True):
            rows = fixture()
            row = next(r for r in rows if r["event"] == "volume_focus_call" and r["details"]["settlingSeconds"] == "0.25")
            if skipped:
                row["event"] = "volume_focus_call_skipped"
            else:
                row["details"]["secondsSinceRequest"] = "0.05"
            with self.assertRaises(ValueError):
                check(rows)
