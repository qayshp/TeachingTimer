# Automation and evidence boundaries

Run commands from the repository root. Automated checks should detect behavioral
regressions and preserve enough evidence to explain failures. A green result
does not replace the separate physical teaching checklist.

## Offline and CI checks

Choose the commands you need. The first two run on Linux or macOS. The
others require a Mac with [Xcode and the relevant SDKs](../CONTRIBUTING.md#start-in-a-git-checkout).
The combined check requires clean, committed source and already includes
the other checks in this list. Use a new output directory for each run.

```sh
python3 scripts/check-repository.py
sh scripts/check-tools.sh
sh scripts/check.sh

# Standalone native fixtures. Build the helpers before running the OCR check.
sh scripts/check-control-outline.sh work/control-outline-smoke-new
sh scripts/check-simulator-tools.sh work/simulator-tools-new
work/simulator-tools-new/check-screen-text work/simulator-tools-new/ScreenText work/screen-text-smoke-new

# Combined check with disposable Watch Simulators.
python3 scripts/verify-build.py work/verification-new --simulator-smoke
```

`verify-build.py` includes the repository, tooling and Swift checks, a Simulator
build and unsigned archives. With `--simulator-smoke`, it also boots disposable
small and large Watches serially, checks runtime recovery and class retirement,
and tests Count and volume refresh. Omitting that flag skips booted Watch
tests. Use smaller checks while iterating and full verification for a candidate.
The [Simulator-tools script](../scripts/check-simulator-tools.sh) compiles the
fixtures and helpers listed below. The separate screen-text smoke check runs
the compiled OCR helper against two synthetic images.
The independent `control-outline-smoke` runs early in full verification, before
Simulator builds/boots. It compiles the measurement helper and exercises fixed
SE/Ultra outline fixtures and invalid-image guards without opening Device Hub.

| Layer | Automated coverage | Boundary |
| --- | --- | --- |
| Repository | Tracked local Markdown targets and heading fragments, source notices, source whitespace/line-ending hygiene, Python and shell syntax, JSON/plist parsing, standalone Swift suite wiring and private/generated-file exclusions. | Heading checks cover the repository's ATX/plain-text/inline-code forms, including duplicate IDs. Remote URLs, non-Markdown fragments, reference links and other heading syntax remain outside this bounded checker; it is not a general Markdown renderer or legal audit. |
| Swift models/controllers | Class anchoring/persistence, clock edges, geometry/layout, runtime intent/renewal, landmark deadlines/cancellation/restart, journal retention and volume/media policies. | Standalone executables use WatchKit boundary doubles; they cannot establish watchOS acceptance or physical effects. |
| Python tooling | Device command failures/retries, journal summaries, build inspection, action/evidence classification and suite result handling. | Device/process boundaries are faked. Test success is not a successful transfer or deployment. |
| Build/archive | Simulator compilation, website QR decoding, bundled policy/license/website resources and structural inspection of three archives. All three check the Watch privacy manifest. The App Store candidate also checks the iPhone manifest. Signed exports repeat the corresponding manifest checks in the IPA. | Manifest comparison is not an API-usage audit or Apple privacy approval. Unsigned success is not signed distribution, installation or App Store validation. QR decoding is not a physical camera test. |
| Booted Watch smoke | Runs serially on disposable small/large Watches using the same newest available compatible runtime. Checks saved class/Stop persistence, real running-intent recovery after process replacement, live retirement on timer and media pages, and overdue-class retirement on launch. Fresh journals and persisted values must agree. XCTest checks Count and session controls, taps volume refresh during a count and verifies the count continues at default and maximum text sizes. The journal must show refocus on the same native control. | Screenshots require human review. No swipe/menu interaction, pixel assertion, Crown ownership, phone audio, physical haptics or full-duration WatchKit expiry/renewal is tested. No existing Simulator or physical device is targeted. |
| [Booted companion](OPTIONAL_COMPANION.md#checking-the-iphone-home-screen) | On relevant changes the Watch workflow reuses the built iPhone app for guide navigation, unpaired support, a synthetic saved report, both Mail fallbacks and large text in dark mode. | Separate from `verify-build.py`. No paired transfer, Mail delivery or face installation. |
| Diagnostic tools | Compiles the phone-audio, Watch-audio, native-volume, timeline-clock, diagnostic-share, Crown, Watch-local volume, journal writer and Now Playing progress probes, the offline physical helper checks, plus HubInput, ScreenText, MediaPixels, ControlOutline and the OCR smoke fixture. | Compilation catches SDK and syntax regressions; no simulator boots, UI interactions, audio, sharing or device behavior is tested. |
| Screen-text smoke | Runs real text recognition on two harmless 324×394 synthetic images containing nine action/navigation labels. Requires exact labels, corroborated fast recognition, raw confidence and expected centers. | Each image has a 20-second deadline plus bounded termination. This checks OCR execution and its output contract, not app rendering, live UI interaction or device state. |
| Control-outline smoke | Runs the real pixel-measurement helper on 15 independent SE/Ultra fixtures, plus three invalid resolutions. Covers thin/thick outlines, each missing side, black/text-only images, short crossings and the obsolete Ultra inset. | Five-second per-image deadline plus bounded termination. This checks calibrated straight-side coverage, not complete control visibility or touchability. |

The manifest check rejects missing, unreadable or changed tracking/data-collection
declarations and omitted, duplicate or unexpected required-reason entries. Update
the reviewed policy and validator together when data or API use changes. Build 31's
existing archive/export already has the expected manifest; build 32 adds enforcement
at both artifact boundaries rather than correcting a shipped privacy declaration.

Local heading checks now catch the clock-investigation link typo that file-only
validation missed. Fixtures cover same-document links, duplicate/colliding IDs,
encoded fragments and fenced examples. Extend the checker before relying on
Setext headings, custom HTML anchors or richer heading markup in a linked target.
Private ignored evidence is outside repository validation.

GitHub Actions runs the noninteractive verification with its recorded toolchain.
Watch checks and manual release verification compile and run the booted Watch
smoke check described below. Automatic releases reuse the completed Watch result
for the exact source revision.
Full verification retains the screen-text smoke check’s synthetic images,
expected labels, raw OCR output, stderr and result report for 14 days on GitHub
Actions, including failures. The Swift model/controller suites run as separate
host executables with WatchKit boundary doubles. The local Device Hub workflow
below adds swipe, menu and Lock scenarios. See [build evidence](BUILD_VERIFICATION.md)
for retained artifacts. CI does not touch physical devices.

Changes confined to standalone probes or their inspection helpers run the
[short native checks](CI_EFFICIENCY.md#standalone-simulator-tools-and-duplicate-linux-checks).
Changes to the app, model tests or booted Simulator harness run full Mac
verification. Automatic app releases require Watch verification for the
exact commit. Manual TestFlight releases and rehearsals run fresh full checks.
See the
[measured timing review](CI_EFFICIENCY.md) for the gate, savings and next options;
the change does not remove native fixtures, real runtime observations or security
analysis.

### Booted Watch smoke check

```sh
python3 scripts/simulator-smoke.py \
  --app /absolute/path/to/Debug-watchsimulator/TeachingTimer.app \
  --output work/simulator-smoke-new
```

The smoke check requires an available Watch runtime and an ad-hoc-signed Debug
artifact; a missing runtime or failed check fails CI rather than silently
skipping. The default `--watch-size matrix` creates its own unpaired Watches for
the smallest and largest supported millimeter sizes on the newest compatible
runtime and runs them serially. The matrix fails if two distinct sizes are
unavailable or the selected runtime changes between runs. Use `--watch-size small`
or `--watch-size large` for a focused local run; neither alone establishes a
passing matrix.

Each Watch runs the same scenarios:

- **Intentional Stop:** a synthetic 60-minute class and stopped intent must survive
  timer/media/timer process launches byte-for-byte, with fresh page callbacks and
  no runtime start.
- **Running-intent recovery:** two timer process launches must restore the same
  class and intent, recover automatically while awake, and report ordered recovery
  callbacks with a distinct runtime identity for each process.
- **Live class retirement:** separate fixtures reach the real retirement deadline
  while the timer page has a running session and while the media page has stopped
  intent. The same process must remove class and intent without restarting them.
  The running timer case also requires runtime invalidation and a renewal decision
  that rejects restarting after the explicit stop. Reopening must keep the class
  absent.
- **Overdue launch:** a class already past retirement, with saved running intent,
  must retire on launch without starting a runtime.
- **Accessible actions.** In a stopped class, XCTest checks button labels,
  Count value, hit targets and the transition from Start to Stop and back.
  It taps the speaker during the visual count and checks that the count
  remains active. The runner matches the refresh to returned resign and focus
  calls on the original control in both text sizes. See the
  [Watch face checks](../tools/watch-face-checks/README.md).

Fixtures are written only into fresh, never-launched app installations on the
owned test device. No live preferences or system clocks are changed. Live
retirement fixtures are seeded 60 seconds before their deadline on the timer page
and 45 seconds before it on the media page; overdue retirement is five seconds
past its deadline. This tests the app's **scheduled end plus 30 minutes** retirement
rule, not WatchKit's full-duration session expiry or automatic renewal. Each
launch and live retirement includes a three-second observation of its required
postconditions, followed by another check after screenshot capture.

Page selection uses launch arguments and fresh page callbacks; no swipe gestures
or open-menu interactions are tested. No production test hook, Device Hub window,
paired phone, account or release credential is used. Screenshots remain evidence
for human review, and the result keeps `renderingVerified=false`.

Each Watch has eight minutes for the lifecycle checks and five minutes for the subsequent accessibility check. Individual commands and cleanup have shorter deadlines. On success or ordinary
failure/interruption it shuts down and deletes only the device it created. Forced
runner termination can prevent final cleanup; on hosted runners the disposable
runner is the final boundary. CI retains command logs, synthetic journals,
screenshots, runtime/build metadata, per-size results and the combined manifest
for 14 days, including failure evidence. Existing devices and evidence are not
reset. Local output directories are retained for review.

The CI workflows additionally pass `--prepare-ci-runtime`. This guarded dependency
step runs only on **GitHub-hosted** runners and writes its evidence under
`RUNNER_TEMP`; local and self-hosted invocation is rejected. If the selected
Watch Simulator SDK has no matching usable runtime, it performs one ten-minute
bounded `xcodebuild -downloadPlatform watchOS` request with that SDK version and
architecture. It then rechecks availability and fails if the runtime is still
missing. See [Apple's runtime installation commands](https://developer.apple.com/documentation/xcode/downloading-and-installing-additional-xcode-components).

This provision was necessary because the first Xcode 27.2 hosted image had the
Watch SDK but **no Watch runtime**. The first attempt correctly failed before
signing or uploading. Download logs and before/after inventories are retained;
no laptop platforms, physical devices, accounts or license agreements are changed.
CI timeouts include this dependency step. Both PR/main verification and release verification use the xcode-27 hosted
runner with Xcode 27.2 explicitly selected. The older default-runner failure
remains recorded under #27; alignment is not a runtime bug fix. Local smoke uses the already
installed newest compatible runtime and never downloads one.

On a failed run, each Watch's `smoke.json` records `failureStage`, including the
launch label when applicable. A journal-detected launch failure also records the
first observed error in `runtimeFailure`. If its runtime ID matches an earlier
start, the report includes the start's native app state, scene state, luminance,
and elapsed time since launch when available. It also records whether the
journal included a start confirmation before the failure. The first capture uses
the `failure-` prefix. For journal-detected launch failures, the runner also
copies `failure-final-*` journals and preferences after collecting the existing
screenshot and log, so a later journal flush can show the fallback decision.
The screenshot and the process log each get up to 20 seconds, including after
the smoke deadline. If a capture fails, the report records which one failed
and the runner attempts the remaining captures before deleting its Simulator.
The first failure still fails the run and prevents archive verification.

Two checks exercised this path. Replaying the three saved #27 journals
identified a native code 3 rejection before `runtime_started` in each.
A controlled negative on a disposable SE 3 replaced the seeded stopped intent
with unreadable JSON before the first launch. That run stopped at the timer
page with `persistence_read_failed`, saved both snapshots, the screenshot and
the log, and deleted the Simulator. The native rejection remains intermittent.

Python tests cover runtime selection, missing-runtime failure, stale/wrong-page
journal rejection, synthetic state preservation and cleanup ownership. The earlier
three-launch Stop-persistence smoke passed locally on watchOS 27.2 / SE 3 40 mm. The first
[hosted Watch check](https://github.com/qayshp/TeachingTimer/actions/runs/42183165891)
also passed all three launches on watchOS 26.5 / Xcode 26.6 in 87.117 seconds,
with clean device removal. The subsequent November 6
[release verification](https://github.com/qayshp/TeachingTimer/actions/runs/42184213880)
at source `8ddde8f` passed that earlier smoke on watchOS 27.2 / Xcode 27.2 in
152.214 seconds, after 94.781 seconds of runtime setup including download/install.
These are results for the earlier smoke, not the expanded small/large recovery
and retirement matrix described above.

The expanded matrix passed locally on November 6 using Xcode 27.2 / watchOS 27.2
(24S118): SE 3 40 mm in 213.050 seconds and Ultra 4 49 mm in 209.940 seconds.
Both completed ten process launches, two timed retirements and an overdue-launch
check, with clean Simulator removal. All 13 Swift suites and 253 Python tests,
fixture/helper builds, Simulator compilation and unsigned archives passed.

Expanded hosted execution also passed at clean source `d0ac054`:

| Verification | Runtime | Small / large models | Matrix time |
| --- | --- | --- | --- |
| [Watch checks](https://github.com/qayshp/TeachingTimer/actions/runs/42192825908), Xcode 26.6 (17F113) | watchOS 26.5 (23T570) | Series 6 40 mm / Ultra 49 mm | 612.961 s |
| [Release verification](https://github.com/qayshp/TeachingTimer/actions/runs/42192825784), Xcode 27.2 (27B48) | watchOS 27.2 (24S116) | SE 3 40 mm / Ultra 4 49 mm | 699.564 s |

Each hosted matrix completed all 20 launches, four timed retirements, two
overdue-launch checks and clean removal of both devices. All 14 verification
stages passed. These jobs cover two size extremes on their recorded runtime;
they are not a test of every Watch generation or every rendered layout. The
local and hosted 27.2 runtime build numbers differ and are intentionally retained
above. [CodeQL](https://github.com/qayshp/TeachingTimer/actions/runs/42192825381)
passed for the same source. Publishing was skipped because these changes affect
tests and documentation, not the app artifact.

The initial local attempts exposed two harness races: the interface journal can
flush after runtime callbacks, and the preference file can update after a
retirement event is recorded. Readiness now waits for both independent sources
within the existing launch deadline before starting its three-second observation.
It does not treat a callback alone as persisted-state proof. The 49 added Python
tests also reject stale launch/runtime IDs, premature retirement, lost journal
records, late restarts, transient dim/background intervals, and incomplete
matrices. The app's production code was unchanged.

### November 2, 2026 — Swift CodeQL coverage check

Read-only inspection of [the completed Swift job](https://github.com/qayshp/TeachingTimer/actions/runs/41554828979/job/125651053865)
at source `17f2d3c1df8e` confirms Autobuild selected the production
`TeachingTimer` target. Its source phase contains 23 Swift files; CodeQL reported
23 of the repository's 46 Swift files scanned. The remaining files are 13 tests,
two scripts and eight tools. This is production-app analysis, not fixture-only
coverage. The job reported zero unresolved AST nodes; the uploaded Swift analysis
had no analysis error and zero results. Those results cover the configured
queries, not every possible defect, source branch or security property.

Autobuild took about 14 minutes, principally in build preparation and compilation;
database finalization and query results followed in about one minute. It performed
traced, optimized whole-module device builds for `arm64_32` and `arm64`, explicitly
disabling compilation caches and the integrated Swift driver on a clean hosted
runner. A short local build is not an equivalent workload. The log does not
isolate the cause of every preparation or compilation pause.

That job used Xcode 26.6 and the watchOS 26.5 SDK with a 26.0 deployment target.
This adds 26.x SDK compilation evidence; it does not establish execution on
watchOS 26. No workflow was changed or rerun for this inspection.

### Selective Swift CodeQL scheduling

The [CodeQL workflow](../.github/workflows/codeql.yml) uses advanced setup.
Keep repository default setup disabled to allow its uploads. Python and
Actions run on each push to `main` and each pull request targeting `main`.
`scripts/codeql-impact.py` selects the Swift job
for app/resource, dependency, project/configuration, bundled-input and security
configuration changes. Unknown paths and missing/unusable history scan in full.
Edits to the CodeQL workflow, its configuration or its routing scripts also select Swift. Both Watch checks and CodeQL compare the PR head with its unique merge base. Pushes use the before and after revisions. When a comparison cannot be resolved, the workflows select the full checks.
Ordinary docs, tests and standalone diagnostic helpers alone may skip Swift;
their existing app/tool verification gates are independent.

The Tuesday 09:23 UTC schedule and **Run workflow** scan all three languages.
Scheduled and manual Swift scans use the standard macOS 26 Intel pool after the
[November 17](https://github.com/qayshp/TeachingTimer/actions/runs/44150328047/job/134276631805)
and [November 24](https://github.com/qayshp/TeachingTimer/actions/runs/45478692109/job/138745780659)
scheduled runs failed to acquire a hosted arm64 runner. Eligible main pushes
also use Intel after a [November 30 capacity failure](https://github.com/qayshp/TeachingTimer/actions/runs/46500681197/job/142137661284).
Pull requests that require a Swift scan use the macOS 26 arm64 pool.
**Run workflow** can exercise the full Intel scan on demand.
Both jobs select Xcode 26.6, which includes the watchOS 26.5 SDK and supports
[CodeQL traced builds](https://codeql.github.com/docs/codeql-overview/system-requirements/).
When Swift runs it keeps full-target Autobuild, default queries and the remote
threat model, without source filters or cached build products. Analysis jobs have
read access plus `security-events: write`; they do not receive release credentials.
The stable **CodeQL result** requires both interpreted analyses and the applicable
Swift result, and rejects routing failures. Swift also runs if routing fails or
does not explicitly return false. Complete PR ranges and per-commit main
concurrency prevent a docs-only follow-up from suppressing an earlier app scan.

Tests execute the actual routing shell and final result gate, including unknown
events, manual/scheduled runs, missing history, moves/deletions, and an app PR
followed by a docs commit. Source inclusion must still be verified against the
hosted database after changing build/toolchain behavior. The
[platform-coverage comparison](https://github.com/qayshp/TeachingTimer/issues/49)
found that both tested builds included all 31 production files but omitted
iPhone-only branches in shared code. Require extracted source locations for
each platform before adopting the faster build. See the
[CI timing review](CI_EFFICIENCY.md#implemented-selective-swift-codeql-execution)
for baseline evidence and migration validation.

## Interactive Simulator checks

Use the [combined regression suite](../tools/simulator-regression/README.md#run-the-combined-suite)
for serial essential-action, optional lifecycle and count/Lock checks. It requires
Device Hub and explicit selection of a booted disposable test simulator; the
test app's data is reset. Run each size separately, never concurrently through
the same UI.

- **Essential actions:** create/cancel/edit/replace/end classes, count start/stop,
  runtime Stop/Resume, Settings information-page navigation before/during class,
  and media/timer navigation, checked against saved values, rendered content
  and fresh journal events.
- **Focus lifecycle, SE 3:** Crown input, Home/reopen, refresh and media return,
  preserving the app host, class and native control instance.
- **Media lifecycle, SE 3:** opt-in native view-service termination and recovery
  observation. This deliberately injected failure is not a diagnosis of the
  physical blank-media trigger.
- **Process relaunch, SE 3 and Ultra:** run `relaunch.py` after the count suite;
  require journal-confirmed awake state, then verify running-intent recovery
  and intentional Stop across real process replacement, retaining the saved class.
- **Count/Lock captures, SE 3 and Ultra:** timed screenshots, OCR and outline
  measurements, followed by a full locked count with same-run normal completion
  at or after its configured completion deadline, with journal-confirmed reduced
  luminance and no recorded wake through completion. Flags request review; they
  do not automatically declare a disappearing control, certify touch response
  or prove a haptic was felt.

The suite records incomplete assertions or missing evidence as failures. Review
original screenshots independently: callbacks, text recognition and visible
native controls each answer different questions. Keep captured preferences,
journals and logs private under ignored `work/`.

## Practical limits and remaining checks

- The UI runner targets English/default-text layouts. Large text, 12/24-hour
  formats, other geometries and accessibility navigation need separate captures
  and review; historical screenshots are not current-build results.
- The retained volume control can receive a focus call without acquiring Crown
  ownership. Neither a changing ring nor a logged submission proves the iPhone
  received a command or audio remained audible.
- Simulator Lock can exercise reduced luminance. It does not establish display
  cadence, physical haptics, wet-finger usability, battery use or class-length
  runtime reliability on a Watch.
- Build 16 remains a preserved rollback checkpoint; [current status](../DEVELOPMENT_STATUS.md)
  records the last installation evidence. Verify the live build in About
  before testing. Simulator reset authority
  does not authorize a Watch install. Signed/TestFlight deployment and journal
  access remain separately verified workflows.

Record the actual command, source revision, toolchain and retained results in
[current status](../DEVELOPMENT_STATUS.md). Keep dated test counts and observations
in their original reports; do not turn an unrun test or a bounded success into
a claim of complete coverage.

## Maintainer TestFlight release

The `.github/workflows/check.yml` and
`.github/workflows/testflight-release.yml` workflows classify the changed paths
before selecting expensive checks or publishing.
The TestFlight run summary records the source revision and whether release
verification and automatic publication were selected. Manual runs show the
requested mode.

- Every push to `main` and every pull request runs tracked-file and documentation
  validation and the Python tooling tests on Ubuntu.
- Changes under the Watch app, complication, iPhone companion, Xcode project,
  app configuration or package
  inputs, plus bundled `LICENSE`/`docs/PRIVACY.md` and the build-metadata script,
  also run the Mac Simulator build, Swift suites and unsigned archive
  checks. Swift test-harness changes run that Mac verification without triggering
  a TestFlight upload.
- PhoneSupport, shared companion sources, project/configuration and
  `tools/companion-checks/` changes run the iPhone UI suite inside the existing
  verification job. Unknown inputs or missing comparison history also select it.
  A failed suite fails the job. Watch-only changes skip the phone boot. Changes
  confined to the UI harness cannot trigger publication.
- Workflow changes run pinned `actionlint`; other tooling changes run the
  Python tooling checks. Mac build harnesses, diagnostic fixtures and Swift
  inspection helpers additionally receive Mac verification without publishing.
  Standalone fixture apps and inspection helpers covered by the native compile,
  OCR, and outline checks use a short Mac job. Changes to app inputs, model
  checks, or the booted Simulator harness still run the complete suite, which
  includes the same native checks. Non-bundled documentation changes skip Xcode.
- Only app inputs, or an unrecognized path handled conservatively as an app
  input, can trigger automatic TestFlight publishing. CI/workflow configuration
  changes and non-bundled docs alone cannot publish.
- A manual release rehearsal or publish still runs the full verification path.

`scripts/change-impact.py` is the shared classifier. Its unit tests cover
documentation-only, app, mixed, tooling, Swift-test and unknown-path cases. Keep
the app input rules conservative and extend the tests when project layout or
generated app resources change. The Watch-check workflow has a stable
required-result job that reports success only after every applicable check
passes. Unknown paths request full verification and publishing. A missing,
zero or unusable previous SHA stops automatic release even though Watch
checks can run full verification with missing history.
Main-branch Watch checks use a concurrency group per commit, so a later docs-only
push cannot cancel unfinished verification of an earlier app change. Pull-request
runs still replace older runs of the same PR because their comparison includes
the entire proposed diff. Automatic releases now reuse only successful main-push
Watch verification for the exact source SHA. They require the successful Mac and
Required result jobs, one current-attempt artifact, a matching GitHub digest,
clean source before/after, CI identity and every required stage. PR evidence,
green docs-only runs and failed/incomplete/expired evidence cannot authorize
publishing. The read-only wait is bounded; missing evidence fails instead of
silently publishing or rebuilding after a failed check. Manual dispatch retains
fresh full verification as the recovery path. The
[reuse contract](CI_EFFICIENCY.md#implemented-exact-source-verification-reuse)
records the detailed safeguards. Verify [publisher ordering](TESTFLIGHT_PREPARATION.md#publisher-ordering) during live overlap in [#24](https://github.com/qayshp/TeachingTimer/issues/24).

The release workflow separates verification and rehearsal from publishing.
App-affecting main pushes and manual `publish` runs produce internal-only
builds. Manual `store-candidate` runs use production branding and require
App Store eligibility. Both publishing modes require `main`, use the
existing Maintainer pilot and leave App Review submission separate.
[Setup, credentials, reports and resume limits](TESTFLIGHT_PREPARATION.md#automatic-and-manual-github-release).

Release tests use a synthetic API and fake clock for visibility delays, failure,
timeouts, destination and tester enrollment checks, duplicate-build refusal, idempotent notes/
groups, metadata-only resume and uncertain-upload handling. On macOS with
`swiftc` and `openssl` available, a temporary P-256 key exercises the CryptoKit
JWT helper and OpenSSL verifies the signature. Other environments skip this
test. Credential tests validate profile identity/expiry and
cleanup after failure without accessing any real keychain or Apple service.
These checks do not establish live API permissions, CI signing, Apple processing,
or physical TestFlight installation.

The [November 4 hosted validation](TESTFLIGHT_PREPARATION.md#november-4-2026--hosted-release-validation)
separately establishes a successful rehearsal and actual signed build-42 publish,
including Apple processing, saved notes and internal Maintainer pilot assignment.
It records the initial signing-package import failure and the corrected retry,
exact source/toolchain, stage timings and restored main-only publishing access.
The owner subsequently confirmed build 42 installed through the paired iPhone's
TestFlight app without a developer connection. This separate delivery result is
recorded with the release evidence; unattended automatic-update timing remains
unestablished and is not included in CI's server-readiness measurements.

## Companion regression coverage

The shared verification entry point also builds the real iPhone support app and
embedded Watch app for Simulator using a generic iOS Simulator destination.
It deliberately avoids a global iPhone SDK override, which would miscompile the
Watch target. Both PR checks and release verification execute this step.
`DiagnosticRequestChecks` exercises real report-builder output, request retry
isolation, stale/unsolicited receipt, preparation-before-queue ordering, failed
queue/preparation, malformed/oversized input and corrupted saved-report rejection.
These tests run in the regular Swift CI suite; they do not establish paired-device
file delivery or native Mail delivery. Those remain physical validation gates.
