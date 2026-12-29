#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Compare equal Watch dial observation windows without printing journal rows or paths."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import sys

from analyze import ENUMS, require, unique_object


MODES = {"off", "onDemand", "continuous"}
REQUEST = {"send", "reply", "timeout", "error", "retired"}
EVENTS = REQUEST | {"start", "stop", "idle", "expired"}
BASE = {"event", "time", "trial", "mode"}


def load(path):
    require(path.is_file() and 0 < path.stat().st_size <= 4 * 1024 * 1024)
    rows = []
    with path.open("rb") as stream:
        for line in stream:
            require(len(rows) < 4096 and len(line) <= 1024 and line.endswith(b"\n"))
            row = json.loads(line, object_pairs_hook=unique_object)
            require(isinstance(row, dict) and BASE <= row.keys())
            event = row["event"]
            require(event in EVENTS and row["mode"] in MODES)
            fields = BASE | {"sequence"} if event in REQUEST else BASE
            require(fields <= row.keys() <= fields | ({"reason"} if event == "reply" else set()))
            require("reason" not in row or row["reason"] in ENUMS["reason"])
            for field in ("trial", "sequence"):
                if field in row:
                    require(type(row[field]) is int and row[field] > 0)
            time = row["time"]
            require(type(time) in (float, int) and math.isfinite(time) and time >= 0)
            require(not rows or time >= rows[-1]["time"])
            rows.append(row)
    require(rows)
    return rows


def split_trials(rows):
    """Keep callbacks with the original send even if another trial has started."""
    trials = []
    active = None
    highest = 0
    outstanding = {}
    timed_out = set()
    for row in rows:
        event, trial, mode = row["event"], row["trial"], row["mode"]
        if event == "start":
            require(active is None and trial == len(trials) + 1)
            trials.append([row])
            active, idle = trial, False
            continue
        require(trial <= len(trials) and (active == trial or event == "retired"))
        current = trials[trial - 1]
        require(mode == current[0]["mode"] and (mode != "off" or event == "stop"))
        if event == "stop":
            active = None
        elif event == "idle":
            require(mode == "onDemand" and not idle)
            idle = True
        elif event in REQUEST:
            sequence = row["sequence"]
            require(not idle or event == "retired")
            if event == "send":
                require(trial not in outstanding and sequence > highest)
                highest = sequence
                outstanding[trial] = sequence
            else:
                require(outstanding.get(trial) == sequence)
                require(sequence not in timed_out or event == "retired")
                if event == "timeout":
                    timed_out.add(sequence)
                else:
                    del outstanding[trial]
        current.append(row)
    return trials


def summarize(rows, seconds):
    start = rows[0]["time"]
    # Keep the stop boundary even when a later retirement extends the journal.
    stop = next((i for i, row in enumerate(rows) if row["event"] == "stop"), None)
    duration = None if stop is None else round(rows[stop]["time"] - start, 9)
    result = {"mode": rows[0]["mode"], "durationSeconds": duration}
    if duration is None or duration < seconds:
        result["excluded"] = "missingStop" if duration is None else "tooShort"
        return result

    counts = Counter()
    steady = []
    idle_at = None
    for row in rows[1:stop]:
        elapsed = round(row["time"] - start, 9)
        if elapsed >= seconds:
            break
        counts[row["event"]] += 1
        if row["event"] == "reply" and row.get("reason") == "steady":
            steady.append(elapsed)
        elif row["event"] == "idle":
            idle_at = elapsed
    # A 30-second on-demand window includes 15 seconds of deliberate
    # silence. Do not let that mask an interruption during active polling.
    def longest_gap(end):
        edges = [0, *steady, end]
        return round(max(b - a for a, b in zip(edges, edges[1:])), 9)

    polling_end = seconds if idle_at is None else idle_at
    result.update({
        "requests": counts["send"], "steadyReplies": len(steady),
        "otherReplies": counts["reply"] - len(steady),
        "errors": counts["error"], "timeouts": counts["timeout"],
        "awaitingCallback": counts["send"] > counts["reply"] + counts["error"] + counts["retired"],
        "retired": counts["retired"], "expired": counts["expired"], "idleAtSeconds": idle_at,
        "firstSteadySeconds": steady[0] if steady else None,
        "longestGapSeconds": longest_gap(seconds),
        "longestPollingGapSeconds": None if result["mode"] == "off" else longest_gap(polling_end),
    })
    return result


def report(paths, seconds):
    require(math.isfinite(seconds) and seconds > 0 and math.isfinite(60 / seconds))
    journals, trials = [], []
    for path in paths:
        rows = load(path)
        # No launch identifiers. Refuse obvious duplicate or overlapping copies.
        for prior in journals:
            n = min(len(rows), len(prior))
            require(rows[:n] != prior[:n])
        journals.append(rows)
        trials.extend(summarize(trial, seconds) for trial in split_trials(rows))
    require(trials)
    complete = [t for t in trials if "excluded" not in t]
    by_mode = {}
    for mode in sorted(MODES):
        group = [t for t in complete if t["mode"] == mode]
        if not group:
            continue
        requests = sum(t["requests"] for t in group) / len(group)
        steady = sum(t["steadyReplies"] for t in group) / len(group)
        by_mode[mode] = {
            "trials": len(group), "trialsWithSteady": sum(t["steadyReplies"] > 0 for t in group),
            "requestsPerTrial": requests, "requestsPerMinute": round(60 * requests / seconds, 3),
            "steadyRepliesPerMinute": round(60 * steady / seconds, 3),
        }
    if "continuous" in by_mode:
        baseline = by_mode["continuous"]["requestsPerTrial"]
        for mode, stats in by_mode.items():
            if mode != "continuous":
                stats["requestsSavedPerTrialVsContinuous"] = round(baseline - stats["requestsPerTrial"], 3)
    return {"windowSeconds": seconds, "excludedTrials": len(trials) - len(complete),
            "trials": trials, "byMode": by_mode}


class PrivateParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Expected --watch JOURNAL [JOURNAL ...] and --seconds NUMBER.\n")


def main():
    parser = PrivateParser(description=__doc__)
    parser.add_argument("--watch", type=Path, nargs="+", action="extend", required=True)
    parser.add_argument("--seconds", type=float, required=True)
    args = parser.parse_args()
    try:
        result = report(args.watch, args.seconds)
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    except (OSError, KeyError, TypeError, ValueError, OverflowError, RecursionError):
        print("Cannot verify dial journals. Check window, fields, event order and duplicate captures.",
              file=sys.stderr)
        return 2
    return 0 if result["byMode"] else 1


if __name__ == "__main__":
    sys.exit(main())
