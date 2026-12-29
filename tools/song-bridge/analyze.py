#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Summarize one local Song Bridge launch. Never print raw journal rows."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import re
from statistics import median
import sys


COMMON = {"starting", "scene", "link", "activation", "reachability", "peer", "unsupported"}
VERSION = 2
LAUNCH = re.compile(r"[0-9A-F]{8}-[0-9A-F]{4}-4[0-9A-F]{3}-[89AB][0-9A-F]{3}-[0-9A-F]{12}")
REPLY_LIMIT = 0.8
AGE_LIMIT = 1.8
COMMON_ROUTES = {"AirPlay", "USB", "speaker", "receiver", "headphones"}
LEGACY_ROUTES = COMMON_ROUTES | {"unknown", "multiple", "Bluetooth", "other"}
ROUTES = COMMON_ROUTES | {"BluetoothA2DP", "BluetoothHFP", "BluetoothLE"}
WATCH = COMMON | {"settling", "send", "reply", "failure", "retired", "timeout", "stop",
                  "retrySend", "retryResult"}
PHONE = COMMON | {"inactive", "answer", "source", "volume", "volumeUnavailable"}
PREVIEW = {"settling", "previewStart", "previewTick", "previewDelay", "previewTimeout", "previewRetired", "scene", "stop"}
PHASES = {"active", "inactive", "background"}
ENUMS = {
    "phase": PHASES, "peerPhase": PHASES,
    "source": {"unavailable", "silent", "music"},
    "status": {"playing", "paused", "changed", "unknown", "denied", "ended"},
    "reason": {"waiting", "offline", "timeout", "invalid", "changed", "paused", "denied",
               "unknown", "ended", "steady"},
    "route": ROUTES | LEGACY_ROUTES,
}
FLAGS = {"lastTen", "reachable", "installed"}
NUMBERS = {"time", "wall", "roundTrip", "age", "level"}
INTEGERS = {"sequence", "code", "seconds", "activation", "version"}
BASE = {"kind", "time", "wall", "phase"}
PEER = {"source", "status", "peerPhase"}
ESTIMATE = {"age", "seconds", "lastTen"}
DETAILS = {
    "send": {"sequence"},
    "reply": {"sequence", "roundTrip", "reason"} | PEER | ESTIMATE,
    "timeout": {"sequence", "roundTrip"},
    "failure": {"sequence", "roundTrip", "code", "reason"},
    "retired": {"sequence", "roundTrip", "code"} | PEER,
    "retrySend": {"sequence", "age"},
    "retryResult": {"sequence", "roundTrip", "code"} | PEER,
    "answer": {"sequence", "source", "status", "reachable"},
    "volume": {"age", "level", "route"},
    "source": {"source", "status"},
    "previewTick": {"sequence", "source", "status", "reason", "seconds", "lastTen"},
    "previewDelay": {"sequence"},
    "previewTimeout": {"sequence", "roundTrip"},
    "previewRetired": {"sequence", "roundTrip", "reason"},
}
LINK = {"activation", "reachability", "link", "inactive", "peer"}
for name in LINK:
    DETAILS[name] = {"activation", "reachable", "installed", "code"}


def require(condition):
    if not condition:
        raise ValueError("inconsistent journal")


def unique_object(pairs):
    data = dict(pairs)
    require(len(pairs) == len(data))
    return data


def check_sample(row, phase):
    source, status = row["source"], row["status"]
    if source == "unavailable":
        require(status == "unknown")
    elif source == "music":
        require(status != "ended" and (phase != "inactive" or status in {"unknown", "denied"}))
    else:
        require(status != "denied")


def check_response(row, legacy):
    """Validate every decoded response, including Music, which never logs seconds."""
    reply = row["kind"] == "reply"
    reason = row["reason"]
    if reply:
        require(row["roundTrip"] < REPLY_LIMIT)
        if reason == "invalid":
            require(not ESTIMATE.intersection(row))
            require(not PEER.intersection(row) or PEER <= row.keys())
            return
        require(PEER <= row.keys())
        check_sample(row, row["peerPhase"])
    else:
        require(row["source"] == "silent")
        check_sample(row, row["phase"])
    if row["status"] == "playing":
        require(reason in {"waiting", "changed", "steady", "ended"})
    else:
        require(reason == row["status"])
    if reason != "steady":
        require(not ESTIMATE.intersection(row))
        return
    if legacy and not ESTIMATE.intersection(row):
        # The old model could reach the earliest possible end on receipt.
        # It recorded steady but no estimate. Never infer an estimate from it.
        return
    if reply:
        # Both values use the same send and receive instants in Face.finish.
        require(row["age"] == row["roundTrip"] and row["age"] < AGE_LIMIT)
    if row["source"] == "silent":
        require(1 <= row["seconds"] <= 86400 and (not row["lastTen"] or row["seconds"] <= 10))
        require(legacy or row["lastTen"] == (row["seconds"] <= 10))
    else:
        require(row["source"] == "music" and not {"seconds", "lastTen"}.intersection(row))


def check_details(row, legacy):
    kind = row["kind"]
    if kind == "settling":
        require(not legacy and row["phase"] == "active")
    allowed = DETAILS.get(kind, set())
    require(row.keys() <= BASE | {"version", "launch"} | allowed)
    if "sequence" in allowed:
        require(0 < row["sequence"] <= 1_000_000)
    if kind in {"send", "reply", "failure", "previewTick", "previewDelay", "volume", "volumeUnavailable"}:
        require(row["phase"] == "active")
    if kind in {"reply", "previewTick"}:
        check_response(row, legacy)
    elif kind == "answer":
        require(not legacy or "reachable" not in row)
        check_sample(row, row["phase"])
    elif kind == "retrySend":
        require(not legacy and row["phase"] == "active" and row["sequence"] == 2 and row["age"] >= 5)
    elif kind == "failure":
        require(row["roundTrip"] < REPLY_LIMIT and row["reason"] == "offline" and "code" in row)
    elif kind in {"timeout", "previewTimeout"}:
        if kind == "previewTimeout" or not legacy or "roundTrip" in row:
            require(row["roundTrip"] >= REPLY_LIMIT - 1e-9)
    elif kind in {"retired", "retryResult"}:
        require(kind != "retryResult" or (not legacy and row["sequence"] == 2))
        require(legacy or "roundTrip" in row)
        if PEER.intersection(row):
            require(PEER <= row.keys() and "code" not in row)
            check_sample(row, row["peerPhase"])
    elif kind == "previewRetired":
        require({"roundTrip", "reason"} <= row.keys())
    elif kind == "volume":
        require(row["route"] in (LEGACY_ROUTES if legacy else ROUTES) and row["level"] <= 1 and "age" in row)
    elif kind in LINK:
        require(row["activation"] in {0, 1, 2})
        require(("installed" in row) == ("reachable" in row) == (row["activation"] == 2))
        require("code" not in row or kind == "activation")


def load(path, role, allow_legacy=False):
    require(path.is_file() and 0 < path.stat().st_size <= 4 * 1024 * 1024)
    rows = []
    kinds = PHONE if role == "phone" else WATCH
    with path.open("rb") as stream:
        for line in stream:
            require(len(rows) < 4096 and len(line) <= 1024 and line.endswith(b"\n"))
            row = json.loads(line, object_pairs_hook=unique_object)
            require(isinstance(row, dict))
            legacy = "version" not in row
            require((BASE - {"wall"} if legacy else BASE) <= row.keys())
            require(not rows or ("wall" in rows[0]) == ("wall" in row))
            if not rows and role == "watch" and row["kind"] == "previewStart":
                kinds = PREVIEW
            require(row["kind"] in kinds)
            require((row["kind"] in {"starting", "previewStart", "unsupported"}) == (len(rows) == 0))
            if rows and rows[0]["kind"] == "unsupported":
                require(row["kind"] in {"scene", "source", "volume", "volumeUnavailable", "stop"})
            require((legacy and allow_legacy) or row.get("version") == VERSION)
            require(not rows or row.get("version") == rows[0].get("version"))
            require(("launch" in row) == (not legacy and (role == "watch" or row["kind"] == "answer")))
            if "launch" in row:
                require(LAUNCH.fullmatch(row["launch"]))
                require(role != "watch" or not rows or rows[0]["launch"] == row["launch"])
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
            try:
                check_details(row, legacy)
            except KeyError as exc:
                raise ValueError("missing field") from exc
            rows.append(row)
    require(rows)
    return rows


def check_order(rows):
    """A timeout holds the ordinary slot. Only a distinct, once-only test may overlap it."""
    highest = 0
    legacy = "version" not in rows[0]
    pending = prior = None
    cancelled = False
    timed_out = {}
    test_allowed = testing = False
    settle_start = None
    for row in rows:
        kind = row["kind"]
        if kind == "stop" or row["phase"] != "active" or (kind in LINK and not row.get("reachable")):
            prior = None
            cancelled = pending is not None
            test_allowed = False
        if kind == "retrySend":
            require(highest == 1 and test_allowed and 1 in timed_out)
            require(row["age"] >= timed_out[1]["roundTrip"])
            highest = 2
            testing = True
            continue
        if kind == "retryResult":
            require(testing)
            testing = False
            continue
        if kind == "settling":
            # A task can be cancelled while the app is leaving the foreground.
            settle_start = row["time"]
            prior = None
        if kind in {"send", "previewDelay", "previewTick"}:
            if settle_start is not None:
                require(row["time"] - settle_start >= 2 - 1e-6)
                settle_start = None
            require(not testing and pending is None and row["sequence"] > highest)
            test_allowed = row["sequence"] == 1 and kind == "send"
            # The unversioned prototype immediately reused the slot on timeout.
            require(legacy or not timed_out)
            highest = pending = row["sequence"]
            cancelled = False
        if kind in {"timeout", "previewTimeout"}:
            require(row["sequence"] == pending and not cancelled)
            timed_out[pending] = row
            pending = None
            prior = None
        elif kind in {"retired", "previewRetired", "failure", "reply", "previewTick"}:
            token = row["sequence"]
            if token in timed_out:
                require(kind in {"retired", "previewRetired"})
                require(row.get("roundTrip", 0) >= timed_out.pop(token).get("roundTrip", 0))
                continue
            require(token == pending)
            require(not cancelled or kind in {"retired", "previewRetired"})
            pending = None
            if row.get("reason") == "steady" and kind in {"reply", "previewTick"}:
                require(prior is not None and prior["source"] == row["source"])
                require(row["source"] != "music" or prior["peerPhase"] == row["peerPhase"])
            prior = (row if kind in {"reply", "previewTick"} and row.get("status") == "playing"
                     and row["reason"] in {"waiting", "changed", "steady"} else None)


def summary(values):
    values = sorted(values)
    if not values:
        return None
    require(math.isfinite(1000 * values[-1]))
    return {
        "count": len(values), "medianMs": round(1000 * median(values), 2),
        "p95Ms": round(1000 * values[math.ceil(len(values) * 0.95) - 1], 2),
        "maximumMs": round(1000 * values[-1], 2),
    }


def session(rows):
    return {
        "unsupported": rows[0]["kind"] == "unsupported",
        "activationCallbacks": sum(row["kind"] == "activation" for row in rows),
        "activatedObserved": any(row.get("activation") == 2 for row in rows),
        "reachableObserved": any(row.get("reachable") for row in rows),
        "installedObserved": any(row.get("installed") for row in rows),
        "scenes": [row["phase"] for row in rows if row["kind"] == "scene"],
        "journalLimitReached": len(rows) == 4096,
    }


def estimate_rows(replies, sent, matched):
    """Require both inputs to an estimate in one phone phase, backed by the two journals."""
    for number in sorted(matched):
        if number - 1 not in matched:
            continue
        current, previous = replies[number], replies[number - 1]
        elapsed = current["time"] - sent[number - 1]["time"]
        if ("age" in current and previous["status"] == "playing"
                and previous["reason"] in {"waiting", "changed", "steady"}
                and previous["source"] == current["source"] and previous["peerPhase"] == current["peerPhase"]
                and 0 < elapsed < AGE_LIMIT and matched[number] > matched[number - 1]):
            yield current


def estimate_counts(rows):
    by_source = {}
    for row in rows:
        by_source.setdefault(row["source"], Counter())[row["peerPhase"]] += 1
    return by_source


def first_estimate(rows, opening_send, opening_reply):
    """Measure on the Watch clock. Never convert a missing reference to zero delay."""
    if not rows:
        return None
    row = rows[0]

    def elapsed_ms(reference):
        ms = (row["time"] - reference["time"]) * 1000
        require(math.isfinite(ms) and ms >= 0)
        return round(ms, 2)

    return {
        "sequence": row["sequence"], "source": row["source"], "phonePhase": row["peerPhase"],
        "fromOpeningSendMs": elapsed_ms(opening_send),
        "fromOpeningReplyMs": elapsed_ms(opening_reply) if opening_reply else None,
    }


def retirement_kind(row):
    if "code" in row:
        return "error"
    return "reply" if "peerPhase" in row else "unknown"


def unmatched_answer_outcomes(counts, matched, sent, timed_out, callbacks, test=None):
    """Partition unmatched phone rows for this launch, without inferring delivery or clock order."""
    outcomes = Counter()
    for token, count in counts.items():
        if token in matched:
            continue
        callback = callbacks.get(token)
        if count > 1:
            outcome = "duplicateSequence"
        elif test and token == test["sequence"]:
            outcome = "linkTest"
        elif token not in sent:
            outcome = "noObservedSend"
        elif token in timed_out:
            outcome = "timeoutThenRetired" if callback else "timeoutWithoutRetirement"
        elif not callback:
            outcome = "sendWithoutCallback"
        elif callback["kind"] == "reply":
            outcome = "invalidReply" if callback["reason"] == "invalid" else "replyMismatch"
        else:
            outcome = callback["kind"]  # failure or retirement without a logged timeout
        outcomes[outcome] += count
    return outcomes


def request_window(first, last, sent, replies, matched, timed_out, callbacks, candidates):
    """Summarize complete ordinary request ranges. Never infer lock state from a phone phase."""
    tokens = {n for n in sent if first <= n <= last}
    require(tokens and len(tokens) == last - first + 1)
    answers = [row for row in candidates if row["sequence"] in tokens]
    counts = Counter(row["sequence"] for row in answers)
    decoded = [replies[n] for n in tokens if n in replies]
    paired = {n: matched[n] for n in tokens if n in matched}
    estimates = list(estimate_rows(replies, sent, paired))
    return {
        "first": first, "last": last, "sends": len(tokens),
        "uniquePhoneAnswers": sum(count == 1 for count in counts.values()),
        "duplicateAnswerSequences": sum(count > 1 for count in counts.values()),
        "phoneAnswerPhases": Counter(row["phase"] for row in answers),
        "phoneStatuses": Counter(row["status"] for row in answers),
        "timeouts": len(tokens.intersection(timed_out)),
        "sendsWithoutCallback": len(tokens.difference(callbacks)),
        "decodedReplyReasons": Counter(row["reason"] for row in decoded),
        "matchingReplies": len(paired),
        # Require both samples inside this window even if the first reply was steady.
        "matchedEstimates": estimate_counts(estimates),
        "firstMatchedEstimate": first_estimate(estimates, sent[first], replies[first] if first in paired else None),
    }


def analyze(watch_path, phone_path=None, simulator_clock=False, allow_legacy=False, windows=()):
    watch = load(watch_path, "watch", allow_legacy)
    check_order(watch)
    launch = watch[0].get("launch")
    legacy = launch is None
    require(not windows or (not legacy and phone_path is not None))
    local = watch[0]["kind"] == "previewStart"
    require(not local or (phone_path is None and not simulator_clock))
    first = next((row["time"] for row in watch
                  if row["kind"] in {"send", "previewTick", "previewDelay"}), None)
    result = {
        "settlingStarts": sum(row["kind"] == "settling" for row in watch),
        "firstAttemptMs": None if first is None else round(first * 1000, 2),
        "journalVersion": watch[0].get("version"),
        "pairing": "legacy-unverified" if legacy else "not-paired",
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

    sent = {row["sequence"]: row for row in watch if row["kind"] == "send"}
    timed_out = {row["sequence"]: row for row in watch if row["kind"] == "timeout"}
    callbacks = {row["sequence"]: row for row in watch if row["kind"] in {"reply", "failure", "retired"}}
    retired = [row for row in callbacks.values() if row["kind"] == "retired"]
    replies = {token: row for token, row in callbacks.items()
               if row["kind"] == "reply" and row["reason"] != "invalid"}
    failures = Counter(str(row["code"]) for row in callbacks.values() if row["kind"] == "failure")
    decoded_at = [row["time"] for row in replies.values()]
    without_callback = sent.keys() - callbacks.keys()
    test = next((r for r in watch if r["kind"] == "retrySend"), None)
    test_result = next((r for r in watch if r["kind"] == "retryResult"), None)
    if test:
        result["linkTest"] = {
            "firstRequestAgeMs": round(test["age"] * 1000, 2),
            "outcome": retirement_kind(test_result) if test_result else "noCallback",
            "roundTripMs": round(test_result["roundTrip"] * 1000, 2) if test_result else None,
        }

    result.update({
        "watch": session(watch), "sends": len(sent), "failureCodes": failures,
        # Keep the original count of sends with neither a deadline nor a callback.
        # A timeout clears the UI but leaves the native send occupied in v2.
        "unresolvedRequests": len(without_callback - timed_out.keys()),
        "sendsWithoutCallback": len(without_callback),
        "timeoutsWithoutRetirement": len(without_callback & timed_out.keys()),
        "timeoutRetirements": Counter(retirement_kind(row) for row in retired if row["sequence"] in timed_out),
        "timeoutLatency": summary(row["roundTrip"] for row in timed_out.values() if "roundTrip" in row),
        "retiredCallbacks": len(retired),
        "retiredErrorCodes": Counter(str(row["code"]) for row in retired if "code" in row),
        "retiredCallbackLatency": summary(row["roundTrip"] for row in retired if "roundTrip" in row),
        "retiredReplyPhases": Counter(row["peerPhase"] for row in retired if "peerPhase" in row),
        "timeouts": len(timed_out),
        "decodedReplies": len(replies),
        "replyPhases": Counter(row["peerPhase"] for row in replies.values()),
        "estimatePhases": Counter(row["peerPhase"] for row in replies.values() if "age" in row),
        "replyRoundTrip": summary(row["roundTrip"] for row in replies.values()),
        "decodedReplySpacing": summary(b - a for a, b in zip(decoded_at, decoded_at[1:])),
        "replyStatusesByPhase": {
            phase: Counter(row["status"] for row in replies.values() if row["peerPhase"] == phase)
            for phase in sorted({r["peerPhase"] for r in replies.values()})
        },
        "estimateAgeAtReply": summary(row["age"] for row in replies.values() if "age" in row),
    })
    if phone_path is None:
        require(not simulator_clock)
        return result

    phone = load(phone_path, "phone", allow_legacy)
    require(watch[0].get("version") == phone[0].get("version"))
    answers = [row for row in phone if row["kind"] == "answer"]
    candidates = [row for row in answers if row.get("launch") == launch]
    matches, matched = Counter(), {}
    counts = Counter(row["sequence"] for row in candidates)
    if test:
        first, retry = (next((r for r in candidates if r["sequence"] == n), None)
                        if counts[n] == 1 else None for n in (1, 2))
        result["linkTest"].update({
            "firstReachableAtAnswer": first.get("reachable") if first else None,
            "retryReachableAtAnswer": retry.get("reachable") if retry else None,
            "retryPhoneAnswers": counts[2],
            "matchingReply": bool(retry and test_result and test_result.get("source") == retry["source"]
                                  and test_result.get("status") == retry["status"]
                                  and test_result.get("peerPhase") == retry["phase"]),
        })
    for row in candidates:
        token = row["sequence"]
        reply = replies.get(token)
        if (reply and counts[token] == 1 and reply["source"] == row["source"]
                and reply["status"] == row["status"] and reply["peerPhase"] == row["phase"]):
            matches[row["phase"]] += 1
            matched[token] = row["time"]
    if legacy:
        result["unverifiedCandidatesByPhase"] = matches
        result["legacySteadyWithoutEstimate"] = sum(
            row["reason"] == "steady" and "age" not in row for row in replies.values())
        matches = Counter()
    else:
        result["pairing"] = "shared-launch" if candidates else "no-shared-launch"
        result["otherLaunchAnswers"] = len(answers) - len(candidates)
        result["unmatchedAnswersByWatchOutcome"] = unmatched_answer_outcomes(
            counts, matched, sent, timed_out, callbacks, test)
    result.update({
        "phone": session(phone), "answers": len(answers), "matchingRepliesByPhase": matches,
        "matchedEstimates": {} if legacy else estimate_counts(estimate_rows(replies, sent, matched)),
        "unmatchedReplies": len(replies) - sum(matches.values()),
        "unmatchedAnswers": len(answers) - sum(matches.values()),
        "foregroundVolumeByRoute": Counter(row["route"] for row in phone if row["kind"] == "volume"),
        "volumeReadLatency": summary(row["age"] for row in phone if row["kind"] == "volume"),
    })
    if windows:
        require(candidates)
        result["requestWindows"] = [
            request_window(first, last, sent, replies, matched, timed_out, callbacks, candidates)
            for first, last in windows
        ]
    if simulator_clock:
        # Same-host Simulator timestamps are an explicit assumption. Never infer physical lock state.
        for rows in (phone, watch):
            require("wall" in rows[0])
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
    parser.add_argument("--allow-legacy", action="store_true",
                        help="Recheck unversioned captures as unverified. Cannot satisfy either phase.")
    parser.add_argument("--simulator-clock", action="store_true",
                        help="Attribute send attempts using same-host simulator wall times.")
    parser.add_argument("--require-both-phases", action="store_true",
                        help="Fail unless matching answers and replies exist in active and background phases.")
    parser.add_argument("--require-estimates", choices=("music", "silent"),
                        help="Require a matched two-reading estimate for this source in each phone phase.")
    parser.add_argument("--window", action="append", nargs=2, type=int, metavar=("FIRST", "LAST"),
                        help="Also report an inclusive range of ordinary v2 requests. Requires paired journals.")
    args = parser.parse_args()
    if args.window and (args.require_both_phases or args.require_estimates):
        parser.error("Run whole-launch verification separately from request windows.")
    try:
        response = analyze(args.watch, args.phone, args.simulator_clock, args.allow_legacy, args.window)
    except (OSError, KeyError, TypeError, ValueError, OverflowError, RecursionError):
        print("Cannot verify Song Bridge journals. Check completeness, fields, roles and versions. "
              "Unversioned captures require --allow-legacy.", file=sys.stderr)
        return 2
    print(json.dumps(response, sort_keys=True, indent=2))
    if args.require_both_phases or args.require_estimates:
        matches = (response.get("matchedEstimates", {}).get(args.require_estimates, {})
                   if args.require_estimates else response.get("matchingRepliesByPhase", {}))
        if not all(matches.get(phase, 0) for phase in ("active", "background")):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
