# SPDX-License-Identifier: MPL-2.0
"""Validate interrupted playback separately from the continuous progress experiment."""
from progress_analysis import ANCHOR, TRACK, check_frames, number, playing_window, require


def transport(rows, samples):
    """One observed Pause / Play cycle in an otherwise continuous silent source."""
    require(len(samples) == 7, "Missing transport samples")
    window = playing_window(rows, "baseline", rows[0]["runID"])
    pubs = [r for r in window if r["event"] == r.get("lastMetadataEvent")]
    require(len(pubs) == 3, "Expected exactly three publications")
    first, pause, play = pubs
    require(first["event"] == "launch_play" and pause["event"] in ("remote_pause", "remote_toggle_pause")
            and play["event"] in ("remote_play", "remote_toggle_play"), "Wrong transport events")
    require(first["route"] and first["lastMetadataPosition"] <= 0.25
            and abs(pause["playerCurrentTime"] - play["playerCurrentTime"]) <= 0.25,
            "Unexpected route or playback jump")
    expected_pause = first["lastMetadataPosition"] + pause["lastMetadataUptime"] - first["lastMetadataUptime"]
    require(abs(pause["playerCurrentTime"] - expected_pause) <= 0.25, "Elapsed time jumped on pause")
    changes = [r for r in window if r["event"] not in ("scene", "heartbeat")]
    require([r["event"] for r in changes] == [first["event"], pause["event"], "activation_requested",
                                                  "activation_result", "prepare_after_activation", play["event"]]
            and changes[2]["source"] == play["event"] and changes[3]["activated"] is True
            and changes[4]["prepared"] is True, "Unexpected events or failed activation")
    previous = None
    prepare_positions = []
    beats = []
    error = 0.0
    for row in window:
        require(all(number(row[k]) for k in ("timestampUnix", "uptime", "lastMetadataPosition",
                                              "playerCurrentTime", "lastMetadataTimestampUnix", "lastMetadataUptime")),
                "Invalid elapsed time")
        require(max(row["playerCurrentTime"], row["lastMetadataPosition"]) < 180, "Invalid player position")
        require(row["trackID"] == TRACK and row["duration"] == 180 and row["explicitPlaybackState"] is True
                and row["route"] == first["route"] and row["routeGeneration"] == first["routeGeneration"],
                "Wrong fixture or route changed")
        t = row["timestampUnix"]
        n = 1 + int(t >= pause["timestampUnix"]) + int(t >= play["timestampUnix"])
        running = n != 2
        require(row["metadataPublishCount"] == n and row["playbackStateWriteCount"] == n
                and all(row[k] == pubs[n - 1][k] for k in ANCHOR)
                and row["lastMetadataRate"] == int(running) and row["playing"] is running
                and row["reportedPlayingState"] is running, "State and event disagree")
        require(0 <= t - row["lastMetadataTimestampUnix"]
                and abs((t - first["timestampUnix"]) - (row["uptime"] - first["uptime"])) <= 0.25
                and (not previous or (t > previous["timestampUnix"] and row["uptime"] > previous["uptime"])),
                "Player clocks changed")
        if row is pubs[n - 1]:
            require(t - row["lastMetadataTimestampUnix"] <= 0.25
                    and 0 <= row["uptime"] - row["lastMetadataUptime"] <= 0.25, "Stale publication")
        predicted = row["lastMetadataPosition"] + row["lastMetadataRate"] * (row["uptime"] - row["lastMetadataUptime"])
        # The paused AVAudioPlayer can return zero during preparation. Preserve
        # that sample explicitly. Require continuity at resume and every beat.
        if not running and row["event"] == "prepare_after_activation":
            require(play["uptime"] - row["uptime"] <= 0.25 and
                    (row["playerCurrentTime"] == 0 or abs(predicted - row["playerCurrentTime"]) <= 0.25),
                    "Unexpected value while preparing to resume")
            prepare_positions.append(row["playerCurrentTime"])
        else:
            delta = abs(predicted - row["playerCurrentTime"])
            require(delta <= 0.25, "Player diverged from its metadata")
            if row["event"] == "heartbeat":
                error = max(error, delta)
        if row["event"] == "heartbeat":
            prior = beats[-1] if beats and beats[-1]["metadataPublishCount"] == n else pubs[n - 1]
            require(running and 0 < row["uptime"] - prior["uptime"] <= 2
                    and row["playerCurrentTime"] > prior["playerCurrentTime"], "Missing or stalled heartbeat")
            beats.append(row)
        if row is pause:
            require(beats and 0 < pause["uptime"] - beats[-1]["uptime"] <= 2, "Gap before pause")
        previous = row
    held = samples[3]
    require(pause["timestampUnix"] < held["started"] <= held["read"] <= held["ended"] < play["timestampUnix"]
            and held["ended"] - held["started"] <= 3 and held["pauseLabels"] == 0
            and held["playLabels"] >= 1, "Missing paused frame between remote commands")
    frames = [dict(file=f"frame-{i:03}.png", startedUnix=s["started"], endedUnix=s["ended"])
              for i, s in enumerate(samples) if i != 3]
    bounds = check_frames(frames, beats, pause["timestampUnix"])
    require([b["window"] for b in bounds] == ["before"] * 3 + ["after"] * 3, "Wrong sample order")
    return dict(playerGatePassed=True, errors=[], runID=first["runID"], arm="transport", brackets=bounds,
                pauseSeconds=play["lastMetadataUptime"] - pause["lastMetadataUptime"],
                preparePositions=prepare_positions, pauseAt=pause["playerCurrentTime"], maximumHeartbeatErrorMs=1000 * error)
