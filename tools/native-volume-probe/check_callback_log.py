#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Compare a private Simulator unified log with an already validated synthetic callback matrix."""
import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path

from callback_matrix import audit, require


def compare(rows, log, summary):
    commands = [r for r in rows if r["event"] == "command_applied"]
    starts = [r["timestamp"] for r in commands]
    require(len(starts) == 128 and all(b - a > 0.1 for a, b in zip(starts, starts[1:])),
            "Missing command or overlapping 50 ms windows")
    hits = []
    for r in log:
        if r.get("category") != "Volume" or Path(r["processImagePath"]).name != "NativeVolumeProbe":
            continue
        t = datetime.strptime(r["timestamp"], "%Y-%m-%d %H:%M:%S.%f%z").timestamp()
        if starts[0] - 0.05 <= t <= rows[-1]["timestamp"]:
            hits.append((t, r["processID"], r["eventMessage"]))
    require(len({pid for _, pid, _ in hits}) == 1, "Need one matching fixture process")
    counts = Counter()
    used = 0
    max_skew = 0.0
    for r in commands:
        seed, mask, phase = r["label"].split("-")
        # This check characterizes a specific log format. Reject any unexpected signature.
        bits = int(mask) if phase == "test" else (0 if phase == "withhold" else 15)
        window = [(abs(t - r["timestamp"]), message) for t, _, message in hits if abs(t - r["timestamp"]) <= 0.05]
        lines = [message for _, message in window]
        for skew, _ in window:
            max_skew = max(max_skew, skew)
        expected = []
        if bits & 1:
            expected.append("MPVolumeController volumeControlCapabilitiesDidChange capabilities:Absolute")
        if bits & 2:
            expected.append("MPVolumeController volumeControlAvailableDidChange available: YES")
        require(lines == expected, "Log signature or timing changed. Inspect the raw data privately.")
        used += len(lines)
        if phase == "test":
            outcomes = summary["seeds"][seed]
            state = next((k for k in ("synced", "stale", "other") if int(mask) in outcomes[k]), None)
            require(state, "No measured outcome")
            key = ("silent", "capabilities", "availability", "both")[bits & 3]
            counts[key, state] += 1
    require(used == len(hits), "Unexpected extra volume records")
    return {
        "matchedLines": used,
        "largestAbsoluteOffsetMs": round(1000 * max_skew, 2),
        "bySignature": {k: {s: counts[k, s] for s in ("synced", "stale", "other")}
                        for k in sorted({k for k, _ in counts})},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("log", type=Path)
    args = parser.parse_args()
    try:
        summary = audit(args.run)
        rows = json.loads((args.run / "current-process-journal.json").read_bytes())
        with args.log.open() as stream:
            print(json.dumps(compare(rows, (json.loads(line) for line in stream if line.strip()), summary), indent=2))
    except (ValueError, IndexError, KeyError, TypeError, OSError):
        parser.error("Cannot match this run and log. Check the matrix receipt, time bounds and log format.")
