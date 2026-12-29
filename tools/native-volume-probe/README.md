# Native companion volume probe

Build 2 compares native Watch control lifetimes under matched hosts. It runs
separately from Session Clock. The only class state here is an experiment
counter. There is no runtime, player, custom Crown handler, volume setter,
automatic correction or competing gesture. The timer page presents the native
companion control with its own accessibility semantics. Swipe to the native
Now Playing page and back. Keep the regular teaching app installed.

## Build and choose a trial

Run at the repository root with Xcode. Use new output directories. Resolve
`WATCH` from the current available **Watch Simulator** inventory. For these
commands the Simulator must already be booted. Keep raw evidence private.

```sh
xcodebuild -version
xcrun simctl list runtimes available
xcrun simctl list devices available
sh tools/native-volume-probe/build.sh work/volume-sim
xcrun simctl install "$WATCH" work/volume-sim/NativeVolumeProbe.app
xcrun simctl launch --terminate-running-process "$WATCH" \
    net.qays.TeachingTimer.VolumeProbe --retain --isolated --class-first
```

The default Simulator launch uses the three options shown. Use `--configure`
to preview the physical selector. Tap each choice to toggle it and scroll to
**Begin**. The choices stay fixed until the process restarts.

| Comparison | First option | Second option |
| --- | --- | --- |
| Lifetime | `--retain` keeps the same widget across classes | `--fresh-per-class` requests one new identity at each explicit class start |
| Host | `--isolated` puts the control beside the one-second timeline | `--timeline` puts it inside and passes the requested date to its update method |
| Order | `--class-first` starts class 1 at Begin or direct launch, before the setup marker | `--setup-first` initially withholds the widget until **Mark setup 1** then **Start class 1** |

Use **Mark setup N** to annotate an independently verified setup. The probe
cannot discover the route, playback or volume. For later classes the button
alternates between **Start class N** and **Mark setup N** in the selected
order. Setup alone never replaces a control. The first class mounts a new
widget in both lifetime arms. Compare **class 2 or later in one process** to
test reuse. Preserve the earlier journal before restarting to switch arms.
The host comparison uses a small clock and omits the teaching dial.

The circular arrow explicitly resigns and re-requests focus after 250 ms,
as does setup after a background return. Initial mount and media-to-timer
return use the next main-queue turn with zero requested delay. No readiness
gate delays user input. Dimming and wakes alone never request replacement.
Legacy Simulator controls remain available separately. `--replace` recreates
on every refresh, `--staged` adds one second before launch/background setup
and `--immediate` removes refresh settling. Exclude these from matched trials.

```sh
sh tools/native-volume-probe/build.sh work/volume-device device
lipo -archs work/volume-device/NativeVolumeProbe.app/NativeVolumeProbe
```

The device command builds an unsigned arm64 and arm64_32 bundle with a
separate ID, `net.qays.TeachingTimer.VolumeProbe.Device`. There is no signing
account, installation or deployment step. A supervised physical trial still
requires separate development signing, installation and owner coordination.

## Automated Simulator matrix

After installing build 2 above, save any existing probe journal you want to
keep. These commands run offline tests and then eight trials on the selected
Simulator. The runner checks the booted Watch UUID, bundle, platform and build
before relaunching only this probe. It never boots, erases, signs or installs.

```sh
python3 -m unittest discover -s Tests -p 'test_native_volume*.py' -v
python3 tools/native-volume-probe/run_lifecycle.py "$WATCH" work/volume-runs
```

Each process receives `--synthetic --run-id UUID` and one choice from each
row of the table. Only Simulator builds accept these synthetic flags.
The app runs two classes per process, each with a refresh, media selection,
return and a simulated background-return refresh. The last uses the same
setup code without sending the scene to the background. Setup markers are
synthetic. No gesture or physical input is simulated. Each command has a
20-second timeout. Journal polling stops after 25 seconds per launch.

The new results directory gets one private trace per attempted arm plus
`summary.json` with the installed binary hash, runtime, device type, stale
view argument count and time from page selection to the return from
`focus()`. The first failure stops the matrix and preserves the partial
result. Use a new directory for a repeat. The checker requires matching run
IDs and sequence numbers, both classes, expected setup order, page appearance
and disappearance callbacks, correct IDs and teardown, two distinct clock
samples and the expected request/call/return order and delays. A few scheduled
dates are sampled only in the synthetic mode. The timeline widget receives
those dates. The isolated widget does not. There is no on-device pass badge.

## One output and three starting levels

The [offline scorer](VOLUME_SCORING.md) checks a pre-turn card, deduplicates
overlapping Watch exports and compares the first native request with the
declared measurements. It keeps clipped writes and missing writes separate.
The [optical reader](VOLUME_PIXELS.md) checks the visible Watch ring in
existing PNGs. A clear arc can flag a large disagreement. It cannot verify
the phone level or clear a turn.

Use the [physical precautions](../../docs/PHYSICAL_MEDIA_TEST_PLAN.md#volume-reads-around-wake)
and [first-write design](../../docs/MEDIA_DIAGNOSTICS_2026-12-29.md#one-output-three-starting-levels)
outside class. Keep the same quiet, downstream-limited receiver, player, track,
physical adapter, wrist state, page and delay. Establish a working control
before collecting matched trials. Preserve a camera baseline before profiling.

1. In the first class leave a **measured** earlier Watch level below the
   phone target. For later trials choose above and then equal to the same
   target. Counterbalance trial order. For example 0.125, 0.25 and 0.1875
   give three distinct candidates against a common 0.1875 target on the
   historical step grid. These are analytic examples, never automatic values.
2. With the output unchanged, use the phone manually to set the target, or
   leave it untouched for the equal-level control. Tap **Mark setup 2**.
   In the setup-first arm start class 2 after this step. In the class-first
   arm start it before changing the phone. Keep the probe process alive.
   In a separate within-class comparison stay in class 1 throughout.
3. Record the Watch ring, phone level, route and timestamp before any turn.
   **Stop on disagreement, uncertain output or an unexpected change.** When
   confirmed, make one short physical increase and stop. Preserve the first
   Watch request, phone receipt, applied level, audible result and response
   delay separately. Capture before recovery where practical.
4. Compare measured candidates against the first native request only. Mark
   overlap or clipping inconclusive. Separate missing writes from wrong
   values. Reject a candidate mitigation with missed or slower first turns.
   Vary lifetime, host or order individually before adding wake, media or
   route transitions. Rerun both sides of a failure with conditions matched.

## Evidence and limits

`Documents/VolumeProbe.json` keeps up to 1,000 events from the current process.
Copy it before relaunch. Serial background writes use atomic snapshots.
Each event has a run UUID, sequence, UTC milliseconds, monotonic uptime and
class, setup, generation, refresh revision, page and arm fields. Match calls
by control ID and request token. A removed control keeps its original
`controlGeneration` even if the current plan has advanced. Use the bundle ID
and `VolumeProbe` signposts to align host events with an optional Instruments
trace. Keep private logs, screenshots, traces and physical identifiers out of Git.

The events document appearance, scene, dimming, class markers, identity,
requested delays, calls and returns. Native focus ownership, input delivery,
ring value, phone volume and output remain independently unverified. A setup
marker can be wrong. The second tab can be selected without proving service
rendering or transport. Simulator runs cannot establish a physical fix.

## December 29, 2026 Simulator results

Xcode 27.3 (27C47), watchOS 27.3 (24S308), Apple Watch SE 3 (44 mm).
The first matrix run at `94b5ed7` stopped in the fresh, isolated, class-first
arm. Class 2 selected media then returned with neither expected focus request.
An unchanged repeat passed. Further runs also encountered the gap. With extra
instrumentation two fresh, isolated, setup-first runs showed both page
appearances while the adapter received a previous view's focus argument on
media entry. The model already selected media. A later correct update did
not always arrive before return, so the coordinator could keep its old intent.

The probe now reads the same live page for its initial decision and its
asynchronous guard. It records a conflicting view argument as
`selection_mismatch`. The production adapter has a different state path.
This observation cannot explain production Crown failures by itself.

All eight arms then passed. Across 16 synthetic classes and 16 media returns,
seven stale page arguments were logged. Each retained trial created one
control. Each fresh trial created exactly two and dismantled the old one
before the second control's first focus call. Every media return requested
zero delay. The host measured 9.194–15.933 ms (median 11.886 ms) from model
selection to focus call return. This interval excludes physical input and
phone response. Both simulator and unsigned device builds compiled. No
physical trial, paired playback, signing account or distribution was involved.

[Follow-up comparisons](SELECTION.md) use the unchanged production adapter
in an isolated host and repeat the archived native callback experiment.
They separately test missing app focus requests and a stale native display.
The [callback comparison](SELECTION.md#which-callbacks-synchronized-the-stale-values)
isolates all 16 notification subsets against a fake source.
The [background-return comparison](RETURN_TIMING.md) checks the physical
probe's focus timing against retained Session Clock journals.

## October 26, 2026 smoke test

The original retained and replace-on-refresh variants rendered on watchOS
27.0 SE 3 40 mm. The retained control kept its identifier. Replacement created
a new identifier and suppressed an old pending focus request after dismantling.
That exercise established lifecycle isolation only.
