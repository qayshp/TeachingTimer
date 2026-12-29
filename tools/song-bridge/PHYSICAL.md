# Apple Music timing on a physical Watch

December 29, 2026 · Watch SE 3 40 mm, watchOS 27.2.1 · iOS 27.3 · Xcode 27.3.
Development probes from `04747ad` and `ed2950f`, protocol 2. The owner granted Music
access. [Operating instructions](README.md#build-and-operate) and
[paired analysis](README.md#reproduce-and-analyze) apply. Device Hub was
sharing both screens. Only timing estimates appeared on the separate Watch
screen in this series. A later [integrated prototype](DIAL_COMPARISON.md)
tested the teaching dial on hardware. Neither series replaced the teaching
installation.

## What the Watch could show

**A short Apple Music countdown worked with the phone probe in the background.**
That means the app received a request and recorded its phase as background.
The first series (`04747ad`) checked short foreground and background use.
The [second series](#what-survived-phone-lock) checked cold launch and phone
lock separately. The app has no audio background mode. The Watch initiated
each request. Neither series measured power or class-length reliability.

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

## What survived phone lock

A separate series on the same hardware used `ed2950f` on both devices. The
Watch probe remained active during each check. The iPhone speaker was set
to zero. The Mac used Device Hub's Lock command with the owner available
to unlock. The phone reported a passcode was required on repeated checks
between lock and unlock. This was a supervised screen-sharing session.
Neither keeping the display dim for a class nor radio sleep was tested.

**Cold start.** The two probe processes were stopped with the developer
tools, then only the Watch app was launched. The iPhone had no running
probe at the precheck and started a new process in the background.
Requests 1–89 all returned **unknown** with an unavailable source. This is
the intended consent boundary. The first phone foreground started the
silent stopwatch. Both screens showed 38 seconds left and the logs verified
9 active and 28 background estimates. The owner had already granted OS
permission. We selected Music timing once for the two lock tests.
A developer termination is distinct from a user force-quit. This did not test
a cold Music read.

**Lock during the song.** There were two startup timeouts before locking.
The display recovered. Eight captures spanning 34 seconds of reported lock
showed the estimate falling from 1:37 to 1:03. The iPhone answered each of
the 45 requests in the approximate wall-time window (183–227). One callback
took 949 ms and was discarded. A later 794 ms callback met the 800 ms
deadline on its own. Its arrival was about 1.85 s after the **previous**
send, outside the 1.8 s age limit. The model required another reading.
A few successful screenshots can miss such gaps. At the 250 ms margin
the delay analysis could not place either lock-window timeout wholly
before or after the reply. The 2.57 s callback **before** lock included
at least 1.085 s before the phone invoked the reply handler.

**Lock before Watch return.** With the Watch probe in the background, we
resumed the same song in Music with 44 seconds left. We locked the phone
before reopening the Watch probe. The first reply said paused, followed by
playing and then a usable estimate. The request log lacks an independent
playback clock for that first reply. Keep the two-reading rule.

- Nine consecutive one-second Watch captures showed amber **10 through 2**
  with the last-ten label. The next said Ended. There was no captured 1.
- The Watch cleared the number and showed Changed, Timeout and Waiting.
  The next track's estimate appeared about six seconds after Ended in the
  captures. A 1.07 s callback was discarded during the change.
- Music showed a different track after unlock. Pausing on the iPhone
  cleared the estimate and the Watch showed Paused. A pause action is
  distinct from a missing data point. There was no audible comparison.

### Recheck the two intervals

Keep one full pair of private v2 journals. Phone background is **not**
a lock detector. Record permission, lock, unlock and first send separately.
For this run the Mac sampled lock from about 12:15:43 to 12:16:30 and
12:18:22 to 12:19:16 Pacific. Trim about two seconds at either end when
selecting sends and replies to reduce sensitivity to clock differences.
These are approximate windows. No assumption of synchronized clocks enters
the pairing or latency calculations.

| Request range, inclusive | Unique phone answers | Accepted matches | Timeouts | Two-reading Music estimates |
| --- | ---: | ---: | ---: | ---: |
| 185–225, lock during playback | 41 | 40 | 1 | 37 |
| 248–292, lock before re-entry | 45 | 44 | 1 | 39 |

All answers in these ranges were from the background. No duplicates or
missing callbacks remained in the complete capture. Each estimate requires
**both** matched inputs inside its window. This excludes a steady first
row relying on an earlier sample. These counts do not measure time with
the number visible. Ranges are specific to this launch. For new trials
choose the ranges from independent observations and retain the full logs.

```sh
python3 tools/song-bridge/analyze.py --watch "$watchLog" --phone "$phoneLog" \
  --window 1 89 --window 90 160 --window 185 225 --window 248 292 --window 279 292
```

**How long until a usable estimate?** Each window's `firstMatchedEstimate`
uses only the Watch's monotonic times. It is null if no pair qualifies.
`fromOpeningSendMs` starts at the first send in that range.
`fromOpeningReplyMs` starts at its reply, or is null without a matching
phone answer and Watch reply for that first request.

- Requests 248–292 start at the first send after reopening. The first
  matched estimate was 250, **2.316 s** from that send. This excludes
  any time it took to open the app or connect before sending.
- The overlapping 279–292 range starts at the request whose Watch reply
  said Ended. The next matched estimate was 283, **5.275 s** after that
  reply. The captures show about six seconds between those displays.
  Keep the timing of the model, the pixels and audible playback separate.

For another run, choose the opening sequence from its own journal. Avoid
summing overlapping ranges. These fields include any idle time inside the
range. Neither a background phase nor the word Ended proves a lock or an
actual song boundary.

Two attempts to copy a growing Watch journal failed with file transfer
errors (7000 / 11001). Later copies after polling stopped succeeded.
The earlier successful phone and Watch captures were exact prefixes of
the final pair. A failed file copy is not a failed playback request.

## Decision

Keep the estimate optional and hide it when evidence expires. Extending
the timeout could display an old song through a pause, seek or switch.
The [bright-screen trial](DIAL_COMPARISON.md#physical-comparison-on-december-29-2026)
compared request counts. Next, test brief on-demand readings after idle,
with the phone locked and the Watch dimmed between glances. Measure the
first usable estimate, missing seconds, clock error, wrong-player exposure
and response to a Crown turn. Compare with continuous polling and the clock
alone. Keep the same output, duration, display policy and wrist routine,
disable screen sharing, disconnect chargers and record both devices' battery
levels independently. Keep playback identical and alternate test order.
A lower request count by itself is not a battery measurement.
