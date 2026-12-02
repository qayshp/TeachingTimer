# Watch-local audio probe

This standalone Watch app plays a 180-second file of silent PCM audio and
publishes a single finite track, **Silent Watch PCM**, with
`MPNowPlayingInfoCenter`. It provides a source for comparing Apple’s standalone
Now Playing with the separate [bare Now Playing view](../now-playing-progress-probe/README.md)
while both observe the same uninterrupted, Watch-local playback.

The December 2, 2026 physical measurements used an earlier build-2 prototype
of this fixture in its legacy, transitions-only mode. This version preserves
that playback and publication path. It prepares the player after the audio
session activates and publishes playback metadata only at playback transitions
and on seek. A one-second heartbeat records the actual player time without
writing metadata to the system. The fixture has no Teaching Timer code.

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
   `metadataPublishCount`. Compare the captured ring positions separately.

An advancing standalone ring provides the reference for a comparison. Actual
player advancement alone cannot establish that either native view has a
working progress display. Keep the device journals and captures private.
