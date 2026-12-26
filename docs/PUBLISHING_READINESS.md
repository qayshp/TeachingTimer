# Publishing readiness

As of December 25 the unsubmitted listing describes Session Clock while the
selected build still uses Teaching Timer. [Current status](../DEVELOPMENT_STATUS.md#builds-and-distribution)
distinguishes the selected binary, local export, internal pilot and last
physical evidence.

## Release gates

| Gate | Evidence and remaining work |
| --- | --- |
| Build integrity | [Candidate 99](https://github.com/qayshp/TeachingTimer/actions/runs/51884422941) passed production signing, Apple processing and private pilot checks. Verify the installed build on both devices. If branding or app inputs change, repeat the [store-candidate workflow](TESTFLIGHT_PREPARATION.md#app-store-candidate) with approval. |
| Store materials | Verified free U.S.-only availability, manual release, Utilities, listing text, support and privacy links, review contacts and [reviewer notes](DISTRIBUTION_METADATA.md) on December 25. Recheck the age rating, privacy disclosures and [Content Rights](DISTRIBUTION_METADATA.md#content-rights) before submission. Check EU trader status before adding EU territories. |
| Screenshots | Apple processed three Watch Simulator screens (active class, count and schedule) and one support screen in each of two iPhone sizes. Both phone images show build 90 and a synthetic saved report during connection checking. Retake them with the final version. A live transfer remains a separate test. |
| Runtime policy | Review notes disclose mindfulness use, automatic replacement and the 30-minute grace period. The [separate inquiry](DISTRIBUTION_METADATA.md#runtime-use-briefing-for-apple--not-submitted) is deferred. Record any Apple guidance and address objections before release. [#9](https://github.com/qayshp/TeachingTimer/issues/9). |
| Teaching reliability | Finish the physical checks below. The reviewer notes cover volume failures and the progress stall reproduced in Apple’s workout sample. Check the standalone Now Playing workaround on the chosen candidate. |
| Watch size and accessibility | Review the current candidate on small and large Watches and check VoiceOver on hardware. The [earlier five-size layout matrix](V1_READINESS_REVIEW.md#build-35-static-layout-matrix) documents build 35. Verify the watchOS 26 minimum separately from newer runtime checks. [#10](https://github.com/qayshp/TeachingTimer/issues/10). |
| Install, update and support | The [owner installation/update pilot](TESTFLIGHT_PILOT_RESULTS.md) passed with separate app containers. Private email and both companion report directions have worked on hardware. Verify companion upgrades and interruptions. External tester checks apply if the public beta reopens. [#11](https://github.com/qayshp/TeachingTimer/issues/11) · [#26](https://github.com/qayshp/TeachingTimer/issues/26). |

The [build 37 guide](TESTER_GUIDE.md) for the legacy public beta is historical.
The [privacy policy](PRIVACY.md) and [support guide](../SUPPORT.md) apply to
current builds; a short support description is enough. The
[TestFlight procedure](TESTFLIGHT_PREPARATION.md) records signing, group assignment,
and upload milestones.

## Physical acceptance for the 1.0 candidate

The owner used **1.0 (261120.0102.67)** successfully in two AirPlay classes.
On November 26 a timer-page volume drop on USB-C recovered through Now Playing.
The paired logs suggest an earlier volume value was reused. The cause remains
unknown. [Incident and Apple report](APPLE_FEEDBACK.md#november-26-volume-drop-on-the-10-candidate).

Use the [Control A / Isolated B comparison](https://github.com/qayshp/TeachingTimer/pull/33)
to investigate the affected adapter. The experimental apps can identify a
mitigation. Confirm any mitigation on the exact signed release candidate.

Read the Watch app's build in **Settings → About** before starting. Preserve the
development installation and its data through candidate testing.

1. **Recover after reopening.** Start a test class and note its scheduled end.
   Force-close and reopen with the Watch awake. Check that the schedule survives
   and the session resumes. Stop the session intentionally, reopen again, and
   verify that it stays stopped.
2. **Exercise the affected volume route.** With USB-C playback audible at a
   comfortable level, make one small Crown adjustment on the timer. Repeat after
   returning from media and after Home and reopen. If volume drops, stop turning.
   Note the time, output, ring response, and Crown direction, then check the active
   output on the phone before adjusting it. Either Watch page can be stale.
   [December 18](APPLE_FEEDBACK.md#december-18-reversed-volume-recovery)
   showed why switching pages cannot guarantee recovery.
3. **Keep time while adjusting volume.** On the awake timer, follow the seconds
   hand through a minute change. Adjust volume once, pause for a few seconds,
   then adjust again without tapping or swiping. Verify that both hands remain
   readable and that each turn changes volume without seeking, restarting or
   skipping the track. Test at low volume outside class and stop on any drop.
4. **Teach a full class.** Record battery at start and end, wrist-down readability,
   scheduled finish, and any runtime interruption. Try a count with the preferred
   vibration setting. Check whether the session reached the renewal boundary.
5. **Check support and accessibility.** Try one companion report with the
   smallest useful time window. Check the key controls with VoiceOver and
   confirm that you can reach Apple's standalone Now Playing quickly.

Record the actual build, Watch OS, playback route, expected and observed
results, and recovery. A crash, lost class schedule, unrecoverable runtime or
volume control, or unexpected silencing blocks the candidate. A progress
stall can remain a known limitation if the maintainer accepts its effect and
the recovery is documented.

## Submit and release

After the gates pass, confirm the exact build, listing fields, owner
declarations, reviewer notes, and manual release setting. Submit for review
and record Apple's decision or requested changes. Keep the development
installation available while checking the published build.

Apple references: [runtime categories](https://developer.apple.com/documentation/WatchKit/using-extended-runtime-sessions),
[App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/),
and [TestFlight](https://developer.apple.com/testflight/).
