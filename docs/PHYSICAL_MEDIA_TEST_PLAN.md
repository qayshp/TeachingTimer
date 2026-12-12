# Supervised physical media test setup

The October 31 plan below describes a supervised run. A subsequent physical
comparison reproduced frozen progress in the bare embedded Now Playing view and
Apple’s workout sample, while Apple’s standalone Now Playing app advanced on the
same playback. Apple received the comparison and a Watch sysdiagnose under
FB25379883. Use the [minimal probe and comparison](MEDIA_PROGRESS_INCIDENT_2026-11-19.md)
when checking a new watchOS version. For the separate timer-volume drop, use
the [Control A and Isolated B comparison](ROADMAP.md#next-work).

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
