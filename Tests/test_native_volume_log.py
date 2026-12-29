# SPDX-License-Identifier: MPL-2.0
"""Compare synthetic unified log signatures without any Simulator or real volume."""
from datetime import datetime, timezone
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/native-volume-probe"))
import callback_matrix
from check_callback_log import compare


class VolumeLogChecks(unittest.TestCase):
    def setUp(self):
        self.rows, self.events = [], []
        self.summary = dict(seeds={key: dict(synced=[], stale=[], other={}) for key in ("0", "0.25")})
        for i, step in enumerate(callback_matrix.arms()):
            self.rows.append(dict(event="command_applied", timestamp=100 + i, label=step["label"]))
            mask = step["mask"]
            if step["label"].endswith("-test"):
                seed = step["label"].split("-")[0]
                self.summary["seeds"][seed]["synced" if mask & 4 else "stale"].append(mask)
            for bit, suffix in ((1, "CapabilitiesDidChange capabilities:Absolute"),
                                (2, "AvailableDidChange available: YES")):
                if bit & mask:
                    stamp = datetime.fromtimestamp(99.98 + i, timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f%z")
                    self.events.append(dict(timestamp=stamp, processID=1, category="Volume",
                                            processImagePath="/app/NativeVolumeProbe",
                                            eventMessage="MPVolumeController volumeControl" + suffix))

    def test_no_signature_separates_the_two_outcomes(self):
        result = compare(self.rows, self.events, self.summary)
        self.assertEqual(result["matchedLines"], 160)
        self.assertEqual(result["largestAbsoluteOffsetMs"], 20.0)
        self.assertEqual(len(result["bySignature"]), 4)
        for counts in result["bySignature"].values():
            self.assertEqual(counts, dict(stale=4, synced=4, other=0))

    def test_rejects_gaps_unexpected_messages_and_ambiguous_times(self):
        for events in (self.events[:-1], self.events + self.events[-1:],
                       [dict(self.events[0], processID=2)] + self.events[1:],
                       [dict(self.events[0], eventMessage="unrecognized")] + self.events[1:]):
            with self.assertRaises(ValueError):
                compare(self.rows, events, self.summary)
        self.rows[1]["timestamp"] = self.rows[0]["timestamp"] + 0.05
        with self.assertRaises(ValueError):
            compare(self.rows, self.events, self.summary)
