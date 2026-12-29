#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Check a silent Watch source journal independently of native display behavior."""
import argparse
import json
import math
from pathlib import Path

ACTIONS = {"baseline": None, "single": "scheduled_republish", "seek": "scheduled_seek",
           "queue": "scheduled_queue", "half": "scheduled_half", "fast": "scheduled_fast"}
SPEEDS = {"half": 0.5, "fast": 1.5}
ANCHOR = ("lastMetadataUptime", "lastMetadataTimestampUnix", "lastMetadataPosition",
          "lastMetadataRate", "lastMetadataEvent")
TRACK = "watch-local-silent-pcm-180"
MAX_ERROR = 0.25
MAX_GAP = 2.0


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def playing_window(rows, arm, run_id):
    """Require a continuous process journal and a real, uninterrupted playback interval."""
    require(arm in ACTIONS and isinstance(run_id, str) and run_id.strip(), "Missing arm or run ID")
    require(rows and all(row["runID"] == run_id and row["progressArm"] == arm for row in rows),
            "Mixed or incorrect run ID or arm")
    for sequence, row in enumerate(rows, 1):
        require(type(row["eventSequence"]) is int and row["eventSequence"] == sequence,
                "Missing, reordered or duplicated journal records")
    start = next((i for i, r in enumerate(rows) if r["event"] in ("launch_play", "ui_play")), None)
    require(start is not None, "Missing initial play publication")
    require(all(r["metadataPublishCount"] == 0 for r in rows[:start]), "Publication before initial play")
    # A bounded physical capture can include its automatic stop and subsequent scene changes.
    end = next((i for i, r in enumerate(rows) if r["event"] == "playback_limit_reached"), len(rows))
    require(end > start and all(r["event"] == "scene" for r in rows[end + 1:]), "Unexpected restart after limit")
    return rows[start:end]


def check_publications(rows, arm, seek_target):
    """Audit every count and anchor, not just the rows coincident with screenshots."""
    first = rows[0]
    route = first["route"]
    require(isinstance(route, list) and route and all(isinstance(p, str) and p for p in route), "Missing route")
    require(type(first["routeGeneration"]) is int and first["routeGeneration"] >= 0, "Invalid route generation")
    publications = []
    expected = [first["event"]] + ([ACTIONS[arm]] if ACTIONS[arm] else [])
    max_error = 0.0
    for i, row in enumerate(rows):
        event = row["event"]
        if arm == "seek":
            require(row.get("seekTargetSeconds", 120) == seek_target,
                    "Unexpected seek target or change of target")
        require(row["playing"] is True, "Player was not playing throughout")
        require(row["route"] == route and type(row["routeGeneration"]) is int
                and row["routeGeneration"] == first["routeGeneration"], "Sampled route changed")
        require(all(number(row[k]) for k in ("timestampUnix", "uptime", "playerCurrentTime",
                                              "lastMetadataPosition", "lastMetadataUptime",
                                              "lastMetadataTimestampUnix", "lastMetadataRate")),
                "Invalid player or metadata sample")
        rate = SPEEDS.get(arm, 1) if row["lastMetadataEvent"] == ACTIONS[arm] else 1
        if arm in SPEEDS:
            require(number(row.get("playerRate")) and row["playerRate"] == rate,
                    "Player did not report the intended speed")
        require(row["duration"] == 180 and row["trackID"] == TRACK and row["lastMetadataRate"] == rate,
                "Unexpected track, duration or rate")
        require(max(row["lastMetadataPosition"], row["playerCurrentTime"]) < 180, "Invalid position")
        if i:
            require(row["uptime"] > rows[i - 1]["uptime"] and row["timestampUnix"] > rows[i - 1]["timestampUnix"],
                    "Non-increasing source timestamps")
        offset = row["uptime"] - first["lastMetadataUptime"]
        require(abs(row["timestampUnix"] - first["lastMetadataTimestampUnix"] - offset) <= MAX_ERROR,
                "Wall clock disagrees with uptime")
        if event not in ("heartbeat", "scene"):
            require(len(publications) < len(expected) and event == expected[len(publications)],
                    "Unexpected source event or additional publication")
            require(row["lastMetadataEvent"] == event and 0 <= row["uptime"] - row["lastMetadataUptime"] <= MAX_ERROR
                    and 0 <= row["timestampUnix"] - row["lastMetadataTimestampUnix"] <= MAX_ERROR,
                    "Stale or inconsistent publication anchor")
            elapsed = row["lastMetadataUptime"] - first["lastMetadataUptime"]
            require(not publications or 30 <= elapsed <= 32.25, "Intervention outside scheduled interval")
            target = seek_target if event == "scheduled_seek" else elapsed
            require(abs(row["lastMetadataPosition"] - target) <= MAX_ERROR,
                    "Unexpected publication position or unverified seek")
            publications.append(row)
        require(type(row["metadataPublishCount"]) is int and row["metadataPublishCount"] == len(publications)
                and all(row[k] == publications[-1][k] for k in ANCHOR),
                "Publication count or timing anchor changed unexpectedly")
        if row["lastMetadataEvent"] == "scheduled_queue":
            require(type(row["lastQueueCount"]) is int and row["lastQueueCount"] == 1
                    and type(row["lastQueueIndex"]) is int and row["lastQueueIndex"] == 0,
                    "Expected a single-item queue after the marked update")
        else:
            require("lastQueueCount" not in row and "lastQueueIndex" not in row,
                    "Unexpected queue metadata in a control run")
        predicted = row["lastMetadataPosition"] + row["lastMetadataRate"] * (row["uptime"] - row["lastMetadataUptime"])
        delta = abs(predicted - row["playerCurrentTime"])
        require(delta <= MAX_ERROR, "Actual player position disagrees with the last submitted anchor")
        if event == "heartbeat":
            max_error = max(max_error, delta)
    require(len(publications) == len(expected), "Missing scheduled publication")
    return publications, max_error


def check_samples(rows, publications):
    beats = [r for r in rows if r["event"] == "heartbeat"]
    require(beats, "Missing heartbeats")
    previous = rows[0]
    for sample in beats:
        require(sample["uptime"] - previous["uptime"] <= MAX_GAP, "Heartbeat gap over two seconds")
        rewind = (sample["lastMetadataEvent"] == "scheduled_seek" and sample.get("seekTargetSeconds") == 10
                  and sample["metadataPublishCount"] > previous["metadataPublishCount"])
        require(rewind or sample["playerCurrentTime"] > previous["playerCurrentTime"],
                "Actual player time did not advance")
        previous = sample
    cut = publications[-1]["lastMetadataUptime"] if len(publications) == 2 else rows[0]["lastMetadataUptime"] + 30
    require(cut - beats[0]["uptime"] >= 20 and beats[-1]["uptime"] - cut >= 20,
            "Need at least 20 seconds of heartbeats on each side")
    return beats, cut


def check_frames(frames, beats, cut_unix, round_trip=None, late_entry=False, late_rate=False):
    """Bracket the entire screenshot request using measured heartbeats. No interpolated positions."""
    windows = {"before": [], "after": []} if not round_trip else {"first": [], "other": [], "return": []}
    if round_trip:
        require(len(round_trip) == 3 and round_trip[0] == round_trip[2] != round_trip[1],
                "Expected one alternate host followed by a return")
    brackets = []
    last = 0
    for index, frame in enumerate(frames):
        begin, end = frame["startedUnix"], frame["endedUnix"]
        require(number(begin) and number(end) and last < begin <= end and end - begin <= 3,
                "Invalid, slow or overlapping screenshot interval")
        last = end
        left = next((b for b in reversed(beats) if b["timestampUnix"] <= begin), None)
        right = next((b for b in beats if b["timestampUnix"] >= end), None)
        require(left and right and begin - left["timestampUnix"] <= MAX_GAP
                and right["timestampUnix"] - end <= MAX_GAP, "Stale or missing player bracket")
        require(left["metadataPublishCount"] == right["metadataPublishCount"], "Frame bracket crosses a publication")
        if round_trip:
            leg = index // 3
            require(leg < 3 and frame["hostBundle"] == round_trip[leg],
                    "Unexpected host or missing round-trip frames")
            side = ("first", "other", "return")[leg]
        else:
            side = "before" if end < cut_unix else "after"
            require(side == "before" or begin > cut_unix, "Screenshot straddles the comparison boundary")
        windows[side].append(frame)
        brackets.append({"file": frame["file"], "window": side,
                         "firstPosition": left["playerCurrentTime"], "lastPosition": right["playerCurrentTime"],
                         "firstSequence": left["eventSequence"], "lastSequence": right["eventSequence"]})
    for side, window in windows.items():
        if side == "before" and late_rate:
            require(len(window) == 3 and 10 <= cut_unix - window[0]["startedUnix"] <= 16
                    and window[-1]["startedUnix"] - window[0]["endedUnix"] >= 6,
                    "Need three delayed speed references spanning at least six seconds")
            continue
        if side == "before" and late_entry:
            require(len(window) == 1 and cut_unix - window[0]["startedUnix"] <= 6,
                    "Need one late-entry reference within six seconds of the seek")
            continue
        require(window and (not round_trip or len(window) == 3)
                and window[-1]["startedUnix"] - window[0]["endedUnix"] >= 20,
                f"Need 20 seconds of bracketed frames in the {side} window")
    return brackets


def check_preplay(rows, frame, play):
    scheduled, = [row for row in rows if row["event"] == "deferred_play_scheduled"]
    attempt, = [row for row in rows if row["event"] == "deferred_play_attempt"]
    require(number(frame["startedUnix"]) and number(frame["endedUnix"]) and
            scheduled["timestampUnix"] <= frame["startedUnix"] <= frame["endedUnix"]
            < attempt["timestampUnix"] <= play["timestampUnix"] and frame["endedUnix"] - frame["startedUnix"] <= 3,
            "Reference frame must finish before deferred playback is attempted")
    delay = attempt["uptime"] - scheduled["uptime"]
    require(7.9 <= delay <= 10 and abs(attempt["timestampUnix"] - scheduled["timestampUnix"] - delay) <= MAX_ERROR
            and attempt["playing"] is False and scheduled["playing"] is False,
            "Missing or late deferred playback attempt")
    return delay


def analyze(rows, arm, run_id, frames=None, explicit_state=None, round_trip=None, seek_target=None,
            late_entry=False, before_play=None):
    result = {"playerGatePassed": False, "frameTimingPassed": None if frames is None else False,
              "errors": [], "nativeProgressVerified": False}
    try:
        window = playing_window(rows, arm, run_id)
        # Build 3 and physical journals have no Simulator state fields.
        mode = window[0].get("explicitPlaybackState")
        if mode is not None or explicit_state is not None:
            require(type(mode) is bool and (explicit_state is None or mode is explicit_state),
                    "Wrong explicit playback state selection")
            require(all(r["explicitPlaybackState"] is mode and type(r["playbackStateWriteCount"]) is int
                        and r["playbackStateWriteCount"] == int(mode) for r in window),
                    "Missing or repeated Simulator playback state write")
            result["explicitPlaybackState"] = mode
            if mode:
                result["centerReportedPlayingThroughout"] = all(r.get("reportedPlayingState") is True for r in window)
        if arm == "seek":
            seek_target = seek_target if seek_target is not None else window[0].get("seekTargetSeconds", 120)
            require(seek_target in (10, 60, 120), "Invalid scheduled seek target")
            result["seekTargetSeconds"] = seek_target
        publications, error = check_publications(window, arm, seek_target)
        beats, cut = check_samples(window, publications)
        cut_unix = publications[-1]["lastMetadataTimestampUnix"] + (30 if arm == "baseline" else 0)
        result.update(playerGatePassed=True, runID=run_id, arm=arm, heartbeatCount=len(beats),
                      firstPosition=beats[0]["playerCurrentTime"], lastPosition=beats[-1]["playerCurrentTime"],
                      maximumHeartbeatErrorMs=1000 * error, boundaryUnix=cut_unix,
                      boundaryUptime=cut, publications=[{k: r[k] for k in ANCHOR} for r in publications])
        if frames is not None:
            if before_play is not None or any(row["event"] == "deferred_play_scheduled" for row in rows):
                require(before_play is not None, "Missing pre-playback reference frame")
                result["deferredSeconds"] = check_preplay(rows, before_play, window[0])
            require(not round_trip or arm == "baseline", "Round trip requires one uninterrupted baseline")
            require(type(late_entry) is bool and (not late_entry or arm in ("seek", *SPEEDS)),
                    "Late entry requires a scheduled seek or speed change")
            late_rate = late_entry and arm in SPEEDS
            result["lateEntrySingleReference"] = late_entry and not late_rate
            if late_rate:
                result["lateRateEntry"] = True
            result["brackets"] = check_frames(frames, beats, cut_unix, round_trip, late_entry, late_rate)
            result["frameTimingPassed"] = True
    except (ValueError, KeyError, TypeError, IndexError, OverflowError) as error:
        result["errors"].append(str(error))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("journal", type=Path)
    parser.add_argument("--manifest", type=Path, help="Match the capture run and check all frame intervals")
    parser.add_argument("--run-id", help="Explicit run selection from an appended private Watch journal")
    parser.add_argument("--arm", choices=ACTIONS)
    args = parser.parse_args(argv)
    try:
        rows = [json.loads(line) for line in args.journal.read_bytes().splitlines()]
        if args.manifest:
            require(not args.run_id and not args.arm, "The manifest supplies the run ID and arm")
            plan = json.loads(args.manifest.read_text())
            result = analyze(rows, plan["arm"], plan["sourceRunID"], plan["frames"],
                             explicit_state=plan.get("explicitPlaybackState"), round_trip=plan.get("roundTrip"),
                             seek_target=plan.get("seekTargetSeconds"), late_entry=plan.get("lateEntry", False),
                             before_play=plan.get("beforePlay"))
        else:
            require(args.run_id and args.arm, "Provide a manifest or both --run-id and --arm")
            indices = [i for i, r in enumerate(rows) if r.get("runID") == args.run_id]
            require(indices, "Selected run not found")
            result = analyze(rows[indices[0]:indices[-1] + 1], args.arm, args.run_id)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, allow_nan=False))
    return 2 if result["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
