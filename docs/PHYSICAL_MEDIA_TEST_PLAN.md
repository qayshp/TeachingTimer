# Supervised physical media test setup

The October 31 plan below describes a supervised run. A subsequent physical
comparison reproduced frozen progress in the bare embedded Now Playing view and
Apple’s workout sample, while Apple’s standalone Now Playing app advanced on the
same playback. Apple received the comparison and a Watch sysdiagnose under
FB25379883. Use the [minimal probe and comparison](MEDIA_PROGRESS_INCIDENT_2026-11-19.md)
when checking a new watchOS version. For the separate timer-volume drop, use
the [Control A and Isolated B comparison](#timer-volume-comparison).
The [roadmap](ROADMAP.md#next-work) sets priorities. Arrange each physical
session with the owner first. No unattended test is scheduled.

For shorter diagnostic trials, see the December 29 proposals to
[vary the prior timer level on one output](MEDIA_DIAGNOSTICS_2026-12-29.md#one-output-three-starting-levels)
and [republish one accurate position during steady Watch playback](MEDIA_DIAGNOSTICS_2026-12-29.md#one-update-during-steady-playback).
The [Simulator comparison](../tools/watch-audio-probe/RESULTS.md#check-the-transport-before-judging-progress)
now covers the second proposal. An identical publication could be suppressed
at the source. Check actual delivery and use an advancing reference on hardware.

## Timer volume comparison

**Question for [#3](https://github.com/qayshp/TeachingTimer/issues/3).** Does
moving the retained volume host outside the one-second drawing subtree prevent
an incorrect first write while preserving immediate response? The merged
[`ContentView`](../TeachingTimer/ContentView.swift) already isolates the
*media page* (#18). [Draft #33's design](https://github.com/qayshp/TeachingTimer/blob/219d6367b7ddc0e9461736d2f4f861fe423f4359/docs/VOLUME_HOST_ISOLATION.md)
also moves the timer's volume view and static controls. It keeps the native
companion adapter and focus rules. Other layout and redraw effects could
contribute to a difference.

1. Use the matched physical builds from the maintainer. [Recover both sets
   of source](DIAGNOSTIC_TOOLING.md#recovering-history) from main for an
   unsigned rehearsal. Control A is build 67 source (`f06755f`). Isolated B
   is `8ef9379`. Signed binaries stay private. Confirm both installed
   identities before testing. Preserve
   the regular teaching app and avoid testing during a live class.
2. Fix the player and track. Privately identify the room and physical USB-C
   adapter from November 26 when available. [Different adapters can share
   identifiers](APPLE_FEEDBACK.md#november-26-volume-drop-on-the-10-candidate).
   Label any substitution. Use a quiet, safe test setup.
3. Start with iPhone speaker volume at zero. In one trial leave the timer
   in the background. In another, use the timer on the speaker first, verify
   a small increase on the phone and return the speaker to zero. Background
   the timer. Pause playback for each route change.
4. Connect USB-C. Confirm the intended output, audible playback and the
   same nonzero phone level **before** reopening and again **before** the
   first turn. Record wrist state, any intervening standalone Now Playing
   screen and time since reopening. Make one short upward physical Crown
   turn. Record the ring, phone level, sound and first-response delay.
   Repeat both trials on B with the same starting conditions.
5. Stop turning if the volume drops. Preserve timestamps and both readings
   before recovery where practical. With permission, [collect evidence](WATCH_LOG_COLLECTION.md)
   and compare writes with the actual endpoint. If necessary recover through
   the embedded player or phone. For each recovery attempt record the page,
   Crown direction and phone level before and after. Check both controls for
   reads and writes separately, especially if one reports 100% during quiet
   playback (see [December 18 recovery](APPLE_FEEDBACK.md#december-18-reversed-volume-recovery)). Distinguish a wrong write (#3) from Crown
   events without a write [as seen in #2](APPLE_FEEDBACK.md#december-10-timer-crown-nonresponse).

If clean, try a brief Home return with the output unchanged, then a separate
AirPlay-to-USB-C handoff while the timer is backgrounded. Change one factor
per comparison. A short return cannot reproduce hours of suspension by itself.
[AirPlay A/B trials](https://github.com/qayshp/TeachingTimer/pull/33#issuecomment-7356543879)
did not discriminate. Both variants rising is inconclusive. A failure on A
needs repeatable comparison against B, including latency and missed first turns.

**Observation can change playback.** In [November rehearsals](https://github.com/qayshp/TeachingTimer/blob/219d6367b7ddc0e9461736d2f4f861fe423f4359/docs/PHYSICAL_MEDIA_TEST_PLAN.md)
iPhone Device Hub sharing coincided with silent Apple Music. Apple Music
was audible through iPhone Mirroring where Amazon Music was silent. Amazon
worked directly on the phone speaker. The cause is unknown. Establish
a working baseline without sharing if needed. A remote scroll or ring
animation alone cannot verify physical Crown response.

## Volume reads around wake

Use the supervised setup above. Separate a [late volume update from a
conflicting client read](APPLE_FEEDBACK.md#december-19-review-of-companion-volume-timing)
before testing the first Crown write.

1. Keep the track, player and Watch build fixed. Choose two distinct, low
   output levels. Pause for route changes. Start on the embedded page and
   switch the phone output while the Watch sleeps. Repeat with the Watch awake
   and again with the timer selected. Record the phone route and level.
2. On wake, leave the Crown untouched. Record the page actually visible,
   automatic refresh and indicator before any adjustment. A mismatch is a
   useful result by itself. Preserve it and avoid turning into an unknown level.
3. For an agreed capture, compare the phone route event and matched volume
   message IDs with Watch receipt, the Watch service's output and endpoint
   observations, and each client's query and model. Use the Watch clock for
   ordering. Exclude Watch-local queries. Record missing evidence as unknown.
4. Classify whether the wrong read preceded receipt or followed a correct
   service update on the same route. Track writes separately. A Crown press
   or screenshot gesture cannot establish a deliberate volume turn. A clean
   run does not rule out the intermittent drop.

### Last timer write and wake timing

The [December 31 field comparison](MEDIA_DIAGNOSTICS_2026-12-29.md#december-31-usb-volume-and-crown-input)
changed both the time since wake and the preceding page. Test them separately
outside class with a disconnected or independently limited receiver.

1. Keep the player, route, timer page and retained control fixed. Leave the
   last timer write at zero or a measured low nonzero level. Use the phone
   to set the same distinct, low nonzero target in both trials.
2. After about three minutes dimmed, check the route, phone level and ring.
   Stop on disagreement. Otherwise try one small, known upward turn on wake.
   Repeat each starting level with a five-second wait after wake. Record
   actual timing and any page takeover. Stop on a drop and preserve evidence
   before recovery.
3. Compare the [first write](MEDIA_DIAGNOSTICS_2026-12-29.md#one-output-three-starting-levels)
   and paired output against the previous timer level and the phone target.
   Score a zero, missing write and correct increase separately. A zero alone
   cannot identify the starting value. For nonresponse, use a separate trial
   away from either volume limit with a known direction and working reference.

## Timing the embedded controls

Use one installed build, track, player, output and comfortable starting level.
Verify that playback is audible and the phone position is advancing before
each trial. Keep iPhone Device Hub screen sharing off if it silences the
player. With consent, record both physical screens and the gesture on one
timeline. A Mac mirror alone can introduce delay or miss frames.

1. Compare a swipe from timer to media with a wake while media stays selected.
   For wake trials allow at least 30 seconds **dimmed** and 60 seconds since
   any media refresh. Check for `page_entry` or `long_dimmed_wake` in the
   [journal](INTERFACE_DIAGNOSTICS.md). Record a background return or a
   suppressed wake separately.
2. Mark the end of the swipe or wrist raise and the first visible media frame.
   Time the first ring position consistent with the phone. Keep watching for
   another stall. Observe the ring without touching controls first, since
   Pause or Play can update it.
3. In separate trials, record when the first tap or small Crown turn happens
   after the transition, then measure from that input to the first corresponding
   phone play-state or volume change. Check both Pause and Play. Record missed
   inputs, unexpected drops and repeats separately. Stop turning on a drop.
4. Compare matched trials by action and report the number, range and timing
   uncertainty. A successful first attempt only bounds when the control became
   ready. A journal callback alone cannot time visible or audible recovery.

## December 2 quiet-speaker to AirPlay comparison

### Initial comparison

The physical Watch ran Beta `1.0 (261130.1109.76)`, the same build that had
previously sent zero in a separate AirPlay run. One Apple Music trial kept
the timer in the background while the iPhone speaker was selected. The other
verified that the timer Crown worked on the quiet speaker before returning to
AirPlay. Both used the same Apple TV and paused playback during the route change.

| Timer on quiet speaker | AirPlay slider before → after reopening Beta | First upward Crown movement |
| --- | --- | --- |
| Unused | ~17% → ~17% | Ring rose, slider rose to ~24% |
| Used | ~22% → ~22% | Ring rose, slider stayed at ~22% in the sampled frames |

Neither trial reproduced the drop to zero. The first measured Crown movements
came minutes after reopening, so these trials do not measure immediate reentry.
The second trial included a phone-side AirPlay level adjustment before reopening
and a track change before the Crown movement. The app journal recorded a focus
call returning for the same retained native control in both trials. Actual
Crown focus and the native volume request for the second turn were unobserved.
These are screen measurements from one run per arm. The contribution of prior
speaker interaction remained open.

### Matched AirPlay level repeat

Both trials used the same installed Beta, Apple Music track and Apple TV.
Playback was paused for the route switches and resumed from 0:00. The
AirPlay levels were set before speaker playback and checked again before
the timer reopened. No phone-side volume adjustment followed either final
switch to AirPlay before the test turn.

| Timer on quiet speaker | AirPlay slider before reopening | First upward Crown movement |
| --- | ---: | --- |
| Unused | 24.0% | Ring rose, slider rose to 30.4% |
| Used to raise the speaker from 10.3% to 15.8% | 24.3% | Ring dipped, slider emptied while playback continued |

These percentages are screen estimates. The first visible slider changes came
about six seconds and two seconds, respectively, after the timer appeared.
The actual Crown event timestamps were unavailable. The maintainer also
reported wrist-down display sleep and a return to Now Playing before the
failing turn. The Watch journal showed the same retained control and a
background-return focus call in both trials. The repeat establishes the drop
under this combination of conditions. Prior speaker use, wrist state and
reentry timing still need to be isolated. [Apple follow-up](APPLE_FEEDBACK.md#december-2-airplay-volume-follow-ups)

## Purpose

Compare steady song progress, the update after page reentry, and the
[wake refresh introduced in build 24](MEDIA_WAKE_REFRESH.md). Record whether Pause and volume still work. Paired Simulator
media discovery remains open under FB25294079. The [October 30 incident](MEDIA_PROGRESS_INCIDENT_2026-10-30.md)
records the original classroom observations.

## Supervised comparison (20–30 minutes)

| Step | Action | Evidence / exit condition |
| --- | --- | --- |
| 1. Prepare | Record Watch/iPhone/Mac OS, app build, intended audio source/output, battery and device IDs privately. Agree on quiet output and a fixed end time. Copy existing journals. | Explicit target devices and output confirmed; stop if source/route is ambiguous. |
| 2. Control rehearsal | Select Watch/phone in Device Hub; navigate the installed app and capture its screen. Verify one deliberate page switch and recovery. | Actual visible action confirmed, not just a successful automation command. No passcode storage or automated unlock attempts. |
| 3. Known playback | Start an agreed local track on iPhone. Prefer a separate native fixture with actual playback position and metadata timestamps; repeat later in the normal player. | Audible/observed playback, known duration, and independent position reference. The public Simulator fixture is available; physical signing/installation and validation are pending. |
| 4. Observe | Compare continuous screen sharing with a disconnected observation interval. Try short (~10 s), medium (~35 s) and longer (~70 s) dim/wake intervals, including recurrence soon after refresh. | Confirm actual dim/wake. Simulator Lock is not assumed equivalent on hardware. Reconnecting the mirror may itself affect reproduction. |
| 5. Capture before recovery | On suspect progress, save a short recording showing two positions several seconds apart, phone position/play state and exact times. Then one page-away/back recovery. | Freeze candidate distinguished from paused playback, track change or a stale Mac mirror; record recovery duration and recurrence. |
| 6. Finish | Stop test audio and session, save journals. At first useful failure collect one diagnostic capture and validate transfer/archive. | Known stopped audio, saved evidence, readable result, no repeating capture loop. |

An external camera can verify the physical screen if mirroring is suspect; it is
optional and arranged with the maintainer. No visual-only algorithm can establish
that the physical Watch was frozen from a possibly stale mirror alone.

## Minimal harness to prepare after the rehearsal

- Explicit Watch and phone IDs; bounded stages, maximum duration/cycle count,
  timestamped action records and a stop control. One input driver owns Device Hub.
- Record requested action, confirmed UI, file-transfer outcome and playback
  position independently. Native host callbacks do not prove pixels or volume.
- Use screenshots/short recordings at transitions rather than all-night video.
  Keep evidence private in a new incident folder with build/OS/source metadata.
- On lock screen, lost connection, unexpected route, ambiguous UI or screen-sharing
  interference: stop input and report. Do not restart/re-pair, store passcodes,
  force-close apps repeatedly or start multiple sysdiagnoses.
- Check disk space and output route before playback; finish with audio stopped.
  A phone-reported volume value is not a measurement of audible sound.

Appium's current watchOS support is Simulator-only; do not assume it controls a
physical Watch. Device Hub input and wake behavior must be established in the
rehearsal. The existing Simulator helper intentionally rejects physical-device
selection; do not remove that guard to reuse it here.

## Later comparisons and overnight gate

A separate diagnostic identity or minimal native-view probe may compare refresh
on/off without overwriting the teaching build. Capture original progress before
the wake refresh recreates the view. A normal-looking post-refresh frame
alone cannot show whether a freeze occurred.

Only after the supervised control/observation loop works should we arrange a
60–90 minute unattended run, capped cycles/data and stop-after-first-useful-failure.
Do not infer permission to schedule it from this preparation. A test on a charging
Watch also does not substitute for moving/wrist-down classroom validation.

Then reuse the harness for Home → return Crown recovery, tap refresh, no-playback
startup, real output changes, blank native view, track changes and Pause/Resume.
Do not combine those with the first progress experiment. Give Apple the smallest
verified reproduction, exact timeline, versions and diagnostics, with remaining
unknowns explicit.
