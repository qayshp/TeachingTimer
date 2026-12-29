# Reading Watch controls without turning the Crown

These tools run outside Session Clock. For the hypotheses see
[volume and progress diagnostics](../../docs/MEDIA_DIAGNOSTICS_2026-12-29.md).
Use one owner per Simulator, one owner for the physical pair. Keep full screenshots,
accessibility attachments, traces and device identifiers in ignored `work/`.

## Accessible progress and volume

Use the latest available compatible Xcode and a disposable, booted watchOS
Simulator. Check the runtime, device name and pairing first. The read-only
observations use XCTest, which launches and replaces the test processes and
can affect timing. Compare with the [unprofiled player runs](../watch-audio-probe/README.md).
Start with the three **probe** apps below. The runner requires unique output
paths under `work/` and rejects physical and iPhone destinations.

```sh
xcodebuild -version
xcrun simctl list runtimes available
xcrun simctl list devices booted
# Set WATCH to one booted test Watch UUID from that list.
sh tools/watch-audio-probe/build.sh work/samples/audio
sh tools/now-playing-progress-probe/build.sh work/samples/bare
sh tools/native-volume-probe/build.sh work/samples/volume
xcrun simctl install "$WATCH" work/samples/audio/WatchAudioProbe.app
xcrun simctl install "$WATCH" work/samples/bare/NowPlayingProgressProbe.app
xcrun simctl install "$WATCH" work/samples/volume/NativeVolumeProbe.app
for arm in volume seek playing system playing-seek system-seek playing-single late-seek system-late-seek
do
    python3 tools/media-lab/snapshots.py --simulator "$WATCH" --arm "$arm" \
        --output "work/samples/run-$arm" || break
done
```

- **volume** samples the retained native widget without input. Inspect the
  screenshot and numeric entries with their bounds. An absent numeric value
  cannot clear a control of stale state.
- **seek** uses the silent source's ordinary Simulator behavior. The other
  media tests set the *fixture's* playback state to playing once. **playing**
  and **system** compare a bare embedded page with standalone Now Playing.
  The **-seek** controls jump to 120 s at about 30 s of source playback.
  **playing-single** republishes genuine timing once without seeking.
  **late-seek** and **system-late-seek** open the host 14 seconds later.
  Compare the jump with both the player's new absolute position and the earlier
  displayed position plus the size of the seek. These two arms test offsets.
  They record a shorter pre-seek span (at least six seconds) and require at
  least 20 seconds afterwards. Their separate `offsetBrackets` come from actual
  heartbeats and cannot substitute for the two-window motion check.
- Match the visible test item and transport in each capture. A **Play** icon
  with the source advancing is a separate paused-presentation case. A **Pause**
  icon plus an advancing reference is needed to interpret a stall. If the
  standalone app lands on the source picker, discard that comparison.
- The runner builds a Simulator-only test project in a temporary directory
  from the [Watch checks template](../watch-face-checks/WatchFaceChecks.xcodeproj/project.pbxproj).
  The test records the snapshot interval followed immediately by the screen
  capture. Inspect `samples.json` for timing, button percentages when exposed,
  and independent source brackets. A passing XCTest alone says nothing about
  progress correctness. Normal motion checks reject missing heartbeats,
  intervals across the seek and less than 20 s of coverage on either side.
  Incomplete output stays private for investigation. A normal run stops the
  silent player. Its 65 s playback limit also bounds interrupted tests.

## Host comparisons

Run the same command with `--arm tick` (one-second color changes next to
the native view), `remount` (one identity change after 28 seconds) or `trace`
(lifecycle signposts). Check the color marker independently of the arc.
The first two require [Progress Probe build 3](../now-playing-progress-probe/README.md).
Keep a normal `playing` test for comparison. A signpost identifies only
activity in the host, with no visibility into the native service's animation.

Optional `teaching` runs the unchanged Debug teaching app on a **disposable**
Simulator. This launch can create app state. Keep physical devices and
existing teaching installs outside this test. Install the audio fixture as above.

```sh
xcodebuild -project TeachingTimer.xcodeproj -scheme TeachingTimer -configuration Debug \
    -destination 'generic/platform=watchOS Simulator' -derivedDataPath work/app/DerivedData \
    CODE_SIGN_IDENTITY=- DEVELOPMENT_TEAM= build
xcrun simctl install "$WATCH" work/app/DerivedData/Build/Products/Debug-watchsimulator/TeachingTimer.app
python3 tools/media-lab/snapshots.py --arm teaching --simulator "$WATCH" --output work/samples/teaching
```

The test uses the existing `--show-now-playing` debug entry point.
It measures the selected page while bright. User-driven swipes, wake and
Crown response need separate tests.

## Ring pixels

Build the macOS reader from the repository root. Use only original-sized,
manually reviewed frames with the matching geometry. Recalibrate for other
sizes, scaling, display settings or layouts.

```sh
mkdir -p work/analysis
xcrun swiftc -swift-version 5 -strict-concurrency=complete -warnings-as-errors -O \
    tools/media-lab/RingPixels.swift -o work/analysis/ring
work/analysis/ring se44 work/samples/run-playing/frame-*.png
```

| Profile | Pixels | Center from top left | Inner to outer radius |
| --- | --- | --- | --- |
| se40 | 324 × 394 | 162, 344.5 | 34–41 |
| se44 | 368 × 448 | 184.5, 389 | 38–46 |
| hub40 | 482 × 678, compact window without shadow | 241, 475.5 | 31–38 |

The reader counts exact RGBA differences from the previous frame in the
annulus, estimates the clockwise endpoint of a bright arc from the top
(all color channels above 200), and checks the shape of the middle button.
It rejects wrong dimensions. A rounded cap extends the angle a few degrees.
An absent or disconnected arc has no estimated angle. A background change
can change pixels without advancing the arc. A constant ring can accompany
a frozen capture. Check the source, capture timestamps, clock and reference
before interpreting any measurement. Do not infer an audio level or an
audible output from these measurements.
