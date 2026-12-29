# Reading Watch controls without turning the Crown

Start with [results and limitations](RESULTS.md). For a self-contained
comparison in about 90 seconds, use the [portable source package](../progress-reproducer/README.md).
The instruments live outside Session Clock. For the hypotheses see
[volume and progress diagnostics](../../docs/MEDIA_DIAGNOSTICS_2026-12-29.md).
Use one owner per Simulator, one owner for the physical pair. Keep full screenshots,
accessibility attachments, traces and device identifiers in ignored `work/`.

## Accessible progress and volume

Use the latest available compatible Xcode and a disposable, booted watchOS
Simulator. Check the runtime, device name and pairing first. The baseline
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
  least 20 seconds afterwards. Their separate source brackets come from actual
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

## Pause and resume

Only on a disposable Watch Simulator, with the silent source installed, run
`controls` (bare), `system-controls` (standalone) and `teaching-controls`
(Debug teaching page). Unlike the passive observations these actions tap
Pause once, then Play once. They check the known title and a unique, hittable
transport button before either tap. They require the corresponding remote
commands in the **fixture journal**, plus a paused frame bracketed by those
commands. A resume restarts the source's 65-second upper bound. No physical
route, system volume or Crown input is needed.

Compare `delayed-controls` and `longer-controls` with `system-longer-controls`.
All three delay opening by 14 seconds. The latter two request an extra seven
seconds on pause. Use the *measured* pause interval from the two publications.
Compare displayed progress on resume with live elapsed time and with the
earlier displayed time minus the pause, bounded at zero. Treat the paused
position separately. The fixture can transiently read zero at prepare while
paused. The checker records that sample and requires continuity across the
pause and resume publications and subsequent heartbeats.

```sh
for arm in controls system-controls delayed-controls longer-controls system-longer-controls
do
    python3 tools/media-lab/snapshots.py --simulator "$WATCH" --arm "$arm" \
        --output "work/samples/run-$arm" || break
done
```

## Change the playback speed

With Silent Audio build 9 on a disposable Watch Simulator, run the following
after the baseline. This changes the speed of silent PCM only. It issues no
seek, Pause, track change or extra playback-state write.

```sh
for arm in half system-half late-half late-fast system-late-fast
do
    python3 tools/media-lab/snapshots.py --simulator "$WATCH" --arm "$arm" \
        --output "work/samples/run-$arm" || break
done
```

At about 30 seconds of 1× playback the source changes to 0.5× or 1.5×. Check elapsed
positions against the actual player and speed on both sides. Use the same
20-second observation span after the change. Expect half or one and a half
times the original arc motion. Late arms shorten only the first interval,
just like `late-seek`. The optional `teaching-late-fast` arm also requires
the [Debug teaching app](#host-comparisons) on a disposable Simulator.

The fixed-time prediction uses only the **preceding** stationary percentage
and the two player publications. Infer the time that would yield that first
percentage, then evaluate the second publication at the same time. At 1×
followed by 0.5× this is roughly halfway from the old visible percentage to
the new anchor. For a 180-second track and an initial reading of 1%, predict
about 9% after the speed change. Starting from 9%, predict about 13%.
The same predictions follow from simply moving halfway toward the new
anchor. Test **1.5×** from a later entry to tell them apart. At 9%, a
fixed time predicts a backward jump to about 5%, halfway gives about 13%,
and the new anchor is close to 17%. Compare all later readings and the
live position. A tolerance of 1.5 percentage points
covers whole-percent readings and timing. A match cannot identify Apple's
internal implementation.

For a [repeat without XCTest](../watch-audio-probe/README.md#repeat-the-speed-change-without-ui-testing),
compare stable arcs on both sides of a rate change. Without an accessible
percentage the review reports the signed change in degrees and direction
only. A change of eight degrees or less is inconclusive. A moving reference
or missing arc cannot supply a fixed-time prediction.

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

## Automated review

Review one finished `snapshots.py` media directory or one completed
[unprofiled comparison](../watch-audio-probe/RESULTS.md) with the explicit
playing-state option. Leave original attachments and manifests in place.
Use the existing two-scale CPU text reader with English labels.

```sh
xcrun swiftc -O -warnings-as-errors tools/simulator-regression/ScreenText.swift -o work/analysis/read-text
python3 tools/media-lab/review_progress.py --profile se44 --ring work/analysis/ring \
    --text work/analysis/read-text work/samples/run-playing
python3 -m unittest discover -s Tests -p 'test_media_lab_*.py'
```

This rechecks the journal, capture intervals, original XCTest attachments
where present, known item and artist, transport shape, arc continuity and
any accessible percentages. Nonzero exit means unscored. A missing arc
alone cannot establish zero. The combination of no bright pixels and an
independent 0% button reading is reported without assigning an angle.

Read each segment and both comparison hosts. The review requires a
monotonic arc consistent with **both** measured positions and travel for
`tracks_source`. It allows eight degrees for caps, rounding and capture
skew. `stationary` permits a two-degree spread. `identicalRingPixels`
reports an exact measurement separately. Short intervals count only for
position. Check the pictures as well. Samples cannot rule out motion between
frames or determine the internal cause.

The seek check compares the first jump against three predictions. These are the
new published position, the actual position at the first later capture,
and the old displayed position plus the source correction. The transport
check compares the first jump with zero change, the earlier position minus pause
length and current source time. Multiple fits are inconclusive. An endpoint
clipped to zero cannot distinguish subtraction from resetting. Delayed trials
require the first measured source bracket to start between 14 and 23 seconds.
Ordinary starts require 1–9 seconds. Accept 3–7 seconds for a short pause and
10–14 seconds for a long pause. Never fit an interpretation by discarding a
failed control. The disposable Simulator runs remain opt-in. The ordinary
tool suite exercises the analysis using synthetic inputs.
