# Apple Music timing on a physical Watch

December 29, 2026 · Watch SE 3 40 mm, watchOS 27.2.1 · iOS 27.3 · Xcode 27.3.
Development probes from `04747ad`, protocol 2. The phone owner granted Music
access. [Operating instructions](README.md#build-and-operate) and
[paired analysis](README.md#reproduce-and-analyze) apply. Device Hub was
sharing both screens. Only timing estimates appeared on the separate Watch
screen. The [teaching dial](README.md#teaching-face-layout-experiment) has
only seen synthetic input. No change to the published or installed timer.

## What the Watch could show

**A short Apple Music countdown worked with the phone probe in the background.**
That means the app received a request and recorded its phase as background.
A foreground-only phone UI is unnecessary for these short runs. This does
not establish continued execution, a successful cold launch, phone lock,
battery cost or reliability over a class. The app has no audio background
mode. The Watch initiated each request.

| Trial | Requests | Decoded in time | Retired late | Matched estimates, phone active / background |
| --- | ---: | ---: | ---: | ---: |
| Silent stopwatch | 88 | 87 | 1 | 8 / 28 |
| Music, probe moving in and out of foreground, partial capture | 53 | 50 | 3 | 5 / 14 |
| Music, silent iPhone speaker, track ending | 80 | 73 | 7 | 0 / 62 |
| Music, AirPlay, next ending | 88 | 87 | 1 | 0 / 76 |
| Music → Amazon Music → Music on AirPlay | 78 | 66 | 12 | 0 / 25 |

The last three rows are disjoint intervals in one Watch process, 246 sends
in all. Use the final journal once. All 226 timely replies in it matched
the later phone journal. Their median was 142 ms and p95 was 407 ms.
These latencies exclude the 20 late callbacks. Other launches that stalled
at startup are a separate comparison. Each counted estimate used two
advancing readings in one phone phase. Two more silent estimates crossed
a transition or occurred while inactive. The silent and Music phase checks
both passed on their respective first trials. These are measurements at
reply time. No unobserved frames are inferred.

- **Speaker at zero.** During one track ending the Watch showed no number
  in the captures paired with 10, 9, 8 and 7 seconds remaining in Music.
  Request 55 took 2.226 seconds. The first fresh reading was insufficient.
  The Watch then showed about 7 to 2 seconds, cleared at the end and acquired
  the next song after more missed readings. A cue can disappear exactly
  when needed.
- **AirPlay to one Apple TV.** Near the next end the Watch showed amber
  values of 9, 8, 7, 6, 5, 4, 4, 3 and 2 in successive captures. It cleared,
  showed change and waiting states and acquired the next song. The Watch
  often showed one or two seconds more than Music. Captures were sequential.
  Rounding, conservative end bounds, polling, rendering and screen-sharing
  delay prevent an exact error estimate. This compares displayed clocks.
  It says nothing about the sound at the receiver.
- **Other player.** The Watch changed to Unknown after opening Amazon Music,
  even before tapping Play. The second player's display advanced by four
  seconds with AirPlay indicated. The Watch showed Unknown or Timeout and
  no estimate in those samples. The Apple Music cue took about 13 seconds
  to return after resuming Music, with four late replies in a row.
  A seek produced a change indication and a new estimate. Pause cleared
  the number. This supplies neither a countdown for other apps nor a way
  to identify every active player.
- **Passive volume observation failed a basic cross-check.** Music showed
  advancing playback and the AirPlay destination before and after two
  foreground visits to the phone probe. All 38 passive reads during those
  visits reported the built-in speaker at zero. The intervening Music slider
  appeared low but nonzero, then empty on the last return. We lack
  simultaneous receiver telemetry or proof of route continuity. No Crown
  turn was made. Keep passive volume entirely out of timing and recovery.

## Where the late replies spent time

Use [delay_bounds.py](delay_bounds.py) on each complete pair of files from
one Watch process. Only matching timed-out requests that eventually had a
decoded callback and timely controls before and after in the same run can
be bounded. Even short captures must start at launch. Exit 1 means there
were no usable bounds. Exit 2 rejects inconsistent logs or assumptions.

```sh
python3 tools/song-bridge/delay_bounds.py --watch "$watchLog" --phone "$phoneLog" --margin-ms 250
```

Nearby exchanges constrain when the phone could have invoked its reply
handler on the Watch time axis. Compare elapsed intervals on each device.
No shared epoch, wall-clock subtraction or symmetric network assumption.
Allow the indicated maximum lag per log event, plus the same fixed interval
uncertainty and 1,000 ppm clock drift. These are sensitivity checks with
**unverified** limits on scheduling and logging.

Of 23 distinct late Music callbacks above, two had no bracketing controls.
For the other 21, count which parts independently took at least 800 ms.

| Margin | Only before reply established | Only after established | Both | Neither established |
| --- | ---: | ---: | ---: | ---: |
| 50 ms | 12 | 3 | 2 | 4 |
| 250 ms | 4 | 1 | 1 | 15 |

At 250 ms the lower bounds still include 1,896 ms **before** the phone
invoked the reply handler on rollover request 64 and 1,360 ms **after**
invocation on the first Music trial's request 8. Returning from the other
player, request 222 took 3.664 seconds, including at least 1,132 ms before
and 1,184 ms after. These intervals include app and framework work through
the Watch main actor's clock read. They cannot isolate the network, the
time of native callback delivery or a single slow component.

## Decision

Keep the estimate optional and hide it when evidence expires. Extending
the timeout could display an old song through a pause, seek or switch.
Before considering product integration, compare end-of-track availability
with the phone actually locked, the Watch dimmed and a warm return after
idle. Require fresh timing after interruptions and no credible countdown
for the wrong player. Measure missing seconds as well as error, and
separately check class-length power and immediate Crown response.
