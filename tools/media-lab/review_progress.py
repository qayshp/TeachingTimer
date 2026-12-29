#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Recheck the silent Watch source, visible item, button, arc and accessible progress offline."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from snapshots import APPS, grade_source, summarize
from observe import HOSTS
from progress_analysis import SPEEDS, analyze, require
from progress_log import BUNDLE


def read_run(folder):
    """Recompute the brackets. Do not trust a saved analysis or read paths from a manifest."""
    ax = (folder / "samples.json").is_file()
    require(ax != (folder / "manifest.json").is_file(), "Choose one completed capture directory")
    data = json.loads((folder / ("samples.json" if ax else "manifest.json")).read_bytes())
    journal = folder / ("source.jsonl" if ax else "journal.jsonl")
    rows = [json.loads(line) for line in journal.read_bytes().splitlines()]
    samples = None
    if ax:
        name = data["experiment"]
        require(name in APPS and name not in ("volume", "seek"), "Need a playing media experiment")
        action = APPS[name][-1]
        samples = data["samples"]
        attachments = folder / "attachments"
        tests = json.loads((attachments / "manifest.json").read_bytes())
        require(len(tests) == 1 and tests[0]["testIdentifier"] == f"MediaSnapshots/test{APPS[name][0]}()",
                "Wrong test method")
        device = tests[0]["attachments"][0]["deviceId"].upper()
        measured = summarize(attachments, device, APPS[name][2], verify=True)
        require(samples == measured, "Watch values differ from XCTest output")
        hosts = ["system" if name.startswith("system") else ("teaching" if name.startswith("teaching") else "bare")]
        if "installed" in data:
            host_id = HOSTS.get(hosts[0], "com.qayshp.TeachingTimer")
            require(set(data["installed"]) == {BUNDLE, host_id}, "Wrong installed bundles")
        report, frames = grade_source(name, samples, rows, data["source"]["runID"])
    else:
        require(data["sourceBundle"] == BUNDLE and data["sourceStopped"] is True
                and data["explicitPlaybackState"] is True and not data.get("error"), "Incomplete or wrong source")
        action, frames = data["arm"], data["frames"]
        trip = data.get("roundTrip")
        bundles = trip or [data["hostBundle"]]
        require(all(h in HOSTS.values() for h in bundles) and bundles[0] == data["hostBundle"],
                "Unknown host bundle")
        hosts = [next(k for k, v in HOSTS.items() if h == v) for h in bundles]
        if not trip:
            require(all(f.get("hostBundle", bundles[0]) == bundles[0] for f in frames), "Different hosts in one arm")
        name = "trip" if trip else hosts[0] + "-" + action
        require(len(frames) == len(data["targets"]), "Incomplete frame sequence")
        report = analyze(rows, action, data["sourceRunID"], frames, explicit_state=True, round_trip=trip,
                         seek_target=data.get("seekTargetSeconds"), late_entry=data.get("lateEntry", False),
                         before_play=data.get("beforePlay"))
    require(not report["errors"], "Source or timing gate: " + ", ".join(report["errors"]))
    if action != "transport":
        require(report.get("centerReportedPlayingThroughout") is True, "Need a playing source reference throughout")
    paths = [folder / f"frame-{i:03}.png" for i in range(len(frames))]
    require(all(frame["file"] == p.name and p.is_file() and not p.is_symlink() for p, frame in zip(paths, frames)),
            "Missing or mismatched capture")
    return name, hosts, paths, report, samples


def visible_item(rows):
    """Two-scale recognition of the test title and artist. Never output arbitrary screen text."""
    labels = {"".join(row["text"].lower().split()) for row in rows
              if row.get("corroborated") is True and 0.4 < row["x"] < 0.6 and 0.53 < row["y"] < 0.77}
    return {"silentwatchpcm", "localwatchfixture"} <= labels


def inspect_readings(pixels, brackets, snapshots=None):
    require(len(pixels) == len(brackets) and len(pixels) >= 2, "Missing pixel or source readings")
    require(snapshots is None or len(snapshots) == len(pixels), "Incomplete accessibility run")
    out = []
    for i, (p, b) in enumerate(zip(pixels, brackets)):
        require(p["index"] == i and p["buttonShape"] == "pause-like", "Transport missing or not Pause")
        angle = p.get("clockwiseDegrees")
        no_arc = angle is None and p["bright"] == 0 and snapshots and snapshots[i]["buttonValues"] == ["0%"]
        require(no_arc or (angle is not None and 0 < angle <= 360), "No continuous bright arc to measure")
        obs = dict(window=b["window"], lower=b["firstPosition"], upper=b["lastPosition"],
                   angle=angle, changed=p.get("changed"))
        if snapshots is not None:
            s = snapshots[i]
            require(s["pauseLabels"] >= 1 and s["playLabels"] == 0 and len(s["buttonValues"]) == 1
                    and re.fullmatch(r"(100|[0-9]{1,2})%", s["buttonValues"][0]), "Missing unique Pause reading")
            obs["percent"] = int(s["buttonValues"][0][:-1])
            require(no_arc or abs(obs["percent"] * 3.6 - angle) <= 8, "Screen and accessibility disagree")
        out.append(obs)
    return out


def segment(group, host, *, speed=1):
    """Track source agreement and exact pixel changes separately from the amount of motion."""
    lo = group[-1]["lower"] - group[0]["upper"]
    hi = group[-1]["upper"] - group[0]["lower"]
    degrees = [s["angle"] for s in group]
    visible = all(a is not None for a in degrees)
    fits = visible and all(2 * s["lower"] - 8 <= s["angle"] <= 2 * s["upper"] + 8 for s in group)
    # Two degrees per source second. Allow cap, rounding, animation and capture uncertainty.
    consistent = (fits and all(a < b for a, b in zip(degrees, degrees[1:]))
                  and 2 * lo - 8 <= degrees[-1] - degrees[0] <= 2 * hi + 8)
    static = visible and max(degrees) - min(degrees) <= 2
    # Keep the same observation duration at 0.5x and 1.5x. The source validates the speed separately.
    if len(group) < 2 or lo < 17 * speed:
        motion = "offset_only"
    elif all(a is None for a in degrees):
        motion = "accessible_zero_no_arc"
    elif static:
        motion = "stationary"
    elif consistent:
        motion = "tracks_source"
    else:
        motion = "other"
    result = dict(host=host, interval=group[0]["window"], degrees=degrees,
                  sourceAdvanceSeconds=[round(lo, 2), round(hi, 2)], motion=motion,
                  firstAndLastBounds=[[round(s[k], 2) for k in ("lower", "upper")] for s in (group[0], group[-1])],
                  identicalRingPixels=len(group) > 1 and all(s["changed"] == 0 for s in group[1:]))
    if len(group) == 1:
        result["sourceAdvanceSeconds"] = None
        result["sourcePositionSeconds"] = [round(group[0][k], 2) for k in ("lower", "upper")]
    if "percent" in group[0]:
        result["accessiblePercent"] = [s["percent"] for s in group]
    return result


def seek_test(groups, pubs):
    previous, update = pubs
    jump = (update["lastMetadataPosition"] - previous["lastMetadataPosition"]
            - (update["lastMetadataUptime"] - previous["lastMetadataUptime"]) * previous["lastMetadataRate"])
    pre, post = groups[0][-1], groups[1][0]
    if pre["angle"] is None or post["angle"] is None:
        return dict(sourceCorrectionSeconds=round(jump, 3), unscored="missing_arc")
    observed = post["angle"] - pre["angle"]
    return dict(sourceCorrectionSeconds=round(jump, 3), observedChangeDegrees=observed,
                fitsPriorPlusCorrection=abs(observed - 2 * jump) <= 8,
                fitsPublishedPosition=abs(post["angle"] - 2 * update["lastMetadataPosition"]) <= 8,
                fitsCurrentPosition=2 * post["lower"] - 8 <= post["angle"] <= 2 * post["upper"] + 8)


def rate_test(groups, pubs):
    """Predict a new reading before using the post-change screen. Only for a stationary pre-change arc."""
    pre, post = groups
    if (len(pre) < 2 or any(f["angle"] is None for f in pre)
            or max(f["angle"] for f in pre) - min(f["angle"] for f in pre) > 2):
        return dict(unscored="no_stable_pre_change_arc")
    if any("percent" not in f for f in pre + post):
        # Unprofiled frames have no accessibility reading. Compare direction
        # only. Do not reverse engineer a percentage from a rounded arc cap.
        if (len(post) < 2 or any(f["angle"] is None for f in post)
                or max(f["angle"] for f in post) - min(f["angle"] for f in post) > 2):
            return dict(unscored="no_stable_post_change_arc")
        delta = post[0]["angle"] - pre[-1]["angle"]
        return dict(unscored="missing_accessible_position", observedChangeDegrees=delta,
                    direction="backward" if delta < -8 else ("forward" if delta > 8 else "inconclusive"))
    if len({f["percent"] for f in pre}) != 1:
        return dict(unscored="no_stable_pre_change_reading")
    previous, update = pubs
    seconds = pre[-1]["percent"] * 1.8
    offset = (seconds - previous["lastMetadataPosition"]) / previous["lastMetadataRate"]
    fixed_time = previous["lastMetadataUptime"] + offset
    predicted = update["lastMetadataPosition"] + update["lastMetadataRate"] * (fixed_time - update["lastMetadataUptime"])
    halfway = (seconds + update["lastMetadataPosition"]) / 2
    observed = [f["percent"] for f in post]
    stable = (len(post) >= 2 and len(set(observed)) == 1 and all(f["angle"] is not None for f in post)
              and max(f["angle"] for f in post) - min(f["angle"] for f in post) <= 2)
    # The first post-change sample alone cannot establish a stationary response.
    def stationary_fit(value):
        return stable and abs(observed[0] * 1.8 - value) <= 2.7

    return dict(fixedTimePredictionPercent=round(predicted / 1.8, 2), observedPercent=observed,
                halfwayPredictionPercent=round(halfway / 1.8, 2), stableAfter=stable,
                fitsFixedTime=stationary_fit(predicted), fitsUnchanged=stationary_fit(seconds),
                fitsHalfway=stationary_fit(halfway), fitsNewAnchor=stationary_fit(update["lastMetadataPosition"]),
                fitsLivePosition=all(f["lower"] - 2.7 <= f["percent"] * 1.8 <= f["upper"] + 2.7 for f in post))


def pause_test(groups, report, hold):
    early, resumed = groups[0][-1], groups[1][0]
    seconds = report["pauseSeconds"]
    last = resumed["percent"]
    change = (resumed["angle"] - early["angle"]
              if None not in (early["angle"], resumed["angle"]) else None)
    clipped = change is None or early["percent"] * 1.8 <= seconds
    return dict(pauseSeconds=round(seconds, 3), sourcePausedAtSeconds=round(report["pauseAt"], 3),
                preparePositions=report["preparePositions"], accessibleWhilePaused=hold, resumePercent=last,
                fitsPausedPosition=abs(report["pauseAt"] / 1.8 - hold) <= 1.5,
                clippedOrMissing=clipped,
                observedChangeDegrees=change,
                fitsUnchanged=None if change is None else abs(change) <= 8,
                fitsEarlierMinusPause=None if clipped else abs(change + 2 * seconds) <= 8,
                fitsLivePosition=resumed["lower"] / 1.8 - 1.5 <= last <= resumed["upper"] / 1.8 + 1.5)


def review(folder, profile, ring, text):
    name, hosts, paths, report, samples = read_run(folder)
    pixels = json.loads(subprocess.check_output([ring, profile, *paths], timeout=20))
    hold = None
    if report["arm"] == "transport":
        require(len(pixels) == len(samples) == 7 and [p["index"] for p in pixels] == list(range(7)),
                "Missing transport frames")
        held, visual = samples[3], pixels[3]
        require(visual["buttonShape"] == "play-like" and len(held["buttonValues"]) == 1
                and re.fullmatch(r"(100|[0-9]{1,2})%", held["buttonValues"][0]),
                "Pause did not produce a unique Play reading")
        hold = int(held["buttonValues"][0][:-1])
        require(visual.get("clockwiseDegrees") and abs(hold * 3.6 - visual["clockwiseDegrees"]) <= 8,
                "Paused screen and accessibility disagree")
        samples = samples[:3] + samples[4:]
        pixels = [dict(p, index=i) for i, p in enumerate(pixels[:3] + pixels[4:])]
    readings = inspect_readings(pixels, report["brackets"], samples)
    for i, path in enumerate(paths):
        labels = json.loads(subprocess.check_output([text, path], timeout=15, stderr=subprocess.DEVNULL))
        require(visible_item(labels), f"Frame {i} does not confirm the silent fixture")
    windows = list(dict.fromkeys(p["window"] for p in readings))
    groups = [[p for p in readings if p["window"] == key] for key in windows]
    result = dict(experiment=name, profile=profile, source=report["arm"], frames=len(paths),
                  maximumHeartbeatErrorMs=round(report["maximumHeartbeatErrorMs"], 2),
                  segments=[segment(g, hosts[i] if len(hosts) > 1 else hosts[0],
                                    speed=SPEEDS.get(report["arm"], 1) if i == 1 else 1)
                            for i, g in enumerate(groups)])
    if report["arm"] in SPEEDS:
        result["rate"] = rate_test(groups, report["publications"])
    for key in ("seekTargetSeconds", "lateEntrySingleReference", "lateRateEntry", "deferredSeconds"):
        if key in report:
            result[key] = report[key]
    if report["arm"] == "seek" and len(hosts) == 1:
        result["seek"] = seek_test(groups, report["publications"])
    if hold is not None:
        result["transport"] = pause_test(groups, report, hold)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True, choices=["se40", "se44"])
    parser.add_argument("--ring", type=Path, required=True)
    parser.add_argument("--text", type=Path, required=True)
    parser.add_argument("capture", type=Path)
    options = parser.parse_args()
    try:
        print(json.dumps(review(options.capture, options.profile, options.ring.resolve(), options.text.resolve()),
                         indent=2, allow_nan=False))
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError, IndexError) as error:
        parser.error(str(error))
