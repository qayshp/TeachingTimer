# SPDX-License-Identifier: MPL-2.0

from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


TOOLS = Path(__file__).resolve().parents[1] / "tools" / "song-bridge"
sys.path.insert(0, str(TOOLS))
import delay_bounds
sys.path.pop(0)


LAUNCH = "12345678-AAAA-4BBB-8CCC-123456789ABC"
OTHER = "12345678-AAAA-4BBB-8CCC-123456789ABD"


def trial(handoff=1.9, gap=4):
    """Two 100 ms controls around a 2.2 s timeout. Wall clocks even run backwards."""
    def event(kind, time, **fields):
        return dict(kind=kind, time=time, wall=90000 - time, phase="active", version=2,
                    **({} if kind == "starting" else {"launch": LAUNCH}), **fields)

    watch = [dict(event("starting", 0), launch=LAUNCH)]
    phone = [event("starting", 0)]
    for n, delay in enumerate([.05, handoff, .05], 1):
        sent = 1 + (n - 1) * gap
        sample = dict(sequence=n, source="music", status="paused")
        watch.append(event("send", sent, sequence=n))
        if n == 2:
            watch.append(event("timeout", sent + .81, roundTrip=.81, sequence=n))
            watch.append(event("retired", sent + 2.2, roundTrip=2.2, peerPhase="active", **sample))
        else:
            watch.append(event("reply", sent + .1, roundTrip=.1, peerPhase="active",
                               reason="paused", **sample))
        phone.append(event("answer", 789 + sent + delay, **sample))
    return watch, phone


class SongBridgeDelays(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.watch = Path(folder.name) / "private-watch.jsonl"
        self.phone = Path(folder.name) / "private-phone.jsonl"

    def write(self, watch, phone):
        for path, rows in [(self.watch, watch), (self.phone, phone)]:
            path.write_text("".join(json.dumps(row) + "\n" for row in rows))

    def report(self, watch, phone, **options):
        self.write(watch, phone)
        return delay_bounds.report(self.watch, self.phone, **options)

    def test_distinguishes_before_after_and_mixed_delays_without_clock_origins(self):
        for handoff, before, after in [(1.9, True, False), (.2, False, True), (1.1, True, True)]:
            watch, phone = trial(handoff)
            result = self.report(watch, phone)
            self.assertEqual(result["matchedControls"], 2)
            bound, = result["bounds"]
            self.assertEqual((bound["sequence"], bound["roundTripMs"]), (2, 2200))
            self.assertEqual(bound["beforeReplyMinMs"] >= 800, before)
            self.assertEqual(bound["afterReplyMinMs"] >= 800, after)
            for row in phone:
                row["time"] += 4321
                row["wall"] = 77
            self.assertEqual(self.report(watch, phone), result)

    def test_bounds_cover_true_split_with_unequal_log_lags_and_clock_rates(self):
        # The phone can log after the Watch has already finished. The Watch
        # can timestamp its send and callback rows at different lags too.
        for handoff, send_lag, finish_lag, answer_lag, rate, gap in product(
                [.06, 1.1, 2.19], [0, .049], [0, .049], [0, .049], [.9991, 1.0009], [4, 300]):
            watch, phone = trial(handoff, gap=gap)
            watch[3]["time"] += send_lag
            watch[5]["time"] += finish_lag
            for row in phone[1:]:
                lag = answer_lag if row["sequence"] == 2 else .049 - answer_lag
                row["time"] = (row["time"] + lag) * rate
            bound, = self.report(watch, phone)["bounds"]
            self.assertLessEqual(bound["beforeReplyMinMs"], 1000 * handoff)
            self.assertLessEqual(bound["afterReplyMinMs"], 1000 * (2.2 - handoff))

    def test_relaxing_assumptions_weakens_bounds_and_long_gaps_accumulate_drift(self):
        watch, phone = trial(1.1, gap=300)
        tight = self.report(watch, phone, drift_ppm=100)["bounds"][0]
        long = self.report(watch, phone)["bounds"][0]
        loose = self.report(watch, phone, margin_ms=250)["bounds"][0]
        for key in ("beforeReplyMinMs", "afterReplyMinMs"):
            self.assertGreater(tight[key], long[key])
            self.assertGreater(long[key], loose[key])

    def test_ambiguous_or_missing_answer_and_error_are_never_used(self):
        for change in ["duplicate", "wrongLaunch", "phase", "source", "status", "error", "missing"]:
            watch, phone = trial()
            if change == "duplicate":
                phone.insert(2, phone[2].copy())
            elif change == "wrongLaunch":
                phone[2]["launch"] = OTHER
            elif change == "error":
                for field in ("source", "status", "peerPhase"):
                    del watch[5][field]
                watch[5]["code"] = 7001
            elif change == "missing":
                del watch[5:]
            else:
                phone[2][change] = dict(phase="background", source="silent", status="playing")[change]
            with self.subTest(change=change):
                result = self.report(watch, phone)
                self.assertEqual(result["unmatchedTimeouts"], [2])
                self.assertFalse(result["bounds"])

    def test_requires_controls_before_and_after_in_same_run(self):
        for change in ["noEarlier", "noLater", "stop", "invalid"]:
            watch, phone = trial()
            if change == "noEarlier":
                del phone[1]
            elif change == "noLater":
                del phone[-1]
            elif change == "stop":
                watch.insert(3, dict(watch[0], kind="stop", time=2))
            else:
                watch[-1]["reason"] = "invalid"
            result = self.report(watch, phone)
            self.assertEqual(result["unbracketedTimeouts"], [2])
            self.assertFalse(result["bounds"])

    def test_conflicting_order_timing_or_schema_fails_closed(self):
        for change in ["clock", "order", "deadline", "callback", "start", "sequence", "legacy"]:
            watch, phone = trial()
            if change == "clock":
                phone[-1]["time"] += .5
            elif change == "order":
                phone[1]["sequence"], phone[2]["sequence"] = 2, 1
            elif change == "deadline":
                watch[4]["time"] += .1
            elif change == "callback":
                watch[5]["time"] -= .1
            elif change == "start":
                # The implied begin would predate a preceding main actor event.
                watch[5]["time"] -= .03
                watch.insert(3, dict(watch[0], kind="scene", time=watch[3]["time"] - .01))
            elif change == "sequence":
                watch[5]["sequence"] = 1
            else:
                for row in watch + phone:
                    row.pop("version")
                    row.pop("launch", None)
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.report(watch, phone)

    def test_cli_distinguishes_missing_control_from_invalid_input_and_redacts_logs(self):
        watch, phone = trial()
        for status in (0, 1, 2):
            if status == 1:
                phone[-1]["launch"] = OTHER
            if status == 2:
                phone[1]["private"] = "sensitive"
            self.write(watch, phone)
            run = subprocess.run([sys.executable, str(TOOLS / "delay_bounds.py"),
                                  "--watch", self.watch, "--phone", self.phone],
                                 text=True, capture_output=True, timeout=10)
            self.assertEqual(run.returncode, status)
            for secret in (LAUNCH, OTHER, "private", "sensitive", "music", "paused", "wall"):
                self.assertNotIn(secret, run.stdout + run.stderr)
