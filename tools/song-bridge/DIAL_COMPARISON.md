# Compare Watch dial polling

Use [compare_dial.py](compare_dial.py) on private Watch dial journals.
Choose one observation length before testing. For a 30-second comparison,
keep each trial open beyond 30 seconds, including **Off** and the quiet
period after **On demand** stops polling at its 15-second budget. End each
trial explicitly. Repeat **Continuous** and **On demand** with the same
player, phone state and link conditions. Alternate their order.

From the repository root, set `watchLog` to the private JSONL file and run

```sh
python3 tools/song-bridge/compare_dial.py --watch "$watchLog" --seconds 30
python3 -m unittest discover -s Tests -p 'test_song_dial_analysis.py'
```

One file can contain several trials. For separate Watch launches, pass one
file per launch after `--watch`. Keep only the latest snapshot of each.
The tool rejects identical files and exact prefixes. Without a launch ID
it cannot detect every overlap. Keep captures outside Git.

## Read the report

Each entry in `trials` follows input order. `durationSeconds` runs from
start to stop. A missing stop or short trial is marked `excluded` and
contributes nothing to `byMode`. A later callback cannot extend a trial.
The shared window includes its start and excludes its end.

- `requests` counts sends. `steadyReplies` counts only replies with reason
  `steady`. The first such reply gives `firstSteadySeconds`, or null if
  none arrived. `longestGapSeconds` includes initial and trailing silence.
  With no steady reply the gap is the full window. Quiet time after
  `idleAtSeconds` is intentional. `longestPollingGapSeconds` measures the
  longest interval without a steady reply up to the recorded idle event
  or window end, whichever comes first. It is null for Off. The gap can
  include time when an earlier reading was still fresh.
- `errors` and `timeouts` count failed requests separately. A `retired`
  callback closes its original request without adding a failure or reading.
  `awaitingCallback` records an unresolved native request at the boundary,
  including one past its deadline. `expired` counts logged losses of freshness.
- `byMode` reports completed trial counts, trials with a steady reply,
  requests per trial and per-minute rates. Where a continuous baseline
  exists, savings equal its mean requests per window minus the other
  mode's mean. A negative value means more requests. Check acquisition
  and gaps alongside savings. A stalled link can also reduce traffic.

These observations measure Watch requests and accepted readings. They
cannot establish energy use, screen visibility or accuracy against playback.
Exit code 0 indicates at least one complete window, 1 means all trials were
excluded, and 2 indicates invalid input. Output omits paths, raw times and
request identifiers.

## Integrated teaching dial

The study build uses the actual timer page and optional iPhone companion.
The regular Watch and phone installations stay separate. The first
comparison used a development build before the first prototype commit.
[The reconnect change](https://github.com/qayshp/TeachingTimer/commit/9d05439d7b1fd7ba0a212139578b64dde43d57b6)
keeps the original deadline across link changes. Use the revision recorded
for a test or check the prototype branch for newer changes. The standalone
[Song Bridge](README.md) has a different protocol for diagnostic logging.
It cannot produce the dial journal.

For the repeat, use a separate checkout of the [tested revision](https://github.com/qayshp/TeachingTimer/tree/c0f0b73a1b6b8fa3628816b5ee393f3a7423a7cb)
on `feature/song-countdown`. The trial configuration is in that revision.
Run the following from its root using Xcode 27.3 or a compatible newer
version. Set `team` to your development team and `trialID` to a fresh
**test-only** parent ID. The original test commit hard-coded an ID.
Keep the override with this experiment. Never distribute the trial build.

```sh
test -n "$trialID" && test -n "$team" || exit 1
case "$trialID" in net.qays.TeachingTimer*|com.qayshp.TeachingTimer*) exit 1 ;; esac
xcodebuild -project TeachingTimer.xcodeproj -scheme TeachingTimerAppStore \
  -configuration AppStore -xcconfig tools/song-bridge/SongDialTrial.xcconfig \
  -destination 'generic/platform=iOS' -derivedDataPath work/Trial \
  DEVELOPMENT_TEAM="$team" SONG_DIAL_ID="$trialID" build
phoneApp="$PWD/work/Trial/Build/Products/AppStore-iphoneos/TeachingTimerDistribution.app"
watchApp="$phoneApp/Watch/TeachingTimer.app"
codesign --verify --deep --strict "$phoneApp"
for item in "$phoneApp" "$watchApp" "$watchApp/PlugIns/TeachingTimerComplications.appex"
do
  plutil -extract CFBundleIdentifier raw "$item/Info.plist"
  codesign -d --entitlements :- "$item" 2>/dev/null | plutil -extract get-task-allow raw -
done
plutil -extract WKCompanionAppBundleIdentifier raw "$watchApp/Info.plist"
```

Check the three IDs against the intended test parent, its `.watchkitapp`
and `.watchkitapp.complications` children. Require development entitlements
on all three and the test parent in the last line. Xcode may need development
provisioning for these IDs. With device approval, install that pair in
Device Hub. Keep the teaching installation untouched. Use a quiet, confirmed
output and leave the Crown alone for a timing comparison. In **Song Dial**
on iPhone open **Song countdown**. Verify **Show on Watch** starts off.
Turning it on allows a Music permission request and starts with **On demand**.
Set **Continuous** for the comparison. Return to Off and pause playback
afterward. Record phone foreground, background and locked trials separately.

Only trial builds record `Library/Caches/SongDial.jsonl`. It is a bounded
per-launch file. Turn sharing off, leave the dial and let the last callback
finish before copying. Copy before the next launch. Set `watchID` from a fresh
`xcrun devicectl list devices` inventory. Use a new private destination.

```sh
umask 077
private=$(mktemp -d)
watchLog="$private/SongDial.jsonl"
xcrun devicectl device copy from --device "$watchID" --domain-type appDataContainer \
  --domain-identifier "$trialID.watchkitapp" --source Library/Caches/SongDial.jsonl \
  --destination "$watchLog" --timeout 50
```

The first copy attempted while the file was growing failed with 7000/11001.
The Watch recorded a `dtfileserviced` crash in CoreDeviceUtilities in the
same second. A later stopped copy succeeded. Preserve the crash privately.
This timing does not establish a cause or a developer-image failure.

## Physical comparison on December 29, 2026

Watch SE 3 40 mm with watchOS 27.2.1, paired iPhone with iOS 27.3, Xcode
27.3. These were separate development installations using the real dial,
a bright Watch, Device Hub and Apple Music on the iPhone speaker at zero.
The teaching installation stayed in place. No class, Crown turn, haptic
or audible-volume test. The trial log contains elapsed time and outcomes.
Screens and player state were checked separately.

**First integration.** The initial development build preceded the
[`f17c8c4` checkpoint](https://github.com/qayshp/TeachingTimer/commit/f17c8c4edd69a81aa78aa250f16cab58d2b4ba70).
Off sent nothing in 77.37 seconds. The very first on-demand attempt timed
out after 0.82 seconds and that launch had no recorded stop. The Watch
returned to its face. No matching app crash was found, and the cause is
unknown. Reopening started another process. Keep this miss in the record
even though the analyzer excludes incomplete windows.

First 30 seconds of each completed mode after relaunch, in order.
Time to first estimate is measured from the Watch receiving the mode
through accepting two consistent readings. It excludes propagation of the
phone setting and screen rendering.

| Pair | Mode | Requests | Accepted steady replies | First estimate | Timeouts |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | On demand | 15 | 13 | 1.173 s | 0 |
| 1 | Continuous | 29 | 27 | 1.248 s | 0 |
| 2 | On demand | 15 | 14 | 1.127 s | 0 |
| 2 | Continuous | 29 | 26 | 1.125 s | 1 |
| 3 | On demand | 15 | 14 | 1.188 s | 0 |
| 3 | Continuous | 30 | 27 | 1.115 s | 0 |

On demand stopped at 15.005, 15.016 and 15.002 seconds. Continuous
kept asking beyond the comparison window. The first two pairs held the
companion in front. A track boundary may have fallen inside
one comparison. The third continuous trial included switching to Music,
so keep it separate. The two longer continuous runs (318 and 323 seconds)
had 609 sends, 580 steady replies and 13 timeouts. All 13 late callbacks
were discarded. A steady reply supports an estimate. Screen visibility
between captures is unknown.

On the last run, seeking moved the estimate to the new position. The
physical dial showed mint 0:12 and amber 0:05, then cleared at the track
change. The last steady reply for the old track and the first for the
new one were 8.27 seconds apart, with three consecutive timeouts.
Pausing hid the new estimate. The first series ended with playback
paused and the setting off.

**Reverse order.** The clean [`c0f0b73` build](https://github.com/qayshp/TeachingTimer/commit/c0f0b73a1b6b8fa3628816b5ee393f3a7423a7cb)
used the same song and output throughout the two completed modes, with the
phone companion in front. The initial 6.53 seconds of On demand while
selecting Continuous are excluded. Off sent nothing for 217.17 seconds
before enabling and 45.35 seconds after disabling. Music kept playing
during the last Off interval. The table uses the first 30 seconds per mode.

| Mode | Requests | Steady replies | First estimate | Longest gap while polling | Timeouts |
| --- | ---: | ---: | ---: | ---: | ---: |
| Continuous | 29 | 28 | 1.154 s | 1.340 s | 0 |
| On demand | 11 | 7 | 1.129 s | 7.306 s | 1 |

The smaller count of 11 includes a stalled request. At 3.079 s the Watch
sent a request whose callback arrived at 8.733 s. The previous estimate
expired at 3.876 s. The late reply was ignored, the reading at 9.428 s
was insufficient alone, and the next usable pair arrived at 9.976 s.
Requests stopped at 15.005 s. The [Swift replay](../../Tests/SongDialChecks.swift)
uses those offsets and synthetic playback. Its clock and the Python
analysis run in `sh scripts/check.sh` and `sh scripts/check-tools.sh`.

**Interpretation.** In the three earlier completed pairs the short mode used
15 requests versus 29–30 per 30 seconds. Both modes first reached a usable
estimate about 1.1–1.3 seconds after the Watch opened its window. Planned
silence saves messages. A timeout can also lower the count while making the
feature less useful. Do not infer battery savings or a success rate from
these short trials. A last-ten cue can be absent if a glance starts too early
or overlaps a gap. The default is Off. On demand is the first choice after
opt-in, with Continuous available to compare longer glances.

Next, repeat after an idle period with the phone locked, chargers and
screen sharing disconnected. Use identical wrist wakes, playback and
class timing. Compare both batteries against Off, record missed final
seconds and verify Crown response. See the [physical protocol](PHYSICAL.md#decision).
The [locked-phone results](PHYSICAL.md#what-survived-phone-lock) are from
the earlier probe, which used its own permission and transport settings.
