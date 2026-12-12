# Watch face accessibility checks

The Watch XCTest runner launches a development Simulator build by bundle ID. It
uses the accessibility identifiers on the app’s Count and session buttons.
Supply a **disposable**, booted Watch Simulator with TeachingTimer installed, a
current saved class, a stopped session and no count running. The test opens the
app, starts a count, taps volume refresh, stops the count and terminates the app.
It runs at default and maximum text size and records its actions in the
Simulator’s app journal.

```sh
python3 tools/watch-face-checks/run.py \
  --simulator WATCH_SIMULATOR_UDID --output work/face-accessibility
```

The checks require two separate, hittable button frames. They verify **Start
one-minute count** with **Ready**, **Stop count** with **Visual count**, then the
return to Ready. **Start session** must stay available throughout. The runner
requests visual-only counts through the launch preferences. A passing result
requires XCTest to run the selected test on the supplied simulator. The output
directory must be new and contains the result bundle, log and summary. These
checks inspect accessibility properties. Listening to VoiceOver speech and
assessing focus order still require a separate test.

The two-size smoke run builds the XCTest runner while testing the first Watch.
The second Watch runs the same compiled tests on its own seeded app. Each
size keeps its own result bundle and destination check. The matrix removes
the shared build directory when it finishes.

## Compare a different visual label

```sh
python3 tools/watch-face-checks/compare.py --output work/face-label-comparison
```

This builds a temporary source copy with the optional two-line fallback and
three fixed hand positions. Only the minute- and second-hand drawings use the
fixed date. The saved class, count control, hit targets and session use the
ordinary app implementation. The command creates and deletes one small and one
large Watch on the newest compatible installed watchOS Simulator runtime. It
exercises both labels at maximum text size with the hands clear, over Count
and over Start session.

Each size’s result bundle and `screens/manifest.json` identify the original
screenshots by layout, hand position and count state. Captures use a synthetic
class. The shared visual patch lives outside the app targets. If the face
layout changes, review it before reusing the comparison.

See the [comparison and visual decision](../../docs/COUNT_LABEL_COMPARISON.md).
