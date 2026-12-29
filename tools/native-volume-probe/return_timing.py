#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Read a matched pair of Watch app journals. Emit counts and relative times only."""
import argparse
from collections import Counter, defaultdict
from datetime import date, datetime
import json
import math
from pathlib import Path
from zoneinfo import ZoneInfo

SCENE = "scene_state_changed"
CANCEL = "volume_setup_cancelled"
STAGES = {"volume_focus_requested": "request", "volume_focus_call": "call",
          "volume_focus_call_returned": "return", "volume_focus_call_skipped": "skip"}
ORDINARY = {"active", "inactive"}
STATES = ORDINARY | {"background", "unknown"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def seconds(value):
    require(isinstance(value, str), "Expected a journal time string")
    value = float(value)
    require(math.isfinite(value) and value >= 0, "Invalid elapsed time")
    return value


def ms(value):
    return round(value * 1000, 3)


def group(runtime, interface):
    # Only ordinary active/inactive transitions go to InterfaceDiagnostics.
    launches = defaultdict(list)
    sources = [set(), set()]
    for index, rows in enumerate((runtime, interface)):
        require(isinstance(rows, list) and rows, "Expected two nonempty event arrays")
        for row in rows:
            name = row["event"]
            if name not in (SCENE, CANCEL) and name not in STAGES:
                continue
            d = row["details"]
            launch = d["launchID"]
            require(isinstance(launch, str) and launch, "Missing launch")
            ordinary = name == SCENE and {d["previousSceneState"], d["sceneState"]} <= ORDINARY
            require(ordinary == bool(index), "Wrong journal type")
            sources[index].add(launch)
            launches[launch].append((seconds(d["launchElapsedSeconds"]), row))
    require(sources[1] and sources[1] <= sources[0], "Missing or unmatched scene journal")
    return launches.values()


def analyze(runtime, interface, day=None):
    """Score all retained events. The optional Pacific day selects detail rows only."""
    report = {"windows": [], "excluded": 0, "states": {s: Counter() for s in STAGES.values()},
              "delayedReturns": 0, "supersededWithSheet": 0}
    details = []
    for events in group(runtime, interface):
        events.sort(key=lambda pair: pair[0])
        prior, scene, start, inactive, wake = -1, None, None, None, None
        pending = {}
        seen = set()
        for t, row in events:
            require(t > prior, "Ambiguous event order")
            prior = t
            name, d = row["event"], row["details"]
            state = d["sceneState"]
            require(state in STATES, "Unknown scene")
            if name == SCENE:
                before = d["previousSceneState"]
                require(before in STATES and scene in (None, before), "Broken scene history")
                scene = state
                if scene == "background":
                    wake = None
                # No timeout heuristic. Only the next two scene changes qualify.
                if start is not None:
                    if inactive is None and scene == "inactive":
                        inactive = t
                        window["inactiveMs"] = ms(t - start)
                        continue
                    if inactive is not None and scene == "active":
                        window["secondActiveMs"] = ms(t - start)
                        report["windows"].append(window)
                    else:
                        report["excluded"] += 1
                    start = inactive = None
                if (before, scene) == ("background", "active"):
                    page = d["selectedPage"]
                    require(page in ("classProgress", "nowPlaying"), "Unknown page")
                    start = wake = t
                    window = {"page": page, "cancelMs": [], "focus": []}
                continue
            require(state == scene, "Missing or inconsistent scene")
            if name == CANCEL:
                if start is not None and d["source"] == "background_return":
                    window["cancelMs"].append(ms(t - start))
                continue
            require((d["call"], d["requestedFocus"]) in (("focus", "true"), ("resignFocus", "false")),
                    "Inconsistent focus direction")
            if d["call"] == "resignFocus":
                continue
            stage, app = STAGES[name], d["appState"]
            require(app in STATES, "Unknown app state")
            report["states"][stage][f"{state}/{app}"] += 1
            if start is not None:
                window["focus"].append([stage, ms(t - start), state])
            key = d["controlID"], d["requestID"]
            require(all(isinstance(v, str) and v for v in key), "Missing request identity")
            delay = seconds(d["settlingSeconds"])
            elapsed = seconds(d["secondsSinceRequest"])
            require(d["supersededRequest"] == ("true" if stage == "skip" else "false")
                    and (d["latestRequestID"] != d["requestID"]) == (stage == "skip"),
                    "Unexpected supersession")
            require(stage == "request" or elapsed >= delay, "Premature focus callback")
            if stage == "request":
                require(key not in seen, "Duplicate request")
                seen.add(key)
                pending[key] = (delay, False)
            elif stage == "call":
                require(pending.get(key) == (delay, False), "Unexpected call")
                pending[key] = (delay, True)
            else:
                require(pending.pop(key, None) == (delay, stage == "return"), "Unexpected terminal event")
                if stage == "return" and delay > 0:
                    report["delayedReturns"] += 1
                if stage == "skip" and d["lastViewClassSheetRequested"] == "true":
                    report["supersededWithSheet"] += 1
            if day is not None:
                stamp = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))
                require(stamp.tzinfo is not None, "Missing timezone")
                if stamp.astimezone(ZoneInfo("America/Los_Angeles")).date() == day:
                    details.append({"stage": stage, "scene": state, "app": app, "delayMs": ms(delay),
                                    "sinceRequestMs": ms(elapsed),
                                    "sinceActivationMs": None if wake is None else ms(t - wake)})
        require(not pending, "Incomplete request")
        report["excluded"] += int(start is not None)
    if day is not None:
        report["dayFocus"] = details
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runtime", type=Path)
    parser.add_argument("interface", type=Path)
    parser.add_argument("--day", type=date.fromisoformat, help="include per-stage detail for a Pacific date")
    args = parser.parse_args()
    try:
        result = analyze(json.loads(args.runtime.read_bytes()), json.loads(args.interface.read_bytes()), args.day)
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError):
        parser.error("Unreadable or inconsistent matched journals. No timing result.")
