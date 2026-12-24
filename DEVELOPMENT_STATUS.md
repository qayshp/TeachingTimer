# Teaching Timer — current status

Source reviewed December 13, 2026. Physical evidence updated December 19. The
public beta was retired from repository guidance December 21. The last verified
application source on `main` is
[`299afd3`](https://github.com/qayshp/TeachingTimer/commit/299afd377245efbfc825375ba4a870c9f2242a9a)
([#50](https://github.com/qayshp/TeachingTimer/pull/50)). Use the
[resume checks](docs/README.md#resume-work) to find newer changes. Dates below
are Pacific time. A source revision, a processed build and a device installation
answer different questions.

## December 18 maintenance

At `5ae367b`, [recovered probes](docs/DIAGNOSTIC_TOOLING.md) compiled locally
and offline input guards passed. The host journal probe verified 16 synthetic
flushes across four sizes. No physical measurement or app change. The
[publisher checks](docs/TESTFLIGHT_PREPARATION.md#publisher-ordering) use
synthetic Git histories. Actual overlapping uploads remain unverified.

## December 21 public beta retirement

We stopped recommending public TestFlight build 37 and removed its invitation
from current guidance ([#54](https://github.com/qayshp/TeachingTimer/issues/54)).
Build 37 was uploaded November 2, 2026 and lacks later fixes and recovery
changes. TestFlight removes each build 90 days after upload, around January 31,
2027. The [build 37 guide](docs/TESTER_GUIDE.md) is historical. Existing
invitation links may still work: a check on December 23 still showed **Join the
Session Clock beta** and **View in TestFlight**, but that does not prove
enrollment works or identify the offered build. No App Store Connect change was
made here; disabling the link, expiring build 37 or removing it from the Public
beta group remains an owner step. A future public beta needs automated public
publication and an expiry warning before it opens
([#53](https://github.com/qayshp/TeachingTimer/issues/53)). Repository and
Python tooling checks passed locally; no app or Swift source changed.

## Builds and distribution

| Scope | Last verified evidence | Still unknown or pending |
| --- | --- | --- |
| Private Maintainer TestFlight | **1.0 (261212.1432.88)**, `299afd3`. [Release run](https://github.com/qayshp/TeachingTimer/actions/runs/49034896540) verified processing, notes and Maintainer access on December 12 at 3:00 p.m. PST. Includes stricter companion report validation, export cleanup and the retained-control tap from [build 87](CHANGELOG.md#december-11-2026--timer-volume-refresh). | Immediate physical Crown response after refresh. This release was internal only. |
| Physical teaching evidence | The [December 18 recovery](docs/APPLE_FEEDBACK.md#december-18-reversed-volume-recovery) confirms Watch build **1.0 (261212.1432.88)**. The timer raised USB-C volume twice while embedded Now Playing reported 100% and produced no observed writes. | Today's installed versions. Verify About on the Watch and the companion separately. [A previous upgrade left different builds](docs/OPTIONAL_COMPANION.md#connection-and-mail-follow-up--november-11). |
| Public TestFlight (retired) | [GitHub prerelease 1.0 (37)](https://github.com/qayshp/TeachingTimer/releases/tag/v1.0-beta.37), `a36f3be`, was offered in the public group when checked November 26; retired from repository guidance on December 21. Build 37 was uploaded November 2 and ends in TestFlight around January 31, 2027. The [build 37 guide](docs/TESTER_GUIDE.md) is historical. | Existing invitation links may still work. Disabling the link, expiring or removing build 37, and future public-beta automation and expiry tracking are tracked in [#53](https://github.com/qayshp/TeachingTimer/issues/53). External install, update and support remain unverified ([#11](https://github.com/qayshp/TeachingTimer/issues/11)). |
| App Store draft | **1.0 (261120.0102.67)**, [`f06755f`](https://github.com/qayshp/TeachingTimer/actions/runs/44707358307), was saved for manual release on November 20. Two AirPlay classes went well. A [November 26 USB-C drop](docs/APPLE_FEEDBACK.md#november-26-volume-drop-on-the-10-candidate) blocks physical acceptance. | [Release gates](docs/PUBLISHING_READINESS.md), final listing choices and review. No public App Store release is established by these records. |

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
