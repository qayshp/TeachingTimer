# Reading the Watch volume ring before a Crown turn

[VolumePixels.swift](VolumePixels.swift) measures a rough **visible arc**
clockwise from 12 o'clock in an existing PNG. It also identifies the ring and
speaker colors separately. Use this as a check for a large visual disagreement
such as a quarter ring beside a recent phone reading near 90%. Keep each
capture time, device and app state, route, independent phone measurement and
original frame in your private record.

**Stop on disagreement or uncertainty.** A bounded arc cannot verify the
output, native model, focus, live frame, software volume or next adjustment.
Never use pixel estimates as exact [first-write candidates](VOLUME_SCORING.md)
or automatically set `ringAgreesWithPhone`. The three close starting levels in
the [supervised protocol](README.md#one-output-and-three-starting-levels) can
overlap within the optical uncertainty.

## Run offline

From the repository root on macOS with Xcode, put original PNGs in a private
directory under `work/`. Each invocation takes one layout and one or more
matching frames. No simulator, input control, playback or network is involved.

```sh
mkdir -p work/volume-offline
READER=work/volume-offline/VolumePixels
xcrun swiftc -O -swift-version 5 -strict-concurrency=complete -warnings-as-errors \
    tools/native-volume-probe/VolumePixels.swift -o "$READER"
"$READER" timer40 work/volume-offline/before.png work/volume-offline/after.png
"$READER" hubProbe40 work/volume-offline/watch-crop.png
"$READER" hubProbe40Compact work/volume-offline/compact-probe.png
python3 -m unittest discover -s Tests -p 'test_native_volume_pixels.py' -v
```

The JSON array preserves zero-based input order and omits filenames. Exit
code 0 means every frame has a bounded arc. Code 1 preserves all rows when
any result lacks a range. Code 2 indicates a missing argument or unknown
profile. No exit code grants clearance for a turn.

| Status | Interpretation |
| --- | --- |
| `bounded` | `arcLowerPercent` and `arcUpperPercent` bracket the apparent endpoint at five-point resolution. These are heuristic bounds. |
| `solid` | All readable bins have one foreground color. No endpoint or exact percentage. |
| `trackOnly` | Dark track with no visible foreground. Zero, stale display and unavailable controls remain possible. |
| `obscured` | A recognizable ring lacks sufficient coverage or a clear endpoint. Inspect the frame, especially the hands and refresh button. |
| `rejected` | Invalid image, wrong layout, missing speaker or ring, mixed colors or disconnected arc. Discard any partial measurements. |

## Calibrated frames and exclusions

Use a single upright PNG of at most 8 MiB at its original scale. Positions
below are pixels from the upper left. The three Hub layouts need their exact
window or crop including the bezel. A full desktop screenshot, another zoom
level, a thumbnail or a display-only crop needs its own calibration.

| Profile | PNG pixels | Center | Input |
| --- | --- | --- | --- |
| `timer40` | 324 × 394 | 162, 134 | Original 40 mm Watch timer screenshot |
| `hubTimer40` | 482 × 678 | 241, 280.7 | Complete Device Hub window with timer |
| `hubProbe40` | 600 × 600 | 300, 298 | Square Device Hub Watch crop with class probe |
| `hubProbe40Compact` | 482 × 678 | 241, 325 | Compact Device Hub Watch crop with Volume Probe |
| `probe44` | 368 × 448 | 184, 219 | Archived 44 mm Simulator probe with Mark setup button |
| `probe44Compact` | 368 × 448 | 184, 212 | Archived 44 mm Simulator probe with Start class button |

Choose the profile from the captured screen. The compact probe and timer
share the same image dimensions but have different centers. Only the timer
has a refresh button over the ring.

The reader checks the speaker silhouette, its dark surround and a narrow
circular stroke with dark flanks. It samples three radii per three-degree
bin in sRGB. Nominal radius is 37.5 pixels, expanding to 46.875 with the
green speaker. Hub radii use a 0.926 scale. The neutral gray speaker also
appears with a blue ring. White or yellow clock hands can obscure the stroke.
The last two bins may contain the rounded start cap, and the timer refresh
button masks 99–144°. These are excluded, leaving 103 timer bins or 118
probe bins. `visibleBins` counts the remaining bins with consistent samples.

A numeric interval requires at least 80% visible bins, samples near the start
and end, one color followed by a darker track, three or more bins of each,
and at most four missing bins at the transition. Two bins of allowance on
either side precede rounding outward. A passing hand can hide the transition
even at high overall coverage. Uniform colors, frame freshness and app
identity always need independent review. Recalibrate after any control,
device, OS, color or capture change.

## Offline recheck on December 29, 2026

Scoring used private originals offline, including five new compact frames
from the [physical probe](RETURN_TIMING.md#physical-probe-on-december-29). Times are Pacific. Duplicated December 18 review copies
matched the three incoming files byte for byte.

| Existing capture | Result |
| --- | --- |
| [December 4](../../docs/APPLE_FEEDBACK.md#december-4-usb-c-volume-drops), 19:45 | Gray 20–30%, 103 visible bins. The last 91.1% phone reading preceded the screenshot by about 13 seconds. |
| [December 10](../../docs/APPLE_FEEDBACK.md#december-10-timer-crown-nonresponse), 16:38:38 and 17:19:26 | Track only. No numeric inference. |
| December 10, 17:32:36 | Enlarged green 10–20%, 103 visible bins. |
| [December 18](../../docs/APPLE_FEEDBACK.md#december-18-reversed-volume-recovery), 19:54:06 and :15 | Gray, obscured by hands with 55 and 72 visible bins. The embedded Now Playing frame at :10 failed the speaker check. |
| Device Hub timer window | Gray, obscured with 81 visible bins. |
| Device Hub class probe crop | Solid blue, gray speaker, 118 visible bins. The setup selector failed the speaker check. |
| Compact Device Hub probe | All five frames showed a gray speaker and track only, 118 visible bins. The timer profile rejected all five at the speaker check. |
| Archived 44 mm Simulator probes | Track only at both calibrated centers. |

Of 347 archived December 2 Hub PNGs at 482 × 678, 311 had distinct file
contents. Scoring each distinct file once yielded 32 bounded, 57 obscured,
37 track-only and 185 rejected. This includes other pages and repeated scenes.
It gives neither an accuracy rate nor a count of independent volume changes.

The compact probe's dark track spanned x = 204–277 and y = 288–361
(inclusive). The pixel centers place the ring at (241, 325), with a mean
radius near 34.85 pixels, consistent with the existing Hub scale. Sampling
one pixel higher left only 82 readable bins. The central 101 × 101 decoded
pixels were identical across all five frames. This gives one observed ring
appearance. It cannot establish mute, software volume, a frozen display or
how a filled arc would look in this layout.

Synthetic tests distinguished 25% from 90% in all six layouts. On the
compact probe a 35% arc was readable until its endpoint was covered. A 5–95%
sweep in five-point steps on both timer layouts withheld 30%, 35% and 40%
behind the refresh sector. The remaining ranges included the constructed
endpoints. The physical archive supplied low bounded fills and no independent
90% calibration pair. Verify the high end on a separately supervised,
independently measured reference before relying on that comparison.
