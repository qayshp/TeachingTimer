# Does the timer ask for Crown focus while inactive?

**No such call appeared in the two retained app journal pairs.** The short
inactive interval seen in the separate volume probe did recur. The timing
of the call differed. A returned `focus()` establishes only that the
WatchKit method returned. Neither actual Crown ownership nor volume writes
are recorded by these events.

## Offline recheck · December 29, 2026

Each row covers a full retained window across several launches. The samples
include multiple builds and both update and refocus paths. Count only
requests to acquire focus. Exclude `resignFocus()`.

| Pacific dates in 2026 | Returns from background (timer / media) | Setup cancellations before second active | Requests | Calls and matching returns | Delayed returns | Superseded requests |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Dec 3–10 | 6 / 2 | 5 | 57 | 55 | 10 | 2 |
| Dec 11–18 | 3 / 6 | 3 | 56 | 56 | 25 | 0 |

All 17 background → active transitions next went inactive after **22–126 ms**
(median 45 ms), then active again **185–557 ms** after the first activation
(median 340 ms). No positive focus request, call or return occurred between
activations. All 111 calls and returns recorded both scene and app active.
One Dec 18 tap requested focus with the scene inactive and app active.
The scene was active by the delayed call. Both skips had a newer request
and a class sheet requested in the last view snapshot.

- **Dec 10.** The afternoon return went inactive at +99 ms, canceled setup
  at +109 ms and reactivated at +491 ms. The class sheet interrupted the
  retry. The delayed request was skipped at +1.978 s. An immediate focus
  request at sheet dismissal returned at +3.652 s, 61 ms after its request.
  The same control took 62 ms before a successful morning interval. All four
  later taps returned in 260–268 ms. The last tap and a media return took
  264 and 8 ms respectively before the [two no-write windows](../../docs/MEDIA_DIAGNOSTICS_2026-12-29.md#input-without-a-write).
- **Dec 18.** The media returns before the [two successful timer increases](../../docs/APPLE_FEEDBACK.md#december-18-reversed-volume-recovery)
  took 13 and 6 ms from request to return. The write outcomes above come
  from the prior incident reviews. The app journals alone cannot score them.

## Physical probe on December 29

On a 40 mm SE 3 running watchOS 27.2.1, the [separate probe](ProbeLifecycle.swift)
kept the same control in class 1. It used the isolated, class-first arm with
staging off. The first background interval spanned 8 h 44 min by wall clock.
Each row below uses milliseconds on the probe's uptime clock relative to
the first active event. No Crown turns or independently scored output changes.

| Return | Focus requested | Inactive | Called | Returned | Active again |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 22 | 43 | 282 | 289 | 421 |
| 2 | 17 | 37 | 280 | 282 | 400 |
| 3 | 16 | 25 | 278 | 284 | 367 |
| 4 | 7 | 17 | 265 | 267 | 362 |

All four delayed calls returned during the inactive interval. The same
250 ms delay can behave differently depending on when it starts.
The [timer](../../TeachingTimer/RefreshableCompanionVolumeControl.swift)
waits one cancellable second on the active timer page before setup. A
[retained refocus](../../TeachingTimer/CompanionVolumeControl.swift) then
waits another 250 ms. The [class sheet](../../TeachingTimer/SharedClockPage.swift)
can interrupt that request. A new test should interrupt this second wait
with the sheet, verify the obsolete call is skipped and check the first
write independently. These observations give no reason to lengthen the delay.

## Recheck a matched pair

Run from the checkout root with Python 3.9+ and Pacific time zone data.
Use private copies from one collection. Run again with the other pair and
`--day 2026-12-18`. Never concatenate overlapping exports.

```sh
python3 -B tools/native-volume-probe/return_timing.py \
  work/private/RuntimeDiagnostics.json work/private/InterfaceDiagnostics.json \
  --day 2026-12-10
python3 -B -m unittest -v Tests/test_volume_return_timing.py
```

The [reader](return_timing.py) joins the [two journals](../../TeachingTimer/RuntimeDiagnostics.swift)
within a launch by monotonic elapsed time. Each `windows` entry starts at
background → active. Only consecutive inactive → active scene events finish
it. No duration cutoff is imposed. Another transition or the launch ending
early counts as `excluded` (zero here). Tied event times, broken scene
history or incomplete positive request chains invalidate the report.
Missing entire sequences can escape detection.

Times are milliseconds from first activation. `focus` lists stage, offset
and scene strictly between activations. `states` counts scene/app pairs for
the whole export. `--day` adds `dayFocus` without changing those totals.
Its `sinceRequestMs` uses the control's elapsed clock. `sinceActivationMs`
is null without a preceding recorded background return in that foreground
period. The last scene callback and sampled application state can differ.
Keep the original journals private.
