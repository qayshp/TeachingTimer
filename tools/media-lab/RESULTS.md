# What changed in the media investigation

December 29, 2026 · Xcode 27.3 (27C47) · unpaired SE 3 40 and 44 mm
Simulators on watchOS 27.3 (24S308), unless marked **physical**.
Experiments on `research/media-reliability` use the teaching source from
`4cfaa94`. They change no shipping targets, entitlements or release settings.
[Prior evidence](../../docs/MEDIA_DIAGNOSTICS_2026-12-29.md) explains why
we separated progress, wrong volume writes and missing writes.

| Question | Finding | Next useful check |
| --- | --- | --- |
| [Frozen progress #8](https://github.com/qayshp/TeachingTimer/issues/8) | Repeats without a paired phone or the teaching app. A speed increase moved the embedded arc backward. | Run the [source package](../progress-reproducer/README.md) on another runtime. Preserve both hosts and the independent clock. |
| [Volume drop #3](https://github.com/qayshp/TeachingTimer/issues/3) | Withholding a specific update can separate the native adjustment state from the getter. Recreating the widget did not repair it. | Compare the [first physical request](../native-volume-probe/README.md#one-output-and-three-starting-levels) with three distinct measured levels on a fixed output. |
| [Missing writes #2](https://github.com/qayshp/TeachingTimer/issues/2) | [Retained app journals](../native-volume-probe/RETURN_TIMING.md) show calls during active use, even before missing writes. | Check the first physical turn, write and applied change separately. |
| Song seconds on the clock | A separate Watch probe showed [Apple Music seconds with the phone locked](../song-bridge/PHYSICAL.md#what-survived-phone-lock). Some time-sensitive readings went missing. | Compare a short request on demand with continuous polling and a clock alone after idle periods. Measure both batteries. |

## The ring behaves as if it uses an earlier time

For a fast reproduction use [one uninterrupted playback](../progress-reproducer/REPRODUCE.md)
and then the speed change. No account, Song Bridge, iPhone or accessibility
polling is required. The [40 mm results](../watch-audio-probe/RESULTS.md)
include reverse order and captures before Play. The old source could advance
while watchOS presented it as paused. The Simulator source now explicitly
sets its playback state **once** after Play. Reject a Play icon or a stalled
standalone reference for the steady-playback comparison.

With the [44 mm inspection tools](README.md) we can compare
the accessible percentage with the visible arc, elapsed player samples
around each screenshot and the position and rate last published. The
following are distinct trials with the same 180-second silent source.
Repeated percentages indicate separate observations. A clock change or
source update alone cannot establish movement.

| Intervention | Embedded results | Standalone reference |
| --- | --- | --- |
| Steady playback | Bare and teaching app each held at 1% over six samples. Zero ring pixels changed. | 3, 9, 15, 20, 26, 32% |
| One accurate republish, or redraw the host's marker each second | Stays at 1%. An equivalent update can be coalesced. Even a [queue change](../watch-audio-probe/RESULTS.md) visible to the service failed to restart movement. | The reference moved without repeated messages. |
| Replace the native view once at +28 s | 1 → 17%, then stuck at 17% | No replacement necessary. |
| Seek from about 30 s to 120 s | 1 → 51%. Open later and the same seek gives 9 → 59%. | Late entry gives 11, 13, 15 → 70, 76, 82%. |
| Real Pause, then Play in the control | At 42.837 s the paused screen showed 24%. After 10.496 s paused, the pre-pause arc of 37° became 16° and held. | 24% paused, then 26, 32, 38% after 11.168 s paused. |
| Slow to 0.5× | 1 → 9% or, with later entry, 9 → 13%. Both held. | 18, 21, 24% after the change. |
| Speed up to 1.5× at +30 s, after opening late | Bare 9 → 5%, teaching 9 → 6%. Both arcs measured 38° → 24° and held for three later samples. | 11, 13, 15 → 22, 31, 40%. |

**Prediction.** Take the time that would have produced the first displayed
position. Evaluate the next publication at that same time. If the display
froze 16.2 seconds into a three-minute track (9%), then a rate change at
30 seconds gives the following predictions, before rounding.

```text
position = published position + new rate × (16.2 − publication time)
0.5×     = 30 + 0.5 × (16.2 − 30) = 23.1 seconds, about 13%
1.5×     = 30 + 1.5 × (16.2 − 30) =  9.3 seconds, about  5%
```

Moving halfway toward the new position also predicts 13% for the slow trial,
but still predicts 13% for the fast one. The new position alone would give
about 17%. The live player was already above 20% by the first later sample.
The backward jump separates these explanations. The pause comparison also
fits a 10.496 s subtraction at 2° per second. Shorter pauses were ambiguous
or clipped to zero. A transient zero during source preparation appeared
even with the working standalone host.

A [second run without XCTest](../watch-audio-probe/RESULTS.md#follow-up-on-the-44-mm-simulator)
gave 33° → 17°. The original one-view host in the
[extracted package](../progress-reproducer/README.md) gave 33° → 18° at
40 mm. In each case the embedded service logged Playing and 1.5× near 30 s.
Its log cannot establish which private view used that value. Both the
accessible value and the pixels froze in the instrumented runs. That makes
a purely visual failure with a current accessible value unlikely here.
A stale calculation time, an animation timeline that stopped advancing and
equivalent behavior deeper in watchOS remain possible.

**Verification.** The 44 mm review covered 25 completed XCTest media runs
and 157 frames, using player builds 4–9 and the unchanged Debug teaching
app where specified. Tooling milestones are `6b56914`, `fea0359`, `4d9f05a`,
`2ed45b9`, `9f8ed1f` and `ea9ccd7`. Maximum sampled player-clock error was
49.95 ms. This measures source deviation. It cannot bound on-screen delay. A separate pixel
review agreed on the 139 earlier frames it checked. The speed-up trials
followed that review. Signposts observed host activity. A SwiftUI profiling
attempt yielded no usable update data even in the ticking control. No inference
from absent trace events. See [capture quality](../watch-audio-probe/RESULTS.md#capture-quality)
for failed 40 mm attempts and timing exclusions.

The [automated review](README.md#automated-review) rechecked 46 capture
sets and 293 frames across the two sizes, including those 25 runs. This
is a count of accepted capture sets, including repeats and package runs.
It cannot measure how often users experience a stall.

**Physical.** On a 40 mm SE 3 running watchOS 27.2.1 with iOS 27.3,
the existing bare build 1 held at 319° while the phone's Music position
advanced from 3:46 to 4:06 on AirPlay. All 1,514 sampled pixels were
unchanged. The next item appeared, still with Pause, but no bright arc
appeared in four samples from 0:04 to 0:36. Device Hub captures were
sequential. The system comparison was unusable because playback had stopped
at 0:37 and the route changed. Its cause is unknown. Use the earlier
[physical reference](../../docs/MEDIA_PROGRESS_INCIDENT_2026-11-19.md)
separately. No physical speed change was attempted.

## What the volume experiment can establish

- [First writes](../native-volume-probe/VOLUME_SCORING.md) (`aeb9895`).
  The native clients show distinct step sizes. Several baselines can fit
  the same write. A clipped zero cannot identify one.
- [Before input](../native-volume-probe/VOLUME_PIXELS.md) (`1091d02`).
  A ring can expose a large discrepancy without moving the Crown.
  No numeric accessibility value was available in the bare volume trial.
  Hands, overlays and an unavailable state can make a screenshot unscorable.
- [Eight host and class trials](../native-volume-probe/README.md#december-29-2026-simulator-results)
  (`df8d890`) vary retention, host placement and setup order independently.
  The probe itself once used a stale rendered page. We corrected it in the
  probe. [Real app checks](../native-volume-probe/SELECTION.md#class-dismissal-and-swipes-in-the-teaching-app)
  (`b65d859`) saw 38 complete request, call and return sequences, including
  the 250 ms refresh delay. The [interrupted refresh test](../native-volume-probe/SELECTION.md#leaving-during-a-pending-refocus)
  (`333f0ca`) superseded all four pending requests during page changes.
  This used a synthetic revision change and measured no physical input latency.
- [Callback subsets](../native-volume-probe/SELECTION.md#which-callbacks-synchronized-the-stale-values)
  (`ad67ed8`, `0b130ed`, `1c76cba`). Against a fake source at 62.5%,
  all 32 batches containing the volume callback synchronized both internal
  values. The other 32 kept the old 0 or 25%. Retained refocus preserved
  the stale level. A replacement started at zero **before** the fake backend
  attached. All six action trials recovered after complete delivery. No
  outgoing setters. Ordinary log signatures could not distinguish the two
  states. No proof of a lost callback or a zero-producing gesture on hardware.

**Physical.** The [class probe](../native-volume-probe/RETURN_TIMING.md) called
`focus()` during a brief inactive interval on four returns. The shipping
code waits before setup. Across 17 returns in retained app journals there
were no calls to acquire focus between the two activations. All 111 calls
across those journals returned with the scene and app active. The journals
cannot establish Crown ownership. Keep the current delay.

We stopped before turning the Crown because the resting probe control did
not provide a trustworthy level. No physical volume comparison was scored. Keep both setup orders. A class can start before its audio route
exists. Do not rebuild the production control, automatically restore volume
or trade reliable first turns for a cosmetic reset on this evidence.

## Optional song cue

[Song Bridge](../song-bridge/README.md#physical-silent-comparison) separates
the iPhone timing experiment from passive foreground volume samples.
Physical stopwatch transport used `dafc10a`. The later model (`158132b`)
keeps the upper bound on time left from moving later. The
[teaching-face replay](../song-bridge/README.md#teaching-face-layout-experiment)
(`5d27f8e`) exercises it with synthetic timing only. It preserves the dial
and volume position and hides unavailable timing. The stricter
[paired analysis](../song-bridge/README.md#reproduce-and-analyze) (`57e938c`)
requires more than contact. Simulator error 7018 did not predict physical
Watch Connectivity behavior.

The [physical Music runs](../song-bridge/PHYSICAL.md) used `04747ad` and
`ed2950f`. A locked iPhone answered the returning Watch. Captures showed
amber 10 through 2, then Ended. The next song took about six seconds to
appear. Another trial missed several critical seconds. Switching to Amazon
Music hid the estimate. All 38 passive phone volume readings during two
checks reported speaker at zero despite adjacent Music screens showing
AirPlay. Keep this reading out of both timing and volume recovery.

[Startup comparisons](../song-bridge/STARTUP.md) found a reply despite an
unreachable flag and a separate pair of sends with no callbacks observed.
After a cold start the phone answered with no timing until opened.
Music required a new opt-in in the probe. Keep estimates optional, require two fresh readings
and check both devices' energy use before considering a teaching feature.

## Recheck the branch

At `e082aaa` the [repository checks](../../CONTRIBUTING.md#which-checks-to-run),
16 Swift suites and 622 tooling tests passed locally. The standard Simulator
fixture build and offline input guards passed. The revised [probe labels](../song-bridge/README.md#local-display-check)
were verified in local previews and the unsigned device build compiled.
The physical pair retained `ed2950f`. These commands run from the
repository root. Choose a fresh output directory. They do not launch a device.

```sh
python3 scripts/check-repository.py
sh scripts/check.sh
sh scripts/check-tools.sh
sh scripts/check-simulator-tools.sh work/media-standard-tools
```

The standard build covers the base fixtures. Follow [Song Bridge](../song-bridge/README.md#build-and-operate),
[selection](../native-volume-probe/SELECTION.md#does-it-happen-with-the-actual-adapter)
and [media snapshots](README.md#accessible-progress-and-volume) separately
for additional targets and live Simulator runs. Use only synthetic data in
Git. Keep [hardware captures private](../../docs/LOCAL_ARTIFACTS.md).
