# Song Bridge

Development-only test for [an optional estimate on the clock](../../docs/MEDIA_DIAGNOSTICS_2026-12-29.md#diagnostic-tools-and-release-choices).
The teaching app, its media controls and its saved state are independent.

## Timing model

Run the model and synthetic tests from the repository root.

```sh
python3 -m unittest discover -s Tests -p 'test_song_bridge*.py' -v
```

[SongClock](SongClock.swift) uses separate monotonic time origins on the two
devices. A Watch request carries a version and a sequence number. The iPhone
answers with the same request, its app phase, source, read time, status and
optional timing (duration, position, rate). This requires a fresh read after
each request. A fresh reply alone cannot establish that MusicKit's underlying
player data is current.

The Watch requires two advancing readings for the same source and duration
at normal speed. It checks the phone's elapsed interval against the possible
interval between reads, allowing 50 ms of timing error and 200 ms of position
error. These are experimental thresholds. A small seek within that tolerance
can escape detection. A player or queue change that produces the same timing
without a change signal is indistinguishable.

Reject a round trip of 800 ms or longer. Age is bounded from the Watch's send
time, including transit. Hide at 1.8 s, on a failed request, at a discontinuity,
when inactive or offline, or as soon as the song could have ended. Estimate
seconds using the midpoint of the round trip, rounded up. Highlight the final
ten seconds only once even the latest possible read implies ten or fewer.
[Checks](ClockChecks.swift) exercise these rules locally without player access.

## Build and operate

From the repository root with Xcode selected, build the iOS app with the
embedded independent Watch app. The project has no product dependency.

```sh
xcodebuild -project tools/song-bridge/SongBridge.xcodeproj -scheme SongBridge \
    -configuration Debug -destination 'generic/platform=iOS Simulator' \
    -derivedDataPath work/SongBridge ARCHS="$(uname -m)" \
    CODE_SIGN_IDENTITY=- DEVELOPMENT_TEAM= build
```

The result is `work/SongBridge/Build/Products/Debug-iphonesimulator/SongBridge.app`
and its `Watch/SongFace.app`. For an unsigned device build, substitute
`generic/platform=iOS`, omit `ARCHS` and replace `CODE_SIGN_IDENTITY=-` with
`CODE_SIGNING_ALLOWED=NO`. Use separate development signing, authorized hardware
and the [supervised plan](../../docs/PHYSICAL_MEDIA_TEST_PLAN.md) for device
tests. Never replace the teaching build. The probe IDs are `net.qays.SongBridge`
and `net.qays.SongBridge.watchkitapp`.

Open both apps. The phone starts a silent 45-second test with no media session.
Restart it or use the pause, seek and unknown controls on the phone. An active
Watch polls once per second for up to 90 iterations per attempt. Leaving the
Watch app clears the estimate. The time of day comes from the Watch. The
estimate, when present, is labeled by source. The final ten use both color and
text. These are diagnostic rates, with no claim about power or class-length use.

The Watch initiates [live requests](https://developer.apple.com/documentation/watchconnectivity/wcsession/sendmessagedata%28_%3Areplyhandler%3Aerrorhandler%3A%29)
only on an activated, reachable session. Installation status is logged separately.
A background iOS reply can be measured from its recorded phase. This cannot
prove the phone is locked. Test lock separately against a supervised physical
reference, including elapsed time after locking and before the next request.
A fresh launch loses all opt-ins and begins a distinct silent test.

## Optional phone observations

- On an authorized physical phone, **Allow Apple Music timing** requests
  [MusicKit permission](https://developer.apple.com/documentation/musickit/musicauthorization)
  for this app. The read path uses only [the Music app's player](https://developer.apple.com/documentation/musickit/systemmusicplayer).
  Nothing starts, seeks, pauses or changes playback. The probe reads normal-speed
  untrimmed songs only, invalidates on queue notifications and sends no item
  identifiers or content. A denied request hides estimates. Permission persists
  at OS level. The in-app opt-in clears on a new silent test or process restart.
  Simulator hides the permission button. Another app's playback, a stale
  system player or missed queue notifications can make an estimate unreliable.
  No Amazon Music or global active-player detection is implied.
- Enable **Observe phone volume** or explicitly launch the phone probe with
  `--observe-volume` for foreground-only [outputVolume](https://developer.apple.com/documentation/avfaudio/avaudiosession/outputvolume)
  readings, sampled approximately once per second. The app reads the port class
  before and after, drops changing or invalid readings and clears the displayed
  value when inactive. Age measures time since the local read. The OS may
  supply older information. No session activation, category change, output
  selection or volume writes. Never treat this reading as an applied output
  level or use it to restore volume.

Each process replaces `Library/Caches/SongBridge.jsonl` on launch. Collect privately
before relaunch. Logs stop after 4,096 events or a write failure. Timestamps
include monotonic elapsed time and local wall time for offline comparison.
Logs include phase, connectivity, sequence, status, errors, reply latency and
age, synthetic-only estimates, and optional phone-only levels and coarse route
classes. No song timing from real playback is written to the journal. There is
no server, deferred transfer, audio background mode or Watch runtime request.

## Simulator observations · December 29, 2026

Xcode 27.3 (27C47) built both the embedded Simulator pair and unsigned generic
device pair. The iPhone 18 Pro (iOS 27.3, 24C64) and SE 3 40 mm (watchOS 27.3,
24S308) ran both apps. Simulator reported an active connected pair and the
Watch activated with reachability, yet the installed flag was false.
The first test gated sends on the installed flag and sent nothing. We removed
that gate to observe the actual send result. A separate trial with independent
execution disabled and reversed installation order also failed. The checked-in
Watch app retains independent execution.

In the 25-request trial with passive reads enabled, all 25 requests returned
[companionAppNotInstalled](https://developer.apple.com/documentation/watchconnectivity/wcerror/code/companionappnotinstalled)
(7018). Using both simulators' wall timestamps, 21 occurred during the
phone's active phase and four in background. The phone recorded no activation
callback and answered none. The Watch showed no estimate. The phone logged
21 speaker-class readings, all active, with sampling resuming after return.
The simulated value of 0.6 says nothing about actual speaker level.
The phone's Watch Connectivity daemon also logged failure to enumerate paired
apps (appconduitd connection error 4099). Causality is unproven.

This run establishes a failure path. It cannot establish working Watch delivery,
player accuracy, physical route behavior, a locked-phone response or battery
cost. No music, permission request or physical test was involved in this run.
