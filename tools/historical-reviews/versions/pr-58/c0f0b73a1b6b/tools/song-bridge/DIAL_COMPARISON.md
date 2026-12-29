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
  `idleAtSeconds` is intentional. The tool uses the recorded idle event.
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
The regular Watch and phone installations stay separate. The initial
physical comparison used the [integrated prototype](https://github.com/qayshp/TeachingTimer/tree/f17c8c4edd69a81aa78aa250f16cab58d2b4ba70).
[The reconnect change](https://github.com/qayshp/TeachingTimer/commit/9d05439d7b1fd7ba0a212139578b64dde43d57b6)
keeps the original deadline across link changes. Use the revision recorded
for a test or check the prototype branch for newer changes. The standalone
[Song Bridge](README.md) has a different protocol for diagnostic logging.
It cannot produce the dial journal.

For a new development install use a separate checkout of the latest
`feature/song-countdown` branch. The original test commit hard-coded a test
identifier. Use the updated override that takes `SONG_DIAL_ID` from the
command line. Build with Xcode 27.3 or a compatible newer version, your development
team and a fresh **test-only** parent ID. Keep the override with this
experiment. Never upload or export this build for distribution.

```sh
test -n "$trialID" && test -n "$team" || exit 1
case "$trialID" in net.qays.TeachingTimer*) exit 1 ;; esac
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
per-launch file. Stop the trial by changing the mode or leaving the dial.
Copy the file before the next launch. Set `watchID` from a fresh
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
