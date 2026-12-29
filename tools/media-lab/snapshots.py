#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Collect numeric accessibility samples in isolated Watch Simulator probes only."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "watch-audio-probe"))
from observe import app_details
from progress_analysis import analyze, require

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PLAYER = ["WatchAudioProbe", "NowPlayingProgressProbe"]
APPS = {
    "volume": ("Volume", ["VolumeProbe"], 3, None),
    "seek": ("BareSeek", PLAYER, 6, "seek"),
    "controls": ("BareControls", PLAYER, 7, "transport"),
    "delayed-controls": ("DelayedControls", PLAYER, 7, "transport"),
    "longer-controls": ("LongerControls", PLAYER, 7, "transport"),
    "system-longer-controls": ("LongerReference", ["WatchAudioProbe", "NanoNowPlaying"], 7, "transport"),
    "system-controls": ("SystemControls", ["WatchAudioProbe", "NanoNowPlaying"], 7, "transport"),
    "teaching-controls": ("TeachingControls", ["WatchAudioProbe", "com.qayshp.TeachingTimer"], 7, "transport"),
    "teaching": ("Teaching", ["WatchAudioProbe", "com.qayshp.TeachingTimer"], 6, "baseline"),
    "tick": ("HostTick", PLAYER, 6, "baseline"),
    "remount": ("HostRemount", PLAYER, 6, "baseline"),
    "trace": ("HostTrace", PLAYER, 6, "baseline"),
    "playing": ("BarePlaying", PLAYER, 6, "baseline"),
    "playing-seek": ("BarePlayingSeek", PLAYER, 6, "seek"),
    "playing-single": ("BarePlayingUpdate", PLAYER, 6, "single"),
    "half": ("BareHalf", PLAYER, 6, "half"),
    "system-half": ("SystemHalf", ["WatchAudioProbe", "NanoNowPlaying"], 6, "half"),
    "late-half": ("BareLateHalf", PLAYER, 6, "half"),
    "late-fast": ("BareLateFast", PLAYER, 6, "fast"),
    "system-late-fast": ("SystemLateFast", ["WatchAudioProbe", "NanoNowPlaying"], 6, "fast"),
    "teaching-late-fast": ("TeachingLateFast", ["WatchAudioProbe", "com.qayshp.TeachingTimer"], 6, "fast"),
    "late-seek": ("BareLateSeek", PLAYER, 6, "seek"),
    "system-late-seek": ("SystemLateSeek", ["WatchAudioProbe", "NanoNowPlaying"], 6, "seek"),
    "system": ("SystemPlaying", ["WatchAudioProbe", "NanoNowPlaying"], 6, "baseline"),
    "system-seek": ("SystemPlayingSeek", ["WatchAudioProbe", "NanoNowPlaying"], 6, "seek"),
}


def preflight(device, inventory):
    hits = [d for key, group in inventory["devices"].items()
            if ".watchOS-" in key for d in group
            if d["udid"].upper() == device and d["state"] == "Booted" and d["isAvailable"]]
    if len(hits) != 1:
        raise ValueError("Expected one available, booted watchOS Simulator UDID")
    return hits[0]


def test_project(directory):
    # Use the existing Simulator-only, unhosted XCTest settings without modifying the normal CI suite.
    source = HERE.parent / "watch-face-checks" / "WatchFaceChecks.xcodeproj"
    target = directory / "MediaSnapshots.xcodeproj"
    for name in ("project.pbxproj", "xcshareddata/xcschemes/WatchFaceChecks.xcscheme"):
        dst = target / name.replace("WatchFaceChecks", "MediaSnapshots")
        dst.parent.mkdir(parents=True, exist_ok=True)
        body = (source / name).read_text().replace("WatchFaceChecks", "MediaSnapshots")
        dst.write_text(body.replace("teachingtimer.facechecks", "teachingtimer.mediasnapshots"))
    (directory / "MediaSnapshots.swift").write_bytes((HERE / "MediaSnapshots.swift").read_bytes())
    return target


def summarize(attachments, device, count, *, verify=False):
    samples = {}
    output = []
    for test in json.loads((attachments / "manifest.json").read_text()):
        for entry in test["attachments"]:
            if entry["deviceId"].upper() != device or entry["isAssociatedWithFailure"]:
                raise ValueError("Wrong simulator or failed test")
            match = re.match(r"sample-(\d+)-(screen|values)_", entry["suggestedHumanReadableName"])
            if match is None:
                continue
            index, tag = int(match[1]), match[2]
            path = attachments / entry["exportedFileName"]
            if (path.resolve().parent != attachments.resolve() or not path.is_file()
                    or tag in samples.setdefault(index, {})):
                raise ValueError("Invalid or duplicate attachment")
            samples[index][tag] = path
    if sorted(samples) != list(range(count)):
        raise ValueError("Missing or unexpected samples")
    last = 0
    for i in range(count):
        pair = samples[i]
        if pair.keys() != {"screen", "values"}:
            raise ValueError("Missing screenshot or accessibility data")
        data = json.loads(pair["values"].read_text())
        if data["index"] != i or not (last < data["started"] <= data["read"] <= data["ended"]):
            raise ValueError("Inconsistent sample order")
        last = data["ended"]
        # Never emit private screen paths, labels or text, even in a summary.
        values = [row for row in data["rows"] if row.get("numericValue") is not None]
        output.append({
            "index": i, "started": data["started"], "read": data["read"], "ended": last,
            "nodes": len(data["rows"]), "numericValues": len(values),
            "buttonValues": [row["numericValue"] for row in values
                             if row.get("label") in ("play", "pause")
                             and re.fullmatch(r"(?:100|[0-9]{1,2})%", row["numericValue"])],
            "otherValues": sum(row["hasOtherValue"] for row in data["rows"]),
            "playLabels": sum(row.get("label") == "play" for row in data["rows"]),
            "pauseLabels": sum(row.get("label") == "pause" for row in data["rows"]),
        })
        png = attachments.parent / f"frame-{i:03}.png"
        if verify:
            if png.is_symlink() or png.read_bytes() != pair["screen"].read_bytes():
                raise ValueError("Image differs from its XCTest attachment")
        else:
            png.write_bytes(pair["screen"].read_bytes())
    return output


def offset_check(samples, rows, boundary):
    # This short pre-intervention observation tests positions only and does not qualify
    # for the regular two-window, 20 s motion comparison.
    beats = [r for r in rows if r["event"] == "heartbeat"]
    result = []
    if len(samples) != 6:
        raise ValueError("Missing late-entry samples")
    for i, sample in enumerate(samples):
        t0, t1 = sample["started"], sample["ended"]
        left = next((r for r in reversed(beats) if r["timestampUnix"] <= t0), None)
        right = next((r for r in beats if r["timestampUnix"] >= t1), None)
        if (not left or not right or not 0 <= t1 - t0 <= 3
                or (i and samples[i - 1]["ended"] >= t0) or t0 - left["timestampUnix"] > 2
                or right["timestampUnix"] - t1 > 2
                or left["metadataPublishCount"] != right["metadataPublishCount"]
                or (i < 3 and not t1 < boundary) or (i >= 3 and not t0 > boundary)):
            raise ValueError("Missing source samples on the correct side of the intervention")
        result.append([left["playerCurrentTime"], right["playerCurrentTime"]])
    if not (14 <= result[0][0] <= 23 and samples[2]["started"] - samples[0]["ended"] >= 6
            and samples[5]["started"] - samples[3]["ended"] >= 20):
        raise ValueError("Late-entry comparison missing the intended timing")
    return result


def grade_source(arm, samples, rows, run_id):
    """Run the same independent source checks during collection and replay."""
    action = APPS[arm][-1]
    frames = [dict(file=f"frame-{i:03}.png", startedUnix=d["started"], endedUnix=d["ended"])
              for i, d in enumerate(samples)]
    if action == "transport":
        from transport import transport
        report = transport(rows, samples)
        require(report["runID"] == run_id, "Mixed transport journals")
        later = arm == "delayed-controls" or arm.endswith("longer-controls")
        early = report["brackets"][0]["firstPosition"]
        require((14 <= early <= 23) if later else (1 <= early <= 9), "Host entry outside test interval")
        hold = report["pauseSeconds"]
        require((10 <= hold <= 14) if "longer" in arm else (3 <= hold <= 7), "Wrong pause length")
    else:
        late = arm.endswith(("late-seek", "late-half", "late-fast"))
        report = analyze(rows, action, run_id, None if late else frames, arm != "seek",
                         seek_target=120 if action == "seek" else None)
        if late and not report["errors"]:
            bounds = offset_check(samples, rows, report["boundaryUnix"])
            report["brackets"] = [dict(window="before" if i < 3 else "after", firstPosition=a, lastPosition=b)
                                  for i, (a, b) in enumerate(bounds)]
    return report, frames


def run(arm, device, out):
    device = device.upper()
    if out.absolute() != out.resolve() or ROOT / "work" not in out.resolve().parents or out.exists():
        raise ValueError("Choose a new private directory under this checkout's work/")
    out = out.resolve()
    inventory = json.loads(subprocess.check_output(["xcrun", "simctl", "list", "devices", "--json"], timeout=20))
    watch = preflight(device, inventory)
    method, bundles, count, action = APPS[arm]
    installed = {}
    for suffix in bundles:
        prefix = "com.apple." if suffix == "NanoNowPlaying" else "net.qays.TeachingTimer."
        bundle = suffix if suffix.startswith("com.") else prefix + suffix
        installed[bundle] = app_details(device, bundle)
    if action in ("half", "fast"):
        minimum = 8 if action == "half" else 9
        if not minimum <= int(installed["net.qays.TeachingTimer.WatchAudioProbe"]["build"]) <= 9:
            raise ValueError("Use silent fixture build 9 for both speed changes")
    if arm in ("remount", "tick") and installed[bundle]["build"] != "3":
        raise ValueError("Host interventions require the build 3 Simulator probe")
    runtime = next(key for key, group in inventory["devices"].items() if watch in group)
    runtimes = json.loads(subprocess.check_output(["xcrun", "simctl", "list", "runtimes", "--json"], timeout=20))
    build = next(r["buildversion"] for r in runtimes["runtimes"] if r["identifier"] == runtime)
    if action:
        container = Path(subprocess.check_output([
            "xcrun", "simctl", "get_app_container", device, "net.qays.TeachingTimer.WatchAudioProbe", "data",
        ], text=True, timeout=20).strip())
        journal = container / "Documents/WatchAudioProbe.jsonl"
        offset = journal.stat().st_size if journal.exists() else 0
        earliest = time.time()
    out.mkdir(mode=0o700, parents=True)
    result = out / "Snapshots.xcresult"
    with tempfile.TemporaryDirectory(prefix="MediaSnapshots-") as tmp, (out / "test.log").open("w") as log:
        directory = Path(tmp)
        project = test_project(directory)
        subprocess.run([
            "xcodebuild", "-project", project, "-scheme", "MediaSnapshots",
            "-destination", "platform=watchOS Simulator,id=" + device, "-parallel-testing-enabled", "NO",
            "-derivedDataPath", directory / "build", "-resultBundlePath", result,
            "-only-testing:MediaSnapshots/MediaSnapshots/test" + method,
            "DEVELOPMENT_TEAM=", "CODE_SIGN_IDENTITY=-", "SWIFT_TREAT_WARNINGS_AS_ERRORS=YES",
            "SWIFT_STRICT_CONCURRENCY=complete", "ARCHS=" + os.uname().machine, "test",
        ], check=True, timeout=240, stdout=log, stderr=subprocess.STDOUT)
    summary = json.loads(subprocess.check_output([
        "xcrun", "xcresulttool", "get", "test-results", "summary", "--path", result,
    ], timeout=30))
    if (summary["result"], summary["passedTests"], summary["totalTestCount"]) != ("Passed", 1, 1):
        raise ValueError("Expected one completed test")
    attachments = out / "attachments"
    subprocess.run(["xcrun", "xcresulttool", "export", "attachments", "--path", result,
                    "--output-path", attachments], check=True, timeout=45, stdout=subprocess.DEVNULL)
    samples = summarize(attachments, device, count)
    report = {"experiment": arm, "samples": samples, "runtime": runtime, "runtimeBuild": build,
              "model": watch["deviceTypeIdentifier"], "installed": installed}
    if action:
        with journal.open("rb") as f:
            f.seek(offset)
            payload = f.read()
        (out / "source.jsonl").write_bytes(payload)
        rows = [json.loads(line) for line in payload.splitlines()]
        if not rows or rows[0]["timestampUnix"] < earliest or any(
                r.get("explicitPlaybackState") is not (arm != "seek") for r in rows):
            raise ValueError("Missing current source or wrong fixture version/state")
        source, _ = grade_source(arm, samples, rows, rows[0]["runID"])
        report["source"] = source
    (out / "samples.json").write_text(json.dumps(report, indent=2) + "\n")
    if action and report["source"]["errors"]:
        raise ValueError(report["source"]["errors"])
    print(arm, [s["buttonValues"] for s in samples])


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arm", choices=APPS, required=True)
    parser.add_argument("--simulator", required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    run(options.arm, options.simulator, options.output)
