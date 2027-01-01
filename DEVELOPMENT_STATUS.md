# Session Clock — current status

Session Clock is the current name in source and the proposed 1.0 listing.
The project remains TeachingTimer. Builds 67 and 88 use Teaching Timer branding.

App Store draft checked December 25, 2026. Maintainer release verified December 26.
Device inventory and [media experiments](docs/MEDIA_DIAGNOSTICS_2026-12-29.md#follow-up-experiments)
updated December 29. The latest verified app change on `main` is
[`fcaf34b`](https://github.com/qayshp/TeachingTimer/commit/fcaf34bd0439bd60e7bc65dd830f1119018343db)
([#57](https://github.com/qayshp/TeachingTimer/pull/57)).
[Watch checks](https://github.com/qayshp/TeachingTimer/actions/runs/51917053344)
and [CodeQL](https://github.com/qayshp/TeachingTimer/actions/runs/51917053369)
passed. Use the [resume checks](docs/README.md#resume-work) to find newer
changes. Dates below are Pacific time.

## Media research verification

December 29, 2026. At `184fda4` local Xcode 27.3 verification passed
on both watchOS 27.3 Simulator sizes and all three unsigned archive
configurations. [Hosted Watch verification](https://github.com/qayshp/TeachingTimer/actions/runs/52612254673)
could not acquire a Mac on either attempt. The
[release workflow](https://github.com/qayshp/TeachingTimer/actions/runs/52612254502)
skipped publication. The subsequent [Watch checks on main](https://github.com/qayshp/TeachingTimer/actions/runs/52619489934)
passed at `8ce5f1e` and [TestFlight publication](https://github.com/qayshp/TeachingTimer/actions/runs/52619489842)
was skipped. The [progress](tools/progress-reproducer/README.md)
and [volume](tools/volume-focus-reproducer/README.md) samples are reproducible
separately. The [dial comparison](tools/song-bridge/DIAL_COMPARISON.md)
records the distinct physical builds, trials and outstanding checks.

[December 29 source preservation](docs/DIAGNOSTIC_TOOLING.md#recovering-history)
keeps the older probes, matched A/B sources and both draft implementations
recoverable from a full clone of main. Merge `4edf2dd` has the same tree as
`a70baae`. The shipping app still excludes timer-host isolation and the
Apple Music countdown. Continue review on the live PRs. At `137f665` a
fresh single-branch clone without tag refs verified all six source sets,
both Apple sample manifests, all three callback preparation modes and
18 archived offline lab tests. Local verification also passed 642 Python
tests and 17 Swift suites. Xcode 27.3 built both historical A/B arms and
the paired diagnostic identity unsigned. No device or playback test was
part of this preservation pass.

## Optional companion guides

December 25, 2026. The [guide changes](https://github.com/qayshp/TeachingTimer/commit/6bafb4e757791e7af84d7cc592257204563c98bd)
postdate build 99. No Watch logic changed. At `41acd0c` the local
[companion checks](docs/OPTIONAL_COMPANION.md#checking-the-iphone-home-screen)
passed on a fresh, unpaired iPhone 18 Pro Simulator (iOS 27.3, Xcode 27.3)
using the TestFlight configuration. All four guides, nested navigation,
connection details, About, both missing-Mail messages, synthetic report
deletion and large text in dark mode passed. The 16 Swift suites and 468
tool tests passed locally. [Follow-up](https://github.com/qayshp/TeachingTimer/commit/da4234909fff74b49d6828ffdfcf517a0b134cbf)
clarifies the class prerequisite for Count. At that revision all three checks
passed with AppStore on the same simulator model and OS, including scrolling
to the bottom shortcut. Screenshot review caught a clipped Home title at
maximum text size. The companion now uses an inline title at accessibility
sizes. See the [proposed listing](docs/DISTRIBUTION_METADATA.md#description).

[Utility setup and limits](docs/OPTIONAL_COMPANION.md#utility-face-prototype)
cover both launcher taps and the failed shared-face import. Watch Connectivity
did not activate in the paired Simulator. Check real report transfer and Mail
on an authorized pair before release. Build 99 remains a separate candidate.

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
| Private Maintainer TestFlight | **Session Clock 1.0 (261225.2342.101)**, `fcaf34b`. The [internal release](https://github.com/qayshp/TeachingTimer/actions/runs/51917053347) passed with the optional companion guides. | Verify the actual installed build before citing new teaching evidence. The experimental media probes are separate apps. |
| App Store candidate in private testing | **Session Clock 1.0 (261225.1831.99)**, [`6d1333e`](https://github.com/qayshp/TeachingTimer/commit/6d1333e93e39626120b6379aeadea4c066e3f5e0). [Production candidate run](https://github.com/qayshp/TeachingTimer/actions/runs/51884422941) passed. Apple reported valid processing, App Store eligibility and active internal testing. Only the Maintainer pilot was assigned. | Verify the actual build on both devices and complete [physical acceptance](docs/PUBLISHING_READINESS.md#physical-acceptance-for-the-10-candidate). No review submission. |
| Previous internal beta | **1.0 (261224.0057.97)**, [`9312bbc`](https://github.com/qayshp/TeachingTimer/actions/runs/51550438000). Same app inputs as 99, built with beta branding and internal-only eligibility. | No new media fix in 99. Test the production configuration separately. |
| Earlier local App Store export | **1.0 (261223.2358.90)** signed locally at `3aa1c69`, the same Git tree as `9312bbc`. The draft screenshots use this version in Simulator. | Superseded by 99 before upload. Refresh the visible phone build numbers for the final candidate. |
| Physical teaching evidence | The [December 31 comparison](docs/MEDIA_DIAGNOSTICS_2026-12-29.md#december-31-usb-volume-and-crown-input) confirms Watch build **101** (`fcaf34b`). The timer sent zero over USB-C. The instructor recovered on the iPhone. On [December 18 with build 88](docs/APPLE_FEEDBACK.md#december-18-reversed-volume-recovery) the timer itself restored volume. | The Watch journal supersedes the December 29 inventory for this run. Verify the companion build separately. [A previous upgrade left different builds](docs/OPTIONAL_COMPANION.md#connection-and-mail-follow-up--november-11). |
| Public TestFlight (legacy) | [GitHub prerelease 1.0 (37)](https://github.com/qayshp/TeachingTimer/releases/tag/v1.0-beta.37), `a36f3be`, was still assigned on December 23; see [public beta status](#public-beta-status). The [build 37 guide](docs/TESTER_GUIDE.md) is historical. | External install, update and support remain unverified ([#11](https://github.com/qayshp/TeachingTimer/issues/11)). |
| App Store draft | **1.0 (261120.0102.67)**, [`f06755f`](https://github.com/qayshp/TeachingTimer/actions/runs/44707358307), remained selected on December 25. The [listing and reviewer notes](docs/DISTRIBUTION_METADATA.md) now describe Session Clock. Manual release, no submission. | Keep the older selection until the candidate passes the [release gates](docs/PUBLISHING_READINESS.md) and the owner authorizes replacement. |

## December 25 store candidate

[Run 99](https://github.com/qayshp/TeachingTimer/actions/runs/51884422941)
verified `6d1333e` with Xcode 27.2. An Ultra screenshot command exceeded 20
seconds during running-class restoration. The PNG and journal showed a visible
timer and running session. The unchanged retry passed all 18 stages, including
463 tooling tests, ten launches each on the SE 3 and Ultra 4 watchOS 27.2
Simulators, and three unsigned archive checks. A hosted runner then failed to
pick up the signing job. Retrying that job produced a single signed upload.

The workflow first verified private availability at 19:30 PST, 115.5 seconds
after the upload command completed. No external beta or App Review submission was made.
The candidate uses the production name and orange icon. Check the build number
on both devices before testing.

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
  The [December 29 log analysis](docs/MEDIA_DIAGNOSTICS_2026-12-29.md#volume-evidence)
  found first writes consistent with an older timer value in two classes.
  On December 31 the same control sent zero and later made 31 successful
  adjustments. Further input at zero is inconclusive for #2. Next, vary
  [last write and wake timing](docs/PHYSICAL_MEDIA_TEST_PLAN.md#last-timer-write-and-wake-timing)
  independently.
- **Song progress** (#8) can stall even with Now Playing outside the clock
  timeline. [Bare view and Apple sample](docs/MEDIA_PROGRESS_INCIDENT_2026-11-19.md)
  reproduced it while standalone Now Playing advanced. Entry or a qualified
  [wake refresh](docs/MEDIA_WAKE_REFRESH.md) can catch up once. Response latency
  still needs measurement. [Rechecking the Watch-local source clock](docs/MEDIA_DIAGNOSTICS_2026-12-29.md#song-progress-evidence)
  found under 44 ms of deviation across 325 playing samples despite the stall.
  The [Simulator reproduction](docs/MEDIA_DIAGNOSTICS_2026-12-29.md#follow-up-experiments)
  now includes a working standalone reference and a backward jump when playback speeds up.
  The earlier blank-page defect is closed separately.
- **Song countdown experiment.** On December 29 a [separate Watch probe](docs/MEDIA_DIAGNOSTICS_2026-12-29.md#follow-up-experiments)
  at `ed2950f` showed Apple Music seconds with the iPhone locked. Some trials
  missed critical seconds. [Draft PR #58](https://github.com/qayshp/TeachingTimer/pull/58)
  contains the separate [teaching dial prototype](tools/song-bridge/DIAL_COMPARISON.md#physical-comparison-on-december-29-2026).
  At `c0f0b73` the comparison used continuous and 15-second requests with Music playing.
  Both modes showed estimates, with a 7.31 s gap between accepted readings
  in one short trial. Battery cost and reliability after idle remain open.
  This feature is absent from the released builds.
- **Runtime** has a distinct [awake relaunch rejection](docs/RUNTIME_RECOVERY.md)
  (#27) after the dimmed-start fix. Apple guidance on mindfulness sessions
  for teaching and renewal (#9) remains a release dependency.

For the next check use the [ordered roadmap](docs/ROADMAP.md#next-work).
See the [issue and Apple report map](docs/ISSUE_TRACKER.md), [changelog](CHANGELOG.md)
and [archived verification through build 87](docs/history/STATUS_THROUGH_BUILD_87.md)
for earlier results, provenance and corrections.
