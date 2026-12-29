# Watch-local audio probe

This standalone Watch app plays a 180-second file of silent PCM audio and
publishes a single finite track, **Silent Watch PCM**, with
`MPNowPlayingInfoCenter`. It provides a source for comparing Apple’s standalone
Now Playing with the separate [bare Now Playing view](../now-playing-progress-probe/README.md)
while both observe the same uninterrupted, Watch-local playback.

The December 2, 2026 physical measurements used an earlier build-2 prototype
of this fixture in its legacy, transitions-only mode. Build 3 preserves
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
| `seek` | Set the player to 120 seconds and publish its actual resulting position once. |

The first heartbeat at or after 30 seconds triggers the selected action.
After a pause, other publication, sampled endpoint change, lost playback,
large delay or implausible position the action is cancelled or skipped. Start
a new process for another attempt. Invalid or repeated arm selections block
setup. Judge timing from `scheduled_republish` or `scheduled_seek` in the journal.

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
