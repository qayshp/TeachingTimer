#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Check one complete ProductionFocus XCTest launch in a private production journal."""
import argparse
import json
import math
from pathlib import Path
import statistics

from check_selection import MEDIA, REQUESTS, TIMER, require


def check(rows, previous=None):
    if previous:
        require(rows[:len(previous)] == previous, "Previous journal changed or rotated")
        rows = rows[len(previous):]
        require(not {e["details"]["launchID"] for e in rows} & {e["details"]["launchID"] for e in previous},
                "Unexpected events from a previous launch")
    names = [e["event"] for e in rows]
    details = [e["details"] for e in rows]
    times = [float(d["launchElapsedSeconds"]) for d in details]
    require(names.count("app_launched") == 1 and len({d["launchID"] for d in details}) == 1,
            "Need exactly one fresh launch")
    require(times == sorted(times) and all(math.isfinite(t) and t >= 0 for t in times), "Invalid clock")
    require(not set(names) & {"volume_control_dismantled", "volume_setup_cancelled", "start_requested",
                              "runtime_started", "landmark_started"}, "Unexpected teardown or class activity")

    def one(event, **expected):
        require(names.count(event) == 1, f"Missing or repeated {event}")
        i = names.index(event)
        require(expected.items() <= details[i].items(), f"Unexpected {event}")
        return i

    scheduled = one("volume_setup_scheduled", source="startup", backgroundRevision="0")
    setup = one("volume_setup_requested", source="startup", backgroundRevision="0", volumeRequestGeneration="1")
    created = one("volume_control_created", origin="companion")
    ready = one("volume_setup_focus_returned", source="startup", actualFocus="unobserved")
    refresh = one("volume_refresh_requested", source="timer_tap", controlReplaced="false", volumeRequestGeneration="2")
    done = one("volume_refresh_completed", source="timer_tap", completion="focus_call_returned",
               actualFocus="unobserved", audioRecovery="unobserved", volumeRequestGeneration="2")
    control = details[created]["controlID"]
    require(control and scheduled < setup < created < ready < refresh < done, "Unexpected control lifecycle")

    # Request and SwiftUI observer order can differ. Compare the two sequences
    # independently, and keep each complete triple between adjacent observers.
    sheet, page = "class_sheet_state_changed", "page_selection_changed"
    anchors = [i for i, n in enumerate(names) if i in (setup, refresh) or n in (sheet, page)]
    cycles = [MEDIA, TIMER] * 3
    sequence = ["startup", "open", "dismiss", *cycles, "refresh", *cycles, "open", "dismiss"]
    require(len(anchors) == len(sequence), "Incomplete Class or page changes")
    calls = [i for i, n in enumerate(names) if n.startswith("volume_focus_")]
    require([names[i] for i in calls] == REQUESTS * 19, "Missing, extra, interrupted or skipped focus request")
    reloads = [i for i, n in enumerate(names) if n == "media_reload_requested"]
    require([details[i]["source"] for i in reloads] == ["page_entry"] * 6, "Unexpected media reloads")
    requests, returns, dismissals = set(), [], []
    for step, (kind, anchor) in enumerate(zip(sequence, anchors)):
        d = details[anchor]
        require(d["sceneState"] == "active" and d["phase"] == "idle", "Unexpected scene or runtime state")
        left = anchors[step - 1] if step else created
        right = anchors[step + 1] if step + 1 < len(anchors) else len(rows)
        if kind in (MEDIA, TIMER):
            require(names[anchor] == page and d["selectedPage"] == kind and d["scenePhase"] == "active"
                    and d["previousPage"] == (TIMER if kind == MEDIA else MEDIA) and d["luminanceReduced"] == "false",
                    "Unexpected page transition")
            require(any(names[j] == "page_appeared" and details[j]["observedPage"] == kind
                        for j in range(left + 1, right)), "Missing page appearance")
            if kind == MEDIA:
                require(sum(anchor < i < right for i in reloads) == 1, "Missing media entry reload")
        elif kind in ("open", "dismiss"):
            require(names[anchor] == sheet and d["lastViewClassSheetRequested"] == str(kind == "open").lower(),
                    "Missing draft presentation or dismissal")
        else:
            require(anchor == (setup if kind == "startup" else refresh), "Setup or refresh out of order")
        for focus in ([False, True] if kind == "refresh" else [kind not in ("open", MEDIA)]):
            request, call, returned = calls[:3]
            del calls[:3]
            token = details[request]["requestID"]
            require(token and token not in requests and left < request < returned < right, "Misplaced or reused request")
            if kind == "refresh":
                require(refresh < request, "Refocus preceded manual refresh")
            requests.add(token)
            delay = "0.25" if kind == "refresh" and focus else "0.0"
            expected = dict(controlID=control, requestID=token, latestRequestID=token, supersededRequest="false",
                            requestedFocus=str(focus).lower(), call="focus" if focus else "resignFocus",
                            source="refocus" if kind == "refresh" else "update", settlingSeconds=delay,
                            volumeRequestGeneration="1" if anchor < refresh else "2", actualFocus="unobserved",
                            lastViewTimerPageSelected=str(kind != MEDIA).lower(), lastViewClassRecoveryNotice="false",
                            lastViewClassSheetRequested=str(kind == "open").lower(), lastViewLuminanceReduced="false")
            require(all(expected.items() <= details[j].items() for j in (request, call, returned)),
                    f"Wrong focus policy at {kind}")
            if kind == "startup":
                require(returned < ready < right, "Missing startup completion")
            if kind == "refresh" and focus:
                require(float(details[call]["secondsSinceRequest"]) >= 0.25 and returned < done < right,
                        "Interrupted or early manual refocus")
                next_selection = right
            if kind in (TIMER, "dismiss"):
                (returns if kind == TIMER else dismissals).append(round(1000 * (times[returned] - times[anchor]), 3))
    return dict(controls=1, requests=len(requests), mediaRoundTrips=len(returns), classDismissals=len(dismissals),
                timerObserverToFocusReturnMS=returns, medianTimerMS=round(statistics.median(returns), 3),
                dismissalObserverToFocusReturnMS=dismissals, refreshMS=round(1000 * (times[done] - times[refresh]), 3),
                nextMediaSelectionMS=round(1000 * (times[next_selection] - times[refresh]), 3),
                actualFocus="unobserved")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("journal", type=Path)
    parser.add_argument("--before", type=Path, help="Journal saved just before the test, if present")
    args = parser.parse_args()
    print(json.dumps(check(json.loads(args.journal.read_bytes()),
                           json.loads(args.before.read_bytes()) if args.before else None), indent=2))
