# SPDX-License-Identifier: MPL-2.0
"""Synthetic source and screenshot checks. No test launches an app or contacts a device."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

PROBES = Path(__file__).resolve().parents[1] / "tools/watch-audio-probe"
with patch.object(sys, "path", [str(PROBES), *sys.path]):
    import observe
    import progress_analysis as analysis
    import progress_log


def journal(arm="baseline", seconds=60, target=120):
    rows = []
    anchor = {}

    def append(event, offset, position):
        if event != "heartbeat":
            anchor.update(lastMetadataPosition=position, lastMetadataEvent=event,
                          lastMetadataUptime=100 + offset, lastMetadataTimestampUnix=1000 + offset,
                          lastMetadataRate=1, metadataPublishCount=1 if offset == 0 else 2)
            if event == "scheduled_queue":
                anchor.update(lastQueueCount=1, lastQueueIndex=0)
        rows.append(dict(runID="one", eventSequence=len(rows) + 1, event=event, progressArm=arm,
                         playerCurrentTime=position, playing=True, timestampUnix=1000 + offset + 0.002,
                         uptime=100 + offset + 0.002, duration=180, trackID=analysis.TRACK, route=["Headphones"],
                         routeGeneration=1, **anchor))

    append("launch_play", 0, 0)
    for t in range(1, seconds + 1):
        append("heartbeat", t, t + target - 30 if arm == "seek" and t > 30 else t)
        if t == 30 and arm != "baseline":
            append(analysis.ACTIONS[arm], 30.01, target if arm == "seek" else 30)
    if arm in analysis.SPEEDS:
        for row in rows:
            changed = row["lastMetadataEvent"] == analysis.ACTIONS[arm]
            row["lastMetadataRate"] = row["playerRate"] = analysis.SPEEDS[arm] if changed else 1
            if changed:
                row["playerCurrentTime"] = 30 + (row["playerCurrentTime"] - 30) * row["playerRate"]
    if arm == "seek" and target != 120:
        for row in rows:
            row["seekTargetSeconds"] = target
    return rows


def frames():
    return [{"file": f"{i}.png", "startedUnix": 1000 + t, "endedUnix": 1000 + t + 1.2}
            for i, t in enumerate(observe.TIMES)]


class SourceTests(unittest.TestCase):
    def test_independent_prerequisites_for_all_arms(self):
        for arm, count in (("baseline", 1), ("single", 2), ("seek", 2), ("queue", 2)):
            with self.subTest(arm=arm):
                result = analysis.analyze(journal(arm), arm, "one", frames())
                self.assertEqual(result["errors"], [])
                self.assertTrue(result["playerGatePassed"])
                self.assertTrue(result["frameTimingPassed"])
                self.assertFalse(result["nativeProgressVerified"])
                self.assertEqual(len(result["publications"]), count)
                self.assertEqual(result["heartbeatCount"], 60)
                self.assertEqual(result["lastPosition"], 150 if arm == "seek" else 60)
                self.assertEqual(result["brackets"][6]["firstPosition"], 122 if arm == "seek" else 32)

    def test_rate_probe_requires_matching_elapsed_publication_player_and_metadata(self):
        for arm, seconds in (("half", 45), ("fast", 75)):
            result = analysis.analyze(journal(arm), arm, "one", frames())
            self.assertEqual(result["errors"], [])
            self.assertEqual(result["lastPosition"], seconds)
        for index, key, value in ((4, "playerRate", 0.5), (45, "playerRate", 1),
                                  (50, "lastMetadataRate", 1), (43, "playerCurrentTime", 42)):
            with self.subTest(index=index, key=key):
                rows = journal("half")
                rows[index][key] = value
                self.assertFalse(analysis.analyze(rows, "half", "one")["playerGatePassed"])

    def test_queue_marker_never_counts_as_an_equivalent_update(self):
        for arm, index in (("queue", 12), ("queue", 42), ("single", 42)):
            rows = journal(arm)
            rows[index].update(lastQueueCount=2, lastQueueIndex=1)
            self.assertFalse(analysis.analyze(rows, arm, "one")["playerGatePassed"])
        rows = journal("queue")
        del rows[31]["lastQueueIndex"]
        self.assertFalse(analysis.analyze(rows, "queue", "one")["playerGatePassed"])

    def test_reverse_discontinuity_allowed_only_at_the_annotated_seek(self):
        for target in (10, 60, 120):
            rows = journal("seek", target=target)
            result = analysis.analyze(rows, "seek", "one", frames(), seek_target=target)
            self.assertTrue(result["frameTimingPassed"])
            self.assertEqual(result["seekTargetSeconds"], target)
            self.assertEqual(result["brackets"][6]["firstPosition"], target + 2)
        rows = journal("seek", target=10)
        self.assertFalse(analysis.analyze(rows, "seek", "one", frames(), seek_target=120)["playerGatePassed"])
        rows[36]["seekTargetSeconds"] = 120
        self.assertFalse(analysis.analyze(rows, "seek", "one", frames(), seek_target=10)["playerGatePassed"])
        rows = journal("seek", target=10)
        rows[36]["playerCurrentTime"] = rows[35]["playerCurrentTime"]
        self.assertFalse(analysis.analyze(rows, "seek", "one", frames(), seek_target=10)["playerGatePassed"])

    def test_manifest_requires_requested_target_even_if_actual_seek_is_self_consistent(self):
        rows = journal("seek", target=60)
        self.assertFalse(analysis.analyze(rows, "seek", "one", frames(), seek_target=10)["playerGatePassed"])
        self.assertFalse(analysis.analyze(journal("seek", target=45), "seek", "one")["playerGatePassed"])

    def test_no_image_claim_from_source_only(self):
        rows = journal()
        rows.append(dict(rows[-1], eventSequence=62, event="playback_limit_reached", playing=False))
        result = analysis.analyze(rows, "baseline", "one")
        self.assertTrue(result["playerGatePassed"])
        self.assertIsNone(result["frameTimingPassed"])
        self.assertFalse(result["nativeProgressVerified"])

    def test_explicit_state_is_one_write_even_across_the_intervention(self):
        for arm in analysis.ACTIONS:
            for mode in (True, False):
                rows = journal(arm)
                for row in rows:
                    row.update(explicitPlaybackState=mode, playbackStateWriteCount=int(mode),
                               reportedPlayingState=mode)
                result = analysis.analyze(rows, arm, "one", frames(), mode)
                self.assertTrue(result["playerGatePassed"])
                self.assertFalse(result["nativeProgressVerified"])
                self.assertFalse(analysis.analyze(rows, arm, "one", frames(), not mode)["playerGatePassed"])
                rows[35]["playbackStateWriteCount"] += 1
                self.assertFalse(analysis.analyze(rows, arm, "one", frames(), mode)["playerGatePassed"])
        self.assertFalse(analysis.analyze(journal(), "baseline", "one", frames(), True)["playerGatePassed"])

    def test_reference_clock_cannot_replace_real_progress(self):
        for value in (None, -1, True, "20", float("nan"), float("inf"), 19, 20.4):
            rows = journal()
            rows[20].update(playerCurrentTime=value, monotonicExpectedPosition=20)
            with self.subTest(value=value):
                self.assertFalse(analysis.analyze(rows, "baseline", "one")["playerGatePassed"])

    def test_one_bad_record_between_frames_invalidates_run(self):
        for key, value in (("runID", "two"), ("progressArm", "single"), ("playing", 1),
                           ("playing", False), ("metadataPublishCount", True), ("eventSequence", 1),
                           ("route", ["Speaker"]), ("routeGeneration", 2), ("event", "remote_pause"),
                           ("duration", 90), ("trackID", "other"), ("lastMetadataPosition", 0.05),
                           ("lastMetadataRate", True), ("lastMetadataUptime", 99.95),
                           ("timestampUnix", 1020.6), ("uptime", 119.65)):
            rows = journal()
            rows[20][key] = value
            with self.subTest(key=key, value=value):
                self.assertFalse(analysis.analyze(rows, "baseline", "one")["playerGatePassed"])

    def test_insufficient_coverage_failed_action_and_stale_anchors(self):
        for arm in ("baseline", "single", "seek"):
            rows = journal(arm)
            for invalid in ([], rows[:-12], rows[1:], rows[:12] + rows[15:]):
                with self.subTest(arm=arm, length=len(invalid)):
                    self.assertFalse(analysis.analyze(invalid, arm, "one")["playerGatePassed"])
        for event in ("scheduled_action_skipped", "remote_seek", "scheduled_republish"):
            rows = journal("seek")
            rows[31]["event"] = event
            self.assertFalse(analysis.analyze(rows, "seek", "one")["playerGatePassed"])
        for arm, position in (("seek", 30), ("single", 120)):
            rows = journal(arm)
            for row in rows[31:]:
                row["lastMetadataPosition"] = position
            self.assertFalse(analysis.analyze(rows, arm, "one")["playerGatePassed"])

    def test_frames_do_not_upgrade_bad_source_and_are_a_separate_gate(self):
        for index, start, end in ((0, 999, 1001), (0, 1004, 1009), (5, 1029, 1031),
                                  (3, 1014, 1013), (11, 1100, 1101), (5, 1029.5, 1030.1)):
            captures = frames()
            captures[index].update(startedUnix=start, endedUnix=end)
            result = analysis.analyze(journal("seek"), "seek", "one", captures)
            with self.subTest(index=index, start=start):
                self.assertTrue(result["playerGatePassed"])
                self.assertFalse(result["frameTimingPassed"])
                self.assertTrue(result["errors"])
        for captures in ([], frames()[1:], frames()[:6]):
            self.assertFalse(analysis.analyze(journal(), "baseline", "one", captures)["frameTimingPassed"])


class ServiceLogTests(unittest.TestCase):
    def test_match_source_pid_and_bundle_without_claiming_visibility(self):
        def event(process, message, pid=7):
            return json.dumps(dict(timestamp="2026-01-01 00:00:00.123456+0000", processID=pid,
                                   processImagePath="/private/path/" + process, eventMessage=message))

        skipped = "Setting identical nowPlayingInfo, skipping update."
        daemon = (f"{observe.BUNDLE} (7) watch-local-silent-pcm-180/Silent Watch PCM/"
                  "CalculatedPlaybackPosition: 120.01/PlaybackRate: 1.0> playbackState = Paused;")
        response = (f"bundleID[MR]={observe.BUNDLE} pid[MR]=7 state: Paused, rate: 0.0, title: Silent Watch PCM,\n"
                    "DurationSnapshot duration: 180.0, elapsedDuration: 120.0, rate: 0.0,")
        raw = "\n".join([
            event("WatchAudioProbe", skipped, 8), event("WatchAudioProbe", skipped),
            event("mediaremoted", daemon), event("mediaremoted", daemon.replace("(7)", "(70)")),
            event("NanoNowPlaying", response.replace("=7 ", "=70 ")),
            event("NanoNowPlayingViewService", response), event("unrelated", response),
            event("NanoNowPlaying", response.replace(observe.BUNDLE, "other")),
            event("NanoNowPlaying", response.replace("Silent Watch PCM", "<private>")), "{}",
        ])
        rows = progress_log.observations(raw, 7)
        self.assertEqual([r["observation"] for r in rows], ["identical_update_skipped", "daemon_item", "view_response"])
        self.assertEqual((rows[1]["state"], rows[1]["itemRate"]), ("Paused", 1))
        self.assertEqual((rows[2]["elapsed"], rows[2]["rate"]), (120, 0))
        self.assertNotIn("/private/path", json.dumps(rows))
        self.assertEqual(progress_log.observations("", 7), [])


class ObserverTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        (self.root / "work").mkdir()
        self.output = self.root / "work/capture"
        replace_root = patch.object(observe, "ROOT", self.root)
        replace_root.start()
        self.addCleanup(replace_root.stop)
        self.addCleanup(os.umask, os.umask(0o077))

    def invoke(self, *args):
        with contextlib.redirect_stdout(io.StringIO()):
            return observe.main(["--simulator", "watch", "--output", str(self.output), *args])

    def test_plan_only_does_not_query_or_control_devices(self):
        with patch.object(observe, "simctl") as simctl:
            self.assertEqual(self.invoke("--arm", "seek"), 0)
            simctl.assert_not_called()
        plan = json.loads((self.output / "manifest.json").read_text())
        self.assertEqual(plan["arm"], "seek")
        self.assertFalse(plan["executeRequested"])
        self.assertNotIn("analysis", plan)
        self.assertEqual(self.output.stat().st_mode & 0o777, 0o700)

    def test_sparse_plan_preserves_timing_requirements(self):
        with patch.object(observe, "simctl") as simctl:
            self.assertEqual(self.invoke("--arm", "seek", "--sparse-frames", "--explicit-playback-state"), 0)
            simctl.assert_not_called()
        plan = json.loads((self.output / "manifest.json").read_text())
        self.assertIn("--explicit-playback-state", plan["sourceFlags"])
        self.assertNotIn("--explicit-playback-state", plan["hostFlags"])
        captures = [frame for frame, target in zip(frames(), observe.TIMES) if target in plan["targets"]]
        self.assertEqual(len(captures), 6)
        self.assertTrue(analysis.analyze(journal("seek"), "seek", "one", captures)["frameTimingPassed"])
        captures[1]["endedUnix"] += 2
        self.assertFalse(analysis.analyze(journal("seek"), "seek", "one", captures)["frameTimingPassed"])

    def test_round_trip_requires_three_complete_windows_and_one_run(self):
        self.assertEqual(self.invoke("--host", "system", "--round-trip"), 0)
        plan = json.loads((self.output / "manifest.json").read_text())
        hosts = plan["roundTrip"]
        self.assertEqual(hosts, [observe.HOSTS[key] for key in ("system", "bare", "system")])
        shots = [dict(file=f"{i}.png", hostBundle=hosts[i // 3], startedUnix=1000 + t, endedUnix=1001 + t)
                 for i, t in enumerate(plan["targets"])]
        rows = journal(seconds=91)
        self.assertTrue(analysis.analyze(rows, "baseline", "one", shots, round_trip=hosts)["frameTimingPassed"])
        for invalid in (shots[:-1], shots[:2] + shots[3:], list(reversed(shots))):
            self.assertFalse(analysis.analyze(rows, "baseline", "one", invalid, round_trip=hosts)["frameTimingPassed"])
        shots[4]["hostBundle"] = hosts[0]
        self.assertFalse(analysis.analyze(rows, "baseline", "one", shots, round_trip=hosts)["frameTimingPassed"])

    def test_round_trip_rejects_intervention_before_launch(self):
        with patch.object(observe, "simctl") as simctl, contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                self.invoke("--execute", "--arm", "single", "--round-trip")
            simctl.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_seek_target_only_passed_to_the_seek_source(self):
        with patch.object(observe, "simctl") as simctl, contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                self.invoke("--arm", "single", "--seek-target-seconds", "10")
            with self.assertRaises(SystemExit):
                self.invoke("--arm", "seek", "--seek-target-seconds", "45")
            self.assertEqual(self.invoke("--arm", "seek", "--seek-target-seconds", "10"), 0)
            simctl.assert_not_called()
        plan = json.loads((self.output / "manifest.json").read_text())
        self.assertEqual(plan["seekTargetSeconds"], 10)
        self.assertEqual(plan["sourceFlags"][-2:], ["--seek-target-seconds", "10"])
        self.assertNotIn("--seek-target-seconds", plan["hostFlags"])

    def test_late_entry_has_separate_coverage_and_retains_full_post_window(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.invoke("--arm", "baseline", "--late-entry")
        self.assertEqual(self.invoke("--arm", "seek", "--late-entry", "--seek-target-seconds", "10"), 0)
        plan = json.loads((self.output / "manifest.json").read_text())
        self.assertTrue(plan["lateEntry"])
        shots = [dict(file=f"{i}.png", startedUnix=1000 + t, endedUnix=1001 + t)
                 for i, t in enumerate(plan["targets"])]
        rows = journal("seek", target=10)
        result = analysis.analyze(rows, "seek", "one", shots, late_entry=True)
        self.assertTrue(result["lateEntrySingleReference"])
        self.assertTrue(result["frameTimingPassed"])
        self.assertFalse(analysis.analyze(rows, "seek", "one", shots)["frameTimingPassed"])
        for invalid in (shots[:-1], shots[1:], [frames()[1], *shots[1:]]):
            self.assertFalse(analysis.analyze(rows, "seek", "one", invalid, late_entry=True)["frameTimingPassed"])

    def test_delayed_rate_needs_three_references_and_full_post_window(self):
        self.assertEqual(self.invoke("--arm", "fast", "--late-entry"), 0)
        plan = json.loads((self.output / "manifest.json").read_text())
        self.assertEqual(plan["targets"], [17, 22, 27, 35, 46, 58])
        shots = [dict(file=f"{i}.png", startedUnix=1000 + t, endedUnix=1001 + t)
                 for i, t in enumerate(plan["targets"])]
        for arm in analysis.SPEEDS:
            rows = journal(arm)
            result = analysis.analyze(rows, arm, "one", shots, late_entry=True)
            self.assertTrue(result["frameTimingPassed"])
            self.assertTrue(result["lateRateEntry"])
            self.assertFalse(result["lateEntrySingleReference"])
            self.assertFalse(analysis.analyze(rows, arm, "one", shots)["frameTimingPassed"])
            for invalid in (shots[1:], shots[:-1], [frames()[0], *shots[1:]],
                            [dict(shots[0], startedUnix=1020, endedUnix=1021.5), *shots[1:]]):
                self.assertFalse(analysis.analyze(rows, arm, "one", invalid, late_entry=True)["frameTimingPassed"])

    def test_deferred_play_requires_pre_play_frame_and_an_on_time_attempt(self):
        self.assertEqual(self.invoke("--defer-play", "--explicit-playback-state"), 0)
        plan = json.loads((self.output / "manifest.json").read_text())
        self.assertIn("--defer-play", plan["sourceFlags"])
        self.assertIn("--explicit-playback-state", plan["sourceFlags"])
        self.assertNotIn("--defer-play", plan["hostFlags"])
        rows = journal()
        for row in rows:
            row["eventSequence"] += 2
        before = dict(rows[0], eventSequence=1, event="deferred_play_scheduled", timestampUnix=991,
                      uptime=91, metadataPublishCount=0, playing=False)
        attempt = dict(before, eventSequence=2, event="deferred_play_attempt", timestampUnix=999, uptime=99)
        rows = [before, attempt, *rows]
        reference = dict(startedUnix=994, endedUnix=995)
        result = analysis.analyze(rows, "baseline", "one", frames(), before_play=reference)
        self.assertEqual(result["deferredSeconds"], 8)
        self.assertTrue(result["frameTimingPassed"])
        for bad in (None, dict(startedUnix=998, endedUnix=999), dict(startedUnix=993, endedUnix=998)):
            self.assertFalse(analysis.analyze(rows, "baseline", "one", frames(), before_play=bad)["frameTimingPassed"])
        attempt["uptime"] = 103
        self.assertFalse(analysis.analyze(rows, "baseline", "one", frames(), before_play=reference)["frameTimingPassed"])

    def test_delayed_activation_gets_full_preparation_timeout_and_cleanup(self):
        source = self.root / "fixture.jsonl"
        scheduled = dict(event="deferred_play_scheduled", timestampUnix=0, runID="one")
        attempt = dict(scheduled, event="deferred_play_attempt")
        with patch.object(observe, "preflight", return_value=source), patch.object(
            observe, "simctl", side_effect=["player", "host", ""]
        ) as simctl, patch.object(observe, "screenshot", return_value={}), patch.object(
            observe, "wait_for", side_effect=[[scheduled], [scheduled, attempt], RuntimeError("no playback")]
        ) as wait:
            self.assertEqual(self.invoke("--execute", "--defer-play"), 2)
            self.assertEqual([call.args[-1] for call in wait.call_args_list], [5, 10, 12])
            self.assertEqual(simctl.call_args.args, ("terminate", "watch", observe.BUNDLE))
        plan = json.loads((self.output / "manifest.json").read_text())
        self.assertEqual(plan["error"], "no playback")
        self.assertTrue(plan["sourceStopped"])
        self.assertEqual(plan["sourceRunID"], "one")

    def test_reject_output_reuse_outside_work_and_symlinks(self):
        self.output.mkdir()
        link = self.root / "work/alias"
        link.symlink_to(self.output)
        for destination in (self.output, self.root / "other", link / "new", self.root / "work/../escape"):
            with self.subTest(destination=destination), self.assertRaises(ValueError):
                observe.new_output(destination)

    def test_execution_rejects_phone_before_launch(self):
        inventory = {"devices": {"com.apple.CoreSimulator.SimRuntime.iOS-1": [
            dict(udid="watch", state="Booted", deviceTypeIdentifier="example.iPhone-1")
        ]}}
        with patch.object(observe, "simctl", return_value=json.dumps(inventory)) as simctl:
            self.assertEqual(self.invoke("--execute"), 2)
            simctl.assert_called_once_with("list", "devices", "available", "--json")

    def test_ambiguous_launch_timeout_stops_only_the_silent_source(self):
        source = self.root / "fixture.jsonl"
        source.write_text('{"runID":"earlier"}\n')
        with patch.object(observe, "preflight", return_value=source), patch.object(
            observe, "simctl", side_effect=[subprocess.TimeoutExpired("launch", 20), ""]
        ) as simctl:
            self.assertEqual(self.invoke("--execute"), 2)
            self.assertEqual(simctl.call_args.args, ("terminate", "watch", observe.BUNDLE))
        self.assertEqual((self.output / "journal.jsonl").read_text(), "")
        self.assertTrue(json.loads((self.output / "manifest.json").read_text())["sourceStopped"])

    def test_appended_physical_runs_require_explicit_selection(self):
        source = self.root / "fixture.jsonl"
        rows = [{"runID": "other"}] + journal("single") + [{"runID": "another"}]
        source.write_text("".join(json.dumps(r) + "\n" for r in rows))
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(analysis.main([str(source), "--run-id", "one", "--arm", "single"]), 0)
        self.assertEqual(json.loads(output.getvalue())["heartbeatCount"], 60)
        rows.insert(30, {"runID": "other"})
        source.write_text("".join(json.dumps(r) + "\n" for r in rows))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(analysis.main([str(source), "--run-id", "one", "--arm", "single"]), 2)


if __name__ == "__main__":
    unittest.main()
