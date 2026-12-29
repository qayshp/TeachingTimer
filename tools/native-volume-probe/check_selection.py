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


def analyze(rows, serial):
    counts = Counter(row["event"] for row in rows)
    require(counts["app_launched"] == counts["selection_test_begin"] == counts["selection_test_finished"] == 1
            and not counts["selection_test_cancelled"], "incomplete trial")
    require(len({e["details"]["launchID"] for e in rows}) == 1
            and all(e["details"]["serial"] == serial for e in rows if e["event"].startswith("selection_test_")),
            "mixed launches or trial mismatch")
    require(not any(counts[name] for name in ("volume_control_dismantled", "volume_refresh_requested",
                                              "volume_focus_call_skipped", "start_requested", "runtime_started")),
            "unexpected change during comparison")
    controls = [e["details"]["controlID"] for e in rows if e["event"] == "volume_control_created"]
    require(len(controls) == 1 and controls[0], "expected one native control")
    times = [float(e["details"]["launchElapsedSeconds"]) for e in rows]
    require(all(math.isfinite(t) and t >= 0 for t in times) and times == sorted(times), "invalid elapsed times")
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
            selected = [(e["details"]["selectedPage"], e["details"]["scenePhase"]) for e in segment
                        if e["event"] == "page_selection_changed"]
            appeared = [e["details"]["observedPage"] for e in segment if e["event"] == "page_appeared"]
            require(selected == [(page, "active")] and page in appeared, f"missing active page at step {step}")
            reloads = [e["details"]["source"] for e in segment if e["event"] == "media_reload_requested"]
            require(reloads == (["page_entry"] if page == MEDIA else []), "unexpected media reload")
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
    args = parser.parse_args()
    serial = str(args.serial).upper()
    args.output.mkdir(parents=True, exist_ok=False)
    rows = read_run(args.journal, serial)
    (args.output / "selection.json").write_text(json.dumps(rows, indent=2) + "\n")
    summary = analyze(rows, serial)
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
