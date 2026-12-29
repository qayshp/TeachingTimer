# Watch-local audio probe

This standalone Watch app plays a 180-second file of silent PCM audio and
publishes a single finite track, **Silent Watch PCM**, with
`MPNowPlayingInfoCenter`. It provides a source for comparing Apple’s standalone
Now Playing with the separate [bare Now Playing view](../now-playing-progress-probe/README.md)
while both observe the same uninterrupted, Watch-local playback.

See the [40 mm Simulator results](RESULTS.md) for the matched host
comparison, timing update, delivery control and seek measurements.

The December 2, 2026 physical measurements used an earlier build-2 prototype
of this fixture in its legacy, transitions-only mode. Builds 3 through 9 preserve
that default playback and publication path. It prepares the player after
activation and publishes on transitions and seeks. The one-second heartbeat
records actual player time separately from metadata. The fixture has no
Teaching Timer code.

## Build and run

Requires the selected Xcode and Python 3. The build helper requires a new
output directory and does not contact a device.

```sh
sh tools/watch-audio-probe/build.sh work/watch-audio-probe/simulator
sh tools/watch-audio-probe/build.sh work/watch-audio-probe/device device
```

The Simulator build is ad hoc signed. The device build is an unsigned
arm64 and arm64_32 Watch app. Before installing it on a physical Watch, use an
Apple Development identity and development profile that cover the bundle ID
`net.qays.TeachingTimer.WatchAudioProbe` and the target Watch. Embed the
matching profile and sign the app using its matching application and team
identifiers. Verify the signature before installation. The distinct bundle ID
keeps the fixture separate from Teaching Timer and Progress Probe.

Open **Silent Audio** and tap **Play**, or launch it with `--autoplay`.
The optional `--playback-limit-seconds N` pauses playback after 1–180 seconds,
with 180 as the default. The file itself never loops. Use **Stop** to reset
the playhead and release the audio session. The app requires an eligible
audio route. On supported Watch models the built-in speaker is eligible while
off the charger. [Apple Watch audio activation](https://developer.apple.com/documentation/avfaudio/avaudiosession/activate(options:completionhandler:))

## One update during steady playback

Use a fresh source process for each [comparison](../../docs/MEDIA_DIAGNOSTICS_2026-12-29.md#one-update-during-steady-playback).
For example, launch with `--autoplay --progress-arm single --playback-limit-seconds 65`.
Open the comparison view within the first few seconds. Leave it visible,
bright and undisturbed for at least 20 seconds before and after the event.
Use the same route, item and host across arms. The track remains 180 seconds
long and the limit uses elapsed time since Play, including in the seek arm.

| `--progress-arm` | Scheduled action relative to the initial play publication |
| --- | --- |
| `baseline` (default) | None. One publication until a transition or seek. |
| `single` | Republish the actual player position and rate once, without a seek. |
| `seek` | Set the player to 120 seconds by default and publish its actual resulting position once. |
| `queue` (Simulator build 5+) | Republish the actual position and rate once, adding queue index 0 and count 1. |
| `half` (Simulator build 8+) | Slow the player to 0.5× once. Publish the actual position and speed without seeking or pausing. |
| `fast` (Simulator build 9) | Raise the player speed to 1.5× once, with the same publication and checks. |

The first heartbeat at or after 30 seconds triggers the selected action.
After a pause, other publication, sampled endpoint change, lost playback,
large delay or implausible position the action is cancelled or skipped. Start
a new process for another attempt. Invalid or repeated arm selections block
setup. Judge timing from `scheduled_republish`, `scheduled_seek`,
`scheduled_queue`, `scheduled_half` or `scheduled_fast` in the journal.
The speed tests enable rate control before preparation. Check the recorded player rate and
actual position against each submitted timing anchor. See the
[matched speed comparison](../media-lab/README.md#change-the-playback-speed).

Each publication and subsequent sample carries its exact submitted
`lastMetadataPosition`, `lastMetadataRate`, `duration`, `trackID`, the anchor
`lastMetadataUptime` and `lastMetadataTimestampUnix`. These are source-side
times. Apple’s service may receive or render the update later or coalesce it.
Compare each actual heartbeat with the position predicted by that anchor
and uptime. `routeGeneration` increases when sampled output identifiers
change, including swaps of the same port type. The identifiers stay in memory.
An intervening change can be missed between samples. Use `--trace-progress`
only in a separate Instruments comparison to emit publication and scene
signposts in the `Progress` category. Omit it for the unprofiled baseline.

## Compare native progress

1. Pause playback on the paired iPhone. Start the Watch fixture and check that
   its displayed player time advances, then leave it playing in the background.
2. Open Apple’s standalone Now Playing. Select the Watch and **Silent Watch
   PCM** if needed. Capture the ring twice, 20–30 seconds apart, with the same
   track playing.
3. Open the separate Progress Probe. Capture its ring twice, keeping the same
   source and avoiding seeks or pauses. Return to standalone Now Playing for
   a final reference if time permits, then stop the fixture.
4. Read `Documents/WatchAudioProbe.jsonl` from the fixture’s app data container.
   Across both observation windows, verify the same `runID` and route, an
   advancing `playerCurrentTime` with `playing: true`, and a constant
   `metadataPublishCount` in the baseline. Compare the captured ring positions separately.

An advancing standalone ring provides the reference for a comparison. Actual
player advancement alone cannot establish that either native view has a
working progress display. Keep the device journals and captures private.

## Capture and analyze on Simulator

Use the [newest compatible runtime](../../AGENTS.md#simulator-runtime-policy)
and a dedicated, already booted Watch Simulator. Resolve its exact UUID from
`xcrun simctl list devices available` and set `WATCH_SIMULATOR_UUID`. Run from
the checkout root. Install both standalone apps once. No paired phone is
needed for this local-source comparison.

```sh
sh tools/watch-audio-probe/build.sh work/ring-build-new/audio
sh tools/now-playing-progress-probe/build.sh work/ring-build-new/bare
xcrun simctl install "$WATCH_SIMULATOR_UUID" work/ring-build-new/audio/WatchAudioProbe.app
xcrun simctl install "$WATCH_SIMULATOR_UUID" work/ring-build-new/bare/NowPlayingProgressProbe.app
python3 tools/watch-audio-probe/observe.py --simulator "$WATCH_SIMULATOR_UUID" \
    --output work/ring-plan-new --host bare --arm baseline
```

The last command writes a plan without querying any device. Use a fresh
directory for every capture. Keep this Watch free of other input, including
accessibility queries, during the roughly one-minute run. For a complete
comparison, run serially.

```sh
for arm in baseline single seek; do
    for host in bare system; do
        python3 tools/watch-audio-probe/observe.py --simulator "$WATCH_SIMULATOR_UUID" \
            --output "work/ring-new/$host-$arm" --host "$host" --arm "$arm" --execute || break 2
    done
done
```

For the second comparison, add `--explicit-playback-state --sparse-frames`
to each `observe.py` command and change the output root. This is a
**Simulator-only diagnostic** in build 4. The source explicitly assigns
`MPNowPlayingInfoCenter.default().playbackState = .playing` just after
publishing at Play. It makes **no state assignment** on the scheduled
republish or seek. Check `playbackStateWriteCount` stays at 1. Without
the flag the Simulator fixture makes no such assignment. The state code
is compiled out of the device app. Apple lists [playbackState](https://developer.apple.com/documentation/mediaplayer/mpnowplayinginfocenter/playbackstate)
as available on watchOS but describes its effect only for macOS. Recheck
actual behavior on every runtime. No production app uses this control.

When the equivalent timing update is skipped, run a **separate** comparison
with `--arm queue --explicit-playback-state` in both hosts. Check that
`lastQueueCount` and `lastQueueIndex` appear only after the second publication.
The queue description changes while the track, route, title, player, state
write count and item identifier stay the same. Look for a corresponding
service response as well as pixel changes. This tests the combined metadata
event. It cannot isolate elapsed time alone.

To hold the actual source process, item, playback and output constant,
run a separate baseline with three visits. This example opens standalone
Now Playing, then the bare view, then standalone again. Start with
`--host bare` for the reverse order. Each visit requests three frames over
23 seconds. Check the requested host visually at every visit. Any extra
metadata publication, seek, route change or incomplete window invalidates
the comparison.

```sh
python3 tools/watch-audio-probe/observe.py --simulator "$WATCH_SIMULATOR_UUID" \
    --host system --arm baseline --round-trip --explicit-playback-state \
    --output work/ring-round-trip-new --execute
```

The runner verifies the installed 180-second zero PCM and booted Watch
before launching a fresh silent source. It opens the bare probe or Apple’s
standalone app, records 12 PNGs from +4 to +58 seconds by default, then terminates
only the source. It never boots, installs or contacts hardware. For a
lower capture load use `--sparse-frames` to request six frames at +4,
+14, +27, +33, +43 and +58 seconds. Record this choice before the trial.
Both schedules use the same timing requirements. Use the optional
`--trace-progress` for a separate instrumented run. Check the frame
contents even when both timing checks pass. The Simulator can show a Play
triangle while the source advances.

`manifest.json` records build fingerprints, source run ID, arm, requested
and actual screenshot intervals, cleanup, and independent analysis. The
newly appended `journal.jsonl` records the source. Recompute offline, or
check one run from an exported physical journal without screenshots.

```sh
trial=work/ring-new/bare-single
python3 tools/watch-audio-probe/progress_analysis.py "$trial/journal.jsonl" \
    --manifest "$trial/manifest.json"
python3 tools/watch-audio-probe/progress_analysis.py work/WatchAudioProbe.jsonl \
    --run-id "$SOURCE_RUN_ID" --arm single
python3 -m unittest Tests/test_watch_audio_observe.py
```

- **Player.** Require a continuous run, unchanged sampled output, active
  playback, advancing heartbeats, gaps of at most two seconds, the expected
  publications and no other interventions. Reject samples more than 250 ms
  from their source clock prediction. The tolerance is a diagnostic guard
  for this fixture, unrelated to native rendering latency.
- **Capture timing.** Bracket each entire screenshot request with actual
  heartbeats from a single publication. Reject captures over three seconds
  or spanning the event. Require at least 20 seconds between the end of
  the first and start of the last capture on each side. The baseline uses
  +30 seconds as a comparison boundary. Repeat rejected trials in new folders.
- **Service.** After capture, the runner checks this Simulator’s time-bounded
  logs for skipped identical updates, daemon item rate/state and matching
  display responses. It keeps only selected fields for the fixture and
  process. These private diagnostic messages can change, disappear or
  include an inactive service. Empty results prove nothing about delivery.
- **Display.** Confirm the requested host, title, Play versus Pause and ring
  movement separately. A seek that moves the arc establishes response to
  a discontinuity. A skipped single update cannot test whether receiving
  one restarts continuous motion. Keep raw evidence under ignored `work/`.

### Vary the seek distance

Build 6 also accepts `--seek-target-seconds 10`, `60` or `120` for the
Simulator seek arm. Keep the direction and size of each discontinuity
separate. Compare the arc with the absolute target and with the starting
arc plus the change in player time. In this 180-second fixture one second
corresponds to 2°. A backward seek may expose a lower bound at zero.
The analyzer permits a backward step only across the single scheduled
10-second target, still requiring forward motion between all other samples.

```sh
for target in 60 10; do
    python3 tools/watch-audio-probe/observe.py --simulator "$WATCH_SIMULATOR_UUID" \
        --host bare --arm seek --seek-target-seconds "$target" --explicit-playback-state \
        --sparse-frames --output "work/ring-target-new/bare-$target" --execute || break
done
python3 tools/watch-audio-probe/observe.py --simulator "$WATCH_SIMULATOR_UUID" \
    --host bare --arm seek --seek-target-seconds 10 --explicit-playback-state \
    --late-entry --output work/ring-target-new/bare-late-10 --execute
```

For a matched standalone reference use `--host system` and a fresh output
directory. The **late entry** profile requests the host at +24 seconds
and captures at +27, +33, +43 and +58 seconds. It tests the first position
after attaching to existing playback. Its single pre-event reference
cannot establish a prior stall. It has a separate label in the report
and retains the full 20-second post-event timing requirement.

### Repeat the speed change without UI testing

Use player build 9. With `--arm fast` or `--arm half`, `--late-entry`
requests the host at +14 seconds. This leaves enough time for the initial
ring to show a backward change without being clipped to zero. Capture
three pre-change positions at +17, +22 and +27 s, then +35, +46 and +58 s.
The three reference frames must span at least six seconds before the change.
The shorter reference tests position only. Keep the full 20-second
post-change window. There is no accessibility poll, test runner or host
timer in this comparison.

```sh
for host in bare system
do
    python3 tools/watch-audio-probe/observe.py --simulator "$WATCH_SIMULATOR_UUID" \
        --host "$host" --arm fast --explicit-playback-state \
        --late-entry --output "work/ring-speed-new/$host" --execute || break
done
```

Use the [offline review](../media-lab/README.md#automated-review) for each
folder and check the screenshots. Require a verified rate change, advancing
player positions and unchanged output. A shrinking ring after speeding up
is the discriminating observation. Treat a missing arc as unscored. Compare
with the steadily advancing standalone app before attributing a difference
to the embedded host.

### Start playback with the host already open

Build 7 adds `--defer-play` for a separate Simulator baseline. Check the
selected host in `before-play.png` and again after playback begins. The
runner opens the host once, before Play, with no relaunch at the transition.
It requests a screenshot three seconds after scheduling and then uses the
six-frame schedule relative to actual playback. The source waits eight
seconds before requesting its normal audio activation. It skips a late
start after ten seconds. There is no extra background runtime.

```sh
python3 tools/watch-audio-probe/observe.py --simulator "$WATCH_SIMULATOR_UUID" \
    --host bare --defer-play --explicit-playback-state \
    --output work/ring-before-play-new --execute
```

Compare with `--host system` in a different directory. Require the
pre-playback image to finish before `deferred_play_attempt`, then check
the source, service observations and visible controls independently.
If the journal stops after `deferred_play_scheduled`, check the scene and
Simulator process logs for suspension. A missing attempt or rejected audio
activation cannot establish anything about native progress.
