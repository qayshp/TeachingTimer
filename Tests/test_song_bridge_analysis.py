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
        self.assertEqual(self.gate().returncode, 1)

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
        self.assertEqual(self.gate().returncode, 2)

    def test_unmatched_or_duplicate_answers(self):
        for change in [dict(phase="active"), dict(source="music"), dict(status="unknown"), {}]:
            watch, phone = trial()
            if change:
                phone[-1].update(change)
            else:
                phone.append(phone[-1])
            self.write(watch, phone)
            self.assertEqual(analysis.analyze(self.watch, self.phone)["matchingRepliesByPhase"],
                             {"active": 1})
            self.assertEqual(self.gate().returncode, 1)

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
