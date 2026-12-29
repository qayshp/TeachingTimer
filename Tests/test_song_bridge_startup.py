# SPDX-License-Identifier: MPL-2.0

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


TOOLS = Path(__file__).resolve().parents[1] / "tools" / "song-bridge"
sys.path.insert(0, str(TOOLS))
import startup
sys.path.pop(0)


A = "12345678-AAAA-4BBB-8CCC-123456789ABC"
B = "12345678-AAAA-4BBB-8CCC-123456789ABD"
SAMPLE = dict(source="music", status="paused")


def event(kind, time=0, **fields):
    return dict(version=2, kind=kind, time=time, wall=1000 - time, phase="active", **fields)


def link(time, reachable):
    return event("reachability", time, activation=2, installed=True, reachable=reachable)


def answer(launch, time=500, sequence=1):
    return event("answer", time, sequence=sequence, launch=launch, **SAMPLE)


def watch(launch, *tail):
    rows = [event("starting"), event("send", 1, sequence=1), *tail]
    return [dict(row, launch=launch) for row in rows]


REPLY = event("reply", 1.1, sequence=1, roundTrip=.1, peerPhase="active", reason="paused", **SAMPLE)
TIMEOUT = event("timeout", 1.81, sequence=1, roundTrip=.81)


class SongBridgeStartup(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def write(self, name, rows):
        path = self.folder / (name + "-private.jsonl")
        path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        return path

    def run_report(self, phone, *watches):
        paths = [self.write(str(index), rows) for index, rows in enumerate(watches)]
        return startup.report(self.write("phone", [event("starting"), *phone]), paths)

    def test_observation_at_reply_is_distinct_from_last_notification_and_from_receipt(self):
        phone = [link(100, True), dict(answer(A), reachable=False), answer(B, 501)]
        retired = event("retired", 1.3, sequence=1, roundTrip=.3, peerPhase="active", **SAMPLE)
        report = self.run_report(phone, watch(A, retired), watch(B, TIMEOUT))
        self.assertEqual(report["byPriorPhoneReachability"]["reachable"]["launches"], 2)
        grouped = report["byPhoneReachabilityAtReply"]
        self.assertEqual(grouped["unreachable"]["firstRequestOutcomes"], {"retiredMatchedReply": 1})
        self.assertEqual(grouped["unknown"]["firstRequestOutcomes"], {"timeoutWithoutCallback": 1})
        self.assertNotIn("reachable", grouped)

    def test_previous_phone_row_only_and_first_watch_request_only(self):
        phone = [link(300, False), link(320, True), answer(A), link(500, False),
                 answer(B, 501), link(502, True), answer(A, 505, 2), answer(A, 506, 3)]
        first = watch(A, REPLY, event("send", 2, sequence=2), dict(TIMEOUT, time=2.81, sequence=2))
        report = self.run_report(phone, first, watch(B, TIMEOUT))
        self.assertEqual(report["includedLaunches"], 2)
        self.assertEqual(report["includedLaunchesWithAnswersBeyondLastSend"], 1)
        self.assertEqual(report["answersBeyondLastSend"], 1)
        reachable = report["byPriorPhoneReachability"]["reachable"]
        self.assertEqual(reachable["firstRequestOutcomes"], {"matchedReply": 1})
        self.assertEqual(reachable["priorPhoneLinkAge"]["maximumMs"], 180000)
        other = report["byPriorPhoneReachability"]["unreachable"]
        self.assertEqual(other["callbackObserved"], 0)
        self.assertEqual(other["endsAtUnretiredTimeout"], 1)
        self.assertEqual(other["priorPhoneLinkAge"]["minimumMs"], 1000)
        for row in phone:
            row.update(time=row["time"] + 5000, wall=77)
        self.assertEqual(self.run_report(phone, watch(B, TIMEOUT), first), report)

    def test_no_flag_and_lost_activation_are_unknown_not_false(self):
        phone = [answer(A), link(501, True), event("inactive", 502, activation=1), answer(B, 503)]
        report = self.run_report(phone, watch(A), watch(B, TIMEOUT, event("stop", 95)))
        group = report["byPriorPhoneReachability"]["unknown"]
        self.assertEqual(group["firstRequestOutcomes"], {"sendOnly": 1, "timeoutWithoutCallback": 1})
        self.assertIsNone(group["priorPhoneLinkAge"])
        self.assertEqual(group["endsAtUnretiredTimeout"], 0)
        self.assertEqual(group["stopAfterUnretiredTimeout"], 1)
        self.assertEqual(group["watchFollowupAfterUnretiredTimeout"]["maximumMs"], 93190)

    def test_duplicate_and_prefix_captures_use_longest_consistent_snapshot(self):
        late = event("retired", 3, sequence=1, roundTrip=2, peerPhase="active", **SAMPLE)
        short, long = watch(A, TIMEOUT), watch(A, TIMEOUT, late)
        for copies in ((short, long, long), (long, short, short)):
            report = self.run_report([link(500, False), answer(A)], *copies)
            self.assertEqual(report["extraWatchCaptures"], 2)
            self.assertEqual(report["includedLaunches"], 1)
            group = report["byPriorPhoneReachability"]["unreachable"]
            self.assertEqual(group["firstRequestOutcomes"], {"retiredMatchedReply": 1})
            self.assertEqual(group["callbackObserved"], 1)
            self.assertEqual(group["endsAtUnretiredTimeout"], 0)
            self.assertEqual(group["priorPhoneLinkAge"]["medianMs"], 0)
        report = self.run_report([answer(A)], short, watch(A, REPLY))
        self.assertEqual(report["excludedWatchLaunches"], {"conflictingWatchCaptures": 1})
        self.assertEqual(report["includedLaunches"], 0)

    def test_exclude_missing_duplicate_and_out_of_order_first_answers(self):
        for phone, why in (([answer(B)], "missingInitialAnswer"),
                           ([answer(A, sequence=2)], "missingInitialAnswer"),
                           ([answer(A), answer(A)], "duplicateInitialAnswer"),
                           ([answer(A, sequence=2), answer(A)], "initialAnswerOutOfOrder")):
            with self.subTest(reason=why):
                report = self.run_report(phone, watch(A, REPLY))
                self.assertEqual(report["excludedWatchLaunches"], {why: 1})
                self.assertEqual(report["includedLaunches"], 0)
                self.assertEqual(report["duplicatePhoneAnswerRows"], int(why == "duplicateInitialAnswer"))
        report = self.run_report([answer(A), answer(B)], [watch(A)[0], dict(watch(A)[1], sequence=2)])
        self.assertEqual(report["excludedWatchLaunches"], {"missingInitialSend": 1})
        self.assertEqual(report["phoneOnlyLaunches"], 1)

    def test_every_terminal_callback_counts_but_only_matching_timely_replies_are_delivery(self):
        retired = event("retired", 3, sequence=1, roundTrip=2)
        failure = event("failure", 1.1, sequence=1, roundTrip=.1, reason="offline", code=7018)
        invalid = event("reply", 1.1, sequence=1, roundTrip=.1, reason="invalid")
        for events, expected in (((failure,), "failure"), ((invalid,), "invalidReply"),
                                 ((dict(REPLY, peerPhase="background"),), "mismatchedReply"),
                                 ((TIMEOUT, dict(retired, code=7018)), "retiredError"),
                                 ((TIMEOUT, retired), "retiredUnknown"),
                                 ((TIMEOUT, dict(retired, peerPhase="active", source="silent",
                                                 status="paused")), "retiredMismatchedReply")):
            with self.subTest(outcome=expected):
                report = self.run_report([answer(A)], watch(A, *events))
                group = report["byPriorPhoneReachability"]["unknown"]
                self.assertEqual(group["callbackObserved"], 1)
                self.assertEqual(group["firstRequestOutcomes"], {expected: 1})

    def test_only_settling_before_first_send_counts(self):
        marker = event("settling", 1, launch=A)
        delayed = [watch(A)[0], marker, dict(watch(A)[1], time=3)]
        later = watch(B, REPLY, dict(marker, time=5))
        report = self.run_report([answer(A), answer(B)], delayed, later)
        self.assertEqual(report["byPriorPhoneReachability"]["unknown"]["settlingBeforeFirstSend"], 1)

    def test_command_accepts_many_journals_and_does_not_echo_private_data(self):
        phone = self.write("phone", [event("starting"), answer(A), answer(B)])
        first = self.write("one", watch(A, REPLY))
        second = self.write("two", watch(B, TIMEOUT))

        def run(expected):
            result = subprocess.run([sys.executable, str(TOOLS / "startup.py"), "--phone", phone,
                                     "--watch", first, second], capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, expected)
            for private in (A, B, "private", str(self.folder)):
                self.assertNotIn(private, result.stdout + result.stderr)
            return result.stdout

        self.assertEqual(json.loads(run(0))["includedLaunches"], 2)
        self.write("phone", [event("starting")])
        self.assertEqual(json.loads(run(1))["includedLaunches"], 0)
        for invalid in ([event("previewStart", launch=B)], [dict(watch(B)[0], version=1)],
                        watch(B, TIMEOUT, event("send", 3, sequence=2)),
                        watch(B, dict(REPLY, title="private"))):
            self.write("two", invalid)
            self.assertEqual(run(2), "")
