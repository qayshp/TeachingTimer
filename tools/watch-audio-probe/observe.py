#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Capture a silent Watch Simulator comparison. Without --execute, write only a plan."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import plistlib
import subprocess
import time
import wave

from progress_analysis import ACTIONS, SPEEDS, analyze
from progress_log import BUNDLE, collect

ROOT = Path(__file__).resolve().parents[2]
HOSTS = {"bare": "net.qays.TeachingTimer.NowPlayingProgressProbe", "system": "com.apple.NanoNowPlaying"}
# Skip the 30–32 s intervention window. Use 20+ seconds of viewing on both sides.
TIMES = (4, 9, 14, 19, 24, 27, 33, 38, 43, 48, 53, 58)
SPARSE_TIMES = (4, 14, 27, 33, 43, 58)
ROUND_TRIP_TIMES = (4, 14, 27, 35, 45, 58, 66, 76, 89)
LATE_ENTRY_TIMES = (27, 33, 43, 58)
LATE_RATE_TIMES = (17, 22, 27, 35, 46, 58)


def simctl(*args):
    return subprocess.check_output(["xcrun", "simctl", *map(str, args)], text=True, timeout=20).strip()


def new_output(value):
    output = value.absolute()
    if output != output.resolve() or ROOT / "work" not in output.parents or output.exists():
        raise ValueError("Use a new, nonsymlink directory under this checkout's ignored work/")
    output.mkdir(parents=True, mode=0o700)
    return output


def app_details(device, bundle):
    path = Path(simctl("get_app_container", device, bundle, "app"))
    info = plistlib.loads((path / "Info.plist").read_bytes())
    if info["CFBundleIdentifier"] != bundle:
        raise ValueError("Unexpected installed bundle")
    executable = path / info["CFBundleExecutable"]
    if bundle == BUNDLE:
        with wave.open(str(path / "silence.wav"), "rb") as audio:
            if audio.getparams()[:5] != (1, 2, 22050, 180 * 22050, "NONE"):
                raise ValueError("Expected the 180-second mono PCM fixture")
            data = audio.readframes(audio.getnframes())
            if len(data) != 2 * audio.getnframes() or data.strip(b"\0"):
                raise ValueError("Expected an intact all-zero fixture")
    return {"build": info["CFBundleVersion"], "sha256": hashlib.sha256(executable.read_bytes()).hexdigest()}


def preflight(device, plan):
    inventory = json.loads(simctl("list", "devices", "available", "--json"))["devices"]
    matches = [(runtime, d) for runtime, devices in inventory.items() for d in devices
               if d["udid"] == device and d["state"] == "Booted" and ".watchOS-" in runtime
               and ".Apple-Watch-" in d["deviceTypeIdentifier"]]
    if len(matches) != 1:
        raise ValueError("Expected the exact UUID of an available, booted Watch Simulator")
    runtime_id, watch = matches[0]
    runtimes = json.loads(simctl("list", "runtimes", "--json"))["runtimes"]
    runtime = next((r for r in runtimes if r["identifier"] == runtime_id), None)
    if not runtime:
        raise ValueError("Booted runtime no longer available")
    plan.update(runtime=runtime_id, runtimeBuild=runtime["buildversion"], model=watch["deviceTypeIdentifier"],
                source=app_details(device, BUNDLE), host=app_details(device, plan["hostBundle"]))
    if plan["roundTrip"]:
        plan["otherHost"] = app_details(device, plan["roundTrip"][1])
    minimum_build = 5 if plan["arm"] == "queue" else 4
    if "--seek-target-seconds" in plan["sourceFlags"]:
        minimum_build = 6
    if plan["deferPlay"]:
        minimum_build = 7
    if plan["arm"] == "half":
        minimum_build = 8
    if plan["arm"] == "fast":
        minimum_build = 9
    if not minimum_build <= int(plan["source"]["build"]) <= 9:
        raise ValueError("Install silent fixture build 9 for all Simulator comparisons")
    data = Path(simctl("get_app_container", device, BUNDLE, "data"))
    return data / "Documents/WatchAudioProbe.jsonl"


def live_rows(journal, offset):
    if not journal.exists():
        return []
    with journal.open("rb") as stream:
        stream.seek(offset)
        # Ignore only an in-flight partial append. Every complete line must parse.
        return [json.loads(line) for line in stream if line.endswith(b"\n")]


def wait_for(journal, offset, predicate, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        rows = live_rows(journal, offset)
        if rows and predicate(rows):
            return rows
        time.sleep(0.1)
    raise RuntimeError("No timely matching player journal sample")


def launch_host(device, plan, bundle, returning=False):
    options = ["--terminate-running-process"] if bundle == HOSTS["bare"] and not returning else []
    flags = plan["hostFlags"] if bundle == HOSTS["bare"] else []
    launched = simctl("launch", *options, device, bundle, *flags)
    plan["hostLaunches"].append({"hostBundle": bundle, "result": launched, "endedUnix": time.time()})


def screenshot(device, out, name, bundle):
    before = time.time()
    simctl("io", device, "screenshot", out / name)
    after = time.time()
    (out / name).chmod(0o600)
    return {"file": name, "hostBundle": bundle, "startedUnix": before, "endedUnix": after}


def capture(device, out, plan, save):
    journal = preflight(device, plan)
    offset = journal.stat().st_size if journal.exists() else 0
    plan["launchUnix"] = time.time()
    try:
        # Even a launch that times out can leave this fixture running.
        plan["sourceLaunch"] = simctl("launch", "--terminate-running-process", device, BUNDLE, *plan["sourceFlags"])
        plan["hostLaunches"] = []
        bundle = plan["hostBundle"]
        if plan["deferPlay"]:
            rows = wait_for(journal, offset, lambda rs: any(r["event"] == "deferred_play_scheduled" for r in rs), 5)
            scheduled = next(r for r in rows if r["event"] == "deferred_play_scheduled")
            plan["sourceRunID"] = scheduled["runID"]
            launch_host(device, plan, bundle)
            time.sleep(max(0, scheduled["timestampUnix"] + 3 - time.time()))
            plan["beforePlay"] = screenshot(device, out, "before-play.png", bundle)
            save()
            # The scheduled delay must not consume the normal player preparation budget.
            outcomes = {"deferred_play_attempt", "deferred_play_skipped"}
            rows = wait_for(journal, offset, lambda rs: any(r["event"] in outcomes for r in rs), 10)
            if any(row["event"] == "deferred_play_skipped" for row in rows):
                raise RuntimeError("Source skipped deferred Play")
        rows = wait_for(journal, offset, lambda rs: any(r["event"] == "launch_play" for r in rs), 12)
        first = next(r for r in rows if r["event"] == "launch_play")
        if (first["timestampUnix"] < plan["launchUnix"] or first["playing"] is not True
                or first["runID"] != plan.get("sourceRunID", first["runID"])
                or first["progressArm"] != plan["arm"]
                or first.get("seekTargetSeconds", plan["seekTargetSeconds"]) != plan["seekTargetSeconds"]
                or first["explicitPlaybackState"] is not plan["explicitPlaybackState"]):
            raise ValueError("Missing current launch playback")
        plan["sourceRunID"] = first["runID"]
        start = time.monotonic() - (time.time() - first["lastMetadataTimestampUnix"])
        if plan["lateEntry"]:
            delay = 14 if plan["arm"] in SPEEDS else 24
            time.sleep(max(0, start + delay - time.monotonic()))
        for index, target in enumerate(plan["targets"]):
            if not plan["deferPlay"] and (index == 0 or (plan["roundTrip"] and index in (3, 6))):
                bundle = plan["roundTrip"][index // 3] if plan["roundTrip"] else plan["hostBundle"]
                launch_host(device, plan, bundle, returning=index == 6)
            time.sleep(max(0, start + target - time.monotonic()))
            frame = screenshot(device, out, f"frame-{index:03}.png", bundle)
            plan["frames"].append(dict(frame, targetSeconds=target))
            save()
        after = plan["frames"][-1]["endedUnix"]
        wait_for(journal, offset, lambda rs: any(
            row["event"] == "heartbeat" and row["timestampUnix"] >= after for row in rs
        ), 4)
    finally:
        try:
            simctl("terminate", device, BUNDLE)
            plan["sourceStopped"] = True
        except (OSError, subprocess.SubprocessError) as error:
            plan.update(sourceStopped=False, cleanupError=str(error))
        if journal.exists():
            with journal.open("rb") as stream:
                stream.seek(offset)
                (out / "journal.jsonl").write_bytes(stream.read())
    rows = [json.loads(line) for line in (out / "journal.jsonl").read_bytes().splitlines()]
    plan["analysis"] = analyze(rows, plan["arm"], plan["sourceRunID"], plan["frames"],
                               explicit_state=plan["explicitPlaybackState"], round_trip=plan["roundTrip"],
                               seek_target=plan["seekTargetSeconds"], late_entry=plan["lateEntry"],
                               before_play=plan.get("beforePlay"))
    try:
        plan["serviceObservations"] = collect(simctl, device, plan)
    except (OSError, ValueError, IndexError, TypeError, KeyError, subprocess.SubprocessError) as error:
        # A missing log is inconclusive and independent of the journal / timing gates.
        plan["serviceLogError"] = str(error)
    return plan["sourceStopped"] and not plan["analysis"]["errors"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulator", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--host", choices=HOSTS, default="bare")
    parser.add_argument("--arm", choices=ACTIONS, default="baseline")
    parser.add_argument("--seek-target-seconds", type=int, choices=(10, 60, 120),
                        help="Only with --arm seek. The default target is 120 seconds")
    parser.add_argument("--trace-progress", action="store_true")
    parser.add_argument("--explicit-playback-state", action="store_true",
                        help="Opt in to one Simulator-only playback state assignment at Play")
    schedule = parser.add_mutually_exclusive_group()
    schedule.add_argument("--sparse-frames", action="store_true", help="Use three requested frames on each side")
    schedule.add_argument("--round-trip", action="store_true",
                          help="Open the other host and return during one uninterrupted baseline")
    schedule.add_argument("--late-entry", action="store_true",
                          help="Open at +24 s for a seek, +14 s for a speed change")
    schedule.add_argument("--defer-play", action="store_true",
                          help="Request playback after eight seconds with the comparison host already open")
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args(argv)
    if args.round_trip and args.arm != "baseline":
        parser.error("--round-trip requires --arm baseline")
    if args.seek_target_seconds is not None and args.arm != "seek":
        parser.error("--seek-target-seconds requires --arm seek")
    if args.late_entry and args.arm not in ("seek", *SPEEDS):
        parser.error("--late-entry requires a seek or speed change")
    if args.defer_play and args.arm != "baseline":
        parser.error("--defer-play requires --arm baseline")
    os.umask(0o077)
    try:
        out = new_output(args.output)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    trace = ["--trace-progress"] if args.trace_progress else []
    deferred = ["--defer-play"] if args.defer_play else []
    state = ["--explicit-playback-state"] if args.explicit_playback_state else []
    seek = ["--seek-target-seconds", str(args.seek_target_seconds)] if args.seek_target_seconds else []
    primary = HOSTS[args.host]
    other = HOSTS["system" if args.host == "bare" else "bare"]
    targets = SPARSE_TIMES if args.sparse_frames or args.defer_play else TIMES
    if args.late_entry:
        targets = LATE_RATE_TIMES if args.arm in SPEEDS else LATE_ENTRY_TIMES
    limit = "96" if args.round_trip else "65"
    plan = {
        "executeRequested": args.execute, "simulator": args.simulator, "sourceBundle": BUNDLE,
        "hostBundle": primary, "arm": args.arm, "createdUTC": datetime.now(timezone.utc).isoformat(),
        "explicitPlaybackState": args.explicit_playback_state,
        "seekTargetSeconds": (args.seek_target_seconds or 120) if args.arm == "seek" else None,
        "lateEntry": args.late_entry,
        "deferPlay": args.defer_play,
        "sourceFlags": ["--autoplay", "--progress-arm", args.arm, "--playback-limit-seconds", limit,
                        *trace, *state, *seek, *deferred],
        "hostFlags": trace if args.host == "bare" or args.round_trip else [],
        "roundTrip": [primary, other, primary] if args.round_trip else None,
        "targets": ROUND_TRIP_TIMES if args.round_trip else targets, "frames": [],
        "nativeProgressResult": "requires_independent_title_transport_and_ring_review",
    }

    def save():
        (out / "manifest.json").write_text(json.dumps(plan, indent=2, allow_nan=False) + "\n")

    save()
    if not args.execute:
        print("Plan only, no device commands.", out)
        return 0
    try:
        passed = capture(args.simulator, out, plan, save)
    except (ValueError, OSError, RuntimeError, KeyError, TypeError, EOFError, subprocess.SubprocessError, wave.Error) as error:
        plan["error"] = str(error)
        passed = False
    finally:
        save()
    print(json.dumps({"output": str(out), "passedSourceTimingAndCleanup": passed,
                      "error": plan.get("error"), "cleanupError": plan.get("cleanupError"),
                      "errors": plan.get("analysis", {}).get("errors", []),
                      "nativeProgressResult": plan["nativeProgressResult"]}, indent=2))
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
