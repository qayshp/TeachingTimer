# Historical experiment sources

Recovered December 29, 2026. This is a read-only record of earlier probes,
including rejected trials. Use the [experiment index](https://github.com/qayshp/TeachingTimer/blob/main/docs/DIAGNOSTIC_TOOLING.md)
for maintained replacements and the procedure to export a fresh copy.
**Do not deploy this snapshot.** Old projects can reuse a bundle identifier,
start playback, change an output or wait indefinitely. Prepare disposable
copies and use the current supervised test plan before any device work.
No recorded audio, private logs, authentication material or device IDs belong
in this set. Original instructions inside the samples are historical.

## Volume and focus

- `focus` contains two independent patches against `a75cacd`. Experiment 1
  keeps the control through a manual refresh. Experiment 2 keeps it across
  subsequent setups too. Apply only one per copy. Their result pairs start
  with `21284e3` for SharedClockPage and `11fad58` or `20682c5` for
  VolumeRefreshState. See the [Simulator investigation](https://github.com/qayshp/TeachingTimer/blob/main/docs/SIMULATOR_VOLUME_FOCUS.md).
- `focus-draft` is the earlier ten-file FocusedVolume project from December
  19, including the media reload policy. The [eight-file VolumeFocus exporter](https://github.com/qayshp/TeachingTimer/tree/main/tools/volume-focus-reproducer)
  is authoritative for the sample sent to Apple. Neither sample alone has
  established a physical mute.
- `volume-analysis/correlate.py` records the original December 4 investigation.
  It assumes local Pacific standard time, a specific day, a UTC journal and
  previously extracted compact log files in a private folder. It can print
  sensitive raw text. Its process matching and narrow time windows can miss
  other commands or assign a nearby event to the wrong gesture. Never publish
  the results. Compare [later evidence](https://github.com/qayshp/TeachingTimer/blob/main/docs/MEDIA_DIAGNOSTICS_2026-12-29.md)
  before interpreting a match.

## Playback, progress and timing

- `phone-discovery` holds the October 23 SimulatorMediaDiscovery sources.
  The old script expects a local tone.wav and has no modern playback limit.
  Prefer the maintained phone-audio-probe with its generated tone.
  `local-volume` is the original October 24 Watch-local tone fixture.
  Neither tests companion volume on a physical iPhone.
- `automatic-media` preserves the October 24 experimental ContentView.
  `media-recovery` contains the four October 26 alternative ContentViews
  from MediaRecoveryComparison.zip. Inspect one at a time. The delayed
  captures displayed Not Playing. The [October 28 correction](https://github.com/qayshp/TeachingTimer/blob/main/docs/APPLE_MEDIA_UPDATE_2026-10-28.md)
  supersedes the original ranking.
- `api-checks` contains four November SDK availability probes. Some calls
  may be unavailable. A type check cannot establish playback behavior.
- `bare-progress` preserves the original Watch Xcode project with its signing
  settings removed. Sources match `56229de`. The scheme is
  `NowPlayingProgressProbe`. `watch-local` holds the two December 2 versions
  of the local source. The second moved player preparation after activation.
  These Swift files are alternatives, never combined in the same target.
- `ring-controls` contains three earlier Simulator variants of the silent
  player at `0152968`. Substitute one file for WatchAudioProbe.swift in
  a disposable copy of tools/watch-audio-probe. The order variant registers
  remote commands later. The player variant uses AVPlayer. The state
  variant optionally sets playback state in Simulator. All three compiled
  on Xcode 27.3. No matched result was verified for the first two. One state
  run had 59 advancing heartbeats and Playing responses at 1x, but failed
  the screenshot timing check. Use the [accepted comparisons](https://github.com/qayshp/TeachingTimer/blob/main/tools/watch-audio-probe/RESULTS.md)
  for conclusions.
- `music-timing` preserves the small delayed-reply example. The maintained
  song-bridge/ClockChecks.swift regression covers the 2.75-second response.

## Clock and accessibility

- `hand-isolation` isolates the timeline anchor and drawing method.
  `hand-analysis` contains old, geometry-specific angle and pixel readers.
  `clock-boundary` preserves the raw run 3 source from the November 2
  FB25329087 comparison, the precision check, analyzer and replay. Compare
  the current timeline-clock-probe and Tests/WallClockDisplayChecks.swift.
- `accessibility` is the early Simulator button test. Its app identity and
  labels are historical. Use tools/watch-face-checks for current verification.

The source is covered by the repository's Mozilla Public License 2.0.
Files that lacked a source notice received an SPDX comment. The bare project
was reserialized without signing settings. No production code was changed.
