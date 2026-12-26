# Session Clock — current status

Session Clock is the current name in source and the proposed 1.0 listing.
The project remains TeachingTimer. Builds 67 and 88 use Teaching Timer branding.

Distribution checked December 25, 2026. Physical evidence updated December 19.
The latest verified app change on `main` is
[`9312bbc`](https://github.com/qayshp/TeachingTimer/commit/9312bbc891ac0366282fa59f1d31ecda0a4b925c)
([#56](https://github.com/qayshp/TeachingTimer/pull/56)).
[Watch checks](https://github.com/qayshp/TeachingTimer/actions/runs/51550437881)
and [CodeQL](https://github.com/qayshp/TeachingTimer/actions/runs/51550437909)
passed. Use the [resume checks](docs/README.md#resume-work) to find newer
changes. Dates below are Pacific time.

## December 18 maintenance

At `5ae367b`, [recovered probes](docs/DIAGNOSTIC_TOOLING.md) compiled locally
and offline input guards passed. The host journal probe verified 16 synthetic
flushes across four sizes. No physical measurement or app change. The
[publisher checks](docs/TESTFLIGHT_PREPARATION.md#publisher-ordering) use
synthetic Git histories. Actual overlapping uploads remain unverified.

## Public beta status

**Public enrollment is closed.** [PR #55](https://github.com/qayshp/TeachingTimer/pull/55)
removed the recommendation for build 37. On December 23, 2026, App Store
Connect showed zero external testers and no reported installs or sessions for
build 37. The public link was disabled and verified after reload. The group
retains its one approved build for natural expiration (39 days remaining at
the check, around January 31, 2027). The private Maintainer group was unchanged.
See [#53](https://github.com/qayshp/TeachingTimer/issues/53) before reopening.

## Builds and distribution

| Scope | Last verified evidence | Still unknown or pending |
| --- | --- | --- |
| Private Maintainer TestFlight | **1.0 (261224.0057.97)**, `9312bbc`. The [release run](https://github.com/qayshp/TeachingTimer/actions/runs/51550438000) passed. Apple lists this Session Clock Beta build as valid and internal only. | Installation and classroom use of this build. It cannot be selected for App Review. |
| Local App Store export | **1.0 (261223.2358.90)** signed locally at `3aa1c69`, the same Git tree as `9312bbc`. The draft screenshots use this version in Simulator. | No upload, Apple validation or physical test of this export. Use a newer [store candidate](docs/TESTFLIGHT_PREPARATION.md#app-store-candidate) for a forward upgrade from 97. |
| Physical teaching evidence | The [December 18 recovery](docs/APPLE_FEEDBACK.md#december-18-reversed-volume-recovery) confirms Watch build **1.0 (261212.1432.88)**. The timer raised USB-C volume twice while embedded Now Playing reported 100% and produced no observed writes. | Today's installed versions. Verify About on the Watch and the companion separately. [A previous upgrade left different builds](docs/OPTIONAL_COMPANION.md#connection-and-mail-follow-up--november-11). |
| Public TestFlight (legacy) | [GitHub prerelease 1.0 (37)](https://github.com/qayshp/TeachingTimer/releases/tag/v1.0-beta.37), `a36f3be`, was still assigned on December 23; see [public beta status](#public-beta-status). The [build 37 guide](docs/TESTER_GUIDE.md) is historical. | External install, update and support remain unverified ([#11](https://github.com/qayshp/TeachingTimer/issues/11)). |
| App Store draft | **1.0 (261120.0102.67)**, [`f06755f`](https://github.com/qayshp/TeachingTimer/actions/runs/44707358307), remained selected on December 25. The [listing and reviewer notes](docs/DISTRIBUTION_METADATA.md) now describe Session Clock. Manual release, no submission. | Replace the older binary and check [release gates](docs/PUBLISHING_READINESS.md) before review. |

## Verification for the December 12 merge

- [Watch checks](https://github.com/qayshp/TeachingTimer/actions/runs/49034896626)
  passed all 18 stages at `299afd3`, including unsigned archives and booted SE 3
  40 mm and Ultra 4 49 mm Simulators on watchOS 27.2 (24S118). Each ran ten
  launches and two class retirements. [CodeQL](https://github.com/qayshp/TeachingTimer/actions/runs/49034896628)
  passed. Static analysis and Simulator focus callbacks cannot establish Crown
  delivery, audible audio, haptics or a full class on hardware.
- Local verification at `fb5248d` (same Git tree) passed 16 Swift suites,
  436 Python checks, OCR and outline fixtures, both Simulator builds and three
  unsigned archives. Two overlapping TestFlight archive builds produced their
  own versions after isolating temporary files. This fixes a local build
  collision. [Publisher ordering](https://github.com/qayshp/TeachingTimer/issues/24) remains open.
- A separate [iPhone Simulator inbox check](docs/OPTIONAL_COMPANION.md#report-compatibility)
  exercised synthetic files. Earlier [physical deliveries](docs/OPTIONAL_COMPANION.md#later-physical-delivery--november-12)
  used other builds. Upgrade and interruption coverage remains incomplete.

## December 13 fresh checkout

A clean clone at [`6e6d938`](https://github.com/qayshp/TeachingTimer/commit/6e6d938b543b3c385d0187519f5a879eb7ec7221)
had the same app and tooling as `299afd3`. On this Mac with Xcode 27.2
(27B52) and Python 3.9.6, all 16 [default verification stages](docs/BUILD_VERIFICATION.md#local-verification)
passed, including both Simulator builds and three unsigned archives.
No Simulator was booted. All three archives recorded the checked-in build
number **41** and the new source revision. The [release workflow](docs/TESTFLIGHT_PREPARATION.md#automatic-and-manual-github-release)
overrides that number. Match the revision and distribution record before
identifying any local artifact as a historical release.

A separate reviewer resumed from the README and ran the [#27 failure tests](docs/README.md#resume-work).
The first proposed command missed those cases. The corrected command passed
all six, including preservation of delayed journal evidence. This exercise
did not access devices, sign for distribution or upload.

## What to preserve and investigate

- The Watch owns the class, runtime and Count. It can teach without the
  optional iPhone diagnostics app. The complication launches the Watch app.
  [Architecture and checks](CONTRIBUTING.md#repository-layout) cover the three targets.
- **Timer volume** has two open failures. On December 10 Crown input reached
  the timer window with no corresponding writes (#2). Other incidents recorded
  zero or large downward writes on USB-C and AirPlay (#3). A stale adjustment
  value is a hypothesis. The [December 19 log review](docs/APPLE_FEEDBACK.md#december-19-review-of-companion-volume-timing)
  found incorrect readings both before and after Watch volume updates.
  The [retained tap](docs/VOLUME_CONTROL_RECOVERY.md#retained-control-after-refresh--december-11)
  requests focus. Use embedded Now Playing or phone controls if it fails.
  [Host isolation](docs/PHYSICAL_MEDIA_TEST_PLAN.md#timer-volume-comparison) remains experimental.
- **Song progress** (#8) can stall even with Now Playing outside the clock
  timeline. [Bare view and Apple sample](docs/MEDIA_PROGRESS_INCIDENT_2026-11-19.md)
  reproduced it while standalone Now Playing advanced. Entry or a qualified
  [wake refresh](docs/MEDIA_WAKE_REFRESH.md) can catch up once. Response latency
  still needs measurement. The earlier blank-page defect is closed separately.
- **Runtime** has a distinct [awake relaunch rejection](docs/RUNTIME_RECOVERY.md)
  (#27) after the dimmed-start fix. Apple guidance on mindfulness sessions
  for teaching and renewal (#9) remains a release dependency.

For the next check use the [ordered roadmap](docs/ROADMAP.md#next-work).
See the [issue and Apple report map](docs/ISSUE_TRACKER.md), [changelog](CHANGELOG.md)
and [archived verification through build 87](docs/history/STATUS_THROUGH_BUILD_87.md)
for earlier results, provenance and corrections.
