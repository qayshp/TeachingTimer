# SPDX-License-Identifier: MPL-2.0
"""Recognize a few Simulator log observations. Private labels can disappear or change."""
import json
import math
from pathlib import Path
import re

BUNDLE = "net.qays.TeachingTimer.WatchAudioProbe"
PREDICATE = (
    '(process == "WatchAudioProbe" AND eventMessage CONTAINS "identical nowPlayingInfo") OR '
    '((process == "NanoNowPlaying" OR process == "NanoNowPlayingViewService" OR process == "mediaremoted") '
    f'AND eventMessage CONTAINS "{BUNDLE}" '
    'AND (eventMessage CONTAINS "DurationSnapshot" OR eventMessage CONTAINS "playbackState ="))'
)


def observations(log, source_pid):
    """Extract only matched fixture evidence. Never treat missing entries as a negative result."""
    results = []
    for line in log.splitlines():
        event = json.loads(line)
        message = event.get("eventMessage", "")
        process = Path(event.get("processImagePath", "")).name
        if not message or not event.get("timestamp"):
            continue
        row = {"timestamp": event["timestamp"], "process": process}
        if process == "WatchAudioProbe" and event.get("processID") == source_pid:
            if "Setting identical nowPlayingInfo, skipping update" in message:
                results.append(dict(row, observation="identical_update_skipped"))
        elif process == "mediaremoted" and f"{BUNDLE} ({source_pid})" in message:
            item = re.search(r"watch-local-silent-pcm-180/Silent Watch PCM/CalculatedPlaybackPosition: "
                             r"([0-9.]+)/PlaybackRate: ([0-9.]+)>", message)
            state = re.search(r"playbackState = (\w+);", message)
            if item and state:
                results.append(dict(row, observation="daemon_item", state=state[1],
                                    calculatedPosition=float(item[1]), itemRate=float(item[2])))
        elif process in ("NanoNowPlaying", "NanoNowPlayingViewService"):
            if f"bundleID[MR]={BUNDLE} pid[MR]={source_pid} " not in message or "title: Silent Watch PCM," not in message:
                continue
            state = re.search(r"state: (\w+), rate:", message)
            snapshot = re.search(r"duration: 180(?:\.0+)?, elapsedDuration: ([0-9.]+), rate: ([0-9.]+),", message)
            if state and snapshot:
                results.append(dict(row, observation="view_response", state=state[1],
                                    elapsed=float(snapshot[1]), rate=float(snapshot[2])))
    return results


def collect(simctl, device, plan):
    """Use the launcher PID and time range, not an unscoped system log or a prior run."""
    pid = int(plan["sourceLaunch"].rsplit(":", 1)[1])
    start = math.floor(plan["launchUnix"])
    end = math.ceil(plan["frames"][-1]["endedUnix"])
    log = simctl("spawn", device, "log", "show", "--style", "ndjson",
                 "--start", f"@{start}", "--end", f"@{end}", "--predicate", PREDICATE)
    return observations(log, pid)
