# Native ring on the 40 mm Watch Simulator

December 29, 2026 · watchOS 27.3 (24S308) · Xcode 27.3 (27C47).
This was an unpaired Apple Watch SE 3 (40 mm) Simulator. The source was
180 seconds of zero PCM on the simulated Watch. The embedded host was
[Progress Probe](../now-playing-progress-probe/README.md) build 2 at
`0152968`. The reference was Apple’s standalone Now Playing on the same
Simulator. These runs used no XCTest input, accessibility queries or
Instruments. They do not test physical hardware or Session Clock.

**The embedded ring stayed at its entry position while the standalone ring
advanced.** The embedded view did respond to seeks. Its jump was close to
the *change* in player time added to the displayed position. It did not
catch up to the player.

## One playback, three visits

The most informative run used one source process, one Play publication
and one state assignment. The player advanced from 0.977 to 89.985 seconds
across 90 heartbeats. Its largest deviation from the submitted clock was
24.8 ms. The sampled output stayed the same. The visible item was **Silent
Watch PCM** with **Pause** in all nine frames.

| Visit | Requested seconds after Play | Clockwise arc endpoints |
| --- | --- | --- |
| Standalone | 4, 14, 27 | 13°, 32°, 57° |
| Embedded | 35, 45, 58 | 58°, 58°, 58° |
| Standalone again | 66, 76, 89 | 133°, 153°, 179° |

The embedded launch returned at +27.45 s. None of the 1,658 ring pixels
changed across its three sampled frames. The final standalone position
agreed with the independently advancing player. This narrows the failure
to the presentation path under these conditions. It cannot identify the
component responsible.

### Reverse the order

A separate run on the same build 4 source executable began in the
embedded host. Its first three frames showed 5°, 5° and 5°. Standalone
then showed 73°, 92° and 118°. The original embedded process returned
at +58.38 s and showed 5°, 5° and 5° through the final capture at +89 s.
The system clock changed between visits, yet all six embedded frames
matched in every sampled ring pixel. The last capture was bracketed by
actual player positions of 88.98 s and 89.98 s. Foregrounding that process
did not refresh the arc. A process ID cannot establish identity of the
underlying SwiftUI view.

## Check the transport before judging progress

In all six build 3 comparisons (baseline, single update and seek in each
host), the fixture played at 1×. The media daemon logged an item rate of 1
and a **Paused** state. The view responses reported rate 0 and both hosts
showed **Play**. Baseline and single had no bright arc. A seek to 120 s
produced a stationary 243° arc in both hosts. Those runs lacked an advancing
standalone reference.

Build 4 (`0528290`) tested one extra action at Play. The Simulator fixture
assigned `.playing` after publishing the item. Apple’s
[playbackState documentation](https://developer.apple.com/documentation/mediaplayer/mpnowplayinginfocenter/playbackstate)
lists watchOS availability but describes the property as applying only on
macOS. The observed Simulator effect needs independent validation. The
option is compiled out of the device fixture. With the option disabled,
the same build 4 executable reproduced the Play icon, rate 0 response and
absent arc in both baseline hosts. Each run had 60 advancing heartbeats.

With the option enabled, the center read back Playing throughout each
accepted run. Both hosts displayed **Pause** and service responses showed
Playing at 1×. The source made no additional state assignment at the timed
event. In separate runs, each sequence below was sampled at +4, +14, +27,
+33, +43 and +58 seconds. The arrow between groups marks the 30 s boundary.

| Action | Embedded endpoints in degrees | Standalone endpoints in degrees |
| --- | --- | --- |
| Baseline | 6, 6, 6 → 6, 6, 6 | 13, 32, 57 → 68, 87, 118 |
| One accurate update | 6, 6, 6 → 6, 6, 6 | 13, 33, 57 → 68, 89, 118 |
| Seek to 120 s | 5, 5, 5 → 182, 182, 182 | 13, 33, 57 → 249, 270, 301 |

**Submitted versus delivered.** In the single-update arm, the player
published 29.984 s for embedded and 29.981 s for standalone. The source
framework logged skipping an identical update in each case. A second
source publication alone cannot establish a second delivery. Apple describes
[elapsed time](https://developer.apple.com/documentation/mediaplayer/mpnowplayinginfopropertyelapsedplaybacktime)
as advancing from playback rate without requiring frequent updates.

**Delivery control.** In build 6, `--arm queue` also supplied the true
one-item queue count and index. Both services logged Playing at 1× with
new elapsed times of 29.982 s in the embedded trial and 29.987 s in the
standalone trial. The embedded endpoint was 5° in every frame. Eight ring
pixels changed across the event, then none. Standalone measured 13°, 33°,
57°, 68°, 87° and 118°. A delivered update with these queue fields did
not restart the embedded ring. This comparison cannot isolate elapsed
time from the queue fields.

## Vary the seek

With a 180-second track, a one-second change corresponds to 2°. The
embedded service reported the requested 120 s at 1× after the seek at
+30.016 s. The player samples surrounding the three subsequent captures
were 122.96–123.96 s, 132.96–133.96 s and 146.97–148.97 s. Every captured
endpoint remained at 182°. The annulus changed by 719 pixels at the jump
and zero pixels between the remaining frames.

Build 6 (`26c524b`) added other targets and a later launch. Compare the
first post-seek frame with the last pre-seek frame.

| Embedded launch | Seek near 30 s | Approximate change from seek alone | Measured before → after |
| --- | --- | --- | --- |
| Early | 120 s | +180° | 5° → 182° |
| Early | 60 s | +60° | 5° → 64° |
| Early | 10 s | −40° | 6° → no visible arc |
| +24 s | 10 s | −40° | 52° → 13° |

Both 10 s trials returned a 10 s service snapshot with a rate of 1. The
early trial had 20 bright pixels before the rewind and none afterwards.
A lower bound at zero could explain this. The later view launched at
+24.22 s. It had just one pre-seek reference at +27 s. The three
subsequent frames all measured 13° as player time advanced from about
13 s to 38 s. This supports evaluating progress at a
stale render time, or equivalently adding only the seek correction to the
previous display. These observations cannot distinguish the two mechanisms
or establish continuous behavior between captures.

## Open the controls before playback

With build 7 (`4258ab0`) and `--defer-play --explicit-playback-state`,
both hosts initially displayed **Silent Audio** with Play. Both changed
to **Silent Watch PCM** with Pause without a host relaunch. The fixture
made one publication and one state assignment at Play.

| Host | Delay to activation request | Endpoints at +4, +14, +27, +33, +43 and +58 s from Play |
| --- | --- | --- |
| Standalone | 8.18 s | 13°, 33°, 57°, 68°, 88°, 118° |
| Embedded | 8.39 s | No visible arc in any frame |

No pixels in the embedded ring changed between the six frames. Its
service response changed from Paused at rate 0 to Playing at rate 1 with
origin 0. It had no bright pixels while the standalone reference advanced.
The same symptom occurred when the host preceded playback.

The first embedded attempt reached successful audio session activation
after an 8.62 s delay but timed out before recording preparation. The
Simulator reported ignoring suspension for the audio-capable process.
The observer now waits for the scheduled attempt separately, allowing the
usual 12 seconds for preparation (`e117367`). The repeat used the same
fixture and no extra background runtime. The Simulator's handling of
background execution cannot establish what hardware would allow.

## Separate signpost check

A five-second smoke test with both `--trace-progress` options and the
Simulator log stream received seven `Progress` events. Both Published
events matched the source journal's run ID. They recorded Play at 0 s
and the automatic limit at 4.983 s of player time. The audio scene went
active, inactive and background. The embedded host reported appearing
inactive with reduced luminance off, then becoming active. These are the two
apps' own lifecycle markers. They do not expose internal SwiftUI drawing
or an embedded service animation timeline.

To record these events separately from unprofiled observations, run the
following in a second terminal from the checkout root before launching
[the capture](README.md#capture-and-analyze-on-simulator) with
`--host bare --arm baseline --trace-progress --explicit-playback-state`.
Allow the stream to finish. Select only matching processes, run ID and
timestamps for review. The stream can include non-JSON header lines.

```sh
umask 077
mkdir work/ring-markers-new &&
xcrun simctl spawn "$WATCH_SIMULATOR_UUID" log stream \
    --style ndjson --timeout 90 --signpost --level debug \
    --predicate 'subsystem == "net.qays.TeachingTimer.WatchAudioProbe" OR subsystem == "net.qays.TeachingTimer.NowPlayingProgressProbe"' \
    > work/ring-markers-new/signposts.ndjson
```

## Reproduce and check

Follow [Simulator setup and capture](README.md#capture-and-analyze-on-simulator).
Keep the same source binary and host geometry across each comparison.
Use a fresh output directory each time. Run the two baseline hosts once
without `--explicit-playback-state` and once with it. Keep the latter
option for the three visits, queue update, [forward and backward seeks](README.md#vary-the-seek-distance)
and [deferred Play](README.md#start-playback-with-the-host-already-open).
For the three visits, use `--host system --arm baseline --round-trip`.
Repeat with `--host bare` to reverse the order.
For the other two-host trials use `--sparse-frames` except with
`--late-entry` or `--defer-play`, which select their own schedule.

Build the [ring reader](../media-lab/README.md#ring-pixels), then inspect
the original 324 × 394 images with its `se40` profile.

```sh
trial=work/ring-round-trip-new
python3 tools/watch-audio-probe/progress_analysis.py "$trial/journal.jsonl" \
    --manifest "$trial/manifest.json"
work/analysis/ring se40 "$trial"/frame-*.png
```

Inspect title, transport and host separately. The reader reports the
endpoint of the bright arc, including a rounded cap of a few degrees.
Missing bright pixels do not establish an exact zero. Service messages
correlate to source PID and time, and can include an inactive client.
They cannot prove which view was visible.

### Capture quality

Across 37 distinct capture attempts including pilots, 23 met the source,
timing and cleanup checks. They supplied 172 playback frames and 1,433
heartbeats with a maximum absolute error of 24.91 ms against their
respective source anchors. Twelve attempts had a screenshot command over
three seconds, one crossed the comparison boundary and one timed out
during preparation. Repeats used new directories. These counts describe
capture quality across different experiments. They cannot estimate how
often a user would encounter a stall.

Accepted runs required continuous playback, steady sampled output,
expected publications, bracketed screenshots and successful cleanup.
Each comparison provided at least 20 seconds of observations on each
side except for the explicitly shorter pre-seek window at late entry.
The signpost smoke test is separate. Keep screenshots, journals and log
excerpts private.

On hardware, first require a visibly advancing standalone reference with
the correct item and Pause. Compare the embedded view on the same source
before any intervention. Keep the fixture's normal playback state handling.
A skipped equivalent update leaves the effect of a delivered timing-only
change unresolved. A stationary standalone reference leaves the comparison
unresolved as well.

## Follow-up on the 44 mm Simulator

On the same OS build, the [delayed speed comparison](README.md#repeat-the-speed-change-without-ui-testing)
used Silent Audio build 9 from `9f8ed1f` and the bare build 3 host without
optional flags. The host opened about 14 s into playback. At 30 s the player
increased speed from 1× to 1.5× without a pause, seek or track change.
These runs used no XCTest, accessibility sampling or Instruments.
They are separate from the 40 mm totals above.

| Host | Before, degrees | After, degrees | Largest player clock error |
| --- | --- | --- | --- |
| Embedded | 33, 33, 33 | 17, 17, 17 | 48.97 ms |
| Standalone | 38, 48, 58 | 79, 112, 147 | 48.72 ms |

The embedded app's service logged a Playing response for this fixture with
elapsed 29.959 s and rate 1.5. Standalone logged 29.963 s and 1.5 on its
separate run. Both player clocks kept advancing. In the embedded host the
arc **moved backward 16°**, then stayed there. The short first window
measures a reference position only. There are no accessible percentages
in this test. The [pixel reader](../media-lab/README.md#ring-pixels) measures
the direction between stable samples, without inferring elapsed time from
the arc. We rejected the first bare attempt because a screenshot took
3.17 s, beyond the three-second limit. The repeat and standalone reference
passed all six capture brackets, source checks and cleanup.
