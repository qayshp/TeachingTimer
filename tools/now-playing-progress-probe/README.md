# Now Playing progress probe

This separate watchOS app (`net.qays.TeachingTimer.NowPlayingProgressProbe`)
puts one Apple `NowPlayingView` in a `WindowGroup`. It lets us test whether
the progress ring can stall in a minimal third-party app. Apple owns
the display and transport controls.

Build 2 adds an optional `--trace-progress` launch argument. With that argument
only, the probe emits appearance, disappearance, scene and reduced-luminance
signposts in the `Progress` category under its bundle ID. Compare a normal
launch first. These markers describe the host, and cannot establish which
updates reached Apple's service or what it drew. The separate
[silent fixture](../watch-audio-probe/README.md#one-update-during-steady-playback)
can mark its own metadata publications in the same Instruments capture.

Build 3 includes two **Simulator-only** host tests. With `--lab-tick` a dot
changes color once a second for a minute, with the native view retaining its
identity. With `--lab-remount` the dot changes once after 28 seconds and
the native view gets a new identity. Neither option commands the player.
The default launch is still a bare native view. Use the [timed capture
runner](../media-lab/README.md#host-comparisons) for a matched source.

## Build

Build and open it in an already booted compatible Watch Simulator.

```sh
sh tools/now-playing-progress-probe/build.sh work/now-playing-progress-probe/simulator
xcrun simctl install SIMULATOR_UUID work/now-playing-progress-probe/simulator/NowPlayingProgressProbe.app
xcrun simctl launch SIMULATOR_UUID net.qays.TeachingTimer.NowPlayingProgressProbe
```

Simulator installation checks that the native view can load. The paired
Simulator media-discovery limitation is tracked separately in
[#6](https://github.com/qayshp/TeachingTimer/issues/6).

```sh
sh tools/now-playing-progress-probe/build.sh work/now-playing-progress-probe/device device
```

The device command produces an unsigned universal Watch app. A registered
bundle ID, an appropriate development provisioning profile, and development
signing are required for hardware installation. The probe's distinct ID
keeps its installation separate from Session Clock.

The [November 19 hardware comparison](../../docs/MEDIA_PROGRESS_INCIDENT_2026-11-19.md) records the original observations and matched standalone control.
The [Watch-local comparison](../../docs/MEDIA_PROGRESS_INCIDENT_2026-11-19.md#december-2-follow-up-with-watch-local-playback)
also reproduces the stall on hardware using the [silent Watch audio fixture](../watch-audio-probe/README.md).

## Compare on a paired Watch and iPhone

1. On iPhone, start one track long enough for all three observations. Keep the
   playback app, track, and output route the same. Pause or seek only after
   all observations are complete.
2. Open Apple's standalone Now Playing on the Watch and select the iPhone
   source if needed. With the display awake, record the Watch ring and iPhone
   elapsed time on entry and again 20–30 seconds later.
3. Open Progress Probe and repeat with the native view filling the screen.
4. Open Teaching Timer, swipe to its media page, and repeat once more.
5. Record the three pairs of observations, wall-clock capture times, Watch and
   iPhone OS versions, Teaching Timer build, and playback route. Keep capture
   images and device details private until reviewed for sharing.

Count a stall only when the iPhone advances on the same track over the full
interval and the visible Watch ring stays fixed. A stall in the probe while
Apple's app advances would give Apple a minimal third-party reproduction. A
stall limited to Teaching Timer would direct further investigation to its
view hierarchy or lifecycle.
