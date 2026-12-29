# Does the embedded Now Playing ring advance?

Compare the same uninterrupted local track in standalone Now Playing, a
SwiftUI app containing only `NowPlayingView()`, then standalone Now Playing
again. The host has no timer, refresh logic, media code or navigation.
In the baseline the player publishes one 180-second item at Play and records
`AVAudioPlayer.currentTime` once a second. The build creates zero-filled
PCM locally. No music, account, phone, project checkout or development
signing identity is needed.

## Build

Use a Mac with full Xcode selected, Python 3 and a compatible watchOS 26+
Simulator SDK and runtime. In a fresh extraction, run from `WatchProgress`
in a real directory without symlinks. These commands verify the sources
and build two ad hoc signed Simulator apps without contacting a device.

```sh
shasum -a 256 -c SHA256SUMS &&
sh tools/watch-audio-probe/build.sh work/audio &&
sh tools/now-playing-progress-probe/build.sh work/host
```

## Compare in about 90 seconds

Use a fresh, disposable Watch Simulator with the newest compatible runtime.
Boot it in Xcode or Simulator and wait until the watch face is ready.
Keep unrelated media, notifications and personal accounts off this Simulator.
The experiment activates an audio session, saves screenshots and checks
time-bounded Simulator logs for messages about the fixture.

```sh
xcodebuild -version
xcrun simctl list runtimes available
xcrun simctl list devices available
```

Set `WATCH` to the exact UUID of that **booted Watch**. Confirm the model and
runtime before installing. Do not use the generic `booted` alias. The two
installs replace any earlier copies of these probes on the chosen Simulator.

```sh
WATCH='REPLACE_WITH_WATCH_SIMULATOR_UUID'
xcrun simctl install "$WATCH" work/audio/WatchAudioProbe.app &&
xcrun simctl install "$WATCH" work/host/NowPlayingProgressProbe.app &&
python3 tools/watch-audio-probe/observe.py --simulator "$WATCH" \
  --host system --arm baseline --round-trip --explicit-playback-state \
  --output work/comparison --execute
```

Leave the Simulator awake and untouched. The player writes `.playing` once
as a Simulator diagnostic, with no further metadata updates during the
comparison. The runner checks for an exact booted Watch, installed apps and
intact silent file before playback. It requests nine screenshots and tries
to terminate the source after the last one. The player also has a 96-second
playback limit. If cleanup fails, stop Silent Audio in the disposable
Simulator. Repeat captures in a new output directory.

## Read the result

Require `passedSourceTimingAndCleanup` in the command output and
`analysis.centerReportedPlayingThroughout` in `work/comparison/manifest.json`
to be true. Inspect all nine `frame-*.png` files there. Confirm the expected
host, **Silent Watch PCM**, **Local Watch fixture** and a Pause control in
each frame. Reject interruptions, ambiguous screens or missing controls.

| Files | Requested seconds from Play | Expected host |
| --- | --- | --- |
| 000–002 | 4, 14, 27 | Standalone Now Playing |
| 003–005 | 35, 45, 58 | Embedded NowPlayingView |
| 006–008 | 66, 76, 89 | Standalone Now Playing |

Compare the bright arc around Pause **within each group**. Expect about
46 degrees of clockwise travel over 23 seconds in all three groups.
The symptom is a stationary middle arc while the player and both standalone
groups advance. Use `analysis.brackets` for actual player positions at each
capture. The player and timing checks cannot establish what was displayed.
A moving middle arc with valid controls is a useful non-reproduction.
A stalled standalone reference makes this comparison inconclusive.

To test order effects, repeat the capture command with `--host bare` and
`--output work/reverse`. Expect embedded, standalone, embedded. Keep screen
images, the player journal and the manifest private. Record the Xcode,
runtime build and model along with the result. The observation applies to
this Simulator setup and makes no claim about physical devices or cause.

## Optional speed check in about two more minutes

Run each host separately on the same booted Simulator. Keep the screen
awake. Use new output names if repeating. This time the player changes
the actual speed from 1× to 1.5× at about +30 s and publishes its new
position and rate. Playback continues on the same item without a seek.

```sh
for host in bare system
do
    python3 tools/watch-audio-probe/observe.py --simulator "$WATCH" \
        --host "$host" --arm fast --late-entry --explicit-playback-state \
        --output "work/speed-$host" --execute || break
done
```

Require the same source, timing, cleanup and visual checks in both
folders. Each run opens the host about 14 seconds after Play. Compare
the three frames before (+17, +22, +27 s) with the three after (+35,
+46, +58 s). The short first group gives a reference position. Expect
continuous forward motion and faster travel after the change. In the
observed failure the embedded arc **shrinks** after the speed change and
then remains stationary while standalone advances. Report the actual
direction in each host. A missing arc or interrupted source is inconclusive.

Source is provided under Mozilla Public License 2.0. See `LICENSE`.
