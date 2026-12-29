# SPDX-License-Identifier: MPL-2.0

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


PROGRAM = Path(__file__).resolve().parents[1] / "tools" / "song-bridge" / "analyze.py"
SPEC = importlib.util.spec_from_file_location("song_bridge_analysis", PROGRAM)
analysis = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(analysis)
LAUNCH = "12345678-AAAA-4BBB-8CCC-123456789ABC"
OTHER = "12345678-AAAA-4BBB-8CCC-123456789ABD"


def event(kind, time=0, phase="active", **fields):
    return dict(kind=kind, time=time, wall=2000 + time, phase=phase, **fields)


def trial():
    watch = [event("starting"), event("activation", activation=2, reachable=True, installed=True)]
    phone = [event("starting")]
    for number, phase in enumerate(["active", "background"], 1):
        sample = dict(source="silent", status="playing", sequence=number)
        phone += [
            event("scene", number - .1, phase),
            event("answer", number + .05, phase, **sample),
        ]
        watch += [
            event("send", number, sequence=number),
            event("reply", number + .1, peerPhase=phase, roundTrip=.1, **sample,
                  **(dict(reason="waiting") if number == 1 else
                     dict(reason="steady", age=.1, seconds=8, lastTen=True))),
        ]
    return watch, phone


def music_trial():
    watch, phone = trial()
    phone[-1]["source"] = "music"
    watch[-1] = event("reply", 2.1, sequence=2, source="music", status="playing",
                      peerPhase="background", reason="waiting", roundTrip=.1)
    watch.append(event("send", 3, sequence=3))
    sample = dict(sequence=3, source="music", status="playing")
    watch.append(event("reply", 3.1, peerPhase="background", reason="steady",
                       age=.1, roundTrip=.1, **sample))
    phone.append(event("answer", 3.05, "background", **sample))
    return watch, phone


class SongBridgeAnalysis(unittest.TestCase):
    def setUp(self):
        output = tempfile.TemporaryDirectory()
        self.addCleanup(output.cleanup)
        self.watch = Path(output.name) / "watch.jsonl"
        self.phone = Path(output.name) / "phone.jsonl"

    def write(self, watch, phone=None, legacy=False):
        for path, rows in [(self.watch, watch), (self.phone, phone)]:
            if rows:
                with path.open("w") as output:
                    for row in rows:
                        defaults = {}
                        if not legacy:
                            defaults["version"] = 2
                            if path == self.watch or row["kind"] == "answer":
                                defaults["launch"] = LAUNCH
                        output.write(json.dumps({**defaults, **row}) + "\n")

    def gate(self, *options):
        return subprocess.run(
            [sys.executable, str(PROGRAM), "--watch", self.watch, "--phone", self.phone,
             "--require-both-phases", *options],
            text=True, capture_output=True, timeout=10,
        )

    def test_window_needs_both_readings_inside_the_range(self):
        watch, phone = music_trial()
        self.write(watch, phone)
        command = [sys.executable, str(PROGRAM), "--watch", self.watch, "--phone", self.phone,
                   "--window", "2", "3", "--window", "3", "3"]
        output = subprocess.run(command, text=True, capture_output=True, check=True, timeout=10)
        both, last = json.loads(output.stdout)["requestWindows"]
        self.assertEqual(both["matchedEstimates"], {"music": {"background": 1}})
        self.assertEqual(both["firstMatchedEstimate"], {
            "sequence": 3, "source": "music", "phonePhase": "background",
            "fromOpeningSendMs": 1100, "fromOpeningReplyMs": 1000,
        })
        self.assertIsNone(last["firstMatchedEstimate"])
        self.assertEqual(last["decodedReplyReasons"], {"steady": 1})
        self.assertEqual(last["matchingReplies"], 1)
        self.assertEqual(last["matchedEstimates"], {})
        self.assertNotIn(LAUNCH, output.stdout)
        self.assertEqual(self.gate("--window", "1", "3").returncode, 2)

    def test_window_times_recovery_from_ended_on_the_watch_clock(self):
        watch, phone = music_trial()
        watch[3].update(source="music", reason="ended")
        phone[2]["source"] = "music"
        for row in phone:
            row["time"] += 3600
            row["wall"] += 1800
        self.write(watch, phone)
        window = analysis.analyze(self.watch, self.phone, windows=[(1, 3)])["requestWindows"][0]
        self.assertEqual(window["firstMatchedEstimate"]["fromOpeningSendMs"], 2100)
        self.assertEqual(window["firstMatchedEstimate"]["fromOpeningReplyMs"], 2000)

    def test_unmatched_opening_reply_cannot_time_a_later_estimate(self):
        watch, phone = music_trial()
        self.write(watch, [row for row in phone if row.get("sequence") != 1])
        window = analysis.analyze(self.watch, self.phone, windows=[(1, 3)])["requestWindows"][0]
        self.assertEqual(window["firstMatchedEstimate"]["fromOpeningSendMs"], 2100)
        self.assertIsNone(window["firstMatchedEstimate"]["fromOpeningReplyMs"])

    def test_window_distinguishes_answer_callback_and_timeout(self):
        watch, phone = music_trial()
        watch[-1] = event("timeout", 3.81, sequence=3, roundTrip=.81)
        phone.append(phone[-1])
        self.write(watch, phone)
        data = analysis.analyze(self.watch, self.phone, windows=[(2, 3)])["requestWindows"][0]
        self.assertEqual(data["uniquePhoneAnswers"], 1)
        self.assertEqual(data["duplicateAnswerSequences"], 1)
        self.assertEqual(data["matchingReplies"], 1)
        self.assertEqual(data["timeouts"], 1)
        self.assertEqual(data["sendsWithoutCallback"], 1)
        self.assertEqual(data["matchedEstimates"], {})
        self.assertIsNone(data["firstMatchedEstimate"])

    def test_window_rejects_missing_sequences_and_unpaired_inputs(self):
        watch, phone = music_trial()
        self.write(watch, phone)
        for span in [(1, 4), (2, 1), (0, 3), (4, 4)]:
            with self.assertRaises(ValueError):
                analysis.analyze(self.watch, self.phone, windows=[span])
        with self.assertRaises(ValueError):
            analysis.analyze(self.watch, windows=[(1, 3)])
        self.write(watch, [dict(r, launch=OTHER) if r["kind"] == "answer" else r for r in phone])
        with self.assertRaises(ValueError):
            analysis.analyze(self.watch, self.phone, windows=[(1, 3)])

    def test_startup_comparison_requires_a_real_quiet_period(self):
        watch, _ = trial()
        self.write(watch)
        baseline = analysis.analyze(self.watch)
        self.assertEqual((baseline["settlingStarts"], baseline["firstAttemptMs"]), (0, 1000))
        self.write(watch[:2] + [event("settling", .1), event("scene", .5, "inactive")])
        self.assertIsNone(analysis.analyze(self.watch)["firstAttemptMs"])
        watch.insert(2, event("settling", .1))
        self.write(watch)
        with self.assertRaises(ValueError):
            analysis.analyze(self.watch)
        for row in watch[3:]:
            row["time"] += 2
            row["wall"] += 2
        self.write(watch)
        delayed = analysis.analyze(self.watch)
        self.assertEqual((delayed["settlingStarts"], delayed["firstAttemptMs"]), (1, 3000))
        self.assertEqual(delayed["decodedReplies"], baseline["decodedReplies"])
        watch[2]["phase"] = "inactive"
        self.write(watch)
        with self.assertRaises(ValueError):
            analysis.analyze(self.watch)

    def test_link_test_isolated_from_ordinary_replies_and_required_estimates(self):
        watch, phone = trial()
        watch = watch[:3] + [event("timeout", 1.81, roundTrip=.81, sequence=1),
                             event("retrySend", 6, sequence=2, age=5)]
        result = event("retryResult", 6.2, sequence=2, roundTrip=.2, peerPhase="background",
                       source="silent", status="playing")
        phone[2]["reachable"] = False
        phone[-1].update(time=6.1, reachable=True)
        self.write(watch, phone)
        evidence = analysis.analyze(self.watch, self.phone)
        self.assertEqual(evidence["linkTest"]["outcome"], "noCallback")
        self.assertFalse(evidence["linkTest"]["matchingReply"])
        self.write(watch + [result], phone)
        evidence = analysis.analyze(self.watch, self.phone)
        self.assertEqual(evidence["linkTest"], {
            "firstRequestAgeMs": 5000, "roundTripMs": 200, "outcome": "reply",
            "firstReachableAtAnswer": False, "retryReachableAtAnswer": True,
            "matchingReply": True, "retryPhoneAnswers": 1,
        })
        self.assertEqual(evidence["unmatchedAnswersByWatchOutcome"],
                         {"timeoutWithoutRetirement": 1, "linkTest": 1})
        self.assertEqual((evidence["sends"], evidence["decodedReplies"]), (1, 0))
        self.assertEqual(evidence["matchedEstimates"], {})
        self.assertEqual(self.gate().returncode, 1)
        self.write(watch + [result], phone + [phone[-1]])
        self.assertFalse(analysis.analyze(self.watch, self.phone)["linkTest"]["matchingReply"])

    def test_link_test_must_be_bounded_and_both_callbacks_must_drain(self):
        watch, _ = trial()
        watch = watch[:3]
        timeout = event("timeout", 1.81, sequence=1, roundTrip=.81)
        retry = event("retrySend", 6, sequence=2, age=5)
        error = event("retryResult", 6.2, sequence=2, code=7007, roundTrip=.2)
        retired = event("retired", 6.1, sequence=1, roundTrip=5.1)
        again = event("send", 7, sequence=3)
        for tail in [[timeout, retry, retired, error, again],
                     [timeout, retry, error, dict(retired, time=6.4, roundTrip=5.4), again]]:
            self.write(watch + tail)
            self.assertEqual(analysis.analyze(self.watch)["linkTest"]["outcome"], "error")
        for tail in [[retry], [timeout, retry, retry], [timeout, dict(retry, age=4.999)],
                     [timeout, event("scene", 2, "inactive"), retry],
                     [timeout, event("stop", 2), retry], [timeout, error],
                     [timeout, retry, dict(error, lastTen=True)], [timeout, retry, error, error],
                     [timeout, retry, retired, again], [timeout, retry, error, again],
                     [timeout, dict(retry, sequence=3)], [timeout, retry, dict(error, sequence=1)]]:
            self.write(watch + tail)
            with self.assertRaises(ValueError):
                analysis.analyze(self.watch)

    def test_pair_without_shared_time_origin(self):
        watch, phone = trial()
        for row in phone:
            row["wall"] += 500
            row["time"] += 250
        self.write(watch, phone)
        result = analysis.analyze(self.watch, self.phone)
        self.assertEqual(result["pairing"], "shared-launch")
        self.assertNotIn(LAUNCH, json.dumps(result))
        self.assertEqual(result["matchingRepliesByPhase"], {"active": 1, "background": 1})
        self.assertNotIn("simulatorSendPhaseByWallTime", result)
        self.assertEqual(result["replyRoundTrip"]["medianMs"], 100)
        self.assertEqual(result["finalTenEstimates"], 1)
        self.assertEqual(self.gate().returncode, 0)

    def test_contact_cannot_substitute_for_two_matched_readings_in_each_phase(self):
        watch, phone = trial()
        self.write(watch, phone)
        self.assertEqual(self.gate().returncode, 0)
        result = self.gate("--require-estimates", "silent")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["matchedEstimates"], {})
        for source in ("silent", "music"):
            watch, phone = [event("starting")], [event("starting")]
            for i, phase in enumerate(["active", "active", "background", "background"], 1):
                sample = dict(source=source, status="playing", sequence=i)
                phone.append(event("answer", i + .04, phase, **sample))
                fields = dict(reason="waiting")
                if i % 2 == 0:
                    fields = dict(reason="steady", age=.1)
                    if source == "silent":
                        fields.update(seconds=9, lastTen=True)
                watch.extend([event("send", i, sequence=i),
                              event("reply", i + .1, peerPhase=phase, roundTrip=.1, **sample, **fields)])
            self.write(watch, phone)
            result = self.gate("--require-estimates", source)
            self.assertEqual(result.returncode, 0)
            report = json.loads(result.stdout)
            self.assertEqual(report["matchedEstimates"], {source: {"active": 1, "background": 1}})
            self.assertEqual(report["replyStatusesByPhase"]["background"]["playing"], 2)
            self.assertEqual(report["decodedReplySpacing"]["maximumMs"], 1000)
            other = "silent" if source == "music" else "music"
            self.assertEqual(self.gate("--require-estimates", other).returncode, 1)
            # Lose the first phone answer, duplicate it, or let the first reading expire.
            for partial in (phone[:1] + phone[2:], phone[:1] + phone[1:2] + phone[1:]):
                self.write(watch, partial)
                self.assertEqual(self.gate().returncode, 0)
                self.assertEqual(self.gate("--require-estimates", source).returncode, 1)
            watch[1].update(time=.1)
            watch[2].update(time=.2)
            self.write(watch, phone)
            self.assertEqual(self.gate("--require-estimates", source).returncode, 1)

    def test_foreground_only_volume_and_reachable_error(self):
        watch, phone = trial()
        for index in (3, 5):
            watch[index] = event("failure", watch[index]["time"], sequence=watch[index]["sequence"],
                                 reason="offline", code=7018, roundTrip=.002)
        phone[2] = event("volume", 1, route="speaker", age=.002, level=.6)
        self.write(watch, phone[:-1])
        result = analysis.analyze(self.watch, self.phone, simulator_clock=True)
        self.assertEqual(result["failureCodes"], {"7018": 2})
        self.assertEqual(result["simulatorSendPhaseByWallTime"], {"active": 1, "background": 1})
        self.assertEqual(result["foregroundVolumeByRoute"], {"speaker": 1})
        self.assertTrue(result["watch"]["reachableObserved"])
        self.assertIsNone(result["replyRoundTrip"])
        self.assertEqual(result["silentEstimates"], 0)
        self.assertEqual(self.gate().returncode, 1)

    def test_late_reply_never_counts_as_delivery(self):
        watch, phone = trial()
        watch[-1:] = [
            event("timeout", 2.8, sequence=2, roundTrip=.8),
            event("retired", 4, sequence=2, source="silent", peerPhase="background",
                  status="playing", roundTrip=2),
        ]
        self.write(watch, phone)
        result = analysis.analyze(self.watch, self.phone)
        self.assertEqual(result["retiredCallbackLatency"]["medianMs"], 2000)
        self.assertEqual(result["retiredReplyPhases"], {"background": 1})
        self.assertEqual(result["matchingRepliesByPhase"], {"active": 1})
        self.assertEqual(result["estimatePhases"], {})
        self.assertEqual(result["timeouts"], 1)
        self.assertEqual(result["unresolvedRequests"], 0)
        self.assertEqual(result["sendsWithoutCallback"], 0)
        self.assertEqual(result["timeoutsWithoutRetirement"], 0)
        self.assertEqual(result["timeoutRetirements"], {"reply": 1})
        self.assertEqual(result["unmatchedAnswersByWatchOutcome"], {"timeoutThenRetired": 1})
        self.assertEqual(self.gate().returncode, 1)

    def test_phone_answer_and_ui_timeout_do_not_release_the_native_send(self):
        watch = [event("starting"), event("send", 1, sequence=1),
                 event("timeout", 1.81, sequence=1, roundTrip=.81), event("stop", 2)]
        answer = event("answer", 100, "background", sequence=1, source="music", status="paused")
        self.write(watch, [event("starting"), {**answer, "launch": OTHER}, answer])
        for phone in (None, self.phone):
            report = analysis.analyze(self.watch, phone)
            self.assertEqual(report["unresolvedRequests"], 0)
            self.assertEqual(report["sendsWithoutCallback"], 1)
            self.assertEqual(report["timeoutsWithoutRetirement"], 1)
            self.assertEqual(report["timeoutRetirements"], {})
            self.assertEqual(report["timeoutLatency"]["medianMs"], 810)
            self.assertIsNone(report["retiredCallbackLatency"])
            self.assertEqual(report["decodedReplies"], 0)
            self.assertNotIn(LAUNCH, json.dumps(report))
            self.assertNotIn(OTHER, json.dumps(report))
        self.assertEqual(report["unmatchedAnswers"], 2)
        self.assertEqual(report["otherLaunchAnswers"], 1)
        self.assertEqual(report["unmatchedAnswersByWatchOutcome"], {"timeoutWithoutRetirement": 1})
        self.assertEqual(report["matchingRepliesByPhase"], {})
        self.assertEqual(self.gate().returncode, 1)
        self.write(watch + [event("send", 3, sequence=2)])
        with self.assertRaises(ValueError):
            analysis.analyze(self.watch)

    def test_errors_and_unidentified_retirements_stay_separate_from_answers(self):
        watch = [event("starting"),
                 event("send", 1, sequence=1),
                 event("failure", 1.1, sequence=1, reason="offline", code=7018, roundTrip=.1),
                 event("send", 2, sequence=2), event("timeout", 2.8, sequence=2, roundTrip=.8),
                 event("retired", 3, sequence=2, code=7012, roundTrip=1),
                 event("send", 4, sequence=3), event("timeout", 4.8, sequence=3, roundTrip=.8),
                 event("retired", 5, sequence=3, roundTrip=1),
                 event("send", 6, sequence=4), event("scene", 6.1, "inactive"),
                 event("retired", 6.2, "inactive", sequence=4, code=7007, roundTrip=.2),
                 event("scene", 7), event("send", 8, sequence=5)]
        phone = [event("starting")] + [
            event("answer", i, sequence=i, source="silent", status="playing") for i in range(1, 7)]
        self.write(watch, phone)
        report = analysis.analyze(self.watch, self.phone)
        self.assertEqual(report["failureCodes"], {"7018": 1})
        self.assertEqual(report["retiredErrorCodes"], {"7012": 1, "7007": 1})
        self.assertEqual(report["retiredCallbacks"], 3)
        self.assertEqual(report["timeoutRetirements"], {"error": 1, "unknown": 1})
        self.assertEqual(report["timeoutsWithoutRetirement"], 0)
        self.assertEqual(report["unresolvedRequests"], 1)
        self.assertEqual(report["sendsWithoutCallback"], 1)
        self.assertEqual(report["unmatchedAnswersByWatchOutcome"], {
            "failure": 1, "timeoutThenRetired": 2, "retired": 1,
            "sendWithoutCallback": 1, "noObservedSend": 1})
        self.assertEqual(report["matchingRepliesByPhase"], {})
        self.assertEqual(report["matchedEstimates"], {})

    def test_preview_is_distinct(self):
        self.write([
            event("previewStart"),
            event("previewTick", 0, sequence=1, source="silent", status="playing", reason="waiting"),
            event("previewTick", 1, sequence=2, source="silent", status="playing", reason="steady",
                  seconds=10, lastTen=True),
            event("previewTick", 11, sequence=3, source="silent", status="ended", reason="ended"),
        ], [event("starting")])
        result = analysis.analyze(self.watch)
        self.assertEqual(result["mode"], "local-preview")
        self.assertTrue(result["endedWithoutEstimate"])
        self.assertNotIn("decodedReplies", result)
        self.assertNotIn("sendsWithoutCallback", result)
        self.assertEqual(self.gate().returncode, 2)

    def test_unmatched_or_duplicate_answers(self):
        for change in [dict(phase="active"), dict(source="music"), dict(status="unknown"), {}]:
            watch, phone = trial()
            if change:
                phone[-1].update(change)
            else:
                phone.append(phone[-1])
            self.write(watch, phone)
            report = analysis.analyze(self.watch, self.phone)
            self.assertEqual(report["matchingRepliesByPhase"], {"active": 1})
            self.assertEqual(report["unmatchedAnswersByWatchOutcome"],
                             {"replyMismatch": 1} if change else {"duplicateSequence": 2})
            self.assertEqual(self.gate().returncode, 1)

    def test_invalid_reply_releases_send_without_matching_an_answer(self):
        watch, phone = trial()
        watch[-1] = event("reply", 2.1, sequence=2, roundTrip=.1, reason="invalid")
        self.write(watch, phone)
        report = analysis.analyze(self.watch, self.phone)
        self.assertEqual(report["sendsWithoutCallback"], 0)
        self.assertEqual(report["unmatchedAnswersByWatchOutcome"], {"invalidReply": 1})
        self.assertEqual(report["matchingRepliesByPhase"], {"active": 1})

    def test_stale_impossible_unknown_or_real_track_fields_rejected(self):
        for change in [dict(age=1.8), dict(roundTrip=.8), dict(roundTrip=float("nan")),
                       dict(sequence=1), dict(age=-1), dict(time=.3), dict(seconds=0),
                       dict(seconds=11), dict(lastTen=1), dict(lastTen=False), dict(phase="background"), dict(status="paused"),
                       dict(source="music"), dict(level=.7), dict(code=True), dict(name="private")]:
            watch, phone = trial()
            watch[-1].update(change)
            self.write(watch, phone)
            with self.assertRaises(ValueError):
                analysis.analyze(self.watch, self.phone)

    def test_reject_invalid_volume(self):
        for change in [dict(phase="inactive"), dict(level=1.1), dict(route="private"),
                       dict(route="unknown"), dict(route="multiple"), dict(route="Bluetooth")]:
            row = event("volume", 1, route="USB", level=.5, age=.001)
            row.update(change)
            self.write([event("starting")], [event("starting"), row])
            with self.assertRaises(ValueError):
                analysis.analyze(self.watch, self.phone)

    def test_music_does_not_need_or_allow_logged_seconds(self):
        watch, phone = music_trial()
        self.write(watch, phone)
        report = analysis.analyze(self.watch, self.phone)
        self.assertEqual(report["estimatePhases"], {"background": 1})
        self.assertEqual(report["estimateAgeAtReply"]["count"], 1)
        self.assertEqual(report["silentEstimates"], 0)
        self.assertEqual(self.gate().returncode, 0)
        for change in [dict(age=2, roundTrip=2), dict(age=.8, roundTrip=.8), dict(age=.2),
                       dict(lastTen=False), dict(seconds=9), dict(reason="waiting"),
                       dict(status="paused"), dict(peerPhase="inactive"), dict(peerPhase="active"),
                       dict(source="unavailable"), dict(reason="invalid")]:
            with self.subTest(change=change):
                self.write(watch[:-1] + [{**watch[-1], **change}], phone)
                with self.assertRaises(ValueError):
                    analysis.analyze(self.watch, self.phone)
        for field in ["status", "source", "reason", "roundTrip", "age", "peerPhase"]:
            row = watch[-1].copy()
            del row[field]
            self.write(watch[:-1] + [row], phone)
            self.assertEqual(self.gate().returncode, 2)

    def test_waiting_and_nonplaying_replies_must_be_timely_and_have_no_estimate(self):
        watch, phone = trial()
        for status, reason in [("playing", "waiting"), ("unknown", "unknown"), ("paused", "paused")]:
            watch[-1] = event("reply", 2.2, sequence=2, source="music", status=status, reason=reason,
                              peerPhase="background", roundTrip=.2)
            phone[-1].update(source="music", status=status)
            self.write(watch, phone)
            self.assertEqual(self.gate().returncode, 0)
            self.assertEqual(analysis.analyze(self.watch, self.phone)["estimatePhases"], {})
            for change in [dict(age=.2), dict(age=2, roundTrip=2), dict(roundTrip=.8),
                           dict(roundTrip=2), dict(code=1)]:
                self.write(watch[:-1] + [{**watch[-1], **change}], phone)
                with self.assertRaises(ValueError):
                    analysis.analyze(self.watch, self.phone)

    def test_retirement_is_terminal_and_timeout_keeps_the_send_slot(self):
        watch, phone = trial()
        reply = watch[-1]
        retired = event("retired", 2.05, sequence=2, roundTrip=.05)
        failure = event("failure", 2.05, sequence=2, roundTrip=.05, reason="offline", code=7018)
        timeout = event("timeout", 2.8, sequence=2, roundTrip=.8)
        self.write(watch[:-1] + [retired], phone)
        self.assertEqual(analysis.analyze(self.watch, self.phone)["retiredCallbacks"], 1)
        for tail in [[retired, reply], [retired, retired], [retired, failure], [failure, retired],
                     [retired, timeout], [timeout, event("send", 3, sequence=3)],
                     [event("stop", 2.05), failure], [event("scene", 2.05, "inactive"), timeout],
                     [timeout, {**reply, "time": 3}], [timeout, {**retired, "time": 3}],
                     [timeout, timeout], [{**timeout, "roundTrip": .5}],
                     [event("send", 2.2, sequence=3)], [{**retired, "age": .05}],
                     [{**retired, "status": "playing"}], [{**failure, "roundTrip": 1}]]:
            self.write(watch[:-1] + tail, phone)
            with self.assertRaises(ValueError):
                analysis.analyze(self.watch, self.phone)

    def test_independent_launch_even_with_identical_sequences_and_phases(self):
        watch, phone = trial()
        for row in phone:
            if row["kind"] == "answer":
                row["launch"] = OTHER
        self.write(watch, phone)
        report = analysis.analyze(self.watch, self.phone)
        self.assertEqual(report["pairing"], "no-shared-launch")
        self.assertEqual(report["matchingRepliesByPhase"], {})
        self.assertEqual(report["otherLaunchAnswers"], 2)
        self.assertEqual(report["unmatchedAnswersByWatchOutcome"], {})
        self.assertEqual(self.gate().returncode, 1)
        # An older Watch launch in the same phone process cannot validate or
        # invalidate a genuine response with a reused sequence.
        phone.append({**phone[-1], "launch": LAUNCH})
        self.write(watch, phone)
        report = analysis.analyze(self.watch, self.phone)
        self.assertEqual(report["matchingRepliesByPhase"], {"background": 1})
        self.assertNotIn(OTHER, json.dumps(report))
        for value in (OTHER, "private", "00000000-0000-0000-0000-000000000000"):
            watch[-1]["launch"] = value
            self.write(watch, phone)
            self.assertEqual(self.gate().returncode, 2)

    def test_legacy_requires_explicit_recheck_and_cannot_pass_or_mix_versions(self):
        watch, phone = trial()
        self.write(watch, phone, legacy=True)
        self.assertEqual(self.gate().returncode, 2)
        recheck = self.gate("--allow-legacy")
        self.assertEqual(recheck.returncode, 1)
        report = json.loads(recheck.stdout)
        self.assertEqual(report["pairing"], "legacy-unverified")
        self.assertEqual(report["unverifiedCandidatesByPhase"], {"active": 1, "background": 1})
        self.assertEqual(report["matchingRepliesByPhase"], {})
        self.write(watch)
        self.assertEqual(self.gate("--allow-legacy").returncode, 2)
        self.write(watch, phone)
        self.write(watch, legacy=True)
        self.assertEqual(self.gate("--allow-legacy").returncode, 2)
        for change in [dict(version=3), dict(version=1), dict(version=2, launch=LAUNCH)]:
            self.write(watch[:-1] + [{**watch[-1], **change}], phone, legacy=True)
            self.assertEqual(self.gate("--allow-legacy").returncode, 2)

    def test_legacy_timeout_slot_reuse_and_missing_estimate_never_promote_evidence(self):
        watch, phone = trial()
        for key in ("age", "seconds", "lastTen"):
            del watch[-1][key]
        watch += [event("send", 3, sequence=3), event("timeout", 4, sequence=3),
                  event("send", 4, sequence=4), event("retired", 5, sequence=3)]
        self.write(watch, phone, legacy=True)
        report = analysis.analyze(self.watch, self.phone, allow_legacy=True)
        self.assertEqual(report["legacySteadyWithoutEstimate"], 1)
        self.assertEqual(report["estimatePhases"], {})
        self.assertEqual(report["retiredCallbacks"], 1)
        self.assertEqual(report["unresolvedRequests"], 1)
        self.assertEqual(report["sendsWithoutCallback"], 1)
        self.assertEqual(report["timeoutRetirements"], {"unknown": 1})
        self.assertIsNone(report["timeoutLatency"])
        self.assertNotIn("unmatchedAnswersByWatchOutcome", report)
        self.write(watch + [event("timeout", 5.1, sequence=4), event("send", 6, sequence=5)],
                   legacy=True)
        report = analysis.analyze(self.watch, allow_legacy=True)
        self.assertEqual(report["unresolvedRequests"], 1)
        self.assertEqual(report["timeoutsWithoutRetirement"], 1)
        self.assertEqual(report["sendsWithoutCallback"], 2)
        self.write(watch[:6], phone)
        self.assertEqual(self.gate().returncode, 2)

    def test_unsupported_is_explicit_and_cannot_have_transport_events(self):
        self.write([event("unsupported"), event("scene")], [event("unsupported")])
        report = analysis.analyze(self.watch, self.phone)
        self.assertTrue(report["watch"]["unsupported"] and report["phone"]["unsupported"])
        self.assertEqual(report["sends"], 0)
        self.assertEqual(self.gate().returncode, 1)
        self.write([event("unsupported"), event("send", 1, sequence=1)])
        self.assertEqual(self.gate().returncode, 2)

    def test_partial_duplicate_or_private_rows_never_echoed(self):
        self.write(*trial())
        for line in ['{"private":"do not echo"', '{"private":"do not echo"}\n',
                     '{"time":0,"time":1,"private":"do not echo"}\n']:
            with self.watch.open("a") as stream:
                stream.write(line)
            result = self.gate()
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("do not echo", result.stderr + result.stdout)
