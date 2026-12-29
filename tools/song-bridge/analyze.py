#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Summarize one local Song Bridge launch. Never print raw journal rows."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path
from statistics import median
import sys


COMMON = {"starting", "scene", "link", "activation", "reachability", "peer", "unsupported"}
WATCH = COMMON | {"send", "reply", "failure", "retired", "timeout", "stop"}
PHONE = COMMON | {"inactive", "answer", "source", "volume", "volumeUnavailable"}
PREVIEW = {"previewStart", "previewTick", "previewDelay", "previewTimeout", "previewRetired", "scene", "stop"}
PHASES = {"active", "inactive", "background"}
ENUMS = {
    "phase": PHASES, "peerPhase": PHASES,
    "source": {"unavailable", "silent", "music"},
    "status": {"playing", "paused", "changed", "unknown", "denied", "ended"},
    "reason": {"waiting", "offline", "timeout", "invalid", "changed", "paused", "denied",
               "unknown", "ended", "steady"},
    "route": {"unknown", "multiple", "AirPlay", "USB", "speaker", "receiver", "headphones",
              "Bluetooth", "other"},
}
FLAGS = {"lastTen", "reachable", "installed"}
NUMBERS = {"time", "wall", "roundTrip", "age", "level"}
INTEGERS = {"sequence", "code", "seconds", "activation"}
FIELDS = {"kind"} | set(ENUMS) | FLAGS | NUMBERS | INTEGERS


def require(condition):
    if not condition:
        raise ValueError("inconsistent journal")


def unique_object(pairs):
    data = dict(pairs)
    require(len(pairs) == len(data))
    return data


def load(path, role):
    require(path.is_file() and 0 < path.stat().st_size <= 4 * 1024 * 1024)
    rows = []
    kinds = PHONE if role == "phone" else WATCH
    with path.open("rb") as stream:
        for line in stream:
            require(len(rows) < 4096 and len(line) <= 1024 and line.endswith(b"\n"))
            row = json.loads(line, object_pairs_hook=unique_object)
            require(isinstance(row, dict) and row.keys() <= FIELDS)
            require({"kind", "time", "wall", "phase"} <= row.keys())
            if not rows and role == "watch" and row["kind"] == "previewStart":
                kinds = PREVIEW
            require(row["kind"] in kinds)
            require((row["kind"] in {"starting", "previewStart"}) == (len(rows) == 0))
            for key, value in row.items():
                if key in ENUMS:
                    require(value in ENUMS[key])
                elif key in FLAGS:
                    require(type(value) is bool)
                elif key in NUMBERS:
                    require(type(value) in (float, int) and math.isfinite(value) and value >= 0)
                elif key in INTEGERS:
                    require(type(value) is int)
            require(not rows or row["time"] >= rows[-1]["time"])
            if row["kind"] in {"send", "reply", "answer", "failure", "timeout", "retired", "previewTick"}:
                require(0 < row["sequence"] <= 1_000_000)
            if row["kind"] in {"send", "reply", "previewTick"}:
                require(row["phase"] == "active")
            if row["kind"] in {"volume", "volumeUnavailable"}:
                require(row["phase"] == "active")
            if row["kind"] == "volume":
                require(row["route"] in ENUMS["route"] and row["level"] <= 1 and "age" in row)
            else:
                require(not {"route", "level"} & row.keys())
            if "seconds" in row or "lastTen" in row:
                require(row["kind"] in {"reply", "previewTick"} and row["source"] == "silent")
                require(row["reason"] == "steady" and row["status"] == "playing")
                require(1 <= row["seconds"] <= 86400 and (not row["lastTen"] or row["seconds"] <= 10))
                if row["kind"] == "reply":
                    require(row["age"] < 1.8 and row["roundTrip"] < 0.8)
            rows.append(row)
    require(rows)
    return rows


def summary(values):
    values = sorted(values)
    if not values:
        return None
    return {
        "count": len(values), "medianMs": round(1000 * median(values), 2),
        "p95Ms": round(1000 * values[math.ceil(len(values) * 0.95) - 1], 2),
        "maximumMs": round(1000 * values[-1], 2),
    }


def session(rows):
    return {
        "activationCallbacks": sum(row["kind"] == "activation" for row in rows),
        "activatedObserved": any(row.get("activation") == 2 for row in rows),
        "reachableObserved": any(row.get("reachable") for row in rows),
        "installedObserved": any(row.get("installed") for row in rows),
        "scenes": [row["phase"] for row in rows if row["kind"] == "scene"],
        "journalLimitReached": len(rows) == 4096,
    }


def analyze(watch_path, phone_path=None, simulator_clock=False):
    watch = load(watch_path, "watch")
    local = watch[0]["kind"] == "previewStart"
    require(not local or (phone_path is None and not simulator_clock))
    result = {
        "mode": "local-preview" if local else "watch-connectivity",
        "silentEstimates": sum("seconds" in row for row in watch),
        "finalTenEstimates": sum(row.get("lastTen", False) for row in watch),
        "outcomes": Counter(row["reason"] for row in watch if "reason" in row),
    }
    if local:
        result["previewDeadlines"] = summary(
            row["roundTrip"] for row in watch if row["kind"] == "previewTimeout")
        result["endedWithoutEstimate"] = any(
            row.get("reason") == "ended" and "seconds" not in row for row in watch)
        return result

    sent, finished, replies, retired = {}, set(), {}, {}
    failures = Counter()
    for row in watch:
        kind = row["kind"]
        if kind == "send":
            require(row["sequence"] not in sent)
            sent[row["sequence"]] = row
        elif kind == "retired":
            token = row["sequence"]
            require(token in sent and token not in retired and token not in replies)
            retired[token] = row
        elif kind in {"failure", "reply", "timeout"}:
            token = row["sequence"]
            require(token in sent and token not in finished)
            finished.add(token)
            if kind == "failure":
                failures[str(row["code"])] += 1
            elif kind == "reply" and row["reason"] != "invalid":
                require({"status", "source", "roundTrip", "peerPhase"} <= row.keys())
                replies[token] = row

    result.update({
        "watch": session(watch), "sends": len(sent), "failureCodes": failures,
        "unresolvedRequests": len(sent.keys() - finished - retired.keys()),
        "retiredCallbacks": len(retired),
        "retiredCallbackLatency": summary(row["roundTrip"] for row in retired.values() if "roundTrip" in row),
        "retiredReplyPhases": Counter(row["peerPhase"] for row in retired.values() if "peerPhase" in row),
        "timeouts": sum(row["kind"] == "timeout" for row in watch),
        "decodedReplies": len(replies),
        "replyPhases": Counter(row["peerPhase"] for row in replies.values()),
        "estimatePhases": Counter(row["peerPhase"] for row in replies.values() if "age" in row),
        "replyRoundTrip": summary(row["roundTrip"] for row in replies.values()),
        "estimateAgeAtReply": summary(row["age"] for row in replies.values() if "age" in row),
    })
    if phone_path is None:
        require(not simulator_clock)
        return result

    phone = load(phone_path, "phone")
    answers = [row for row in phone if row["kind"] == "answer"]
    matches = Counter()
    counts = Counter(row["sequence"] for row in answers)
    for row in answers:
        token = row["sequence"]
        reply = replies.get(token)
        if (reply and counts[token] == 1 and reply["source"] == row["source"]
                and reply["status"] == row["status"] and reply["peerPhase"] == row["phase"]):
            matches[row["phase"]] += 1
    result.update({
        "phone": session(phone), "answers": len(answers), "matchingRepliesByPhase": matches,
        "unmatchedReplies": len(replies) - sum(matches.values()),
        "unmatchedAnswers": len(answers) - sum(matches.values()),
        "foregroundVolumeByRoute": Counter(row["route"] for row in phone if row["kind"] == "volume"),
        "volumeReadLatency": summary(row["age"] for row in phone if row["kind"] == "volume"),
    })
    if simulator_clock:
        # Same-host Simulator timestamps are an explicit assumption. Never infer physical lock state.
        for rows in (phone, watch):
            require(all(first["wall"] <= second["wall"] for first, second in zip(rows, rows[1:])))
        scenes = [row for row in phone if row["kind"] == "scene"]
        result["simulatorSendPhaseByWallTime"] = Counter(
            next((scene["phase"] for scene in reversed(scenes) if scene["wall"] <= row["wall"]), "unknown")
            for row in sent.values())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch", required=True, type=Path)
    parser.add_argument("--phone", type=Path)
    parser.add_argument("--simulator-clock", action="store_true",
                        help="Attribute send attempts using same-host simulator wall times.")
    parser.add_argument("--require-both-phases", action="store_true",
                        help="Fail unless matching answers and replies exist in active and background phases.")
    args = parser.parse_args()
    try:
        response = analyze(args.watch, args.phone, args.simulator_clock)
    except (OSError, KeyError, TypeError, ValueError, OverflowError, RecursionError):
        print("Cannot verify Song Bridge journals. Check completeness, fields and roles.", file=sys.stderr)
        return 2
    print(json.dumps(response, sort_keys=True, indent=2))
    if args.require_both_phases:
        matches = response.get("matchingRepliesByPhase", {})
        if not all(matches.get(phase, 0) for phase in ("active", "background")):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
