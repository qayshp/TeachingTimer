# SPDX-License-Identifier: MPL-2.0
"""Fabricated callback receipts. Never build or launch a Simulator fixture."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/native-volume-probe"))
import callback_matrix as matrix


def fixture(reverse=False, working_bit=4):
    plan = matrix.arms(reverse)
    rows, results = [], []

    def event(name, when, **data):
        rows.append(dict(event=name, fakeBackend=True, mainThread=True, revision=i, uptime=i + 1 + when,
                         capabilities=2, available=True, feedback=False, label=arm["label"],
                         modelVolume=arm["volume"], **data))

    i, arm = -1, plan[0]
    event("hook_started", 0, simulatorOnly=True, realEndpoint=False, rawCapabilityOverride=0)
    identity = dict(view="one", controller="two")
    event("fake_data_source_installed", 0.1, **identity)
    value = 0
    for i, arm in enumerate(plan, 1):
        event("command_applied", 0, notify=arm["notify"])
        if arm["mask"] & working_bit:
            value = arm["volume"]
        state = dict(nativeModel=arm["volume"], viewValue=value, sequencerOffset=value, **identity)
        if arm["notify"]:
            event("fake_delegate_notification", 0.01, delivered=arm["mask"], **state)
        for when in [0.2, 0.3]:
            event("matrix_sample", when, nativeViews=[state.copy()])
        results.append(dict(label=arm["label"], revision=i, measuredGetterViewSequencer=[arm["volume"], value, value]))
    receipt = dict(arms=plan, fixtureBundle="net.qays.TeachingTimer.VolumeProbe",
                   status="matrix_collected", executeRequested=True, results=results,
                   cleanup=[dict(stage=name, acknowledged=True) for name in
                            ("terminate-injected-fixture", "restore-ordinary-fixture")])
    return receipt, rows


class CallbackMatrix(unittest.TestCase):
    def test_all_subsets_both_seeds_in_opposite_orders(self):
        cases = [a["label"] for a in matrix.arms() if a["label"].endswith("-test")]
        self.assertEqual(len(cases), 32)
        self.assertEqual(len(set(cases)), 32)
        self.assertEqual(cases[::-1], [a["label"] for a in matrix.arms(True) if a["label"].endswith("-test")])

    def test_sufficiency_comes_from_measurements(self):
        for i, name in enumerate(matrix.BITS):
            receipt, rows = fixture(bool(i % 2), 1 << i)
            _, summary = matrix.score(rows, receipt["arms"])
            for seed in ("0", "0.25"):
                self.assertEqual(summary["seeds"][seed]["sufficientAlone"], [name])
                self.assertEqual(len(summary["seeds"][seed]["stale"]), 8)
                self.assertEqual(summary["seeds"][seed]["other"], {})

    def test_partial_response_does_not_count_as_sync(self):
        receipt, rows = fixture()
        for row in rows:
            if row["label"] == "0-04-test" and row["event"] == "matrix_sample":
                row["nativeViews"][0]["sequencerOffset"] = 0
        _, summary = matrix.score(rows, receipt["arms"])
        self.assertEqual(summary["seeds"]["0"]["other"], {4: [0.625, 0]})
        self.assertEqual(summary["seeds"]["0"]["sufficientAlone"], [])
        self.assertEqual(summary["afterBatchDisagreements"], 1)

    def test_changed_identity_or_delivery_invalidates_run(self):
        for key, change in (("controller", "other"), ("delivered", 4), ("feedback", True),
                            ("available", False), ("modelVolume", 0.33), ("revision", 5)):
            receipt, rows = fixture()
            next(r for r in rows if r["event"] == "fake_delegate_notification")[key] = change
            with self.subTest(key=key), self.assertRaises(ValueError):
                matrix.score(rows, receipt["arms"])

    def test_no_inference_from_short_or_unstable_sample(self):
        for field in ("uptime", "slider"):
            receipt, rows = fixture()
            if field == "uptime":
                rows[-1]["uptime"] -= 0.09
            else:
                rows[-1]["nativeViews"][0]["viewValue"] = 0.25
            with self.assertRaises(ValueError):
                matrix.score(rows, receipt["arms"])

    def test_recheck_complete_final_file_cleanup_and_late_setter(self):
        receipt, rows = fixture()
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            raw = folder / "NativeBaselineJournal.jsonl"

            def save():
                raw.write_text("".join(json.dumps(row) + "\n" for row in rows))
                (folder / "current-process-journal.json").write_text(json.dumps(rows))
                (folder / "run.json").write_text(json.dumps(receipt))

            save()
            self.assertEqual(matrix.audit(folder)["outgoingSetters"], 0)
            raw.write_text(raw.read_text() + "incomplete")
            with self.assertRaises(ValueError):
                matrix.audit(folder)
            receipt["cleanup"][1]["acknowledged"] = False
            save()
            with self.assertRaises(ValueError):
                matrix.audit(folder)
            receipt["cleanup"][1]["acknowledged"] = True
            for event in ("native_outgoing_setVolume", "native_outgoing_setMuted", "hook_exception"):
                rows.append(dict(rows[-1], event=event))
                save()
                with self.assertRaisesRegex(ValueError, "Unexpected event"):
                    matrix.audit(folder)
                rows.pop()
