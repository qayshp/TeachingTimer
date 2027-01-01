# Diagnosing volume jumps and stalled song progress

December 29, 2026 · Session Clock source `7e00d40` · Xcode 27.3 (27C47).
The original review used retained physical evidence and SDK type checks.
The [follow-up](#follow-up-experiments) adds new trials in separate probes.
The [December 31 field comparison](#december-31-usb-volume-and-crown-input)
uses the private Maintainer build on a physical Watch.
No production change or submission. Times below are Pacific. Keep the raw
captures, trace exports, exact hardware and app identifiers [private](LOCAL_ARTIFACTS.md#when-evidence-is-missing).

Two questions are worth testing before changing the teaching UI.

- **Volume.** Can the timer follow its own earlier level instead of the current
  output, even without a route change? Compare [first writes](#one-output-three-starting-levels).
  Score a missing write separately.
- **Progress.** Does one accurate timing update move the ring once or restart
  continuous movement? Try a [single update](#one-update-during-steady-playback)
  in the silent Watch fixture. Keep an independent player clock and visible reference.

## Follow-up experiments

December 29, 2026 · [results and reproduction steps](../tools/media-lab/RESULTS.md)
from `research/media-reliability` through `6083f1a`, based on `4cfaa94`.
The proposals below describe the starting questions. The probes, analysis
and tests are preserved on main, outside shipping targets. The [attachment
sent to Apple](APPLE_FEEDBACK.md#december-29-portable-progress-reproduction)
can be rebuilt from this history.

- **Progress.** The [source-only comparison](../tools/progress-reproducer/README.md)
  runs in a Watch Simulator without a phone or account. Publishing Playing
  once in the silent fixture gave a moving standalone reference. In one
  playback the standalone ring advanced, the embedded ring held at 58° for
  23 seconds, and standalone advanced again. Increasing the actual rate
  from 1× to 1.5× without seeking moved the embedded ring **backward** on
  both sizes. The results fit extrapolating from an earlier fixed time.
  They cannot locate the fault inside watchOS. Repeat on a new runtime.
- **Volume.** In a [controlled Simulator experiment](../tools/native-volume-probe/SELECTION.md#which-callbacks-synchronized-the-stale-values),
  changing a fake source to 62.5% left the native values at zero or 25%
  in all 32 trials without a volume callback. All 32 including it synchronized.
  Neither refocus nor replacement reliably repaired the withheld update.
  This does not show a lost notification on hardware. Compare first physical
  requests with [pre-recorded levels](#one-output-three-starting-levels).
  Vary whether the class or the audio output is set up first.
- **Crown focus.** The separate probe sometimes called `focus()` while
  inactive. In [two pairs of retained app journals](../tools/native-volume-probe/RETURN_TIMING.md),
  the timer never called `focus()` between the two activations observed
  on each of 17 returns from the background. All 111 calls across these journals returned
  with both app and scene active, including calls preceding missing writes.
  A returned call does not establish Crown ownership. Keep the existing delay.
- **Song cue.** On December 29 a [physical Watch probe](../tools/song-bridge/PHYSICAL.md#what-survived-phone-lock)
  at `ed2950f` obtained Apple Music estimates with the iPhone already locked.
  The Watch showed amber 10 through 2, then Ended. The next estimate took
  about six seconds to appear. The [other trials](../tools/song-bridge/PHYSICAL.md#what-the-watch-could-show)
  include a gap during the final ten seconds and suppressed estimates during
  Amazon Music playback. A [subsequent dial prototype](../tools/song-bridge/DIAL_COMPARISON.md#physical-comparison-on-december-29-2026)
  displayed estimates on the physical Watch, with gaps in both modes.
  Across the first 30 seconds of four completed trials per mode, On demand
  sent 56 requests and Continuous sent 117. One stalled request lowered
  the On demand total. Energy use on each device remains unmeasured.
  The shipping app has no song countdown.
- **Phone observations.** During two checks, all 38 passive volume readings
  reported speaker at zero. Adjacent Music screens indicated AirPlay. The
  receiver level was not independently measured. Never restore volume from
  these readings. Keep them out of the timing calculation.

### Dial placement and late replies

On December 29 the [prototype at `a72bbd7`](https://github.com/qayshp/TeachingTimer/tree/a72bbd7ec6530d1b210817299c978d63ff521787/tools/song-bridge/face)
passed the [scripted dial replay](../tools/song-bridge/README.md#replay-uneven-replies-on-the-actual-layout)
on SE 3 40 mm and Ultra 4 49 mm Simulators with watchOS 27.3 (24S308).
Each size showed all three label positions with Count running and 59:59
with maximum text and split controls. With a delayed reply the cue was
absent at 3,950 and 4,250 ms, returned at 5,250 ms as 0:08, and was gone
at 12,375 ms. These fixed inputs exercise the real label and placement.
They cannot show what a teacher sees during a wrist raise or measure
wireless delivery. Check the integrated dial after idle with the phone
locked, then compare Crown response and both batteries against Off.

## Volume evidence

[Issue #3](https://github.com/qayshp/TeachingTimer/issues/3) · FB25747428.
The [December 19 review](APPLE_FEEDBACK.md#december-19-review-of-companion-volume-timing)
found disagreement between clients even after the Watch knew a correct level.
We can now compare the **size** of the next change against specific starting
values. All values below use the 0–1 software volume scale.

In retained Watch logs across ten dates from October 24 through December 18,
the two controls produced different patterns of small changes. We checked
adjacent, distinct, non-boundary `setVolume to:` values within one second in
the same process. These are observations of native requests, not a count of
gestures or proof of changes at the speaker.

| Watch process | Pairs consistent with multiples of 0.000375 | Pairs consistent with multiples of 0.000390625 |
| --- | ---: | ---: |
| Timer (`TeachingTimer`) | 1,477 / 1,477 | 49 / 1,477 |
| Embedded service (`NanoNowPlayingViewService`) | 33 / 1,556 | 1,556 / 1,556 |

The timer step is 0.0375 percentage points. It can be recovered separately
from the 186 qualifying December 4 timer differences before 18:00. Their
greatest common divisor in millionths is 375. The [calculation](#recheck-the-increments)
allows one millionth for log rounding. These are empirical increments for this
sample. Recalibrate on another device or OS.

### Similar handoffs with different results

Same Watch, timer process, build `261130.1109.76` and USB-C playback on
[December 4](APPLE_FEEDBACK.md#december-4-usb-c-volume-drops). The gap is
from the last embedded request to the next timer request.

| Timer return | Last timer write | Last embedded write | Gap | Next timer write | Which candidate fits? |
| --- | ---: | ---: | ---: | ---: | --- |
| 14:50:49 | 0.656203 | 0.745656 | 242 s | 0.748656 | Embedded + 8 timer increments |
| 19:49:15 | 0.231875 | 0.911719 | 259 s | 0.222500 | Old timer − 25 timer increments |

In the afternoon the timer logged `MPLogVolume volume: 0.745656` just after
the embedded adjustment. In the evening the retained excerpt has no such
timer model update between its writes. The last observed iPhone level was
0.9109375. Neither that value nor the embedded request fits the next timer
write within rounding. The phone then reported 0.2225. The two gaps are
similar, but time since the timer's own last write and intervening activity
differ. This is a retrospective comparison, not a controlled trial.

The earlier evening timer request of 0.126125 also fits 0.125000 + 3 increments.
On [November 26](APPLE_FEEDBACK.md#november-26-volume-drop-on-the-10-candidate)
the timer requested 0.226688, exactly 6 increments above its previous 0.224438,
after the phone had reported 0.609985. On December 10 at 10:58:50, a successful
first write of 0.456094 fit the timer's model of 0.453469 (+7 increments)
better than the other client's request of 0.452297. Keep model, request and
applied level separate.

**Limits.** Many possible baselines differ by whole increments. In particular,
0.125000 and 0.231875 fit the same pattern. A match cannot identify the stored
value, the responsible process or the intended direction. Later writes in a
burst are dependent. A command clipped to zero or one loses this distinction.
This analysis cannot explain the [confirmed zero](APPLE_FEEDBACK.md#december-3-usb-c-recovery)
or turn the [December 18 decrease](APPLE_FEEDBACK.md#december-18-reversed-volume-recovery)
into another confirmed jump.

### Input without a write

[Issue #2](https://github.com/qayshp/TeachingTimer/issues/2) · FB25329167.
On [December 10](APPLE_FEEDBACK.md#december-10-timer-crown-nonresponse),
the 10:34:01–04 and 10:58:50–52 timer windows with single event subtypes
(200 and 201 respectively) contained 14 decreasing and 10 increasing native
writes. In the same process:

| PST interval, end excluded | Just before | Type 7 window dispatch records (200 / 201) | Timer setters |
| --- | --- | ---: | ---: |
| 17:19:27–17:19:35 | Refocus returned at 17:19:25 | 71 / 193 | 0 |
| 17:32:29–17:32:37 | Returned from media at 17:32:28 | 176 / 49 | 0 |

Count only `Sending UIEvent` lines with `to windows: 1` in the timer process.
Both intervals also include generic UIKit control actions. These records cannot
identify the receiving widget or map subtypes to universal Crown directions.
Input well after refocus makes the 250 ms settling interval alone a poor
explanation. [Retaining the widget](VOLUME_CONTROL_RECOVERY.md#retained-control-after-refresh--december-11)
avoided a replacement regression. The volume source files differ from the
failing build (`bc111bb`) only in comments at this checkpoint.

[Pocket Casts #487](https://github.com/Automattic/pocket-casts-ios/issues/487)
and its [support thread](https://forums.pocketcasts.com/forums/topic/apple-watch-app-bug-volume-control-via-digital-crown-will-stop-working/)
describe similar muting or lost control and some improvement on watchOS 10.5.
They lack a matched trace establishing a common cause.

### December 31 USB volume and Crown input

December 31, 2026, PST. Session Clock 1.0 (261225.2342.101, `fcaf34b`) on
watchOS 27.3.1, paired with iOS 27.3.1. Two iPhone captures, one Watch
capture and the Watch journals cover both classes. The app retained the same
[companion control](../TeachingTimer/CompanionVolumeControl.swift). Times
use each device's clock. Levels are software readings.

| PST | Evidence |
| --- | --- |
| 10:42:59 | On the iPhone speaker the timer requested zero after reading 12.5%. The phone logged zero shortly afterward. Intent is unknown and we found no matching request ID. This was the last recorded timer write before the afternoon class. |
| 16:35:20–59 | Apple Music over USB-C. The phone reached 100%. After hours in the background the timer reported several levels including zero, then 100% at 16:35:56.200. Refocus returned before the display dimmed. |
| 16:39:23.934–24.943 | Wrist raise, then the first timer window input 219 ms later. At 16:39:24.786 the first timer write was zero. The iPhone received the matching request and USB volume fell from 100% to zero. Playback continued. |
| 16:39:24.800–28.123 | 108 further type 7 window dispatches (12 subtype 200 and 96 subtype 201). No further timer write in this interval. |
| 16:39:32–41 | The instructor used the iPhone volume buttons. USB volume rose to 6.25% and eventually settled at 87.5%. The first afternoon visit to embedded Now Playing was at 17:00:57. |
| 17:30:30–43 | After waking on media and returning to the timer, input started 5.243 seconds after wrist raise. The first request was 87.2375%, consistent with seven observed steps below 87.5%. Across 31 writes the level fell gradually to 74.9%. |

**[#3](https://github.com/qayshp/TeachingTimer/issues/3) · Confirmed zero.**
All 32 afternoon request IDs, message IDs and requested values matched
across devices. On the iPhone, each local request had a matching USB update
12–55 ms later. The zero originated on the Watch. The last 100% timer
reading preceded it by 208.586 seconds. A previous zero write, intervening
nonzero reads and a zero at the lower limit cannot tell us which value the
control used at wake. Count one confirmed unexpected drop.

**[#2](https://github.com/qayshp/TeachingTimer/issues/2) · Inconclusive.**
The zero followed 38 dispatches in 633 ms. The later working adjustment took
50 dispatches in 841 ms. Count [window dispatches](#input-without-a-write)
once per event. They establish neither the recipient control nor intended
direction. At zero, a further decrease could produce no change. The December
10 trace remains the clearer example of nonresponse.

**Separate morning playback issues.** Amazon Music stopped output 241 ms
after the 10:37:19 phone lock with the same AirPlay destination selected.
An earlier stop preceded another lock. The instructor tried both receivers
and restarted the phone while troubleshooting. After Wi-Fi rejoined, two
stall records at 11:17 may describe one episode. A system interruption and
switch to speaker followed at 11:18:53. The captures establish neither a
repeatable lock regression nor receiver failure. Compare both players
through lock on one fixed receiver before changing outputs.

### One output, three starting levels

Proposed short supervised test, outside class. Use the [physical safety and capture plan](PHYSICAL_MEDIA_TEST_PLAN.md#volume-reads-around-wake).
Keep the regular build installed. Start with a quiet, verifiable output and a
fixed track and player. Use a controlled receiver with downstream volume limited.

1. Establish working timer control. Use the timer to leave a low level, then
   use the phone to set an intermediate target. In another trial begin above
   that same target. Include a control starting at the target with no change.
   Keep page, wrist state and time before the next turn fixed. Alternate order.
2. Choose distinguishable levels. For example, 0.125, 0.1875 and 0.25 leave
   remainders of 125, 0 and 250 millionths when divided into 375-unit steps.
   Use measured levels. If candidates overlap, label the trial inconclusive.
3. Record the ring and phone **before** turning. Stop on disagreement or
   unknown output. Otherwise make one short physical increase and stop.
   Capture any unexpected jump before recovery. Compare the first request with
   the pre-recorded candidates, the last timer model and the phone's result.
4. If the first writes follow the earlier levels from both sides, a route
   switch was unnecessary in those runs. If clean, vary one factor at a time. Try an
   embedded adjustment instead of the phone, background return, wrist sleep
   with standalone Now Playing taking over, then [route change](PHYSICAL_MEDIA_TEST_PLAN.md#matched-airplay-level-repeat).
   If reproducible, compare the reduced Volume Focus project and [A/B hosts](PHYSICAL_MEDIA_TEST_PLAN.md#timer-volume-comparison)
   with the same steps. Require correct **and** responsive first adjustments.

For Apple, preserve a matched good and bad handoff with the client reads,
first request, phone receipt and applied value. Ask which value the Crown
calculation used and when it was invalidated. For missing writes ask where
processing stopped between window delivery, control dispatch and setter.
Apple documents [focus()](https://developer.apple.com/documentation/watchkit/wkinterfacevolumecontrol/focus%28%29)
for directing Crown input. Whether that also refreshes the volume used
for the first adjustment remains an open question for the
[focused sample](../tools/volume-focus-reproducer/README.md).

**Mitigation experiment if the prior timer level predicts the first write.**
In a separate probe, compare retaining the control with creating it once at
the start of a new class after output setup. Keep the same control for the
whole class, including wrist wakes and media returns. This directly tests
cross-class reuse. It cannot address the two drops within one evening class.
Reject the change if it introduces missed first turns or slower response,
even if no jumps occur. The [replacement regression](VOLUME_CONTROL_RECOVERY.md#retained-control-after-refresh--december-11)
is why this belongs in the probe first. The [synthetic callback test](CROWN_CALIBRATION_2026-11-15.md)
can exercise stale data without hardware but cannot prove a native fix.

## Song progress evidence

[Issue #8](https://github.com/qayshp/TeachingTimer/issues/8) · FB25379883.
The [bare view, Apple sample and Watch-local comparisons](MEDIA_PROGRESS_INCIDENT_2026-11-19.md)
already remove the teaching clock, class runtime and paired phone as necessary
conditions. Apple's standalone Now Playing advanced in the reference runs.

**November 19, Apple workout sample.** The Watch media daemon logged Playing
at 23:27:22.094 and rate 1 at 23:27:23.473. The embedded service logged
metadata invalidations at :23.482 and view-model response replacements at
:23.505 and :23.515. The ring then stayed at 0° as the phone went from
0:04 to 0:24. Standalone Now Playing logged a replacement at 23:28:12.707
and advanced from about 79° to 109° over 20 seconds. Neither process logged
a view-model replacement during its respective screenshot interval. The
payloads are redacted and the receiving scene is unknown. A Core Animation handler
warning occurred in both processes. A theory based solely on a late initial
rate also needs to explain why the bare view stalled when opened mid-song.

**December 2, Watch speaker.** Rechecked the private build-2 silent fixture
journal. Two runs had 150 and 175 playing heartbeats, each with one publication
at elapsed 0, rate 1, duration 180 s and no remote commands. For each sample,
compare actual player time with the [elapsed-time prediction](https://developer.apple.com/documentation/mediaplayer/mpnowplayinginfopropertyelapsedplaybacktime):

```text
predicted = lastMetadataPosition + lastMetadataRate × (uptime − lastMetadataUptime)
```

Maximum absolute errors were 43.86 and 40.52 ms. The original 482 × 678
captures from 12:10:30 and 12:10:58 had **zero changed pixels out of 1,514**
in the bare ring while playback advanced from 62.61 to 90.61 s (about 56°
of expected travel). In the second run the standalone arc moved from about
11° to 54° as playback advanced from 4.7 to 26.7 s. On entering the bare
view there was no bright arc at 31.7, 45.7 or 52.7 s. The standalone arc
was near 115° at 57.7 s.

For those captures only, compare decoded RGBA pixel centers 31–38 px from
(241, 475.5), measured from the upper left. Estimate the clockwise endpoint
from the top using pixels with all RGB channels above 200. Recalibrate on
any other layout. These are sampled screenshots. The 44 ms bound concerns
the source clock alone. It does not measure screen synchronization, metadata
delivery or the visible delay after a swipe.

### One update during steady playback

Proposed development-only arm for [Silent Audio](../tools/watch-audio-probe/README.md).
The tracked fixture currently publishes on transitions and seeks. The older
journal's publication anchor fields need to be recorded for this comparison.

1. Keep the existing transition-only run as control. With the same physical
   Watch and output, compare [bare](../tools/now-playing-progress-probe/README.md)
   and standalone views. Use an independent camera baseline before profiling.
2. In a separate run publish the actual elapsed time and rate **once** after
   20 seconds of steady viewing. Keep item identity, audio and route unchanged.
   Record the publication time, then watch for another 20 seconds without input.
   At 1×, expect about 40° of travel in each 20-second interval. Use a deliberate
   seek in a separate positive control to verify the view can show a new position.
3. A jump then another stall supports event-driven updates without sustained
   movement. Continued movement would justify testing whether a new anchor
   restarts animation. No change is inconclusive because the system may
   coalesce an equivalent update. Compare starting playback while visible
   with opening during playback. The fixture cannot republish another app's music.

For Apple, compare the selected item, elapsed time, timestamp, duration and
rate **in the visible service** at attachment and ten seconds later. Compare
the resulting fraction with animation scheduling and the pixels actually
presented. This separates input data, time calculation and display failure.

## Diagnostic tools and release choices

- **Read without turning.** A watchOS [UI test snapshot](https://developer.apple.com/documentation/xcuiautomation/xcuielementsnapshotproviding/snapshot%28%29)
  and screenshot type-checked with the selected Watch SDK. In a separate test
  target sample at 0, 10 and 20 s. Check for a changing accessible value when
  the ring is stationary. Calibrate against a seek. Try the same approach on
  a bare volume widget before a turn. The [production wrapper](../TeachingTimer/RefreshableCompanionVolumeControl.swift)
  exposes refresh status. A missing or static accessible value proves little.
  Keep raw snapshots private. The test may itself affect timing.
- **Trace a separate development build.** Add sparse [signposts](https://developer.apple.com/documentation/os/recording-performance-data)
  around appearance, active/dim transitions, focus and fixture publication.
  Compare with an unprofiled run. [SwiftUI Instruments](https://developer.apple.com/documentation/xcode-release-notes/xcode-27_3-release-notes)
  can profile the host. Record Low Power Mode and Reduce Motion before varying
  either. Visibility into Apple's service is uncertain. An idle host or missing
  trace row cannot identify a stopped animation. Keep private log labels in
  offline analysis, never in app behavior.
- **Reduce exposure to a mute.** [WatchKit](https://developer.apple.com/documentation/watchkit/wkinterfacevolumecontrol)
  gives the app focus and tint controls. There is no public pre-write check or
  baseline setter. [Phone output volume](https://developer.apple.com/documentation/avfaudio/avaudiosession/outputvolume)
  can be observed, but a phone-side observer needs route-specific validation.
  Never automatically restore a previous volume on a possibly different output.
  A voluntary mode omitting timer Crown volume would remove that particular
  write path at the cost of in-place adjustments. Embedded Now Playing has
  [also failed to recover](APPLE_FEEDBACK.md#december-18-reversed-volume-recovery).
  Decide that tradeoff before changing defaults.
- **Preserve the teaching clock.** For now use the [two watch-face shortcuts](TEACHING_FACE_GUIDE.md)
  when continuous progress matters. A shorter [wake threshold](MEDIA_WAKE_REFRESH.md#policy)
  cannot help a continuously bright screen. Measure [ring and input latency](PHYSICAL_MEDIA_TEST_PLAN.md#timing-the-embedded-controls)
  before changing it. Avoid periodic remounting, forced playback commands and
  extra controls on the full-screen [native page](https://developer.apple.com/documentation/watchkit/nowplayingview).
- **Explore an optional time-remaining display on the timer.** A read-only
  [SystemMusicPlayer](https://developer.apple.com/documentation/musickit/systemmusicplayer)
  query for playback status, rate, elapsed time and current song duration
  type-checked for iPhone and was explicitly unavailable on watchOS. Test
  [authorized](https://developer.apple.com/documentation/musickit/musicauthorization)
  Apple Music only. Request a timestamped sample using [Watch Connectivity](https://developer.apple.com/documentation/watchconnectivity/wcsession/sendmessage%28_%3Areplyhandler%3Aerrorhandler%3A%29).
  The [short physical trials](#follow-up-experiments) established feasibility
  with a running, opted-in phone probe. After a cold launch, the probe
  deliberately withheld Music timing until the user opted in again.
  A phone can answer while reporting the Watch unreachable, and a second
  send [did not guarantee recovery](../tools/song-bridge/STARTUP.md).
  Hide the estimate on stale or ambiguous data. Require two fresh readings
  before showing seconds again. The [bright-screen comparison](../tools/song-bridge/DIAL_COMPARISON.md)
  measured requests and delays. Repeat with real wrist wakes after idle,
  screen sharing off and the clock alone as a control. Measure both
  batteries, missed seconds and first useful reading.
  Leave teaching independent of the phone. No Amazon Music countdown was
  demonstrated.

## Recheck the increments

Save the Python example below as `work/increments.py`. Try it first with
these synthetic records. Only the timer step should fit (1 of 1).

```sh
python3 work/increments.py <<'LOG'
2026-01-01 12:00:00.000 Df TeachingTimer[1:1] setVolume to: 0.125000 endpoint: test
2026-01-01 12:00:00.100 Df TeachingTimer[1:1] setVolume to: 0.126125 endpoint: test
LOG
```

For a private review pass compact Watch log exports as arguments. Use the
same local time zone, millisecond timestamps and six-decimal native setters.
This review covered 53 overlapping exports and 3,301 unique
setter records. The timestamp, process, PID and value remove duplicate copies
at millisecond precision. Keep different Watches separate. Retained logs can
omit calls. The results describe the available sample, not an incidence rate.

```python
from collections import defaultdict
from datetime import datetime
import fileinput
import re

events = set()
pattern = re.compile(r'(TeachingTimer|NanoNowPlayingViewService)\[(\d+):.*?setVolume to: ([01])\.(\d{6}) ')
for line in fileinput.input():
    match = pattern.search(line)
    if match:
        name, pid, whole, frac = match.groups()
        events.add((datetime.fromisoformat(line[:23]), name, pid, int(whole + frac)))

previous, deltas = {}, defaultdict(list)
for t, name, pid, value in sorted(events):
    key = (name, pid)
    t0, old = previous.get(key, (t, value))
    previous[key] = (t, value)
    interior = 0 < min(old, value) and max(old, value) < 1000000
    if 0 < (t - t0).total_seconds() <= 1 and old != value and interior:
        deltas[name].append(abs(value - old))

for name, changes in sorted(deltas.items()):
    # 8 times a millionth unit keeps both candidate steps integral.
    for step in (3000, 3125):
        fits = sum(abs(8 * d - step * round(8 * d / step)) <= 8 for d in changes)
        print(name, step / 8000000, fits, len(changes))
```
