# Follow-up checks for missing focus and stale values

December 29, 2026 · Xcode 27.3 (27C47) · Apple Watch SE 3 (44 mm)
Simulator, watchOS 27.3 (24S308). These two checks answer different
questions raised by the [native volume probe](README.md).

## Can a missed page update suppress refocus?

[ContentView](../../TeachingTimer/ContentView.swift) holds selection in
`@State`. Its one-second timeline passes a Boolean into
[SharedClockPage](../../TeachingTimer/SharedClockPage.swift), which also
checks the class sheet and recovery notice. The [wrapper](../../TeachingTimer/RefreshableCompanionVolumeControl.swift)
checks the background setup revision. The [adapter](../../TeachingTimer/CompanionVolumeControl.swift)
receives a value. It does not independently observe a page object as the
first [probe](README.md#december-29-2026-simulator-results) did.

The [focus model](../../TeachingTimer/VolumeRefreshState.swift) suppresses
repeated intent at the same generation. In a host-only experiment with
unchanged product models, normal delivery and a stale timer value followed
by the correct media value both produced a resign and immediate return.
Supplying **only** timer values through the absence produced just the initial
focus. A new generation still requested a 250 ms refocus. A diagnostic
snapshot change alone left a pending call eligible. A new request invalidated
it. The supplied inputs cannot establish a missed event in the product.

Run at the repository root. Keep output private in a new directory.

```sh
mkdir -p work/selection-model
xcrun --sdk macosx swiftc -swift-version 5 -warnings-as-errors -strict-concurrency=complete \
    -parse-as-library TeachingTimer/VolumeRefreshState.swift TeachingTimer/VolumeControlDiagnostics.swift \
    tools/native-volume-probe/SelectionModel.swift -o work/selection-model/check
work/selection-model/check
python3 -m unittest discover -s Tests -p 'test_native_volume*.py' -v
```

### Does it happen with the actual adapter?

The [separate Simulator host](SelectionCheck.swift) compiles the repository's
Watch Swift sources except the app entry and ContentView. It keeps the actual
SharedClockPage, refresh wrapper, volume control, focus logic, media entry
policy and journals. Its replacement page owner assigns selection with
`@State`. It omits class retirement, runtime startup, background recovery and
phone support setup. It makes no playback commands. Run only on a quiet,
available Watch Simulator with no one else using it. Resolve `WATCH` from
the selected Xcode's live [inventory](README.md#build-and-choose-a-trial).

```sh
sh tools/native-volume-probe/build-selection.sh work/selection-build
xcrun simctl install "$WATCH" work/selection-build/SelectionCheck.app
BUNDLE=net.qays.TeachingTimer.VolumeProbe.SelectionCheck
TRIAL=$(uuidgen)
xcrun simctl launch --terminate-running-process "$WATCH" "$BUNDLE" --trial "$TRIAL"
DATA=$(xcrun simctl get_app_container "$WATCH" "$BUNDLE" data)
python3 tools/native-volume-probe/check_selection.py \
    "$DATA/Documents/RuntimeDiagnostics.json" "$TRIAL" work/selection-result
xcrun simctl terminate "$WATCH" "$BUNDLE"
```

The checker waits up to 35 seconds for the matching trial, then saves just
that launch to `selection.json` before checking it. Preserve the trace if
an arm fails. Only a successful check writes `summary.json`. The trial
requests three media dwells each of 100, 200, 600 and 1,200 ms, alternating
the order. Entry intentionally rebuilds the native media view. Multiple media
appearance callbacks are possible. Each selection must have a corresponding
appearance and one focus or resign sequence on the original control.
The request can precede the page change observer within that assignment.

Use the active phase recorded by the page change observer. The task's own
synthetic markers retained the launch view's `inactive` environment value
while all 24 selection callbacks recorded `active`. The checker uses the
markers for trial boundaries and elapsed time only.

| Run | Round trips | Control IDs | Request / call / return triples | Missing or skipped | Median timer assignment to focus return |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pilot | 12 | 1 | 25 | 0 | 14.924 ms |
| Trial with explicit UUID | 12 | 1 | 25 | 0 | 15.509 ms |

Both used the same Watch sources as `df8d890`. The 25 triples include the
initial focus. All returns requested zero delay. This did not reproduce the
probe's gap. Programmatic page selection in a separate host cannot establish
behavior under real swipes, Class dismissal, wrist sleep or physical input.

### Leaving during a pending refocus

The 44 mm host changed only the input background revision, waited for the
actual one-second setup and observed the delayed request in the journal's
in-memory snapshot. It selected media while that request was pending.
Four round trips in one foreground launch kept one control. All four old
requests were skipped 256.750–262.195 ms after issue. The remaining 17
requests each had exactly one call and return. Each return to the timer
requested zero delay and completed that generation without another rearm.

| Media dwell requested | Timer assignment relative to nominal 250 ms deadline | Latest request when skipped | Timer assignment to focus return |
| --- | --- | --- | --- |
| 100 ms twice | 128.9 and 128.6 ms before | New timer focus | 17.0 and 10.7 ms |
| 400 ms twice | 181.9 and 180.3 ms after | Media resign | 27.0 and 28.3 ms |

This exercises the shared delayed path with a synthetic revision change.
There was no background transition, tap, swipe, Crown input or audio.
The API returning cannot establish actual focus. The 128 journal records
matched after termination.

Repeat the selection recipe above with `--cancel-refocus` appended to
**both** launch and checker commands. Omit the flag for the normal trial.
To preserve the preinstalled host we used the following before installation,
then set `BUNDLE` to the same new ID for launch, checking and termination.
Verify the temporary ID is absent first. Remove only that temporary copy
afterward and compare the app inventory.

```sh
APP=work/selection-build/SelectionCheck.app
BUNDLE=net.qays.TeachingTimer.VolumeProbe.SelectionCheck.Cancellation
plutil -replace CFBundleIdentifier -string "$BUNDLE" "$APP/Info.plist"
codesign --force --sign - "$APP"
codesign --verify --deep --strict "$APP"
```

### Class dismissal and swipes in the teaching app

On December 29 a dedicated unpaired Watch SE 3 **40 mm** Simulator used the
same Xcode and runtime as above. The teaching app was absent before installing
the existing Debug build 41. Its revision field was `4c58d873a4cb-dirty`.
The recorded base and `main` at `4cfaa94` have identical Watch sources and
project. The installed executable matched the supplied build byte for byte
before and after both runs. The dirty build label limits source attribution.

[ProductionFocus.swift](ProductionFocus.swift) opens Class options, checks
the new-class draft, cancels, swipes left and right three times, taps volume
once, immediately requests three more round trips, then opens and cancels
Class again. It checks the timer targets on return. It never starts a class
or requests playback. XCTest and the [journal checker](check_swipes.py)
must both pass.

| Run | Complete request / call / return triples | Median timer selection observer to API return | Manual request to completion | Manual request to next media selection |
| --- | ---: | ---: | ---: | ---: |
| First launch | 19 | 4.803 ms | 257.638 ms | 722.433 ms |
| Repeat | 19 | 4.646 ms | 263.451 ms | 722.898 ms |

Each run had one control, six media entry reloads, twelve page changes and
four Class sheet changes. Startup accounted for one focus, Class and media
for sixteen alternating resign and focus calls, and the refresh for one
explicit resign and one focus with a requested 250 ms delay. Every normal
return requested zero delay. SwiftUI can report a sheet change *after*
the adapter requests focus. The checker allows either order within the
transition. The recorded intervals measure callback order, excluding the
gesture and any independent Crown response.

The first selection after each tap followed refresh completion. The
[separate cancellation check](#leaving-during-a-pending-refocus) exercises
the shared rearm logic. A real swipe interrupting a tap-triggered refresh
remains untested, as do physical focus, input delivery and actual volume.

To repeat, use a fresh disposable, booted and unpaired Watch Simulator.
Resolve `WATCH` from the live inventory and [build the Debug teaching app](../media-lab/README.md#host-comparisons)
without installing over an existing app. From the repository root run the
following in a new shell. Keep the output private.

```sh
set -eu
umask 077
APP=work/app/DerivedData/Build/Products/Debug-watchsimulator/TeachingTimer.app
BUNDLE=com.qayshp.TeachingTimer
OUT=work/teaching-swipes
mkdir "$OUT"
xcrun simctl listapps "$WATCH" > "$OUT/apps.plist"
plutil -convert json -o - "$OUT/apps.plist" | python3 -c '
import json, sys
apps = json.load(sys.stdin)
if not apps or "com.qayshp.TeachingTimer" in apps:
    raise SystemExit("Need a fresh Simulator")
'
xcrun simctl install "$WATCH" "$APP"
cmp "$APP/TeachingTimer" "$(xcrun simctl get_app_container "$WATCH" "$BUNDLE" app)/TeachingTimer"
DATA=$(xcrun simctl get_app_container "$WATCH" "$BUNDLE" data)
python3 - "$OUT" <<'PYTEST'
from pathlib import Path
import sys
sys.path.insert(0, "tools/media-lab")
from snapshots import test_project
test_project(Path(sys.argv[1]).resolve())
PYTEST
cp tools/native-volume-probe/ProductionFocus.swift "$OUT/MediaSnapshots.swift"
xcodebuild -project "$OUT/MediaSnapshots.xcodeproj" -scheme MediaSnapshots \
    -destination "platform=watchOS Simulator,id=$WATCH" -parallel-testing-enabled NO \
    -derivedDataPath "$OUT/build" -resultBundlePath "$OUT/check.xcresult" \
    -only-testing:MediaSnapshots/MediaSnapshots/testClassAndSwipes \
    DEVELOPMENT_TEAM= CODE_SIGN_IDENTITY=- SWIFT_TREAT_WARNINGS_AS_ERRORS=YES \
    SWIFT_STRICT_CONCURRENCY=complete ARCHS="$(uname -m)" test
cp "$DATA/Documents/RuntimeDiagnostics.json" "$OUT/journal.json"
python3 tools/native-volume-probe/check_swipes.py "$OUT/journal.json"
```

For a second run on that same test install, repeat only the `xcodebuild`
command with `test-without-building` and a new result bundle name, then
copy the journal to a different file. Supply the first journal to the
checker as `--before "$OUT/journal.json"` followed by the new journal.
It requires the previous contents to be intact and one new launch.

## Can the native display keep an old value?

The [November 15 experiment](../../docs/CROWN_CALIBRATION_2026-11-15.md#controlled-notification-state-experiment)
used an artificial source inside an isolated Simulator fixture. We repeated
the same eight arms from the [archived lab](https://github.com/qayshp/TeachingTimer/tree/219d636/tools/watch-media-lab).
The getter reads that fake source. The slider and sequencer are native
measurements. One view and one controller were retained throughout.

| Source change | Getter | Slider | Sequencer |
| --- | ---: | ---: | ---: |
| Notify 0.25 | 0.25 | 0.25 | 0.25 |
| Withhold 0.625 | 0.625 | 0.25 | 0.25 |
| Notify 0.625 | 0.625 | 0.625 | 0.625 |
| Notify available zero | 0 | 0 | 0 |
| Withhold 0.625 | 0.625 | 0 | 0 |
| Notify 0.625 | 0.625 | 0.625 | 0.625 |
| Notify unavailable zero | 0 | 0 | 0 |
| Notify available 0.625 | 0.625 | 0.625 | 0.625 |

All eight arms passed, including a final 30-record journal audit with zero
outgoing setters. Complete notification batches restored agreement in both
withheld cases. No individual callback was isolated. No Crown input, audio
or real output change occurred. This experiment cannot show whether the
physical device missed callbacks or which value a turn would use.

### Reproduce the archived comparison

The private-API lab remains outside the maintained build. Use the original
files together under ignored `work/`. These preparation steps run the archived
offline tests and write the comparison plan with no Simulator commands.

```sh
LAB=work/callback-219d636
mkdir -p "$LAB"
git archive 219d6367b7ddc0e9461736d2f4f861fe423f4359 -- \
    tools/watch-media-lab tools/native-volume-probe tools/crown-event-probe \
    Tests/test_watch_media_lab.py | tar -x -C "$LAB"
(cd "$LAB" && python3 -m unittest discover -s Tests -p test_watch_media_lab.py -v)
sh "$LAB/tools/watch-media-lab/build.sh" "$LAB/work/lab"
python3 "$LAB/tools/watch-media-lab/native-state.py" \
    --simulator "$WATCH" --probe "$LAB/work/lab/native-volume-probe/NativeVolumeProbe.app" \
    --hook "$LAB/work/lab/NativeBaselineHook.dylib" --output "$LAB/work/plan"
```

The 18 archived offline tests passed. For the live synthetic run follow the
archived `tools/watch-media-lab/README.md`, using a fresh output directory
and `--execute` only on the chosen Watch Simulator. The archive uses the
same Simulator **VolumeProbe bundle ID** and reinstalls its own older app
after the test. Preserve the current app artifact and journal before running.
Check final evidence and both cleanup acknowledgments in `run.json`. For this
comparison the test process terminated and the ordinary archived app was
restored. We then restored the current build and verified its executable and
previous journal byte for byte, plus the app signature. Never deploy the
archived lab to hardware or include it in an app target.

### Which callbacks synchronized the stale values?

On December 29 the unpaired **40 mm** SE 3 Simulator, watchOS 27.3 (24S308),
ran a separate [extension](callback_matrix.py) of the archived experiment.
It kept one native view and controller per launch. **Volume alone synchronized
both the slider and sequencer from 0 and 0.25.** The combination of the
other three callbacks left both stale. This held in both trial orders.

| Callbacks sent after withholding 0.625 | From 0, slider and sequencer | From 0.25, slider and sequencer | Tests across both orders |
| --- | ---: | ---: | ---: |
| None | 0 | 0.25 | 4 |
| Capabilities alone | 0 | 0.25 | 4 |
| Availability alone | 0 | 0.25 | 4 |
| Volume alone | 0.625 | 0.625 | 4 |
| Muted alone | 0 | 0.25 | 4 |
| Any two or three excluding volume | 0 | 0.25 | 16 |
| Any two, three or four including volume | 0.625 | 0.625 | 28 |

Each comparison first delivered all four callbacks at the seed, then
changed only the fake source to 0.625 without notification. The getter had
to report 0.625 while the native values still showed the seed. A test sent
the chosen subset at that same level, followed by an all-four repair as a
positive control. Each launch tested all 16 subsets at both seeds. The
second launch reversed **trial order**. The callbacks within a batch always
kept the original order, with bits 1, 2, 4 and 8 in the table's single-callback
order. Availability stayed true, mute false, capabilities fixed and setter
feedback disabled. The optional code only gates the four existing fake-source
calls, logs completed calls and samples even when the display is unchanged.

The 32 tests containing volume all synchronized. The other 32 stayed stale.
At each of the 60 nonempty test batches the state recorded immediately
after the callbacks matched the last sample, taken 393.6–508.6 ms after
the command. The checker requires a stable pair of final samples.
The two 128-command runs produced 1,027 and 1,025 complete journal records.
Neither recorded an outgoing volume or mute setter. Both final audits
matched the live observations after termination. Each ordinary app
reinstallation passed signature and executable checks. VolumeProbe was
absent initially. Removing that temporary install restored the original
bundle inventory. No Crown input, audio or real output was used.

This tests sufficiency with synchronous delivery from a deliberately fake
source. It leaves open what the physical controller received, what an actual
Crown adjustment would use, and whether changing the other fields rather than
repeating their values would also synchronize the control.

#### Repeat only in a disposable Simulator

Use a full local checkout containing `219d636`. These steps extract only the
archived fixture and runner into a **new ignored** directory. No archived
private API enters the maintained app or a normal build. The Python
`prepare` and `audit` commands never invoke Simulator tools.

```sh
set -eu
umask 077
MATRIX=tools/native-volume-probe/callback_matrix.py
LAB=work/callback-subsets
python3 "$MATRIX" prepare "$LAB"
python3 "$MATRIX" prepare "$LAB-reverse" --reverse
sh "$LAB/tools/native-volume-probe/build.sh" "$LAB/work/probe"
PROBE="$LAB/work/probe/NativeVolumeProbe.app"
HOOK="$LAB/work/NativeBaselineHook.dylib"
xcrun --sdk watchsimulator clang -fobjc-arc -fblocks -Wall -Wextra -Werror \
    -dynamiclib -isysroot "$(xcrun --sdk watchsimulator --show-sdk-path)" \
    -target "$(uname -m)-apple-watchos26.0-simulator" -framework Foundation \
    "$LAB/tools/watch-media-lab/NativeBaselineHook.m" -o "$HOOK"
codesign --force --sign - "$HOOK"
codesign --verify --strict "$HOOK"
codesign --verify --deep --strict "$PROBE"
python3 -m unittest discover -s Tests -p test_native_volume_callbacks.py -v
```

Resolve `WATCH` from the current inventory. Use only an explicit booted,
unpaired disposable Watch Simulator **without an existing VolumeProbe**.
Both launches share the same compiled fixture. Each takes about 70 seconds.
Preserve the output on any failure and check cleanup before another run.

```sh
FIXTURE=net.qays.TeachingTimer.VolumeProbe
xcrun simctl listapps "$WATCH" > "$LAB/work/before.plist"
plutil -convert json -o - "$LAB/work/before.plist" | python3 -c '
import json, sys
apps = json.load(sys.stdin)
if not apps or "net.qays.TeachingTimer.VolumeProbe" in apps:
    raise SystemExit("Need a disposable Simulator without the fixture")
'
for BASE in "$LAB" "$LAB-reverse"
do
    python3 "$BASE/tools/watch-media-lab/native-state.py" --simulator "$WATCH" \
        --probe "$PROBE" --hook "$HOOK" --output "$BASE/work/run" --execute
    python3 "$MATRIX" audit "$BASE/work/run"
    RESTORED=$(xcrun simctl get_app_container "$WATCH" "$FIXTURE" app)
    codesign --verify --deep --strict "$RESTORED"
    cmp "$RESTORED/NativeVolumeProbe" "$PROBE/NativeVolumeProbe"
done
# Only remove this temporary fixture after the successful checks above.
xcrun simctl uninstall "$WATCH" "$FIXTURE"
xcrun simctl listapps "$WATCH" > "$LAB/work/after.plist"
```

Compare bundle IDs in the two inventories. Expect no changes. The archived
attempt to stop a prior fixture may report no running process before launch.
Termination of the measured process and restoration must both be acknowledged.
The summary lists the synchronized, stale and other measured pairs by subset.
An unsupported callback, identity change, outgoing setter, truncated final
record or incomplete restoration invalidates that run.

### Does a focus request repair the missing volume update?

**No recovery in this fixture.** Six fresh processes on the same unpaired
40 mm Simulator withheld volume while the fake getter stayed at 0.625.
Each row below has one run per seed. Cells show both slider and sequencer
after the action. Both values agreed at each reported endpoint.

| Action | Seed 0 | Seed 0.25 | Automatic batches during action, per run |
| --- | ---: | ---: | ---: |
| Idle | 0 | 0.25 | 0 |
| Resign, then focus the retained control | 0 | 0.25 | 0 |
| Recreate the control and request focus | 0 | 0 | 2, each without volume |

All runs first proved the seed was still visible internally after changing
the source to 0.625 and delivering capabilities, availability and mute
(mask 11). A fourth command held those settings without explicit delivery.
Only then did the ignored fixture log an idle marker or call the same
`refresh` function as its button, with the existing 250 ms focus delay.
We sampled every 100 ms. Last samples were 1,256–1,284 ms after the marker,
989–1,021 ms after the focus call returned in the four active cases.
All six final all-four deliveries restored both values to 0.625.

The retained control kept its identity. Each remount replaced both native
objects and the old control's pending focus request was superseded. The
new getter, slider and sequencer were all **already zero** at the first
scan before the fake source was attached. After attachment they measured
0.625, 0, 0. Thus remounting also changed initialization and callback
traffic. The 0.25 trial demonstrates losing the earlier displayed value
under these conditions. It cannot establish what a new controller would
receive from a paired phone. The checker expects this unpaired zero getter
at replacement and the observed old-control cancellation sequence. Other
sequences require separate review. A returned call does not prove focus
ownership. No Crown input, production app, physical device or audio was
involved in these six trials.

To repeat, use a new `LAB` and substitute the following preparation for
**both** prepare commands in the previous recipe. Build its probe and
the same hook and take the same inventory and absence checks.

```sh
python3 "$MATRIX" prepare "$LAB" --refocus
```

Run this loop in place of the two-order loop, then perform the same
temporary removal and inventory comparison. Reverse mode order for the
second seed as shown.

```sh
for CASE in idle-0 refocus-0 remount-0 remount-0.25 refocus-0.25 idle-0.25
do
    python3 "$LAB/tools/watch-media-lab/$CASE.py" --simulator "$WATCH" \
        --probe "$PROBE" --hook "$HOOK" --output "$LAB/work/$CASE" --execute
    python3 "$MATRIX" audit "$LAB/work/$CASE"
    RESTORED=$(xcrun simctl get_app_container "$WATCH" "$FIXTURE" app)
    codesign --verify --deep --strict "$RESTORED"
    cmp "$RESTORED/NativeVolumeProbe" "$PROBE/NativeVolumeProbe"
done
```

The six post-termination journals contained 358 records with zero volume
or mute setter calls. The audit joins the app and backend clocks, checks
identities, delivered masks and settled states, and requires acknowledged
termination and restoration. All six ordinary installs passed signature
and executable comparisons. Removing the temporary fixture restored the
original app inventory.

### Can the standard log tell us which control synchronized?

On December 29 we independently compared the unified log in each of the
two 128-command [callback trials](#which-callbacks-synchronized-the-stale-values)
with the measured slider and sequencer. The ordinary `Volume` category in
the probe process showed four signatures. Capabilities only, availability
only, both and neither **each** occurred with eight synchronized and eight
stale results across the two trials. Even a known volume delivery to this
fake source could leave that category silent.

Use local time bounds bracketing both runs and the same Simulator. Keep
the log private. Run the comparison before the log rolls over.

```sh
# Set START and END as local dates and times, e.g. YYYY-MM-DD HH:MM:SS.
xcrun simctl spawn "$WATCH" log show --style ndjson --info --debug \
    --start "$START" --end "$END" \
    --predicate 'process == "NativeVolumeProbe" AND category == "Volume"' \
    > "$LAB/work/volume.ndjson"
for BASE in "$LAB" "$LAB-reverse"
do
    python3 tools/native-volume-probe/check_callback_log.py \
        "$BASE/work/run" "$LAB/work/volume.ndjson"
done
```

The [checker](check_callback_log.py) first audits the private run. It excludes
startup before the commands, requires one matching process per run and matches
each message in an unambiguous ±50 ms window. All 160 lines per run matched.
Maximum absolute offsets were 21.49 and 22.09 ms. Command timestamps are
recorded **after** the calls. These offsets do not measure delivery latency.
A changed message, missing expected line or overlapping windows invalidate
this comparison. The artificial backend bypasses parts of the real path.
Do not use presence or absence of these messages to diagnose a missed volume
callback on a physical Watch.
