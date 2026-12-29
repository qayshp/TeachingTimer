#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Bound time before and after iPhone reply invocation in matched v2 Watch timeouts.

The split is SongClock.begin -> reply-handler invocation -> Face.finish's
clock read. This includes scheduling, encoding, framework work and decoding.
Neither bound isolates the network or timestamps native callback delivery.

Assume a maximum lag from begin to send log, from each Watch roundTrip
endpoint to its log, and from invoking the iPhone handler to logging answer
after reply.send returns. Also allow the same fixed margin plus proportional
drift for disagreement between devices' elapsed intervals. These assumptions
are uncalibrated. A blocked handler or preemption can exceed them.
No wall time, shared epoch, path symmetry or constant service time is needed.
"""

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import sys
from typing import NamedTuple

from analyze import check_order, load, require


class Exchange(NamedTuple):
    sequence: int
    run: int
    timed_out: bool
    sent: float
    answered: float
    rtt: float
    earliest_start: float  # Watch begin relative to send log
    latest_start: float


def matched(watch, answers, margin):
    """Keep unique agreeing answers and decoded controls or timed-out retirements."""
    counts = Counter(row["sequence"] for row in answers)
    unique = {row["sequence"]: row for row in answers if counts[row["sequence"]] == 1}
    pairs = []
    run = 0
    for index, row in enumerate(watch):
        kind = row["kind"]
        if kind == "stop":
            run += 1
        if kind == "send":
            sent, send_run, timeout = row["time"], run, None
            # Face.request does not yield or log between begin and send.
            previous = watch[index - 1]["time"] - sent
        if kind == "timeout":
            timeout = row
        if kind not in {"reply", "retired"}:
            continue
        if (kind == "retired" and timeout is None) or row.get("reason") == "invalid":
            continue
        sequence = row["sequence"]
        answer = unique.get(sequence)
        if (not answer or row.get("peerPhase") != answer["phase"]
                or row["source"] != answer["source"] or row["status"] != answer["status"]):
            continue
        require(not pairs or pairs[-1].answered < answer["time"])
        # begin <= send log <= actual send. The Watch timestamps the callback
        # and deadline logs *after* reading the clock used for roundTrip.
        offsets = [0, row["time"] - sent - row["roundTrip"]]
        if timeout:
            offsets.append(timeout["time"] - sent - timeout["roundTrip"])
        earliest, latest = max(previous, max(offsets) - margin), min(offsets)
        require(earliest <= latest and latest + row["roundTrip"] >= 0)
        pairs.append(Exchange(sequence, send_run, timeout is not None, sent,
                              answer["time"], row["roundTrip"], earliest, latest))
    return pairs


def bounds(target, pairs, margin, drift):
    """Intersect the handoff intervals implied by accepted controls on both sides."""
    low, high = 0, target.latest_start + target.rtt
    earlier = later = False
    for other in pairs:
        if other.run != target.run or other is target:
            continue
        # Relative to its Watch send log, the control's handoff is between
        # zero and its latest possible finish. The difference in two phone
        # log lags lies in [-margin, margin]. Add the clock interval budget.
        elapsed = target.answered - other.answered
        shift = elapsed - (target.sent - other.sent)
        slack = 2 * margin + abs(elapsed) * drift
        left = shift - slack
        right = shift + slack + other.latest_start + other.rtt
        require(left <= target.latest_start + target.rtt and right >= 0)
        if not target.timed_out or other.timed_out:
            continue
        earlier |= other.sequence < target.sequence
        later |= other.sequence > target.sequence
        low, high = max(low, left), min(high, right)
    require(low <= high)
    if earlier and later:
        return {
            "sequence": target.sequence,
            "roundTripMs": math.floor(1000 * target.rtt),
            "beforeReplyMinMs": math.floor(1000 * max(0, low - target.latest_start)),
            "afterReplyMinMs": math.floor(1000 * max(0, target.earliest_start + target.rtt - high)),
        }


def report(watch_path, phone_path, margin_ms=50, drift_ppm=1000):
    require(math.isfinite(margin_ms) and margin_ms > 0 and 0 < drift_ppm <= 1_000_000)
    watch, phone = load(watch_path, "watch"), load(phone_path, "phone")
    check_order(watch)
    require(watch[0]["kind"] == phone[0]["kind"] == "starting")
    # Reject clocks too coarse for the extra microsecond of arithmetic slack.
    for row in watch + phone:
        require(math.ulp(row["time"]) < 1e-8 and math.ulp(row.get("roundTrip", 0)) < 1e-8)
    margin = margin_ms / 1000 + 1e-6
    answers = [row for row in phone if row["kind"] == "answer"]
    shared = [row for row in answers if row["launch"] == watch[0]["launch"]]
    pairs = matched(watch, shared, margin)
    timeouts = {row["sequence"] for row in watch if row["kind"] == "timeout"}
    matched_timeouts = {pair.sequence for pair in pairs if pair.timed_out}
    estimates = []
    unbracketed = []
    for pair in pairs:
        # Validate agreement even between controls. A conflicting interval
        # invalidates the assumptions for this run, not just a chosen anchor.
        estimate = bounds(pair, pairs, margin, drift_ppm / 1_000_000)
        if estimate:
            estimates.append(estimate)
        elif pair.timed_out:
            unbracketed.append(pair.sequence)
    return {
        "assumedLogLagAndIntervalJitterMs": margin_ms,
        "assumedIntervalDriftPpm": drift_ppm,
        "otherLaunchAnswers": len(answers) - len(shared),
        "unusedSharedAnswers": len(shared) - len(pairs),
        "matchedControls": len(pairs) - len(matched_timeouts),
        "timeouts": len(timeouts),
        "unmatchedTimeouts": sorted(timeouts - matched_timeouts),
        "unbracketedTimeouts": unbracketed,
        "bounds": estimates,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch", required=True, type=Path)
    parser.add_argument("--phone", required=True, type=Path)
    parser.add_argument("--margin-ms", type=int, default=50,
                        help="Maximum log lag and fixed interval error, each in ms (default 50).")
    parser.add_argument("--drift-ppm", type=int, default=1000,
                        help="Relative interval error in parts per million (default 1000).")
    args = parser.parse_args()
    try:
        result = report(args.watch, args.phone, args.margin_ms, args.drift_ppm)
    except (OSError, KeyError, TypeError, ValueError, OverflowError, RecursionError):
        print("Cannot verify v2 journals, event order or timing assumptions.", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["bounds"] else 1


if __name__ == "__main__":
    sys.exit(main())
