# Scoring native volume requests offline

[score_volume.py](score_volume.py) reads local compact Watch logs and prints
JSON. It has no device, network or volume control operations. Keep real inputs,
plans and output private. Process IDs and raw log lines stay out of the report.
Trial labels, times, levels and ages can still identify an incident.
Run from the repository root with Python 3.9 or later.

## Compare a single first request

```sh
SCORE=tools/native-volume-probe/score_volume.py
python3 "$SCORE" compare 0.222500 timer=0.231875 model=0.125000 phone=0.9109375
python3 "$SCORE" compare 0.500391 service=0.500000 --step 0.000390625
python3 -m unittest discover -s Tests -p 'test_native_volume_score.py' -v
```

Use measured values between 0 and 1 with up to nine decimal places. The
default timer step is 0.000375. Arithmetic uses integer billionths. For each
candidate the nearest signed integer step count minimizes the absolute
residual, with exact half steps rounded to even.

```text
residual = first request − (candidate + nearest steps × step)
```

One millionth of absolute residual is allowed for six-place log rounding.
In the first example, timer −25 and model +260 both fit exactly. Phone
−1,836 misses by +0.0000625. A residual measures compatibility. It cannot
identify the stored baseline. Never interpret the step count as Crown
detents, gestures or applied volume. Keep coarse readings separate.

- `ambiguous_baselines` means different numbers fit. `same_level_multiple_sources`
  means multiple sources supplied the same fitting number. `overlappingGrids`
  lists candidate pairs whose tolerance bands intersect even before a turn.
- `single_fit` only compares the stated choices. `no_fit` can reflect a
  missing candidate or different increment. `zeroStepFits` includes matches
  consistent with no change. With no candidates the result is `no_candidates`.
- A first request of zero or one is `boundary_unscored`. Preserve it even if
  the next write is interior. Clipping can erase the evidence needed to infer
  the originating level.

## Measure increments and handoffs

Use a single Watch and local time basis per invocation. Keep separate boots,
process lifetimes and routes apart when interpreting handoffs. Export compact
millisecond timestamps and six-place `setVolume to:` and `MPLogVolume volume:`
values. Redacted or malformed values from a recognized client stop the run.
Supply exports as separate paths for overlap handling. With no paths the tool
reads standard input.

```sh
python3 "$SCORE" increments <<'LOG'
2026-01-01 12:00:00.000 Df TeachingTimer[1:1] setVolume to: 0.125000 endpoint: test
2026-01-01 12:00:00.100 Df TeachingTimer[1:1] setVolume to: 0.126125 endpoint: test
LOG
```

Only the timer step fits this pair. The next example scores two contrasting
historical windows. Replace `"$EXPORTS"/*/v` with your private export paths.
`phone` is a separately documented prior reading. Watch exports alone cannot
establish it. For new trials specify the windows and candidates before looking
at the writes. The historical windows below were chosen retrospectively.

```sh
mkdir -p work/volume-offline
cat > work/volume-offline/windows.json <<'JSON'
[
  {"name":"afternoon","start":"2026-12-04 14:50:49","end":"2026-12-04 14:50:51"},
  {"name":"evening","start":"2026-12-04 19:49:15","end":"2026-12-04 19:49:17",
   "candidates":{"phone":"0.9109375"}}
]
JSON
python3 "$SCORE" handoffs work/volume-offline/windows.json "$EXPORTS"/*/v
python3 "$SCORE" increments "$EXPORTS"/*/v
python3 "$SCORE" increments --start '2026-12-04 00:00:00' --end '2026-12-04 18:00:00' "$EXPORTS"/*/v
python3 "$SCORE" increments --exclude-date 2026-11-26 --exclude-date 2026-12-04 "$EXPORTS"/*/v
```

Windows include the start and exclude the end. Each requires a distinct
`name`, `start` and `end`. Use the following optional fields.

| Field | Meaning |
| --- | --- |
| `process` | `timer` (default), `embedded`, `probe` or `selection`. The two diagnostic hosts use the timer step as a hypothesis. |
| `pid` | Explicit target process ID for a mixed window. Otherwise `multiple_processes` prevents scoring. PID reuse remains possible. |
| `historySeconds` | Default 3,600, maximum 86,400. Zero disables auto-selection of candidates. |
| `candidates` | Up to 20 named measurements, such as `phone`, `ring` or `earlierModel`. Use simple labels. `prior_` is reserved. |
| `step` | Calibrated step if different from the historical timer or embedded step. |

The tool adds the latest model and setter **before the window opens** for
the chosen process and the other client. The chosen process must match the
first request's PID. A mixed peer history or tied latest readings omit that
candidate. Ages are measured to the first request. A later model update,
route change, export gap or poorly chosen window can invalidate the comparison.
A first millisecond with conflicting requests is unorderable.

For setters and model reads the deduplication key is millisecond, process,
PID, event kind and scalar. Only `Sending UIEvent type: 7` entries with
`to windows: 1` count as dispatches. For each subtype in one millisecond
and process, keep the highest multiplicity in any one export. Partial overlap
can hide repeated events. Dispatches strictly before the first request and
those tied with its millisecond are reported separately. Counts for the
whole window include later events. `dispatch_without_setter` and
`no_dispatch_or_setter` distinguish window input evidence from its absence.
Neither establishes complete capture or native widget delivery.

## Before a supervised three-level trial

Use the [matched protocol](README.md#one-output-and-three-starting-levels)
and [physical precautions](../../docs/PHYSICAL_MEDIA_TEST_PLAN.md#volume-reads-around-wake).
Record the three measured levels and trial order privately before starting.
Reverse the order for a second block. Keep a separate card for each trial.
The card below deliberately stops because the ring has not been confirmed.

```json
{
  "levels": {"lower":"0.125", "equal":"0.1875", "higher":"0.25"},
  "order": ["lower", "equal", "higher"],
  "trial": 1,
  "timer": "0.125",
  "phone": "0.1875",
  "checks": {
    "supervised": true, "outsideClass": true, "quietLimitedOutput": true,
    "sameKnownOutput": true, "samePlayerAndTrack": true, "controlWorking": true,
    "samePageWristAndDelay": true, "ringAgreesWithPhone": false
  }
}
```

Save your actual observations to `work/volume-offline/card.json` and run
`python3 "$SCORE" preflight work/volume-offline/card.json`. A missing or false
check, unconfirmed output, altered levels, non-interior target or overlapping
grids stops the trial. Invalid input also exits nonzero. Here `timer` is the
previous timer level, `phone` the current target. The equal arm leaves the
target unchanged. This check uses the historical timer step. Recalibrate for
a different device or OS before relying on it. `checks_recorded` records
self-reported conditions only. The tool cannot observe the ring, verify
listening safety, authorize a session or detect changed conditions. Stop if
anything becomes uncertain. Use the returned `candidates` for offline scoring.

## December 29, 2026 recheck

The [historical comparison](../../docs/MEDIA_DIAGNOSTICS_2026-12-29.md#volume-evidence)
reproduced from 53 overlapping exports across ten dates. The 8,400 matched
setter rows reduced to **3,301 unique requests**, with no conflicting times
within one process. Adjacent pairs require the same process and PID, a
positive gap up to one second and different interior values. An ambiguous
millisecond breaks adjacency.

| Client | Requests | Pairs | Fit 0.000375 | Fit 0.000390625 |
| --- | ---: | ---: | ---: | ---: |
| Timer | 1,648 | 1,477 | 1,477 | 49 |
| Embedded | 1,653 | 1,556 | 33 | 1,556 |

The exact greatest common divisor for the 186 December 4 timer differences
before 18:00 was 0.000375. Over the whole sample the exact GCD was only
0.000001 for each client. Rounding matters.

| First request | Numeric evidence |
| --- | --- |
| November 26, 0.226688 | Previous timer 0.224438 +6 and prior model 0.171938 +146 both fit. Phone and embedded 0.609985 miss by 47 millionths. |
| December 4 afternoon, 0.748656 | Both models and the embedded request shared 0.745656 (+8). The earlier timer 0.656203 misses by 172 millionths. |
| December 4 early evening, 0.126125 | Timer model 0.125000 +3 fits. The preceding 1.0 reading misses by 125 millionths. The afternoon zero remains unscored. |
| December 4 evening, 0.222500 | Both 0.231875 −25 and 0.125000 +260 fit. Embedded 0.911719 and phone 0.9109375 miss by 31 and 62.5 millionths. |
| December 10, 0.456094 | Both models shared 0.453469 (+7). The last embedded request 0.452297 misses by 47 millionths. |
| December 18, 0.733750 | Timer 0.743500 −26 and earlier embedded model 1.0 −710 fit. Both imply decreases. There is no basis here to relabel the reported decrease an abrupt reset. |

Both [December 10 no-write windows](../../docs/MEDIA_DIAGNOSTICS_2026-12-29.md#input-without-a-write)
reproduced with 71/193 and 176/49 subtype 200/201 dispatches. The morning
windows contained 14 and 10 timer writes. Check each client's state independently.

### An exploratory direction check

The first two requests in a burst can provide a separate direction clue.
Start a burst at the first retained setter for a process and PID or after
more than one second without its setters. Require two distinct interior
requests at ordered timestamps within a second, with neither timestamp
ambiguous. Use dispatch subtypes from the **one second strictly before the
first request**, including its lower bound. Count each burst once. The
quantity observed is the sign of the second request minus the first.

| Client | Only 200, lower / higher | Only 201, lower / higher | Mixed | No dispatch |
| --- | ---: | ---: | ---: | ---: |
| Timer | 62 / 0 | 0 / 59 | 2 | 30 |
| Embedded | 42 / 0 | 0 / 43 | 3 | 5 |

Excluding November 26 and December 4 still gave 38 lower and zero higher
timer pairs for 200 alone, zero lower and 39 higher for 201 alone.
The comparison is exploratory. Retention, selection and dependent gestures
limit generalization. The public [Crown binding](../../docs/CROWN_CALIBRATION_2026-11-15.md#public-binding-calibration)
showed the opposite direction and zero-motion events.

In the December 4 evening example 33 subtype-200 dispatches preceded the
first request in the specified window. Subtype 201 appeared later. The
second request decreased. **If the first step had the same direction**, this
favors −25 over +260. Intent and the actual starting level remain unknown.
The scorer keeps both fits. For November 26 even that assumption leaves both
positive candidates. Matched low and high starting levels with distinct
remainders remain necessary.
