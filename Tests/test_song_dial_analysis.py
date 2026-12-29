# SPDX-License-Identifier: MPL-2.0

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


TOOLS = Path(__file__).resolve().parents[1] / "tools" / "song-bridge"
sys.path.insert(0, str(TOOLS))
import compare_dial
sys.path.pop(0)


def trial(number, mode, start, *events):
    rows = []
    for event, offset, *details in [("start", 0), *events]:
        row = dict(event=event, mode=mode, trial=number, time=start + offset)
        row.update(zip(["sequence", "reason"], details))
        rows.append(row)
    return rows


class DialComparison(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def write(self, rows, name="private"):
        path = self.folder / (name + ".jsonl")
        path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        return path

    def test_fixed_window_counts_failures_once_and_keeps_intentional_silence(self):
        rows = trial(1, "continuous", 10,
                     ("send", 0, 1), ("reply", .2, 1, "waiting"),
                     ("send", 1, 2), ("reply", 1.1, 2, "steady"),
                     ("send", 2, 4), ("reply", 2.2, 4, "steady"), ("expired", 3.8),
                     ("send", 4, 6), ("timeout", 4.81, 6), ("retired", 5, 6),
                     ("send", 6, 7), ("error", 6.2, 7), ("send", 20, 8), ("stop", 21))
        rows += trial(2, "onDemand", 40, ("send", 0, 9), ("reply", .1, 9, "waiting"),
                      ("send", 1, 10), ("reply", 1.2, 10, "steady"), ("idle", 15), ("stop", 20))
        rows += trial(3, "off", 70, ("stop", 20))
        result = compare_dial.report([self.write(rows)], 20)
        continuous, demand, off = result["trials"]
        self.assertEqual(continuous, dict(mode="continuous", durationSeconds=21, requests=5,
                         steadyReplies=2, otherReplies=1, errors=1, timeouts=1, retired=1, expired=1,
                         awaitingCallback=False, idleAtSeconds=None, firstSteadySeconds=1.1,
                         longestGapSeconds=17.8, longestPollingGapSeconds=17.8))
        self.assertEqual((demand["idleAtSeconds"], demand["longestGapSeconds"]), (15, 18.8))
        self.assertIsNone(off["firstSteadySeconds"])
        self.assertEqual(off["longestGapSeconds"], 20)
        self.assertIsNone(off["longestPollingGapSeconds"])
        self.assertEqual(demand["longestPollingGapSeconds"], 13.8)
        modes = result["byMode"]
        self.assertEqual(modes["continuous"]["requestsPerMinute"], 15)
        self.assertEqual(modes["onDemand"]["requestsSavedPerTrialVsContinuous"], 3)
        self.assertEqual(modes["off"]["requestsSavedPerTrialVsContinuous"], 5)

    def test_polling_gap_exposes_a_stall_hidden_by_planned_silence(self):
        # Synthetic offsets based on the December 29 reverse-order run.
        rows = trial(1, "onDemand", 0,
                     ("send", 0, 1), ("reply", .074, 1, "waiting"),
                     ("send", 1.017, 2), ("reply", 1.129, 2, "steady"),
                     ("send", 2.045, 3), ("reply", 2.670, 3, "steady"),
                     ("send", 3.079, 4), ("expired", 3.876), ("timeout", 3.881, 4),
                     ("retired", 8.733, 4), ("send", 8.734, 5), ("reply", 9.428, 5, "waiting"),
                     ("send", 9.739, 6), ("reply", 9.976, 6, "steady"),
                     ("idle", 15.005), ("stop", 31.4))
        measured = compare_dial.report([self.write(rows)], 30)["trials"][0]
        self.assertEqual(measured["longestGapSeconds"], 20.024)
        self.assertEqual(measured["longestPollingGapSeconds"], 7.306)
        self.assertEqual(measured["timeouts"], 1)
        self.assertEqual(measured["expired"], 1)

    def test_retirement_belongs_to_original_trial_and_cannot_extend_short_capture(self):
        rows = trial(1, "continuous", 0, ("send", 1, 5), ("stop", 3), ("retired", 24, 5))
        old = rows.pop()
        rows += trial(2, "onDemand", 10, ("send", 13, 9), ("idle", 15), ("retired", 16, 9), ("stop", 20))
        rows.insert(-3, old)
        rows += trial(3, "continuous", 40, ("send", 25, 11))
        result = compare_dial.report([self.write(rows)], 20)
        short, complete, unclosed = result["trials"]
        self.assertEqual(result["excludedTrials"], 2)
        self.assertEqual((short["durationSeconds"], short["excluded"]), (3, "tooShort"))
        self.assertEqual((complete["requests"], complete["retired"]), (1, 1))
        self.assertEqual(unclosed["excluded"], "missingStop")
        self.assertNotIn("continuous", result["byMode"])
        self.assertNotIn("requestsSavedPerTrialVsContinuous", result["byMode"]["onDemand"])

    def test_rates_use_trial_means_and_do_not_credit_an_outcome_on_the_boundary(self):
        rows = trial(1, "continuous", .1, ("send", .1, 1), ("reply", .2, 1, "steady"), ("stop", 2))
        rows += trial(2, "continuous", 3, ("stop", 2))
        other = trial(1, "off", 0, ("stop", 1))
        files = [self.write(rows), self.write(other, "other")]
        result = compare_dial.report(files, .2)
        self.assertTrue(result["trials"][0]["awaitingCallback"])
        self.assertEqual(result["byMode"]["continuous"]["trialsWithSteady"], 0)
        self.assertEqual(result["byMode"]["off"]["requestsSavedPerTrialVsContinuous"], .5)
        with self.assertRaises(ValueError):
            compare_dial.report([files[0], self.write(rows[:4], "copy")], .2)

    def test_rejects_illegal_trials_sends_and_outcomes(self):
        for rows in [
            trial(2, "continuous", 0), trial(1, "off", 0, ("send", 0, 1)),
            trial(1, "continuous", 0) + trial(2, "continuous", 1),
            trial(1, "continuous", 0, ("send", 1, 1), ("send", 2, 2)),
            trial(1, "continuous", 0, ("send", 1, 1), ("error", 2, 1), ("send", 3, 1)),
            trial(1, "continuous", 0, ("send", 1, 1), ("timeout", 2, 1), ("reply", 3, 1, "steady")),
            trial(1, "continuous", 0, ("send", 1, 1), ("stop", 2), ("error", 3, 1)),
            trial(1, "continuous", 0, ("retired", 1, 1)),
            trial(1, "onDemand", 0, ("idle", 15), ("send", 16, 1)),
            trial(1, "onDemand", 0, ("idle", 15), ("idle", 16)),
            trial(1, "onDemand", 0, ("send", 14, 1), ("idle", 15), ("reply", 16, 1, "steady")),
            trial(1, "continuous", 1, ("stop", -1)), trial(1, "continuous", float("nan")),
            trial(1, "continuous", 0, ("send", 1, True)), trial(1, "continuous", 0, ("send", 1)),
        ]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                compare_dial.report([self.write(rows)], 10)

    def test_cli_reports_incomplete_capture_and_redacts_invalid_input(self):
        rows = trial(1, "continuous", 7890, ("send", 1, 123456), ("stop", 5))
        for seconds, code in [("5", 0), ("6", 1), ("0", 2), ("nan", 2), ("private", 2), ("3", 2)]:
            if seconds == "3":
                rows[1]["track"] = "sensitive"
            run = subprocess.run([sys.executable, str(TOOLS / "compare_dial.py"),
                                  "--watch", self.write(rows), "--seconds", seconds],
                                 capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, code)
            for private in ("private", "sensitive", "7890", "123456", "sequence"):
                self.assertNotIn(private, run.stdout + run.stderr)
