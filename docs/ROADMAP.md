# Active roadmap

Reviewed December 21, 2026. Runtime guidance updated December 25. GitHub issues own the task checklists. This page
orders the work. [Current status](../DEVELOPMENT_STATUS.md)
owns build, installation and distribution facts.

## Next work

| Priority | Work | Completion gate |
| --- | --- | --- |
| P0 — [#3](https://github.com/qayshp/TeachingTimer/issues/3) | Diagnose timer-volume drops on the 1.0 candidate | Run the [matched USB-C comparison](PHYSICAL_MEDIA_TEST_PLAN.md#timer-volume-comparison). Look for a reproducible drop on Control A and preserved first-turn response on Isolated B. [Incident and Apple follow-ups](APPLE_FEEDBACK.md#december-4-usb-c-volume-drops). |
| P0 — [#2](https://github.com/qayshp/TeachingTimer/issues/2) | Recurrent timer-volume unresponsiveness | Verify initial, post-tap and media-return Crown volume on the retained-control build. Compare with the [December 10 missing writes](APPLE_FEEDBACK.md#december-10-timer-crown-nonresponse) on the same output if it recurs. Preserve normal Crown responsiveness. |
| P0 — [#8](https://github.com/qayshp/TeachingTimer/issues/8) | Diagnose frozen native song progress | [Measure swipe and wake latency](PHYSICAL_MEDIA_TEST_PLAN.md#timing-the-embedded-controls) on the same track and output before changing refresh frequency. Keep the [minimal probe](MEDIA_PROGRESS_INCIDENT_2026-11-19.md) for watchOS regression checks. |
| P0 — [#9](https://github.com/qayshp/TeachingTimer/issues/9) | Establish supported runtime policy | Disclose teaching use and session renewal in [review notes](DISTRIBUTION_METADATA.md#detailed-reviewer-execution-notes--draft). Record Apple guidance or verify a supported alternative. The separate inquiry is deferred. Beta review approval alone does not resolve this. |
| P1 — [#27](https://github.com/qayshp/TeachingTimer/issues/27) | Awake-relaunch runtime rejection | Compare the [seeded launch and relaunch after termination](README.md#resume-work). Capture the rejection and any subsequent fallback. Keep the runtime assertion in force while investigating code 3. |
| P1 — [#10](https://github.com/qayshp/TeachingTimer/issues/10) | Release-critical hardware validation | Supervised media/route/count checks, teaching-length renewal and battery results, readable controls and accessibility. Requires coordinated physical use. |
| P1 — [#11](https://github.com/qayshp/TeachingTimer/issues/11) | External beta installation | The public beta is retired from current guidance ([#54](https://github.com/qayshp/TeachingTimer/issues/54)). Reopen only after public publication and expiry tracking are automated ([#53](https://github.com/qayshp/TeachingTimer/issues/53)); then verify a new tester's install, update and support experience. |
| P1 — [#26](https://github.com/qayshp/TeachingTimer/issues/26) | Private tester journal sharing | Support received reports requested from iPhone and prepared on Watch. A physical development build passed phone request, first Mail composition and local file export. Retest interruptions and upgrade preservation. [Validation](OPTIONAL_COMPANION.md). |
| P1 — [#14](https://github.com/qayshp/TeachingTimer/issues/14) | Contribution and release safeguards | Main still has no required-check enforcement. Define a practical recovery/bypass policy. Retain durable source tags/notes after workflow artifacts expire. |
| P2 — [#24](https://github.com/qayshp/TeachingTimer/issues/24) | Release ordering | Verify the shared publisher lane and superseded-source skips during overlapping releases. Preserve exact-source verification reuse for automatic runs and fresh manual checks. |
| P2 — [#49](https://github.com/qayshp/TeachingTimer/issues/49) | Swift CodeQL platform coverage | Check extracted Watch and iPhone branches in shared files before adopting a faster scan. [Coverage limits](AUTOMATION.md#selective-swift-codeql-scheduling). |
| P2 — [#17](https://github.com/qayshp/TeachingTimer/issues/17) | Transient missing Simulator controls | Keep original early/delayed captures and separate capture timing, dim state and actual missing pixels. The Ultra outline checker is calibrated with regression coverage. Older early-rendering observations still merit follow-up. |
| P3 — [#15](https://github.com/qayshp/TeachingTimer/issues/15) | Performance baseline | Runtime invariant table and 1,280 seeded mixed events are implemented. A synthetic Watch run measured background writer latency. Measure render cost and realistic workload separately. Physical battery work remains in #10. |
| Later — [#40](https://github.com/qayshp/TeachingTimer/issues/40) | Preset countdowns for timed circuits | Review the Watch sketches and validate quick repeat starts alongside the existing one-minute count-up. The default direction and duration choices are open design questions. The shipped action still counts up. |

Within a priority tier, work top to bottom. Physical-device and Apple-dependent
items can proceed alongside the laptop-only release/test work. There is no
unattended hardware test scheduled.

## Open decisions and experiments

- [Draft #33](https://github.com/qayshp/TeachingTimer/pull/33) was the only
  open PR at the December 13 review. Its head `219d636` conflicted with
  `main` at `299afd3`. Inspect individual changes against today's dial and
  [retained-control behavior](VOLUME_CONTROL_RECOVERY.md#retained-control-after-refresh--december-11)
  before porting. The [December 2 AirPlay comparison](https://github.com/qayshp/TeachingTimer/pull/33#issuecomment-7356543879)
  did not distinguish the variants. The separate Now Playing change in
  [#18](https://github.com/qayshp/TeachingTimer/pull/18) already shipped.
- For #8, a 15-second dim threshold without a cooldown was suggested for
  frequent glances during exercises. It could make input delays more frequent.
  Keep the [current policy](MEDIA_WAKE_REFRESH.md#policy) until matched timing
  data can inform that tradeoff. It cannot repair a stall while continuously bright.
- For #49, the [single-architecture benchmark](https://github.com/qayshp/TeachingTimer/commit/f806b679f3db8377943394855a29da31e3fcbb5e)
  remains separate. Timing is meaningful only with comparable analysis coverage.
  For #24 see [publisher ordering](TESTFLIGHT_PREPARATION.md#publisher-ordering).
- For #15, the [November writer measurements](JOURNAL_RETENTION.md) predate
  later writer changes. Use the [journal probe](../tools/journal-writer-probe/README.md). Rebuild against the target revision and label synthetic results.
- The public beta is retired from current guidance
  ([#54](https://github.com/qayshp/TeachingTimer/issues/54)). Automated public
  publication and expiry warnings are deferred to
  [#53](https://github.com/qayshp/TeachingTimer/issues/53). Do not reopen a
  public invitation before those protections exist.

## On recurrence or an Apple reply

Use the [issue map](ISSUE_TRACKER.md) for linked Apple reports and closed
defects. Reopen a resolved issue on a matching recurrence. Preserve evidence
when a symptom could instead have a different cause, as with dimmed startup
(#7) versus awake recovery (#27).

- **#5** and the [separate developer-image request](APPLE_FEEDBACK.md#december-10-developer-image-request)
  need a matched CoreDevice capture on recurrence. Check temporary profile
  coverage first. [Preserve the failure](WATCH_LOG_COLLECTION.md) before retrying.
- **#6** lacks a [paired Simulator media baseline](PAIRED_SIMULATOR_MEDIA_TEST.md).
  Retest on a relevant system change or new Apple guidance. Watch-local
  playback cannot establish paired media discovery.

## Historical work

- [Earlier numbered roadmap through build 37](history/ROADMAP_THROUGH_BUILD_37.md)
  preserves original items and their dated completion limits.
- [Builds 17–21](history/ROADMAP_BATCHES_17_TO_21.md) and
  [status checkpoints](history/STATUS_THROUGH_BUILD_37.md) retain evidence provenance.
- [Changelog](../CHANGELOG.md) summarizes changes for testers;
  [publishing readiness](PUBLISHING_READINESS.md) retains release gates.
