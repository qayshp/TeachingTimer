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

Next compare the unchanged app under repeated swipes and Class dismissal,
including a media departure during the 250 ms manual refresh. For each
launch and control, require a recorded resign on departure, rejection of
a superseded request and one immediate focus on return. Check the page,
sheet, recovery notice, active state and background revision first. Treat
absent or truncated journals as unknown. Record physical Crown response and
the first outgoing scalar separately before considering a product change.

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
