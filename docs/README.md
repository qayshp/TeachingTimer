# Documentation map

For teaching, start with the [overview](../README.md). The public beta is retired
from current guidance ([#54](https://github.com/qayshp/TeachingTimer/issues/54)); the
[build 37 guide](TESTER_GUIDE.md) is historical. For development, read the short
[project constraints](../AGENTS.md), then [current status](../DEVELOPMENT_STATUS.md).
Use the sections below as a reference. Dated reports describe their original
builds and can contain obsolete procedures.

See [reusable experiments](DIAGNOSTIC_TOOLING.md) for current probes or
[recover earlier sources from main](DIAGNOSTIC_TOOLING.md#recovering-history)
for the original samples, both review snapshots and the physical A/B pair.

## Resume work

1. Use a Git checkout of [TeachingTimer](https://github.com/qayshp/TeachingTimer).
   Run from its root. Check local changes before switching branches or building.

   ```sh
   git status --short --branch
   git rev-parse HEAD
   git log -5 --oneline
   git remote -v
   git ls-remote --symref origin HEAD
   ```

   The upstream branch at last review was `main`. Substitute the upstream
   remote if `origin` is a fork. If offline, label the revision local.
   With network access, use `git fetch origin main` and compare work with
   `git log --oneline --left-right FETCH_HEAD...HEAD`. Check the actual
   diff as squashed patches may already be present. Preserve concurrent edits.
2. Compare [pull requests](https://github.com/qayshp/TeachingTimer/pulls),
   [issues](https://github.com/qayshp/TeachingTimer/issues),
   [Actions](https://github.com/qayshp/TeachingTimer/actions) and
   [releases](https://github.com/qayshp/TeachingTimer/releases) with
   [status](../DEVELOPMENT_STATUS.md). Match the exact revision and jobs run,
   including skipped checks. A PR test merge can differ from the branch tip.
   Record TestFlight access and Watch installation separately.
3. Choose the highest [roadmap item](ROADMAP.md#next-work) whose prerequisites
   are available. Run the [baseline checks](../CONTRIBUTING.md#which-checks-to-run)
   before editing.

**Example without a device — [#27](https://github.com/qayshp/TeachingTimer/issues/27).**
Start with the [smoke runner](../scripts/simulator-smoke.py) and
[failure tests](../Tests/test_smoke_lifecycle.py).

```sh
python3 -m unittest discover -s Tests -p 'test_smoke_lifecycle.py' -k FailedLaunchReportChecks -v
```

The synthetic cases must keep the first failure even if a later journal
flush reveals a fallback. For a real [booted Watch run](AUTOMATION.md#booted-watch-smoke-check),
compare `running-restored` (seeded launch) with `running-recovered` (after
terminating the running app). Inspect each size's `smoke.json` for
`failureStage` and, when present, `runtimeFailure`. Compare `failure-*` with
`failure-final-*` before attributing a cause. Passing harness tests cannot
resolve the watchOS rejection.

| Task | Start here | Preserve or verify |
| --- | --- | --- |
| Clock, class and Count | [App root](../TeachingTimer/TeachingTimerApp.swift), [page ownership](../TeachingTimer/ContentView.swift), [clock](../TeachingTimer/SharedClockPage.swift), [Count](../TeachingTimer/LandmarkController.swift), [time tests](TIME_EDGE_TESTS.md) | The page owner keeps class and Count above both tabs. Use actual wall time when retiring a class. A projected dial frame may be in the future. Test class edits, cancellation and relaunch. |
| Runtime and relaunch | [Controller](../TeachingTimer/ExtendedRuntimeController.swift), [saved intent](RUNTIME_RECOVERY.md), [invariants](RUNTIME_INVARIANTS.md) | Distinguish a saved schedule, renewal intent and a native start callback. Keep first-failure evidence. |
| Volume or frozen progress | [Evidence and experiments](MEDIA_DIAGNOSTICS_2026-12-29.md), [native adapter](../TeachingTimer/CompanionVolumeControl.swift), [focus state](../TeachingTimer/VolumeRefreshState.swift), [media policy](../TeachingTimer/MediaReloadPolicy.swift), [supervised tests](PHYSICAL_MEDIA_TEST_PLAN.md) | Separate missing commands, incorrect writes and frozen pixels. Keep [retained refocus](VOLUME_CONTROL_RECOVERY.md#retained-control-after-refresh--december-11) and immediate return from media. |
| Report transfer | [Companion contract](OPTIONAL_COMPANION.md#report-compatibility), [request checks](../Tests/DiagnosticRequestChecks.swift), [privacy](PRIVACY.md) | Test synthetic input and interruptions. Transfer, composition and receipt are separate. |
| CI and publishing | [Routing](AUTOMATION.md), [build evidence](BUILD_VERIFICATION.md), [distribution](TESTFLIGHT_PREPARATION.md) | Compare the jobs selected with the changed inputs. Start with unsigned checks. Confirm scope before a main push or release. |

[Private evidence](LOCAL_ARTIFACTS.md#when-evidence-is-missing) is optional for
ordinary work. Coordinate device use, account access and distribution with the
maintainer. Do not replay archived commands against someone's hardware.

## Using and contributing

| Document | Purpose |
| --- | --- |
| [Teaching-face visual key](TEACHING_FACE_GUIDE.md) | Dated dial examples, control locations, and watch-face shortcuts. |
| [Support](../SUPPORT.md) | Private email for a short report; public issues are optional and journals are not attached automatically. |
| [Optional iPhone companion](OPTIONAL_COMPANION.md) | Offline teaching guides, Watch report requests, private transfer and email. Teaching stays independent on Watch. |
| [Privacy](PRIVACY.md) | Local storage, retention and diagnostic sharing boundaries. |
| [Contributor guide](../CONTRIBUTING.md) | Repository layout, behavior boundaries and maintenance rules. |
| [Teaching checkpoint](TEACHING_CHECKPOINT.md) | Preserved build 16 provenance and private recovery artifacts. |
| [Active roadmap](ROADMAP.md) | Agreed ordering, acceptance criteria and work awaiting external evidence. |
| [Changelog](../CHANGELOG.md) | Concise user-facing beta milestones. |

## Building and testing

[Native TestFlight notes](../TestFlight/README.md): reviewed recent changes, manual
overrides, exact-source handoff and preview commands.

| Document | Purpose |
| --- | --- |
| [Repository review](REPOSITORY_REVIEW_2026-10-29.md) | October 29 organization, test additions and verification boundaries. |
| [Automation map](AUTOMATION.md) | Offline/CI, interactive Simulator and physical evidence boundaries. |
| [Build verification](BUILD_VERIFICATION.md) | Reproducible build/archive checks and artifact inspection. |
| [CI timing and safeguards](CI_EFFICIENCY.md) | Measured bottlenecks, duplicate-verification reduction and ranked improvements that preserve useful checks. |
| [Watch face accessibility checks](../tools/watch-face-checks/README.md) | Count, session and volume-refresh actions on two disposable Watch sizes. |
| [Simulator regression runner](../tools/simulator-regression/README.md) | Interactive lifecycle, action, focus and rendering checks with bounded evidence capture. |
| [Device Hub testing](DEVICE_HUB_TESTING.md) | Lock/Always-On, haptic sound and remote-input limits. |
| [Time-edge checks](TIME_EDGE_TESTS.md) | Scheduled-time, clock-change and monotonic-count cases. |
| [Runtime invariants](RUNTIME_INVARIANTS.md) | Seeded lifecycle sequences, cancellation and explicit Stop checks. |
| [Essential-action run](ESSENTIAL_ACTION_CHECKS.md) | Build 18 action sequence and historical results; use current status for later runs. |
| [Form-factor validation](FORM_FACTOR_VALIDATION.md) | Dated multi-size visual checks, not hardware certification. |
| [Phone audio fixture](../tools/phone-audio-probe/README.md) | Bounded native playback and remote-command evidence, independent of TeachingTimer. |
| [Media experiment results](../tools/media-lab/RESULTS.md) | Findings, evidence limits and next checks for timing and volume. |
| [Portable progress comparison](../tools/progress-reproducer/README.md) | Reproduce the stall and backward jump without a paired phone or account. |
| [Reading Watch controls](../tools/media-lab/README.md) | Accessibility snapshots, matching screenshots and calibrated ring measurements. |
| [Dial comparison](../tools/song-bridge/DIAL_COMPARISON.md) | Off, on-demand and continuous Apple Music timing on the teaching dial. |
| [Song Bridge](../tools/song-bridge/README.md) | Independent Watch and iPhone timing experiments and passive foreground volume readings. |
| [Watch audio fixture](../tools/watch-audio-probe/README.md) | Bounded silent Watch-local playback with an independent elapsed-time journal. |
| [Volume Focus](../tools/volume-focus-reproducer/README.md) | Rebuild the eight reviewed sources for Apple’s companion-volume investigation. |
| [Native volume probe](../tools/native-volume-probe/README.md) | Isolated companion-volume experiment. |
| [Count label comparison](COUNT_LABEL_COMPARISON.md) | Matched 40 mm and 49 mm captures, accessible control labels and tap results. |
| [Now Playing progress probe](../tools/now-playing-progress-probe/README.md) | Bare WatchKit view and [matched hardware comparison](MEDIA_PROGRESS_INCIDENT_2026-11-19.md). |
| [Timeline probe](../tools/timeline-clock-probe/README.md) | Isolated Always-On clock experiment. |
| [Diagnostic sharing probe](../tools/diagnostic-share-probe/README.md) | Historical native Watch sharing experiment; Simulator attachment staging, not receipt. |
| [Diagnostic sharing plan](DIAGNOSTIC_EXPORT_PLAN.md) | Current companion route plus the superseded native Watch share-sheet design. |

## Current guidance and dated reviews

- [December Crown nonresponse and developer-image request](APPLE_FEEDBACK.md#december-10-timer-crown-nonresponse)
  and [December USB-C volume drops](APPLE_FEEDBACK.md#december-4-usb-c-volume-drops).
- [Retained-control refresh](VOLUME_CONTROL_RECOVERY.md#retained-control-after-refresh--december-11)
  and [matched wake and swipe timing plan](PHYSICAL_MEDIA_TEST_PLAN.md#timing-the-embedded-controls).

- [November 13 consistency review](CONSISTENCY_REVIEW_2026-11-13.md): menu and
  support wording, current versus historical documentation, report contracts,
  and verification evidence.

- [November 12 volume incident](VOLUME_INCIDENT_2026-11-12.md): later-build physical delivery, recurrent timer-volume failure and the system-log retention limit.
- [November 13 silencing incident](VOLUME_INCIDENT_2026-11-13.md): Amazon Music/USB-C recurrence, Watch-side media recovery and validated Watch and iPhone captures.

- [Diagnostic sharing validation](DIAGNOSTIC_SHARING_VALIDATION.md): historical November 6 native-share Simulator checks; current delivery evidence is in the [companion guide](OPTIONAL_COMPANION.md).

- [November 12 companion and CI review](REVIEW_2026-11-12.md): consistency fixes and regression coverage.

- [November 6 issue review](ISSUE_REVIEW_2026-11-06.md): resolved bugs, remaining priorities, stronger media evidence checks and a new hosted runtime rejection.

- [November 5 full review](REVIEW_2026-11-05.md): pipelines, runtime tests, five-size Simulator inspection, issue triage, Apple status and local cleanup.

- [V1 readiness review](V1_READINESS_REVIEW.md): November 2 audit, fixes, evidence and release gates.

- [Build 26 on newer runtimes](RUNTIME_27_2_VALIDATION.md): 15-action pass, input-helper adjustment and paired-media test limits.

- [Publishing readiness](PUBLISHING_READINESS.md): onboarding and outstanding release gates.
- [Private support intake](PRIVATE_SUPPORT_PLAN.md): verified incoming/outgoing email, description-based public support and owner-pilot attachment-delivery checks.
- [Supervised physical media plan](PHYSICAL_MEDIA_TEST_PLAN.md): AirPlay comparison, planned timing checks and supervised test boundaries.
- [Settings and information pages](SETTINGS_PASS_25.md): build 25 preferences and
  build 27 Help/Privacy/About screenshots and limits.
- [Media wake refresh](MEDIA_WAKE_REFRESH.md): current bounded recovery policy.
- [October 29 progress incident](MEDIA_PROGRESS_INCIDENT_2026-10-29.md) and
  [October 30 progress incident](MEDIA_PROGRESS_INCIDENT_2026-10-30.md): physical reports and log correlations.
- [Repository maintenance, October 29](REPOSITORY_REVIEW_2026-10-29.md) and
  [October 31 cleanup](REPOSITORY_REVIEW_2026-10-31.md): scope, results and remaining work.

- [Local artifacts](LOCAL_ARTIFACTS.md): private catalogs, evidence and generated outputs.

## State and diagnostics

| Document | Purpose |
| --- | --- |
| [Runtime recovery](RUNTIME_RECOVERY.md) | Persistent session intent and intentional Stop semantics. |
| [Late landmark haptics](HAPTIC_DELAYS.md) | Current scheduling policy, its introduction and subsequent cleanup. |
| [Persistence diagnostics](PERSISTENCE_DIAGNOSTICS.md) | Saved-state failures and preserved recovery copies. |
| [Journal retention](JOURNAL_RETENTION.md) | Build 17 storage bounds and synthetic multi-class capacity tests. |
| [Interface diagnostics](INTERFACE_DIAGNOSTICS.md) | Event meanings, historical schema differences and limits on inference. |
| [Diagnostic tools](DIAGNOSTIC_TOOLS.md) | Bounded journal copies, authorized installs and offline summaries. |
| [Watch log collection](WATCH_LOG_COLLECTION.md) | System logs, developer connections and collection history. |
| [View split](VIEW_SPLIT.md) | Build 19 presentation refactor and preserved shared state. |

## Bugs and evidence

[GitHub issues](ISSUE_TRACKER.md) track project work;
[Apple feedback](APPLE_FEEDBACK.md) records submissions and the last observed
Apple responses. The two trackers do not establish a root cause or a fix.
Read corrections before relying on earlier screenshot descriptions.

| Topic | Evidence and limits |
| --- | --- |
| Original black-media pixels and later misclassification | [Image audit](MEDIA_IMAGE_AUDIT.md), [Apple correction](APPLE_MEDIA_UPDATE_2026-10-28.md), [superseded recovery comparison](MEDIA_RECOVERY_COMPARISON.md). |
| Native media service loss and recovery | [Service-loss reproduction](NOW_PLAYING_SERVICE_RECOVERY.md), [earlier force-close/class-persistence test](SIMULATOR_MEDIA_RECOVERY.md). |
| Historical page failures | [Sequence reconstruction](BLANK_PAGE_RECONSTRUCTION.md), [exact Lock/reentry test](EXACT_LOCK_REENTRY_TEST.md), [timer-control correction](TIMER_CONTROL_INVESTIGATION.md). |
| Physical media and volume incident | [October 23 timeline](MEDIA_INCIDENT_2026-10-23.md). |
| Embedded media progress stalls | [November 2 physical Beta 35 test](MEDIA_PROGRESS_INCIDENT_2026-11-02.md): repeated entry, standalone comparison, seek response and separate Crown passes. |
| Volume availability and focus | [Availability investigation](VOLUME_AVAILABILITY_INVESTIGATION.md), [retained-control comparison](SIMULATOR_VOLUME_FOCUS.md), [tap-to-refresh behavior](VOLUME_CONTROL_RECOVERY.md). |
| Paired Simulator media discovery | [Clean-pair tests](PAIRED_SIMULATOR_MEDIA_TEST.md); no validated companion-media baseline. |
| Seconds-hand transition | [Always-On investigation](ALWAYS_ON_HAND_TRANSITION.md); Simulator and physical evidence stay separate. |

## Usability and screenshots

- [Build 22 review](USABILITY_PASS_22.md): Suggested time, action wrapping,
  accessibility and the hand-label experiment.
- [Builds 20–21 follow-up](USABILITY_FOLLOWUP_2026-10-28.md): neutral volume
  refresh acknowledgement and saved-class recovery notice.
- [Build 16 versus 19](BUILD_16_VS_19.md) and its
  [usability review](USABILITY_REVIEW_BUILD_19.md): original side-by-side captures
  with the missing-control interpretation corrected.
- [October 26 review](USABILITY_REVIEW_2026-10-26.md): earlier action-button and
  large-text changes.
- [Icon concepts](design/icon-drafts/README.md): selected rolled-mat source, badge variants and retained alternatives.

`images/` contains curated Simulator captures referenced by these records.
Their times, build versions and test settings vary. Do not relabel an older
image as the current build or infer successful audio/haptics from visible controls.

## Distribution preparation

- [TestFlight preparation](TESTFLIGHT_PREPARATION.md): separate identities,
  signed artifact history, owner-pilot assignment and reusable validation checklist.
- [Physical owner-pilot results](TESTFLIGHT_PILOT_RESULTS.md): observed installation,
  update/relaunch, journal access and remaining validation boundaries.
- [Distribution metadata draft](DISTRIBUTION_METADATA.md): review before broader distribution.

## Milestone review

For a release, a change of maintainers or a substantial architecture change,
extend the [ordinary maintenance rules](../CONTRIBUTING.md#documentation-maintenance).

1. Compare the upstream tree, unmerged work and recent decisions with the issue
   map and roadmap. Look for equivalent patches before reviving experiments.
2. Trace each changed claim to code, test, original observation or a specific
   build receipt. Separate hypotheses from measurements. Keep corrections
   beside earlier evidence and link the replacement for an obsolete procedure.
3. Check public instructions against the build testers can actually obtain.
   Reconcile status and release records, including failures and skipped checks.
   Keep sensitive evidence private and record what can still be requested.
4. Have a fresh reader follow the entry points in a clean checkout. Run the
   documented checks, verify links and leave a next task with a clear success
   condition. Record which commands were inspected only and which were run.

## Historical archive

These records preserve past decisions and results rather than define current
behavior:

- [Prototype notes](history/PROTOTYPE_NOTES.md)
- [Original review notes](history/REVIEW_NOTES.md)
- [Verification through build 25](history/VERIFICATION_THROUGH_BUILD_25.md)
- [Verification through build 16](history/VERIFICATION_THROUGH_BUILD_16.md)
- [Roadmap batches 17–21](history/ROADMAP_BATCHES_17_TO_21.md)
- [Selected checkpoints through build 87](history/STATUS_THROUGH_BUILD_87.md)
- [Status checkpoints through build 37](history/STATUS_THROUGH_BUILD_37.md)
- [Earlier roadmap through build 37](history/ROADMAP_THROUGH_BUILD_37.md)
- [Build 37 tester guide](TESTER_GUIDE.md) (legacy public beta)

Other dated investigations retain their existing paths so issue/report links
remain stable. Raw journals, private device captures, generated builds and signed
checkpoints belong in ignored local storage; they are not public documentation.

## Historical media experiments

- [Volume timeline](VOLUME_TIMELINE_2026-11-13.md), [comparison](VOLUME_COMPARISON_2026-11-14.md) and [experimental host isolation](VOLUME_HOST_ISOLATION.md)
- [Crown calibration](CROWN_CALIBRATION_2026-11-15.md), [local playback](WATCH_LOCAL_MEDIA_2026-11-15.md) and [capture interference](MEDIA_CAPTURE_AUDIO_2026-11-16.md)
