# Song Bridge

Development-only test for [an optional estimate on the clock](../../docs/MEDIA_DIAGNOSTICS_2026-12-29.md#diagnostic-tools-and-release-choices).
The probe and the teaching app have separate installations and saved state.
They share the pure timing model and the noninteractive label layout. The
probe's synthetic player, volume reader and diagnostic retry stay outside
the teaching targets.
See [the physical Apple Music trials and delay analysis](PHYSICAL.md) for
what worked with the phone app in the background and where the cue vanished.

The separate [dial comparison](DIAL_COMPARISON.md) measures the integrated
prototype. Its journal format and persistent opt-in differ from this probe.

## Timing model

Run the model and synthetic tests from the repository root.

```sh
python3 -m unittest discover -s Tests -p 'test_song_bridge*.py' -v
```

[SongClock](../../TeachingTimer/SongTiming.swift) uses separate monotonic time origins on the two
devices. Version 2 adds a random UUID for this Watch launch to each numbered
request. The UUID stays the same across retries in this process and changes
on relaunch. It contains no device, account or song identity. The iPhone
answers with the same request, its app phase, source, read time, status and
optional timing (duration, position, rate). This requires a fresh read after
each request. A fresh reply alone cannot establish that MusicKit's underlying
player data is current.

The Watch requires two advancing readings for the same source and duration
at normal speed. It checks the phone's elapsed interval against the possible
interval between reads, allowing 50 ms of timing error and 200 ms of position
error. These are experimental thresholds. Each read also bounds the song's
possible end on the Watch clock. Add the reported remaining duration to the
send time for the earliest end and to the arrival time for the latest.
Intersect those ranges across advancing readings. An empty intersection hides
the number and starts a fresh pair, even for a seek within the movement
tolerance. Allow 1 ns of floating-point error in the silent preview. A small
seek with overlapping bounds or a queue change with the same timing and no
change signal can still escape detection.

Reject a round trip of 800 ms or longer. The Watch schedules a separate
deadline so stale estimates clear between one-second view updates. Scheduler
and rendering delays can still affect the pixels. A timed-out native send
retains its slot until its reply or error callback, preventing a backlog.
The old callback cannot restore an estimate. If there is no callback the
run stays blank. Age is bounded from the Watch's send time, including transit.
Hide at 1.8 s, on a failed request, at a discontinuity,
when inactive or offline, or at the newest reading's own earliest possible
end. Round up the time to the latest end still consistent with all readings.
This can overestimate time left by up to a round trip before rounding, assuming
accurate player data. Highlight the last ten only when that bound reaches ten.
On continuous playback neither the number nor this upper bound can increase.

The old per-reply midpoint could change amber 10 to mint 11 while a perfect
24-second stopwatch continued to advance. In the [regression](ClockChecks.swift)
the first two trips take 0.5 s and sample at arrival. The third samples at
send and takes 0.75 s. The new estimate stays amber at 10 both before and
after that reply. The checks vary sampling and arrival times across 49 more
combinations, inject seeks and stale data, and send synthetic Swift journal
events through the offline analyzer. No player or device is needed.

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
If the system launches the phone app in the background after process death,
the app activates its session at startup, then answers with source unavailable
and status unknown until first foreground. That first foreground begins a
distinct silent test. No Music opt-in survives process death. These source
transitions are covered by isolated tests. A background reply from a running
process does not establish wake-up after termination.

### Compare the first request

See [the first-request and retry trials](STARTUP.md) for the comparison and how to
recheck an interrupted first exchange.

For a startup comparison add `--settle-link` to the Watch launch only.
Use the same binary without the argument as a control. Each active run
spends the first two seconds waiting, with at most 88 polls left. A scene
exit cancels the wait. The analyzer counts `settlingStarts` separately from
`firstAttemptMs`, the first request or local tick measured from the Watch
probe's monotonic origin. Preserve both journals before either app relaunches.
Compare a warm return with a new process and a rapid developer relaunch.
Record each separately. A delay can change a race but cannot repair a
message already in flight. Neither the shipping app nor Crown input uses it.

### One extra message after a missed first reply

The optional Watch launch argument `--retry-first` makes one exception
to the single-message limit. If request 1 has timed out, still has no
processed callback and has been outstanding for at least five seconds,
the next active, reachable poll can reserve request 2 for a **link test**.
A recorded scene exit or link loss disarms the test. No other poll can
send before both callbacks have drained. Neither callback can supply an
estimate. A second missing callback leaves both slots occupied. This is
a way to distinguish an isolated lost reply from a longer interruption.

The iPhone now samples its own reachability flag immediately before
invoking the reply handler on an activated session. Compare this field
with the earlier notification in [the startup study](STARTUP.md). The
observation cannot prove delivery. The Watch records `retrySend` and
`retryResult` separately. [The analyzer](analyze.py) reports them under
`linkTest`, outside ordinary request, delivery and estimate counts.
A matching reply requires the same launch, sequence, source, status and
phone phase in a unique phone answer. A second green flag alone has no
bearing on the number shown. Try this first on the silent stopwatch.
Preserve both journals before each relaunch.

## Optional phone observations

- On an authorized physical phone, **Allow Apple Music timing** requests
  [MusicKit permission](https://developer.apple.com/documentation/musickit/musicauthorization)
  for this app. The read path uses only [the Music app's player](https://developer.apple.com/documentation/musickit/systemmusicplayer).
  Nothing starts, seeks, pauses or changes playback. The probe reads normal-speed
  untrimmed songs only, invalidates on queue notifications and sends no item
  identifiers or content. A denied request hides estimates. Permission persists
  at OS level. The in-app opt-in remains in memory through background transitions
  and clears on a new silent test or process restart. If the OS grants execution
  and delivers a background request the same read path runs. The [locked-phone trials](PHYSICAL.md#what-survived-phone-lock)
  demonstrated short reads on one physical pair. Simulator hides the permission button.
- Enable **Observe phone volume** or explicitly launch the phone probe with
  `--observe-volume` for foreground-only [outputVolume](https://developer.apple.com/documentation/avfaudio/avaudiosession/outputvolume)
  readings, sampled approximately once per second. Require a single recognized
  output with the same port class and [port UID](https://developer.apple.com/documentation/avfaudio/avaudiosessionportdescription/uid)
  before and after the read. Compare the UID only in memory within that read.
  A2DP, HFP and Bluetooth LE count separately. Empty, multiple, unknown or
  changing outputs produce an unavailable event. The displayed value clears
  when inactive. Age measures time since the local read. The OS may
  supply older information. No session activation, category change, output
  selection or volume writes. Never treat this reading as an applied output
  level or use it to restore volume.

Normal launches replace `Library/Caches/SongBridge.jsonl` per process. Collect privately
before relaunch. Logs stop after 4,096 events or a write failure. Timestamps
include monotonic elapsed time and local wall time for offline comparison.
Watch rows and phone answer rows carry the Watch launch UUID for offline
matching. Logs include phase, connectivity, sequence, status, errors, reply latency and
age, synthetic-only estimates, and optional phone-only levels and coarse route
classes. No song timing from real playback is written to the journal. There is
no server, deferred transfer, audio background mode or Watch runtime request.

### Music read boundaries

The [permission request](https://developer.apple.com/documentation/musickit/musicauthorization/request%28%29)
starts only on explicit foreground action. If authorization resolves while
inactive, the probe waits for the foreground before accessing the player.
Permission is checked again before reading and before returning a usable
result. Revocation disables the read path. Start a new silent test and opt
in again after restoring permission. A permission denial never selects a
synthetic fallback.

Check the current song, [status](https://developer.apple.com/documentation/musickit/musicplayer/state-swift.class/playbackstatus)
and [rate](https://developer.apple.com/documentation/musickit/musicplayer/state-swift.class/playbackrate)
on both sides of the [position read](https://developer.apple.com/documentation/musickit/musicplayer/playbacktime).
Compare the [queue entry ID](https://developer.apple.com/documentation/musickit/musicplayer/queue/entry/id)
and duration on each side, then discard both IDs. Neither these IDs nor
port UIDs enter messages or logs. Timestamp the position at the midpoint of
two monotonic clock reads immediately around the getter. This bounds the
local read only. Discard invalidated queue samples. Missing,
transient, trimmed, indefinite, paused or non-unit-rate inputs cannot produce
an estimate. Music needs two advancing readings in one active or background
phase. Inactive readings fail closed.

A stale position can be detected when it stops moving or jumps. A stale system
player that continues reporting plausible progress can pass these checks.
MusicKit describes the Music app, with no guarantee that this player is the
one a listener hears. Before any product use compare against an independent
clock in Music, pause, seek, switch songs of similar lengths, then switch to
another player. Reject the approach if a convincing but wrong number survives
outside Music. No Amazon Music or global active-player detection is implied.

### Phone-only synthetic controls

In iOS Simulator launch the installed phone probe with `--phone-checks` for
two repeatable checks. The alternative launch arguments below run one each.
Set `PHONE` to a live iPhone Simulator identifier. Neither mode opens a
Watch Connectivity session or queries Music. The phone runs both ends of
the timing model locally. It writes only the check outcome to standard
output. The controls are excluded from device builds.

```sh
for mode in freeze wake; do
    xcrun simctl launch --terminate-running-process --stdout="$PWD/work/$mode.log" \
        "$PHONE" net.qays.SongBridge "--check-$mode"
    sleep 8
    cat "work/$mode.log"
done
```

Both passed on iPhone 18 Pro Simulator (iOS 27.3, 24C64) on December 29.
**Frozen position** repeats the last elapsed value with a current timestamp
and Playing status. The estimate disappeared, stayed hidden on the catch-up
jump and returned on the next coherent pair. **Delayed wake** waits two
seconds before reading a fresh position. The expired request could not revive
the estimate. Both exercises also check that a cold process supplies unknown
timing before first foreground. These are injected timing scenarios. They
cannot prove OS wake, locked execution, actual Music data or physical delivery.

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

After adding the independent expiry deadline and cold-start guard, the same
pair recorded 29 failures (7018), zero estimates and zero volume events with
the default options. Send times fell in 15 active, two inactive and 12
background phone intervals. Both simulators were returned to shutdown.

This run establishes a failure path. It cannot establish working Watch delivery,
player accuracy, physical route behavior, a locked-phone response or battery
cost. No music, permission request or physical test was involved in this run.

At `158132b` the version 2 pair repeated the passive trial. The Watch
was reachable, the phone logged no activation and all 34 requests failed
with 7018. Nineteen sends fell in active, three in inactive and 12 in
background intervals. There were 21 foreground route samples and no timing
estimates. Both phone-only checks passed. In a separate Watch-only delayed
preview, the deadline fired at 803 ms, the callback at 2.115 s stayed retired,
then the journal recorded a waiting reading before the estimate returned.
The frames showed ~0:13, no number during timeout, amber ~0:08 and an empty
ended state. The waiting step here is journal evidence. The local test
produced 11 estimates, nine highlighted. Both Simulators shut down after use.

## Physical silent comparison

December 29, 2026 · Watch SE 3 40 mm, watchOS 27.2.1 · iOS 27.3.
The separate signed probe at `dafc10a` ran a 45-second stopwatch.
This source generated neither music nor audio. The phone app was initially
open and went to the background when another app came to the front.
It recorded 89 answers. The Watch sent 89 requests and decoded 86 replies.
Its logs group replies by the phase returned by the **phone**.

| Phone phase | Stopwatch advancing | Stopwatch ended | Estimates at reply |
| --- | ---: | ---: | ---: |
| Active | 17 | 0 | 16 |
| Inactive | 1 | 0 | 1 |
| Background | 21 | 47 | 20 |

Of 37 estimates, nine were in the final ten seconds. Captured frames
showed the amber cue near five seconds and cleared at the end. Median
round trip for the 86 replies was 117.5 ms, p95 254.14 ms, max 508.8 ms.
Those numbers exclude three consecutive timeouts after the stopwatch ended.
The three callbacks were retired. The longest gap between decoded replies
was 4.04 s, including the polling interval. We did not identify its cause.
The 68 background replies are evidence of brief background communication
under these conditions. They are **not** 68 live timing estimates.

The original journals have no shared launch token. All 86 decoded replies
have unique candidates in the phone log by sequence, source, status and
phase. The stricter version 2 analyzer keeps them **unverified**. Recheck
with `--allow-legacy`. No claim about locked or suspended execution, a
cold wake, Apple Music accuracy, battery cost or class-length delivery.
This was the older model, before the separate deadline, single-send guard
and end-time bounds. The [subsequent version 2 tests](PHYSICAL.md) paired the logs and
included permissioned Music reads.

In that foreground test the phone took 21 read-only speaker samples at
zero. In a separate paused test, an AirPlay target was selected in the
player while the probe reported speaker at zero. A passive session may
describe a different route or a stale value. We did not establish whether
the route persisted or what the receiver applied. Compare each output
while it is actually playing, independently verify the route and level,
and leave the observation out of the song estimate.

## Reproduce and analyze

Use live identifiers from `xcrun simctl list runtimes`, `xcrun simctl list devices available`
and `xcrun simctl list pairs`. Select a dedicated active pair on the newest
compatible runtimes. Set `PHONE` and `WATCH` in the shell to those identifiers.
This example installs both probes, replaces their previous logs on launch
and backgrounds only the simulated phone probe by opening Settings. It opts
into passive phone volume sampling. Omit `--observe-volume` to skip it.

```sh
app=work/SongBridge/Build/Products/Debug-iphonesimulator/SongBridge.app
out=work/song-bridge-trial
mkdir "$out"
xcrun simctl bootstatus "$PHONE" -b
xcrun simctl bootstatus "$WATCH" -b
xcrun simctl install "$PHONE" "$app"
xcrun simctl install "$WATCH" "$app/Watch/SongFace.app"
xcrun simctl launch "$PHONE" net.qays.SongBridge --observe-volume
xcrun simctl launch "$WATCH" net.qays.SongBridge.watchkitapp
sleep 10
xcrun simctl launch "$PHONE" com.apple.Preferences
sleep 15
xcrun simctl launch "$PHONE" net.qays.SongBridge
sleep 10
xcrun simctl io "$WATCH" screenshot "$out/live.png"
cp "$(xcrun simctl get_app_container "$PHONE" net.qays.SongBridge data)/Library/Caches/SongBridge.jsonl" "$out/phone.jsonl"
cp "$(xcrun simctl get_app_container "$WATCH" net.qays.SongBridge.watchkitapp data)/Library/Caches/SongBridge.jsonl" "$out/watch.jsonl"
python3 tools/song-bridge/analyze.py --watch "$out/watch.jsonl" --phone "$out/phone.jsonl" \
    --simulator-clock --require-both-phases
```

The [analyzer](analyze.py) uses one journal per side. It matches a unique
phone answer by Watch launch UUID and sequence, then checks phase, source
and status. Phone answers from other Watch launches count separately. The
summary omits the UUID. A shared launch establishes which requests to compare.
Each reply must still match its answer. The report includes Watch request
outcomes, unsupported sessions, phone answers, matches by phase,
reply round-trip and age distributions, and passive volume counts by route.
Every reply must arrive in less than 800 ms, including waiting or Music
replies. A steady estimate requires two compatible readings, age equal to
the round trip and only the fields allowed for that source. A timeout can
be followed by one retired callback. That callback closes the send slot and
cannot count as a delivered reply. Retired callback latency is separate from
accepted reply latency. The estimate counts describe readings at reply time,
independent of subsequent rendering.

Check `sendsWithoutCallback` and `timeoutsWithoutRetirement` before starting
another trial. A timeout can leave the native request outstanding for the
rest of the capture even when `unresolvedRequests` is zero. That older field
counts sends with neither a deadline event nor a callback. `timeoutLatency`
measures the Watch deadline. `timeoutRetirements` counts late replies,
errors and unclassified callbacks. `unmatchedAnswersByWatchOutcome` shows
whether the phone answered a timed-out request for this launch. A phone
answer is evidence of handing a response to the framework. It cannot tell
us when or whether the Watch received it. Save both logs before relaunch.

A reachable flag, an error's response time and an actual reply are different
measures. A timing estimate in a log is a model result. Check corresponding
screenshots separately. Use only `--watch` for a Watch-only summary.

With `--require-both-phases` the command exits 1 unless both active and background
answers have matching decoded replies. That tests transport. Check the latency
and estimate counts separately. `decodedReplySpacing` measures consecutive
Watch log times including the poll interval, pauses in testing and any missed
replies. `replyStatusesByPhase` separates ended or unavailable replies from
playing replies. Exit 2 means the inputs could not be verified.

For a stronger test, use `--require-estimates silent` on the paired
stopwatch journals or `--require-estimates music` on an authorized Apple
Music run. These checks require at least one estimate for the selected
source in each of active and background. Both readings for each estimate
must have unique phone matches in order, consecutive request numbers,
the same source and phase, and a Watch log span under 1.8 seconds.
They check the recorded model result. They cannot check actual screen
time, independent song position or continuous availability. No raw song
position or identifier is included. An unmatched or legacy pair cannot
pass. A successful contact-only check may still fail this test.

Use [`--window FIRST LAST`](PHYSICAL.md#recheck-the-two-intervals) to
compare inclusive ranges in one complete v2 pair. Repeat the option for
several ranges. Every sequence in a range must be an ordinary send.
Duplicate answers are counted separately and cannot certify delivery.
An estimate requires both observations in range. For time to the first
usable estimate, start at the first send after return or the request with
an Ended reply. A missing estimate has no latency value. The rest of the
report covers the whole launch. Run the whole-launch gates separately.
Never infer phone lock from a background response.

Only use `--simulator-clock` with same-host Simulator captures. It attributes
send attempts using the latest phone scene transition at the Watch's wall
timestamp. The two independent journals may stop at different times. Avoid
drawing conclusions from sends after the phone capture ends.

For archived unversioned logs only, append `--allow-legacy`. The report says
`legacy-unverified` and lists `unverifiedCandidatesByPhase` separately.
Sequence numbers alone can coincide across launches. These captures cannot
pass `--require-both-phases`. Earlier probes could reuse a timed-out slot
before a callback and log steady without an estimate near the end. Such
callbacks remain retired and missing estimates stay missing. Never combine
journal versions, even with this option. Use matching version 2 builds for
the next supervised pair and collect both journals before either relaunches.

### Local display check

After saving the real attempt, run this separate Watch-only Simulator preview.
It bypasses Watch Connectivity entirely. No local fallback exists on hardware.

```sh
xcrun simctl launch --terminate-running-process "$WATCH" net.qays.SongBridge.watchkitapp --preview-silent
sleep 3
xcrun simctl io "$WATCH" screenshot "$out/before-ten.png"
sleep 5
xcrun simctl io "$WATCH" screenshot "$out/last-ten.png"
sleep 10
xcrun simctl io "$WATCH" screenshot "$out/ended.png"
cp "$(xcrun simctl get_app_container "$WATCH" net.qays.SongBridge.watchkitapp data)/Library/Caches/SongBridge.jsonl" "$out/preview.jsonl"
python3 tools/song-bridge/analyze.py --watch "$out/preview.jsonl"
```

The December 29 SE 3 40 mm preview showed **LOCAL PREVIEW** with green
~0:13, amber ~0:08 and ~0:03 marked **Last 10 s**, then **Ended** with
no estimate. The 16-second local fixture recorded 15 confirmed estimates,
ten highlighted. It cannot verify delivery from a phone. When finished,
terminate only the probe apps and shut down only simulators you booted.

For a second preview append `--preview-delay` to `--preview-silent`. The
fourth request is held for two seconds. Capture near 4.5, 5.7 and 7.6 s,
checking visible clock times in case Simulator screenshot commands lag.
On December 29 the first set of screenshots missed the gap. A second run
showed **Timeout** with no seconds, **Waiting** with no seconds, then amber
~0:08, then **Ended**. The deadline fired after 801 ms and the late callback
at 2.051 s could not restore the estimate. The sixth request supplied the
second fresh reading. This controlled delay does not use Watch Connectivity.

The original **Timeout** label above also applies to the physical build
`ed2950f`. The revised probe can show **Waiting for reply** (a retired request
still awaits a callback), **Link test pending** (one diagnostic message)
and **Waiting** (reachable, insufficient evidence). The journal still records
the deadline as a timeout. On the unpaired 40 mm Simulator the revised preview
showed the first and third states, amber seconds, then **Ended**. The iPhone
Simulator's silent stopwatch showed **Playing** with a Pause button and then
**Ended** at zero without that button. This changes no timing or transport.
The clock checks also replay the [794 ms reply](PHYSICAL.md#what-survived-phone-lock)
that was individually on time but too late to keep the previous sample fresh.

The [supervised hardware runs](PHYSICAL.md) subsequently checked the silent
stopwatch, Apple Music, a second player, process restart and phone lock.
Require fresh estimates after an interruption. Long idle intervals, a dimmed
Watch and battery cost remain separate checks.

## Teaching face layout experiment

This [separate Simulator fixture](face/Preview.swift) compiles the unmodified
[teaching page](../../TeachingTimer/SharedClockPage.swift), hands, class store,
dial, native companion volume control and Count buttons. A noninteractive
overlay adds only a note and a synthetic M:SS value. The session, Count state
and settings sheet are visual stand-ins. The Count arc stays fixed. No runtime,
haptics, playback, MusicKit or phone connection is needed. The probe has its own
bundle, preferences and synthetic class. Neither app project includes it.

With `WATCH` set to a dedicated, booted watchOS Simulator from the live device
list, run from the repository root. The [build](face/build.sh) accepts a new
output directory and only targets Simulator.

```sh
out=work/song-face-trial
sh tools/song-bridge/face/build.sh "$out"
xcrun simctl install "$WATCH" "$out/SongFacePreview.app"
xcrun simctl launch --terminate-running-process --stdout="$PWD/$out/live.log" \
    "$WATCH" net.qays.SongFacePreview --minute 39 --second 51 --left 14 --count --run
sleep 6
xcrun simctl io "$WATCH" screenshot "$out/count.png"
```

For fixed poses omit `--run`. The system clock stays live. Only the teaching
hands and class date use the supplied minute and second. Omit `--left` for
absent timing. Zero, negative values and durations above 59:59 also hide.
Omit `--count` for the idle button. Add `--stopped --maximum-text` to exercise
the split action row and largest text setting. The small song label uses
dial-relative sizing. Check legibility with the owner before product use.

[Placement](../../TeachingTimer/SongPosition.swift) reserves the gear, system time, volume
tap area, action buttons, outer markers and Count track. Header placement
is preferred. A crossing hand can move the estimate below the volume control.
At ten seconds the color changes from mint to amber. The fixture checks
all ten projected hand positions to select one clear slot through the ending.
The slot can change at that transition. Clock corrections, seeks and real
estimate jitter would need a new check. The first placement left too little
room for a prominent class marker at twelve. The revised header starts below
that marker and ends above the Count dot.

December 29, 2026. On the SE 3 40 mm Simulator (watchOS 27.3, 24S308),
idle 1:23, Count active, 0:11 to 0:10, 59:59, a vertical class marker,
both hand crossings and maximum text with split actions were reviewed.
Compare the same pose with and without `--left 8` using 324 × 394 captures
and matching system time. Coordinates below are zero-based, end exclusive.

| Minute, second with `--count` | Slot | Pixel region (x, y) | Changed pixels inside | Outside |
| --- | --- | --- | ---: | ---: |
| 48, 17 | Header | 104–182, 44–72 | 550 | 0 |
| 40, 18 | Header under class marker | 104–182, 44–72 | 550 | 0 |
| 12, 58 | Left | 48–140, 213–247 | 663 | 0 |
| 39, 58 | Right | 184–276, 213–247 | 663 | 0 |

Omitted and zero estimates at 48, 17 were byte-identical. In the moving
trial, sampled frames showed mint 0:11, amber 0:09, 0:06, 0:03 and 0:01
in one right-hand slot, then an empty slot. During that interval the log
recorded one control creation, one returned focus call and no teardown.
This does not establish physical Crown input, output level or dimmed behavior.

The [geometry checks](face/PositionChecks.swift) run with the tests above.
Across eight dial sizes they exercise 28,800 ordinary poses and 28,800 possible
ten-second endings, checking all ten samples including hour rollover. The
40 mm header fit 3,180 of 3,600 ordinary poses and 2,640 complete endings.
The other seven sizes have geometry coverage only. The next decision is
whether occasional movement is less distracting than a fixed location
briefly crossed by a hand, particularly at the last-ten transition.

### Replay uneven replies on the actual layout

The fixed poses above exercise layout. The separate [message replay](face/Replay.swift)
runs the Watch timing model at a requested instant, including outstanding
requests, timeouts and the model's last-ten decision. This is deterministic
synthetic playback in the Simulator. Each launch reconstructs one frame.
Use the build and install commands above, then run from the same shell.

```sh
for t in 1500 2500 2750 3850 3950 4250 5250 7500 12374 12375 12500
do
    xcrun simctl launch --terminate-running-process "$WATCH" net.qays.SongFacePreview \
        --minute 39 --second 51 --count --replay-ms "$t" --late-reply
    sleep 2
    xcrun simctl io "$WATCH" screenshot "$out/replay-$t.png"
done
```

On December 29 the 44 mm Simulator reproduced a visible reversal with
the old timing model from `2ed45b9`. At 2,500 and 2,750 ms, amber 0:10
on the right became mint 0:11 in the header. The underlying playback
continued at normal speed. The revised model (`158132b`) kept 0:10 amber
in the same slot. The 40 mm Simulator reproduced the corrected frames.

The optional fourth reply takes 950 ms. At 3,850 and 3,950 ms the cue
was absent. At 4,250 ms one fresh reading was still insufficient. At
5,250 ms the second fresh reading restored amber 0:08. The 40 mm
boundary check showed 0:01 at 12,374 ms and hid it at 12,375 ms, the
earliest allowed end given the last sample. The known end was 12,500 ms.
[Checks](face/PositionChecks.swift) also step through uninterrupted playback
every 10 ms. A fixed frame verifies rendering at that input. It cannot
measure the real display scheduler, wireless jitter or a live Music song.
