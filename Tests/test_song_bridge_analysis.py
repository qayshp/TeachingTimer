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


class SongBridgeAnalysis(unittest.TestCase):
    def setUp(self):
        output = tempfile.TemporaryDirectory()
        self.addCleanup(output.cleanup)
        self.watch = Path(output.name) / "watch.jsonl"
        self.phone = Path(output.name) / "phone.jsonl"

    def write(self, watch, phone=None):
        for path, rows in [(self.watch, watch), (self.phone, phone)]:
            if rows:
                path.write_text("".join(json.dumps(row) + "\n" for row in rows))

    def gate(self):
        return subprocess.run(
            [sys.executable, str(PROGRAM), "--watch", self.watch, "--phone", self.phone,
             "--require-both-phases"],
            text=True, capture_output=True, timeout=10,
        )

    def test_pair_without_shared_time_origin(self):
        watch, phone = trial()
        for row in phone:
            row["wall"] += 500
            row["time"] += 250
        self.write(watch, phone)
        result = analysis.analyze(self.watch, self.phone)
        self.assertEqual(result["matchingRepliesByPhase"], {"active": 1, "background": 1})
        self.assertNotIn("simulatorSendPhaseByWallTime", result)
        self.assertEqual(result["replyRoundTrip"]["medianMs"], 100)
        self.assertEqual(result["finalTenEstimates"], 1)
        self.assertEqual(self.gate().returncode, 0)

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
            event("timeout", 2.8, sequence=2),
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
            event("previewTick", 1, sequence=1, source="silent", status="playing", reason="steady",
                  seconds=10, lastTen=True),
            event("previewTick", 11, sequence=2, source="silent", status="ended", reason="ended"),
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
                       dict(seconds=11), dict(lastTen=1), dict(phase="background"), dict(status="paused"),
                       dict(source="music"), dict(level=.7), dict(code=True), dict(name="private")]:
            watch, phone = trial()
            watch[-1].update(change)
            self.write(watch, phone)
            with self.assertRaises(ValueError):
                analysis.analyze(self.watch, self.phone)

    def test_reject_invalid_volume(self):
        for change in [dict(phase="inactive"), dict(level=1.1), dict(route="private")]:
            row = event("volume", 1, route="USB", level=.5, age=.001)
            row.update(change)
            self.write([event("starting")], [event("starting"), row])
            with self.assertRaises(ValueError):
                analysis.analyze(self.watch, self.phone)

    def test_partial_duplicate_or_private_rows_never_echoed(self):
        self.write(*trial())
        for line in ['{"private":"do not echo"', '{"private":"do not echo"}\n',
                     '{"time":0,"time":1,"private":"do not echo"}\n']:
            with self.watch.open("a") as stream:
                stream.write(line)
            result = self.gate()
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("do not echo", result.stderr + result.stdout)
