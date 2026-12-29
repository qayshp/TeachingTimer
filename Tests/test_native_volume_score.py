# SPDX-License-Identifier: MPL-2.0
"""Synthetic compact logs. No device or historical exports are required."""
from datetime import date
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PATH = Path(__file__).resolve().parents[1] / "tools/native-volume-probe/score_volume.py"
SPEC = importlib.util.spec_from_file_location("score_volume", PATH)
score = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(score)
SERVICE = "NanoNowPlayingViewService"
TRIAL = {"name": "test", "start": "2026-01-01 12:00:01", "end": "2026-01-01 12:00:02"}


def line(at, body, pid=7, name="TeachingTimer"):
    return f"2026-01-01 12:00:{at} Df {name}[{pid}:1] {body}\n"


def setter(at, value, **options):
    return line(at, f"setVolume to: {value} endpoint: never-echo-this", **options)


def dispatch(at, subtype=200, **options):
    return line(at, f"Sending UIEvent type: 7; subtype: {subtype}; to windows: 1; dispatchLevel: 1", **options)


def read(*rows):
    return score.read_exports([rows])[0]


def compare(request, **values):
    return score.compare(score.level(request), score.named_levels(values))


def card():
    return {"levels": {"lower": "0.125", "equal": "0.1875", "higher": "0.25"},
            "trial": 1, "order": ["lower", "higher", "equal"], "timer": "0.125", "phone": "0.1875",
            "checks": {key: True for key in score.CHECKS}}


class VolumeIncrementChecks(unittest.TestCase):
    def test_overlapping_exports_and_multiple_dispatches_per_ms(self):
        first = setter("01.200", "0.250375")
        later = setter("01.300", "0.250750")
        event = dispatch("01.000")
        rows, raw = score.read_exports([[first, event, event], [event, first, later], [later, event]])
        self.assertEqual(raw["setter"], 4)
        stats = score.increments(rows)
        self.assertEqual(stats["uniqueSetters"], 2)
        self.assertEqual(stats["clients"]["timer"]["pairs"], 1)
        self.assertEqual(score.handoff(rows, TRIAL)["dispatches"], {"200": 2})

    def test_exact_and_rounded_grids_distinguish_clients_and_holdout(self):
        rows = read(setter("00.000", "0.125000"), setter("00.500", "0.126125"),
                    setter("01.500", "0.126500"), setter("01.600", "0.126876"),
                    setter("00.100", "0.100000", name=SERVICE), setter("00.200", "0.100391", name=SERVICE),
                    setter("00.300", "0.100781", name=SERVICE))
        full = score.increments(rows)["clients"]
        self.assertEqual(full["timer"]["exactGCD"], "0.000001")
        self.assertEqual(full["timer"]["tests"]["timer"]["fits"], 3)
        self.assertEqual(full["timer"]["tests"]["embedded"]["misses"], 3)
        self.assertEqual(full["embedded"]["tests"]["embedded"]["fits"], 2)
        self.assertEqual(full["embedded"]["tests"]["timer"]["fits"], 0)
        subset = score.increments(rows, end=score.timestamp("2026-01-01 12:00:01.600"))
        self.assertEqual(subset["clients"]["timer"]["exactGCD"], "0.000375")
        self.assertEqual(score.increments(rows, excluded=[date(2026, 1, 1)])["dates"], 0)

    def test_no_cross_pid_boundary_equal_or_long_gap_pairs(self):
        rows = read(setter("00.100", "0.125000"), setter("00.150", "0.126125", pid=8),
                    setter("00.200", "0.000000"), setter("00.300", "0.126125"),
                    setter("00.400", "0.126125"), setter("01.401", "0.127250"),
                    setter("01.402", "1.000000"))
        self.assertEqual(score.increments(rows)["clients"]["timer"]["pairs"], 0)

    def test_unordered_millisecond_breaks_adjacency_and_first_write(self):
        rows = read(setter("00.999", "0.120000"), setter("01.000", "0.125000"),
                    setter("01.000", "0.126125"), setter("01.100", "0.127250"))
        stats = score.increments(rows)["clients"]["timer"]
        self.assertEqual((stats["ambiguousMilliseconds"], stats["pairs"]), (1, 0))
        self.assertEqual(score.handoff(rows, TRIAL)["status"], "ambiguous_first_millisecond")

    def test_subtype_association_keeps_counterexamples_mixed_and_absent(self):
        rows = read(dispatch("00.000", 200), dispatch("01.000", 201),  # same ms as first is excluded
                    setter("01.000", "0.200000"), setter("01.100", "0.200375"),
                    setter("01.200", "0.200000"),  # third write is dependent
                    dispatch("03.000", 201), dispatch("03.005", 200),
                    setter("03.100", "0.300000"), setter("03.200", "0.299625"),
                    setter("06.100", "0.400000"), setter("06.200", "0.399625"),
                    dispatch("08.000", 201), setter("08.200", "0.500000"), setter("08.300", "0.499625"))
        self.assertEqual(score.burst_changes(rows)["timer"],
                         {"200": {"down": 0, "up": 1}, "201": {"down": 1, "up": 0},
                          "mixed": {"down": 1, "up": 0}, "none": {"down": 1, "up": 0}})

    def test_malformed_known_setters_fail_without_echoing_logs(self):
        for value in ("0.12345", "1.000001", "0.1234567", "<private>"):
            with self.subTest(value=value), self.assertRaises(ValueError) as caught:
                read(setter("01.000", value))
            self.assertNotIn("never-echo-this", str(caught.exception))


class FirstWriteChecks(unittest.TestCase):
    def test_direction_and_residual_use_integer_billionths(self):
        result = compare("0.199625", prior="0.200000", phone="0.200001", distant="0.200001001")
        self.assertEqual(result["scores"]["prior"]["nearestSteps"], -1)
        self.assertEqual(result["scores"]["phone"]["residual"], "-0.000001")
        self.assertTrue(result["scores"]["phone"]["fit"])
        self.assertFalse(result["scores"]["distant"]["fit"])
        self.assertEqual(result["status"], "ambiguous_baselines")
        self.assertEqual(score.nearest(-375_000 // 2, 375_000), (0, -187_500))
        self.assertEqual(score.nearest(562_500, 375_000), (2, -187_500))

    def test_aliases_are_distinct_from_shared_sources_clipping_and_no_fit(self):
        result = compare("0.200375", low="0.2", high="0.200750", phone="0.25")
        self.assertEqual(result["fits"], ["low", "high"])
        self.assertEqual(result["status"], "ambiguous_baselines")
        self.assertEqual(result["scores"]["high"]["nearestSteps"], -1)
        same = compare("0.2", left="0.2", right="0.200000")
        self.assertEqual(same["status"], "same_level_multiple_sources")
        self.assertEqual(same["zeroStepFits"], ["left", "right"])
        for edge in ("0", "1"):
            boundary = compare(edge, model="0.250000")
            self.assertEqual((boundary["status"], boundary["scores"]), ("boundary_unscored", {}))
        self.assertEqual(compare("0.200375", different="0.25")["status"], "no_fit")
        self.assertEqual(compare("0.200375")["status"], "no_candidates")

    def test_half_open_window_before_same_ms_and_later_input_and_first_only(self):
        rows = read(setter("00.750", "0.200000"), dispatch("01.000"), dispatch("01.100", 201),
                    setter("01.100", "0.200375"), dispatch("01.300", 201),
                    setter("01.400", "0.000000"), setter("02.000", "0.250000"))
        result = score.handoff(rows, TRIAL)
        self.assertEqual((result["request"], result["setters"]), ("0.200375", 2))
        self.assertEqual(result["dispatches"], {"200": 1, "201": 2})
        self.assertEqual(result["dispatchesBeforeFirstMS"], {"200": 1})
        self.assertEqual(result["dispatchesSameMS"], {"201": 1})
        self.assertEqual(result["priorAgeAtFirstSeconds"], {"prior_timer_setter": 0.35})
        self.assertEqual(result["fits"], ["prior_timer_setter"])
        self.assertEqual(score.handoff(rows, dict(TRIAL, historySeconds=0))["status"], "no_candidates")

    def test_prior_candidates_exclude_later_read_old_pid_and_ambiguous_service(self):
        rows = read(setter("00.400", "0.200000", pid=4), line("00.800", "MPLogVolume volume: 0.200000"),
                    setter("00.850", "0.200000", name=SERVICE), setter("00.860", "0.250000", name=SERVICE, pid=42),
                    line("01.010", "MPLogVolume volume: 0.250000"), setter("01.020", "0.200375"))
        result = score.handoff(rows, dict(TRIAL, candidates={"phone": "0.25"}))
        self.assertEqual(result["fits"], ["prior_timer_model"])
        self.assertEqual(result["omittedAmbiguousHistory"], ["prior_embedded_setter"])
        self.assertNotIn("prior_timer_setter", result["scores"])

    def test_missing_write_and_missing_dispatch_are_different(self):
        rows = read(dispatch("01.000"), dispatch("01.100").replace("windows: 1", "windows: 10"),
                    dispatch("01.200").replace("type: 7;", "type: 1;"),
                    setter("01.300", "0.350000", name=SERVICE))
        result = score.handoff(rows, TRIAL)
        self.assertEqual((result["status"], result["dispatches"]), ("dispatch_without_setter", {"200": 1}))
        self.assertEqual(score.handoff(rows, dict(TRIAL, process="probe"))["status"], "no_dispatch_or_setter")
        service = score.handoff(rows, dict(TRIAL, process="embedded", candidates={"model": "0.349609375"}))
        self.assertEqual((service["step"], service["fits"]), ("0.000390625", ["model"]))

    def test_different_processes_require_explicit_selection(self):
        rows = read(dispatch("01.000", pid=4), setter("01.050", "0.230000", pid=7))
        self.assertEqual(score.handoff(rows, TRIAL)["status"], "multiple_processes")
        self.assertEqual(score.handoff(rows, dict(TRIAL, pid=4))["status"], "dispatch_without_setter")
        self.assertEqual(score.handoff(rows, dict(TRIAL, pid=7))["request"], "0.23")

    def test_bad_levels_names_and_timezones_rejected(self):
        for value in ("0.1000000001", "1.1", "NaN", "-0.1", "Infinity", True, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                score.level(value)
        for case in (dict(TRIAL, unknown=1), dict(TRIAL, end=TRIAL["start"]),
                     dict(TRIAL, start=TRIAL["start"] + "Z"), dict(TRIAL, candidates={"prior_timer_model": 0})):
            with self.assertRaises(ValueError):
                score.handoff({}, case)


class PreflightAndCommandChecks(unittest.TestCase):
    def test_all_three_predeclared_arms_include_an_equal_control(self):
        for index, arm in enumerate(("lower", "higher", "equal"), 1):
            trial = card()
            trial.update(trial=index, timer=trial["levels"][arm])
            result = score.preflight(trial)
            self.assertEqual((result["status"], result["arm"]), ("checks_recorded", arm))

    def test_missing_confirmation_unexpected_level_or_alias_stops(self):
        for check in score.CHECKS:
            trial = card()
            del trial["checks"][check]
            self.assertEqual(score.preflight(trial)["reasons"], [check])
        trial = card()
        trial["checks"]["ringAgreesWithPhone"] = 1
        self.assertEqual(score.preflight(trial)["status"], "stop")
        trial = card()
        trial["levels"]["higher"] = "0.225001"  # near-alias of equal
        self.assertIn("overlappingGrids", score.preflight(trial)["reasons"])
        self.assertIn("observedLevelsDiffer", score.preflight(dict(card(), phone="0.1"))["reasons"])

    def test_cli_stdin_multiple_files_and_duplicate_labels(self):
        data = setter("00.900", "0.250000") + setter("01.100", "0.250375")
        stats = subprocess.check_output([sys.executable, str(PATH), "increments"], input=data, text=True)
        self.assertEqual(json.loads(stats)["interval"]["uniqueSetters"], 2)
        with tempfile.TemporaryDirectory() as folder:
            plan, log = Path(folder) / "plan.json", Path(folder) / "private"
            plan.write_text(json.dumps([TRIAL]))
            log.write_text(data)
            output = subprocess.check_output([sys.executable, str(PATH), "handoffs", plan, log, log], text=True)
            self.assertNotIn("never-echo-this", output)
            result = json.loads(output)
            self.assertEqual((result["rawSetterRows"], result["uniqueSetterRows"]), (4, 2))
            self.assertEqual(result["trials"][0]["status"], "single_fit")
            plan.write_text('{"a": 0.25, "a": 0.5}')
            with self.assertRaises(ValueError):
                score.load(plan)
            blocked = card()
            blocked["checks"]["sameKnownOutput"] = False
            plan.write_text(json.dumps(blocked))
            failed = subprocess.run([sys.executable, str(PATH), "preflight", plan], capture_output=True, text=True)
            self.assertEqual((failed.returncode, json.loads(failed.stdout)["status"]), (1, "stop"))


if __name__ == "__main__":
    unittest.main()
