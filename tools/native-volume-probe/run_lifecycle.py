#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Exercise two classes in eight arms of the installed Watch Simulator probe."""

import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import plistlib
import subprocess
import time
import uuid


BUNDLE = "net.qays.TeachingTimer.VolumeProbe"
ARMS = tuple(itertools.product(("retain", "fresh-per-class"), ("isolated", "timeline"),
                               ("class-first", "setup-first")))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def simctl(*args):
    return subprocess.run(["xcrun", "simctl", *args], capture_output=True, text=True,
                          timeout=20, check=True).stdout.strip()


def identify(udid):
    devices = json.loads(simctl("list", "devices", "available", "-j"))["devices"]
    matches = [(runtime, device) for runtime, group in devices.items()
               for device in group if device["udid"] == udid]
    require(len(matches) == 1, "pass the UUID of one available Watch Simulator")
    runtime, device = matches[0]
    require(runtime.startswith("com.apple.CoreSimulator.SimRuntime.watchOS-")
            and device["state"] == "Booted", "expected a booted Watch Simulator")
    app = Path(simctl("get_app_container", udid, BUNDLE, "app"))
    info = plistlib.loads((app / "Info.plist").read_bytes())
    require(info["CFBundleIdentifier"] == BUNDLE and info["CFBundleExecutable"] == "NativeVolumeProbe"
            and info["CFBundleVersion"] == "2" and info["CFBundleSupportedPlatforms"] == ["WatchSimulator"],
            "install build 2 of the separate Simulator probe")
    binary = app / info["CFBundleExecutable"]
    return {"deviceType": device["deviceTypeIdentifier"], "runtime": runtime,
            "binarySHA256": hashlib.sha256(binary.read_bytes()).hexdigest()}


def collect(udid, arm, output):
    run_id = str(uuid.uuid4()).upper()
    simctl("launch", "--terminate-running-process", udid, BUNDLE,
           *("--" + factor for factor in arm), "--synthetic", "--run-id", run_id)
    journal = Path(simctl("get_app_container", udid, BUNDLE, "data")) / "Documents" / "VolumeProbe.json"
    deadline = time.monotonic() + 25
    current = []
    while time.monotonic() < deadline:
        try:
            events = json.loads(journal.read_bytes())
        except FileNotFoundError:
            events = []
        # A previous process can leave a complete, but unrelated, journal.
        if events and events[0].get("runID") == run_id:
            current = events
            if current[-1]["event"] in ("synthetic_finished", "synthetic_cancelled"):
                break
        time.sleep(0.15)
    output.write_text(json.dumps(current, indent=2) + "\n")
    require(current, "no matching run before timeout")
    return analyze(current, arm, run_id)


def analyze(events, arm, run_id):
    require(arm in ARMS, "unknown experiment arm")
    mode, host, order = arm
    require(events and events[0]["event"] == "launched"
            and events[-1]["event"] == "synthetic_finished", "incomplete sequence")
    expected = {"mode": mode, "host": host, "order": order, "synthetic": "true",
                "actualFocus": "unobserved", "phoneVolume": "unobserved", "output": "unobserved"}
    last = 0
    for index, entry in enumerate(events, 1):
        require(entry["runID"] == run_id and entry["sequence"] == index, "mixed or missing events")
        require(math.isfinite(entry["uptime"]) and entry["uptime"] >= last, "invalid monotonic time")
        last = entry["uptime"]
        require(expected.items() <= entry["details"].items(), "unexpected factors or claimed observations")
        require(entry["event"] not in ("superseded", "synthetic_cancelled"), "interrupted lifecycle")

    def rows(name):
        return [entry for entry in events if entry["event"] == name]

    def fields(name, key):
        return [entry["details"][key] for entry in rows(name)]

    markers = [entry["event"] for entry in events if entry["event"] in ("setup_marked", "class_started")]
    expected_order = ["class_started", "setup_marked"]
    if order == "setup-first":
        expected_order.reverse()
    require(markers == expected_order * 2 and fields("class_started", "class") == ["1", "2"]
            and fields("setup_marked", "setups") == ["1", "2"], "wrong class/setup sequence")
    require(fields("refresh_requested", "source") == ["synthetic", "simulated_background_return"] * 2,
            "missing or additional refresh")
    require(fields("page_changed", "selected") == ["1", "0"] * 2, "missing media transition")
    require(fields("page_appeared", "observed") == ["0", "1", "0", "1", "0"]
            and fields("page_disappeared", "observed") == ["0", "1", "0", "1"],
            "selected and observed page transitions differ")
    require(len(set(fields("timeline_sample", "frameEpoch"))) >= 2, "clock did not sample distinct dates")
    controls = fields("created", "controlID")
    fresh = mode == "fresh-per-class"
    require(all(controls) and len(controls) == len(set(controls)) == (2 if fresh else 1),
            "wrong native control count")
    require(fields("dismantled", "controlID") == (controls[:1] if fresh else []),
            "unexpected dismantle")
    require(fields("created", "class") == (["1", "2"] if fresh else ["1"]),
            "incorrect creation boundary")
    for control, created, started in zip(controls, rows("created"), rows("class_started")):
        require(created["sequence"] > started["sequence"], "control created before its class")
        frames = {row["details"]["frameEpoch"] for row in rows("control_frame")
                  if row["details"]["controlID"] == control}
        require(len(frames) >= 2 if host == "timeline" else not frames, "wrong clock delivery to widget")

    # Match the exact expected actions and their order independently of SwiftUI
    # rendering activity, which can interleave those events in either host.
    actions = []
    for number in (1, 2):
        if number == 1 or fresh:
            actions.append((number, "created", "true", "0.0"))
        actions += [(number, "refresh_requested", "true", "0.25"),
                    (number, "page_changed", "false", "0.0"),
                    (number, "page_changed", "true", "0.0"),
                    (number, "refresh_requested", "true", "0.25")]
    triggers = {"created", "refresh_requested", "page_changed"}
    steps = [row for row in events if row["event"] in triggers or row["event"].startswith(("focus_", "resign_"))]
    cursor = 0
    seen = set()
    returns = []
    for number, trigger, focused, delay in actions:
        names = [trigger]
        if trigger == "refresh_requested":
            names += ["resign_call", "resign_returned"]
        names += ["focus_requested", "focus_call", "focus_returned"]
        group = steps[cursor:cursor + len(names)]
        cursor += len(names)
        require([row["event"] for row in group] == names,
                f"class {number} after {trigger} (focused={focused}): missing or reordered focus callback")
        require(all(row["details"]["class"] == str(number) for row in group), "wrong class")
        generation = number if fresh else 1
        control = controls[generation - 1]
        token = group[-1]["details"]["token"]
        require((control, token) not in seen, "reused focus token")
        seen.add((control, token))
        request = {"controlID": control, "controlGeneration": str(generation), "token": token,
                   "delay": delay, "focused": focused, "page": "0" if focused == "true" else "1"}
        require(all(request.items() <= row["details"].items() for row in group[1:]),
                "wrong control, token, page or requested delay")
        if trigger == "created" and number == 2:
            removal = rows("dismantled")[0]
            require(removal["details"]["controlGeneration"] == "1"
                    and rows("class_started")[1]["sequence"] < removal["sequence"] < group[-2]["sequence"],
                    "old control was not dismantled between class start and the next focus call")
        if delay == "0.25":
            require(group[-2]["uptime"] - group[-3]["uptime"] >= 0.249, "refresh did not settle")
        if trigger == "page_changed" and focused == "true":
            returns.append(round(1000 * (group[-1]["uptime"] - group[0]["uptime"]), 3))
    require(cursor == len(steps), "unpaired focus events")
    return {"arm": arm, "runID": run_id, "events": len(events), "controlCount": len(controls),
            "stalePageArguments": len(rows("selection_mismatch")), "focusRequests": len(actions),
            "pageReturnToCallReturnMS": returns}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("udid", help="UUID of an already booted Watch Simulator")
    parser.add_argument("output", type=Path, help="new private results directory")
    args = parser.parse_args()
    target = identify(args.udid)
    args.output.mkdir(parents=True, exist_ok=False)
    summary = {**target, "runs": [], "scope": "host lifecycle only"}
    for arm in ARMS:
        label = "_".join(arm)
        print(label, flush=True)
        try:
            result = collect(args.udid, arm, args.output / (label + ".json"))
        except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as error:
            summary["failure"] = {"arm": arm, "message": str(error)}
            raise
        else:
            summary["runs"].append(result)
        finally:
            (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print("All eight host lifecycle comparisons passed. No Crown or output measurement.")


if __name__ == "__main__":
    main()
