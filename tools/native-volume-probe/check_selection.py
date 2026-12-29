#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Check a bounded, synthetic SelectionCheck run from its private journal."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import statistics
import time
import uuid

MEDIA, TIMER = "nowPlaying", "classProgress"
REQUESTS = ["volume_focus_requested", "volume_focus_call", "volume_focus_call_returned"]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def current_run(journal, serial):
    launches = [e["details"]["launchID"] for e in journal if e["event"] == "selection_test_begin"
                and e["details"].get("serial") == serial]
    require(len(launches) <= 1, "ambiguous selection run ID")
    return [e for e in journal if e["details"]["launchID"] == launches[0]] if launches else []


def read_run(path, serial, timeout=35):
    deadline = time.monotonic() + timeout
    while True:
        try:
            rows = current_run(json.loads(path.read_bytes()), serial)
        except FileNotFoundError:
            rows = []
        if any(e["event"] in ("selection_test_finished", "selection_test_cancelled") for e in rows):
            return rows
        if time.monotonic() >= deadline:
            return rows
        time.sleep(0.2)


def check_page(segment, page, step):
    selected = [(e["details"]["selectedPage"], e["details"]["scenePhase"]) for e in segment
                if e["event"] == "page_selection_changed"]
    appeared = [e["details"]["observedPage"] for e in segment if e["event"] == "page_appeared"]
    require(selected == [(page, "active")] and page in appeared, f"missing active page at step {step}")
    reloads = [e["details"]["source"] for e in segment if e["event"] == "media_reload_requested"]
    require(reloads == (["page_entry"] if page == MEDIA else []), "unexpected media reload")


def check_cancellation(rows, times, control):
    names = [r["event"] for r in rows]
    data = [r["details"] for r in rows]
    revisions = [i for i, n in enumerate(names) if n == "synthetic_revision"]
    require(len(revisions) == 4 and names.count("volume_focus_call_skipped") == 4, "Need four interruptions")
    require(names.count("page_selection_changed") == 8 and names.count("media_reload_requested") == 4,
            "Unexpected page change or reload")
    seen, trials = set(), []
    for revision, (left, right) in enumerate(zip([0] + revisions, revisions + [len(rows)])):
        span = range(left, right)
        source = "background_return" if revision else "startup"
        gen = str(revision + 1)
        setup = [i for i in span if names[i].startswith("volume_setup_")]
        require([names[i] for i in setup] == ["volume_setup_scheduled", "volume_setup_requested",
                                             "volume_setup_focus_returned"], "Unexpected setup sequence")
        scheduled, prepared, done = setup
        require(all(data[i]["source"] == source for i in setup)
                and all(data[i]["backgroundRevision"] == str(revision) and data[i]["settlingSeconds"] == "1.0"
                        for i in setup[:2]) and data[scheduled]["setupAttemptID"] == data[prepared]["setupAttemptID"]
                and times[prepared] - times[scheduled] >= 1 and data[prepared]["controlReplaced"] == "false"
                and data[prepared]["volumeRequestGeneration"] == data[done]["volumeRequestGeneration"] == gen
                and data[done]["completion"] == "focus_call_returned", "Wrong setup generation or settling")
        focus = [i for i in span if names[i].startswith("volume_focus_")]
        skipped = [i for i in focus if names[i] == "volume_focus_call_skipped"]
        calls = [i for i in focus if i not in skipped]
        expected = REQUESTS * 2 + REQUESTS[:1] + REQUESTS * 2 if revision else REQUESTS
        require([names[i] for i in calls] == expected and len(skipped) == (1 if revision else 0), "Extra or missing call")

        def request(indices, wants, selected, source="update", generation=gen, delay="0.0"):
            token = data[indices[0]]["requestID"]
            require(token and token not in seen, "Reused request")
            seen.add(token)
            flag = str(wants).lower()
            fields = dict(controlID=control, requestID=token, source=source, requestedFocus=flag,
                          call="focus" if wants else "resignFocus", volumeRequestGeneration=generation,
                          settlingSeconds=delay, actualFocus="unobserved", controlDismantled="false")
            current = dict(fields, supersededRequest="false", latestRequestID=token, latestRequestedFocus=flag,
                           lastViewTimerPageSelected=str(selected).lower())
            require(all(current.items() <= data[i].items() for i in indices), "Wrong request or rearm")
            return fields

        changes = [i for i in span if names[i] in ("synthetic_media", "synthetic_timer")]
        if not revision:
            require(not changes and prepared < calls[0] < calls[-1] < done, "Wrong initial focus")
            request(calls, True, True)
            continue
        require([names[i] for i in changes] == ["synthetic_media", "synthetic_timer"]
                and all(data[i]["trial"] == str(revision) for i in [left, *changes])
                and all(data[i]["appState"] == "active" and data[i]["phase"] == "idle" for i in span),
                "Wrong trial or foreground state")
        media, timer = changes
        check_page(rows[media:timer], MEDIA, revision)
        check_page(rows[timer:right], TIMER, revision)
        dwell = int(data[media]["dwellMS"])
        require(dwell == (100, 400, 400, 100)[revision - 1], "Wrong comparison order")
        early = dwell == 100
        waiting, resign, pending = calls[:3], calls[3:6], calls[6]
        departure, arrival, skip = calls[7:10], calls[10:], skipped[0]
        request(waiting, False, True, generation=str(revision))  # Ineligible during setup.
        request(resign, False, True, "refocus")
        delayed = request([pending], True, True, "refocus", delay="0.25")
        away = request(departure, False, False)
        back = request(arrival, True, True)
        latest = back if early else away
        stale = dict(delayed, supersededRequest="true", latestRequestID=latest["requestID"],
                     latestRequestedFocus=latest["requestedFocus"], lastViewTimerPageSelected=latest["requestedFocus"])
        age = float(data[skip]["secondsSinceRequest"])
        require(stale.items() <= data[skip].items() and age >= 0.25
                and abs(times[skip] - times[pending] - age) < 0.01, "Wrong or early skipped request")
        require(waiting[-1] < prepared < resign[0] and pending < media < departure[0]
                and departure[-1] < timer < arrival[0] and arrival[-1] < done
                and (done < skip if early else departure[-1] < skip < timer),
                "Misplaced resignation, skip or completion")
        deadline = times[pending] + 0.25
        require(times[departure[-1]] < deadline and (times[done] < deadline if early else times[timer] > deadline)
                and times[arrival[-1]] - times[timer] < 0.25, "Missed cancellation window or delayed return")
        trials.append(dict(dwellMS=dwell, skipMS=round(1000 * (times[skip] - times[pending]), 3),
                           timerMinusDeadlineMS=round(1000 * (times[timer] - deadline), 3),
                           timerToFocusReturnMS=round(1000 * (times[arrival[-1]] - times[timer]), 3)))
    return dict(scope="synthetic revision changes and real adapter", controls=1, requests=len(seen),
                superseded=len(trials), actualFocus="unobserved", trials=trials)


def analyze(rows, serial, cancel_refocus=False):
    counts = Counter(row["event"] for row in rows)
    require(counts["app_launched"] == counts["selection_test_begin"] == counts["selection_test_finished"] == 1
            and not counts["selection_test_cancelled"], "incomplete trial")
    require(len({e["details"]["launchID"] for e in rows}) == 1
            and all(e["details"]["serial"] == serial for e in rows if e["event"].startswith("selection_test_")),
            "mixed launches or trial mismatch")
    begin = next(e["details"] for e in rows if e["event"] == "selection_test_begin")
    require(begin.get("cancellation", "false") == str(cancel_refocus).lower(), "Wrong selection mode")
    require(not any(counts[name] for name in ("volume_control_dismantled", "volume_refresh_requested",
                                              "volume_refresh_completed", "start_requested", "runtime_started")),
            "unexpected change during comparison")
    controls = [e["details"]["controlID"] for e in rows if e["event"] == "volume_control_created"]
    require(len(controls) == 1 and controls[0], "expected one native control")
    times = [float(e["details"]["launchElapsedSeconds"]) for e in rows]
    require(all(math.isfinite(t) and t >= 0 for t in times) and times == sorted(times), "invalid elapsed times")
    if cancel_refocus:
        return check_cancellation(rows, times, controls[0])
    require(not counts["synthetic_revision"] and not counts["volume_focus_call_skipped"], "Unexpected cancellation")
    markers = [i for i, row in enumerate(rows) if row["event"] in ("synthetic_media", "synthetic_timer")]
    require([rows[i]["event"] for i in markers] == ["synthetic_media", "synthetic_timer"] * 12,
            "expected twelve round trips")
    require(Counter(int(rows[i]["details"]["dwellMS"]) for i in markers[::2]) == {100: 3, 200: 3, 600: 3, 1200: 3},
            "unmatched media dwell set")

    seen = set()
    returns = []
    # The SwiftUI page observer and native update can arrive in either order.
    # Compare both inside the interval beginning just before each assignment.
    for step, (start, end) in enumerate(zip([0] + markers, markers + [len(rows)])):
        page = MEDIA if step % 2 else TIMER
        segment = rows[start:end]
        if step:
            require(int(segment[0]["details"]["trial"]) == (step + 1) // 2, "out of order trial")
            check_page(segment, page, step)
        callbacks = [e for e in segment if e["event"].startswith("volume_focus_")]
        require([e["event"] for e in callbacks] == REQUESTS, f"missing or extra focus callback at step {step}")
        request = callbacks[0]["details"]["requestID"]
        require(request and request not in seen, "duplicate request ID")
        seen.add(request)
        focus = "true" if page == TIMER else "false"
        expected = {"requestID": request, "controlID": controls[0], "source": "update",
                    "requestedFocus": focus, "lastViewTimerPageSelected": focus,
                    "call": "focus" if page == TIMER else "resignFocus",
                    "settlingSeconds": "0.0", "actualFocus": "unobserved"}
        require(all(expected.items() <= e["details"].items() for e in callbacks),
                f"wrong control, page, settling or request at step {step}")
        if step and page == TIMER:
            returned = float(callbacks[-1]["details"]["launchElapsedSeconds"])
            returns.append(round((returned - times[start]) * 1000, 3))
    return {"scope": "synthetic host and actual adapter, no physical input", "roundTrips": len(returns),
            "controls": len(controls), "requests": len(seen), "timerAssignmentToFocusReturnMS": returns,
            "medianMS": round(statistics.median(returns), 3)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("journal", type=Path, help="SelectionCheck RuntimeDiagnostics.json")
    parser.add_argument("serial", type=uuid.UUID, help="fresh --trial UUID")
    parser.add_argument("output", type=Path, help="new private run directory")
    parser.add_argument("--cancel-refocus", action="store_true", help="Require the interrupted rearm trial")
    args = parser.parse_args()
    serial = str(args.serial).upper()
    args.output.mkdir(parents=True, exist_ok=False)
    rows = read_run(args.journal, serial)
    (args.output / "selection.json").write_text(json.dumps(rows, indent=2) + "\n")
    summary = analyze(rows, serial, args.cancel_refocus)
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
