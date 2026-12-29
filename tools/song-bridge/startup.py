#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Compare first Watch callbacks with earlier and direct phone reachability observations.

Use one v2 phone journal and one or more v2 Watch captures. Link observations
can be stale. No device clocks are aligned and no raw identifiers are emitted.
"""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

from analyze import LINK, check_order, load, require, retirement_kind, summary


def first_outcome(callback, answer, timeout):
    if callback is None:
        return "timeoutWithoutCallback" if timeout else "sendOnly"
    if callback["kind"] == "failure":
        return "failure"
    retired = callback["kind"] == "retired"
    if retired and retirement_kind(callback) != "reply":
        return "retiredError" if "code" in callback else "retiredUnknown"
    if callback.get("reason") == "invalid":
        return "invalidReply"
    agrees = (callback["source"] == answer["source"] and callback["status"] == answer["status"]
              and callback["peerPhase"] == answer["phase"])
    if retired:
        return "retiredMatchedReply" if agrees else "retiredMismatchedReply"
    return "matchedReply" if agrees else "mismatchedReply"


def describe(group):
    outcomes = Counter()
    ages, followup = [], []
    observed = settling = ends_at_timeout = stop_after_timeout = 0
    for watch, answer, prior in group:
        if prior is not None and "reachable" in prior:
            ages.append(answer["time"] - prior["time"])
        send = next(i for i, row in enumerate(watch) if row["kind"] == "send")
        settling += any(row["kind"] == "settling" for row in watch[:send])
        initial = {row["kind"]: row for row in watch if row.get("sequence") == 1}
        callback = initial.get("reply") or initial.get("failure") or initial.get("retired")
        timeout = initial.get("timeout")
        observed += callback is not None
        outcomes[first_outcome(callback, answer, timeout)] += 1
        if timeout and not callback:
            followup.append(watch[-1]["time"] - timeout["time"])
            ends_at_timeout += watch[-1] is timeout
            stop_after_timeout += any(row["kind"] == "stop" for row in watch[send + 1:])
    age = summary(ages)
    if age:
        age["minimumMs"] = round(1000 * min(ages), 2)
    return {
        "launches": len(group), "callbackObserved": observed,
        "noCallbackObserved": len(group) - observed, "firstRequestOutcomes": outcomes,
        "priorPhoneLinkAge": age, "settlingBeforeFirstSend": settling,
        "endsAtUnretiredTimeout": ends_at_timeout, "stopAfterUnretiredTimeout": stop_after_timeout,
        "watchFollowupAfterUnretiredTimeout": summary(followup),
    }


def report(phone_path, watch_paths):
    phone = load(phone_path, "phone")
    require(phone[0]["kind"] == "starting")
    answers = defaultdict(list)
    prior = None
    for row in phone:
        if row["kind"] in LINK:
            # Losing activation clears the old observation. Never look ahead.
            prior = row
        elif row["kind"] == "answer":
            answers[row["launch"]].append((row, prior))

    captures = defaultdict(list)
    for path in watch_paths:
        watch = load(path, "watch")
        check_order(watch)
        require(watch[0]["kind"] == "starting")
        captures[watch[0]["launch"]].append(watch)
    require(captures)

    excluded = Counter()
    groups = defaultdict(list)
    at_reply = defaultdict(list)
    labels = {True: "reachable", False: "unreachable", None: "unknown"}
    extra_answers = shorter_watches = capped = 0
    for launch, copies in captures.items():
        # A later snapshot can add a terminal callback. Never splice divergent logs.
        watch = max(copies, key=len)
        if any(rows != watch[:len(rows)] for rows in copies):
            excluded["conflictingWatchCaptures"] += 1
            continue
        capped += len(watch) == 4096
        sent = {row["sequence"]: row["kind"] for row in watch if row["kind"] in {"send", "retrySend"}}
        shared = answers.get(launch, [])
        first = [(answer, link) for answer, link in shared if answer["sequence"] == 1]
        if sent.get(1) != "send":
            excluded["missingInitialSend"] += 1
        elif not first:
            excluded["missingInitialAnswer"] += 1
        elif len(first) > 1:
            excluded["duplicateInitialAnswer"] += 1
        elif shared[0][0]["sequence"] != 1:
            excluded["initialAnswerOutOfOrder"] += 1
        else:
            answer, link = first[0]
            flag = link.get("reachable") if link else None
            groups[labels[flag]].append((watch, answer, link))
            at_reply[labels[answer.get("reachable")]].append((watch, answer, link))
            last_send = max(sent)
            later = sum(row["sequence"] > last_send for row, _ in shared)
            shorter_watches += later > 0
            extra_answers += later

    return {
        "distinctWatchLaunches": len(captures),
        "extraWatchCaptures": sum(len(copies) - 1 for copies in captures.values()),
        "phoneAnswerLaunches": len(answers), "phoneOnlyLaunches": len(answers.keys() - captures.keys()),
        "duplicatePhoneAnswerRows": sum(
            len(rows) - len({row["sequence"] for row, _ in rows}) for rows in answers.values()),
        "phoneJournalLimitReached": len(phone) == 4096, "watchLaunchesAtJournalLimit": capped,
        "excludedWatchLaunches": excluded, "includedLaunches": sum(map(len, groups.values())),
        "includedLaunchesWithAnswersBeyondLastSend": shorter_watches,
        "answersBeyondLastSend": extra_answers,
        "byPriorPhoneReachability": {key: describe(group) for key, group in groups.items()},
        "byPhoneReachabilityAtReply": {key: describe(group) for key, group in at_reply.items()},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phone", type=Path, required=True)
    parser.add_argument("--watch", type=Path, nargs="+", action="extend", required=True)
    args = parser.parse_args()
    try:
        result = report(args.phone, args.watch)
    except (OSError, KeyError, TypeError, ValueError, OverflowError, RecursionError):
        print("Cannot verify v2 Song Bridge journals. Check input roles, fields and event order.",
              file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if result["includedLaunches"] else 1


if __name__ == "__main__":
    sys.exit(main())
