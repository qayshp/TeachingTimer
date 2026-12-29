# Distribution metadata draft

Use this page for draft store fields and reviewer notes. See
[publishing readiness](PUBLISHING_READINESS.md) for the selected candidate and
[current verification](../DEVELOPMENT_STATUS.md) for current build and distribution status.

**Prototype boundary.** The draft below describes the pre-countdown
candidate. It cannot be used unchanged for a build with
[optional song timing](OPTIONAL_COMPANION.md#optional-song-countdown-on-the-prototype-branch).
In particular, the Content Rights paragraph about library access applies
only to earlier builds. Before distributing this feature, review the
declaration, privacy answers and reviewer steps with the owner. Explain
that **Show on Watch** is off by default, requests Music access on iPhone
and can supply timing to the dial. The paired apps exchange no song titles,
artwork or audio. The Watch still teaches without Music permission.

| Field | Draft |
| --- | --- |
| Listing name | **Session Clock** in the December 25 App Store Connect draft. Confirm the installed name matches before submission. |
| Saved subtitle | Class pacing on your wrist |
| Installed names | **Session Clock** for production and **Session Clock Beta** for internal beta builds. Earlier builds used Teaching Timer. See the [distribution identity](TESTFLIGHT_PREPARATION.md#identities-and-packaging). |
| First external submission | Historical: 1.0 (37), clean source `a36f3be587825e27b424cf54355ea13afdfded83`, signed/exported, uploaded and processed as external-eligible. The public beta was retired from current guidance on December 21 ([#54](https://github.com/qayshp/TeachingTimer/issues/54)); see current status. |
| Internal owner pilot | App-affecting main pushes use the automated signed release and existing Maintainer pilot; this does not submit external review or change public-group membership. |
| Physical Beta | [Current verification](../DEVELOPMENT_STATUS.md) owns the latest owner-reported installation and its validation limits. |
| App Store Connect bundle identifier | net.qays.TeachingTimer |
| Watch payload identifier | net.qays.TeachingTimer.watchkitapp |
| Keywords | yoga,teacher,timer,instructor,interval,hold,studio,fitness |
| Support URL | https://github.com/qayshp/TeachingTimer/blob/main/SUPPORT.md |
| Privacy information | https://github.com/qayshp/TeachingTimer/blob/main/docs/PRIVACY.md |
| License | MPL-2.0 |

**Diagnostic support:** current distribution builds include an optional iPhone
companion for filtered reports and pre-addressed support email. Phone-requested
and Watch-initiated reports have reached support; startup, retries and upgrade
reliability remain under validation. The [November 6 native Watch share-sheet
design](DIAGNOSTIC_EXPORT_PLAN.md) is historical and has been replaced. No upload
service is added. See [current status](../DEVELOPMENT_STATUS.md) and
[companion validation](OPTIONAL_COMPANION.md).

## Description

Proposed for the first candidate with [iPhone guides](OPTIONAL_COMPANION.md).
Pending owner review. The current App Store Connect listing and build 99
predate the guides. Refresh both phone screenshots with the final build.

**Proposed subtitle** — Yoga timing and music controls

```text
When I teach yoga, my iPhone often stays plugged into the studio speakers. I built Session Clock so I could turn the music down without losing sight of the seconds hand.

For a quick hold, glance at the clock on your Apple Watch. There’s no stopwatch to start or reset. When you want a full minute, tap 1-min count. An arc fills as you go, with optional vibrations every 10 seconds.

Start a 60- or 75-minute class and check the suggested start time, even if you’ve already begun teaching. A marker shows when class ends. Turn on Minutes left if you’d like a number, too.

With music playing on your paired iPhone, turn the Digital Crown to adjust volume while the clock stays in view. Swipe left for Now Playing to pause or skip a track.

The clock and count work without music, an account or the iPhone app. The optional iPhone app includes setup tips, a guide to your first class, instructions for adding watch face shortcuts and a way to contact support.

Before class, test the volume at a low level from where you’ll teach. The Crown can stop responding or unexpectedly lower the volume to zero. If that happens, stop turning and check the output and volume on your iPhone. If song progress freezes, try Apple’s separate Now Playing app on your Watch.
```

## Beta test notes

Use the current app guidance in the [README](../README.md) and in-app Help.
Please report app/build and OS versions, what happened before a failure, and any
recovery. Prioritize class timing, Stop/Resume versus End class, count
cancellation, media return and phone volume. No account or login is required by
Session Clock. Do not submit personal logs in public feedback. The historical
build 37 [quick start](TESTER_GUIDE.md) remains for reference only.

## Detailed reviewer execution notes — draft

The notes below include the proposed step 6 for a companion with guides.
The December 25 App Store Connect draft and build 99 still start at the
report controls. The selected build still says Teaching Timer. Recheck
the instructions against the final candidate with the owner. The [separate runtime briefing](#runtime-use-briefing-for-apple--not-submitted)
remains a reference.

```text
Session Clock helps yoga instructors pace classes on Apple Watch. Please start on a physical Watch. Teaching works without the optional iPhone support app, an account, music, HealthKit or a workout.

1. Tap Start class and confirm the suggested 60-minute schedule. Custom schedule lets you change the start or choose 75 minutes. For a saved class use the gear > Edit schedule. The short white hand shows minutes and the long yellow hand shows seconds. The wedge marks the scheduled finish. For 60-minute classes the solid perimeter shows time remaining. The watch-face complication opens the app without starting a class.

2. Tap 1-min count. The inner arc fills over 60 seconds and stays visible for about five more seconds. Optional vibration cues are scheduled every ten seconds and may be late or skipped. Stop count cancels the count. The gear opens class controls and Settings, including Count vibrations, Minutes left, Help, Privacy and About.

3. Starting a class requests a WatchKit mindfulness extended-runtime session so instructors can glance at the clock with their wrist lowered while leading yoga. The class stays open for 30 minutes after its scheduled end unless ended sooner. Stop session keeps the schedule and any active count, and prevents automatic restarts even after relaunch. Start session or Resume session requests runtime again. End class clears the schedule and stops the session and count after confirmation.

4. While the class is open, including during the grace period, the app can request a replacement session after loss of frontmost status, expiration or certain expiration-related errors. After an expiration warning it may end a session in its last 20 seconds. Replacement waits for confirmed invalidation. On relaunch, saved running intent permits one recovery attempt. Other failures require manual recovery. Automatic starts require both the Watch app and its scene to be active. watchOS controls runtime and display updates.

5. Optional media test. Start playback at low volume on the paired iPhone. With the timer awake, turn the Digital Crown slightly to adjust volume. Swipe left for Now Playing.

Content Rights. The Now Playing page is the only place track information and cover art can appear. WatchKit’s system-provided NowPlayingView displays and controls existing playback from another app on the Watch or paired iPhone. Session Clock does not access the music library, fetch artwork, store track information, supply a catalog or stream media.

The progress ring can freeze during playback, also reproduced in Apple’s workout sample (FB25379883). For live progress, try Apple’s standalone Now Playing app. Crown input can fail to change volume (FB25329167) or lower it unexpectedly, even to zero (FB25747428). Either page can show an outdated level. Stop turning if this happens and check the active output and volume on iPhone. Tapping the timer speaker requests focus. Switching pages sometimes helps.

6. Optional support test. The iPhone app opens to four offline teaching guides. Open both apps and keep the Watch awake. On iPhone tap Diagnostics, choose a time window and tap Get diagnostics from Watch. If disabled, tap Check connection. Alternatively, on Watch use Settings > Help > Send diagnostics to iPhone, then Prepare report and Send to iPhone. The latest report replaces the previous one. Check the preparation time and window under Saved report on iPhone. With Apple Mail configured, Email support opens a draft with the report attached. Cancel the draft or use Report options to export. No email needs to be sent for review.
```

## Content Rights

The working answer is **Yes** because [WatchKit’s NowPlayingView](https://developer.apple.com/documentation/watchkit/nowplayingview)
can display third-party track information and artwork during existing playback.
[Apple’s declaration](https://developer.apple.com/help/app-store-connect/reference/app-information/app-and-compliance-information/)
also covers permission to use that content. The account field was still unset on
December 25. Apple Developer Support was asked how the declaration applies to
this system view. Record the answer and confirm rights with the owner before
saving the declaration. Keep the listing images free of third-party artwork.

## Before App Store submission

- The owner filled all four Beta App Review contact fields; they were saved and
  verified after reload before build 37's submission. Account/signing and the
  support route are established. Confirm category, age-rating and remaining
  store-specific declarations against the final candidate; beta submission does
  not complete those decisions.
- Review privacy answers against the final binary and how support diagnostics
  will actually be received. Apple says optional disclosure has specific
  criteria; do not assume all voluntary support data is exempt. See
  [Apple's privacy-detail guidance](https://developer.apple.com/app-store/app-privacy-details/).
- The existing privacy manifest is a starting point, not proof of store acceptance.
  Confirm required-reason declarations against [Apple's API guidance](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacyaccessedapitypes/nsprivacyaccessedapitype).
- Check the [listing screenshots](PUBLISHING_READINESS.md#release-gates)
  against the final build, supported devices and name. Repository comparison
  screenshots record individual Simulator runs with their original indicators.
- The [owner installation/update/relaunch pilot](TESTFLIGHT_PILOT_RESULTS.md)
  completed, including developer-tool Beta journal retrieval in one
  developer-enabled Watch/trusted-Mac setup. The
  [companion guide](OPTIONAL_COMPANION.md) records user-initiated email delivery.
  Check the [remaining gates](PUBLISHING_READINESS.md#release-gates) for the final
  candidate.

### Bounded source-to-declaration inventory

The initial November 2 inventory now covers the listed source paths and the
[Watch](../TeachingTimer/PrivacyInfo.xcprivacy) and [phone](../PhoneSupport/PrivacyInfo.xcprivacy)
privacy manifests, including the December 12 review of temporary exports.
For the [App Store candidate](TESTFLIGHT_PREPARATION.md#rehearsal-and-signed-preparation),
archive and IPA checks verify both manifests. Regular TestFlight preparation
checks only the Watch manifest at those stages. This inventory does not cover
every framework API or settle App Store disclosures.

| Inspected use / data | Source evidence | Declaration or decision boundary |
| --- | --- | --- |
| App-owned preferences and recovery values | [ClassContext](../TeachingTimer/ClassContext.swift), [RuntimeIntentStore](../TeachingTimer/RuntimeRenewalRules.swift), [LandmarkController](../TeachingTimer/LandmarkController.swift), [Settings](../TeachingTimer/ClassControlsView.swift) and [persistence recovery](../TeachingTimer/PersistenceDiagnostics.swift) read/write class timing, runtime intent, count result and settings through UserDefaults/@AppStorage. | The manifest declares UserDefaults reason `CA92.1`. The inspected uses are app-owned storage, consistent with [Apple's reason for app-only defaults](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacyaccessedapitypes/nsprivacyaccessedapitype). This does not authorize reading another app's preferences. |
| Monotonic media-refresh intervals | [MediaReloadPolicy](../TeachingTimer/MediaReloadPolicy.swift) compares `ProcessInfo.systemUptime` samples for dim duration and refresh cooldown. Those absolute samples remain private policy state. | The manifest declares system-boot-time reason `35F9.1`, covering elapsed intervals/timers. [Apple's rule](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacyaccessedapitypes/nsprivacyaccessedapitype) distinguishes shareable in-app elapsed intervals from raw uptime and other derived data. Related [count](../TeachingTimer/LandmarkController.swift), [runtime](../TeachingTimer/ExtendedRuntimeController.swift) and [focus](../TeachingTimer/VolumeControlDiagnostics.swift) diagnostics use elapsed `ContinuousClock` durations; do not treat this declaration as permission to export raw boot-time values. |
| Local operational journals and recovery files | [RuntimeDiagnostics](../TeachingTimer/RuntimeDiagnostics.swift) and [LandmarkDiagnostics](../TeachingTimer/LandmarkDiagnostics.swift) store timestamps, lifecycle/errors and count submissions on the Watch. Valid journals trim on writes at seven days and caps of 10,000/10,000/20,000 events. | There is no automatic developer upload. Corrupt-journal copies are separate files and can accumulate without a count/time cap; they are not covered by the valid journals' rolling limits. Preference recovery is separately one value per store. Exported copies need their own handling/retention assessment. |
| Filtered diagnostics and optional companion | [Report builder](../TeachingTimer/DiagnosticReport.swift), [Watch report UI](../TeachingTimer/DiagnosticSharingView.swift), [prepared-file cache](../TeachingTimer/DiagnosticReportFile.swift), [Watch Connectivity](../TeachingTimer/DiagnosticCompanion.swift) and [phone support](../PhoneSupport/SupportApp.swift) prepare and explicitly transfer filtered JSON, then offer user-reviewed email or export. | Reports can disclose usage times and approved configuration summaries, but omit raw preference files. They are capped at 2 MiB; Watch cache keeps at most eight files with later-preparation cleanup after 24 hours while protecting current/outstanding files. The [phone inbox](../TeachingTimer/DiagnosticRequest.swift) keeps the latest received report until replaced or deleted. Temporary file exports have [separate cleanup rules](PRIVACY.md#sharing-is-a-separate-choice). Physical receipt is verified; general reliability and final distribution declarations remain open. |
| Optional support intake | [Support](../SUPPORT.md) asks for a description first. Email can include the sender, message and any chosen attachments. The [intake procedure](PRIVATE_SUPPORT_PLAN.md) keeps that exchange private. | Public build 37 used descriptions and optional cropped screenshots. The 1.0 draft has a published privacy disclosure for its optional companion workflow. Recheck it against the final candidate. |

Apple excludes data processed solely on-device from its collection answers, but
off-device support intake needs separate assessment. Optional disclosure requires
all applicable criteria; voluntary email alone does not establish an exemption.
[App privacy guidance](https://developer.apple.com/app-store/app-privacy-details/).

### Privacy decisions before broader distribution

- **Known:** class state, preferences and journals stay on the Watch unless copied
  separately. The optional companion receives explicitly requested filtered
  reports and offers a prefilled support email; phone-requested and Watch-initiated deliveries are verified.
  There is no automatic upload service. Support email
  retains the sender, message and chosen attachments as described in
  [the policy](PRIVACY.md).
- **1.0 privacy label and bundled manifests:** the Watch manifest covers its
  local operations. The companion manifest covers voluntary support email and
  the optional attached report. Report **Email Address** for the sender,
  **Customer Support** for the message, **Product Interaction** for app events,
  **Performance Data** for scheduling and runtime latency measurements, and
  **Other Diagnostic Data** for technical state and error codes. Declare
  **App Functionality**, linked to the user through the sender address when the
  message is received, with tracking disabled. The app does not ask for a name
  or access the sender's other email. Keep the App Store label in sync with this
  path. Local Watch Connectivity transfer alone does not send a report to the
  maintainer. [Apple’s collection and disclosure guidance](https://developer.apple.com/app-store/app-privacy-details/).
- [x] **Initial intake scope chosen:** descriptions and optional cropped
  screenshots, without requiring journal export. This still involves
  email/contact information; it does not establish “no data collected.”
- [ ] **Before changing the report or intake workflow:** revisit the fields,
  purposes, identity links and retention. Apple lists multiple conditions for
  [optional disclosure](https://developer.apple.com/app-store/app-privacy-details/#optional-disclosure).
- [x] **External beta review submitted:** the owner saved review-contact details;
  concise runtime-use and limitation notes accompanied the first build-37
  submission. The [public link](../DEVELOPMENT_STATUS.md#public-beta-status) was later disabled. Beta App Review did not settle runtime renewal policy.
- [ ] **Before App Store submission:** owner approves privacy answers against the
  final binary and chosen intake practice; resolve uncertain classifications with
  Apple. This checklist records no account answers or legal determination.

## November 2 candidate checkpoints

The following build, installation, support and privacy states are historical.
Use [current verification](../DEVELOPMENT_STATUS.md) and [the release gates](PUBLISHING_READINESS.md)
for later evidence.

Build 37 at clean source `a36f3be587825e27b424cf54355ea13afdfded83` passed signed
external-eligible archive/export and local checks (13 Swift suites / 130 Python
tests). Upload completed November 2 at 19:56:05 PST; Apple processed it without
Internal Only restriction. It is assigned only to Public beta and submitted for
first Beta App Review, then Waiting for Review. Watch CI and CodeQL pass.
The app's behavior is unchanged
from 36; build number and export eligibility differ. No Watch install was performed.
App Store privacy-label form answers have not been completed.

The following paragraphs retain earlier candidate checkpoints.

Build 36 changes privacy disclosure only. Its clean signed export, CI, Apple
processing, exact notes and owner-pilot assignment are verified. It is available
for the authorized automatic-update test; build 35 remains the last confirmed
physical Beta. See [current verification](../DEVELOPMENT_STATUS.md) and the
[artifact ledger](TESTFLIGHT_PREPARATION.md#build-36) for release evidence.

Build 35 replaces the bundled policy's relative support path with actual in-app
navigation directions. Behavior is unchanged from build 34. The clean source's
signed export, CI, Apple processing, notes and owner-pilot assignment are verified;
[the gallery](V1_READINESS_REVIEW.md#build-35-static-layout-matrix) records five-size
layout and bounded dim/wake/count evidence. Subsequent tooling passes 128 Python
tests, separately from the signed candidate's 117-test source checkpoint. The
subsequent [physical owner pilot](TESTFLIGHT_PILOT_RESULTS.md) verifies initial
Beta installation/update, saved state/relaunch and limited developer-tool journal
retrieval. Cleanup and development-app preservation checks are documented with
normal stale-class retirement and missing pre-install preferences qualified.
Earlier release-stage limits below describe their original checkpoints.

Build 34 adds a stable schedule anchor to the narrow display normalization.
Bounded clock/count integration and 21 app UI-action assertions pass. Clean
source `ee054de666c3` passed signed export, CI, upload and Apple processing;
build notes and one-owner manual-pilot assignment survived reload. Physical
installation, teaching validation and the final owner/review decisions remain open.

Build 33 adds narrow display normalization for the exact-Date boundary mechanism
reproduced in the clock probe. Its bounded normalized comparison and full-app UI
checks pass; signed export, Apple processing and owner-pilot assignment are
complete. Build notes and assignment survived reload. Physical validation remains open.

Build 32 adds queued explicit-Start readiness and artifact privacy-manifest checks.
Its clean signed archive/export, Apple processing and manual owner-pilot assignment
are complete. Build notes and assignment survived reload.

Build 31's scene-readiness guard passes one matched Simulator automatic recovery
comparison, all 12 Swift suites and 107 Python tests; physical behavior remains unverified.
Build 30 adds private support and
accessible Settings navigation to build 29, which fixed explicit Start and
schedule-retirement races. Build 25, including settings and bounded media
wake refresh, is installed as the development identity `com.qayshp.TeachingTimer`.
Build 25 received positive classroom Settings/volume feedback on October 31;
song progress still stalled and recovered by switching pages. Build 27 adds
Help/Privacy/About under Settings. Those pages are now present in the separately
installed physical Beta; the development teaching app remains build 25. See the
[owner-pilot results](TESTFLIGHT_PILOT_RESULTS.md) for the tested scope.

- **Screenshot set:** the [build-35 five-size gallery](V1_READINESS_REVIEW.md#build-35-static-layout-matrix) includes original captures and hashes. The historical [Settings-era teaching face](images/settings-25/se3-face.png)
  was captured on the SE 3 Simulator during build-25 verification.
  The [setup screenshots](USABILITY_PASS_22.md) show the retained interface on
  SE 3 and Ultra. These are development evidence, not approved store assets;
  the face includes the Simulator's disconnected-phone indicator.
- **Privacy review:** [Privacy](PRIVACY.md) describes local journals and voluntary
  support email. The information pages do not add automatic collection and
  provide the full privacy policy and MPL license offline in Settings.
  Final App Store declarations still require review against the distribution binary.
- **Support:** GitHub issues are suitable for sanitized bug descriptions only.
  Incoming and outgoing plain email through the private support alias were
  verified November 2. Native Watch/diagnostic attachment delivery and tester-facing
  journal export remain unverified. Review contact is now saved. Do not ask
  testers to attach raw journals publicly.
- **Saved Test Information:** beta description/known limitations, support address,
  repository and privacy URLs were saved and verified after reload. No custom
  EULA was added; the app requires no sign-in. All four review-contact fields were
  owner-supplied, saved and verified before the first external submission.
- **Public pilot limits:** the description/screenshot intake option is chosen;
  ordinary tester journal export is not promised. Teaching behavior and broader
  reliability remain to be evaluated. The owner install/update/relaunch and
  developer-tool journal checks do not establish those broader results.

## Bundled asset provenance

The three website QR images regenerated byte-for-byte on the November 2 Mac
toolchain. The icon variants use the selected rolled-mat and clock artwork.
Both generators and their inputs are tracked and MPL-noticed.

| Build | Watch icon | Optional iPhone app icon |
| --- | --- | --- |
| Local `TeachingTimer` Debug | Silver `AppIconDev` with **DEV** below the mat | — |
| Regular TestFlight | Muted teal `AppIconBeta` with **β** below the mat | Muted teal `AppIcon` with **BETA** |
| App Store candidate and release | Orange `AppIcon` | Orange `AppIconStore` |

A local `TeachingTimer` Release archive uses the orange Watch icon under the
local bundle identifier. Regular TestFlight builds and App Store candidates
share the distribution bundle identifiers, so installing either can update
the other. Check **Settings → About** for the installed Watch build number.

The [Watch asset catalog](../TeachingTimer/Assets.xcassets/) and
[iPhone asset catalog](../PhoneSupport/Assets.xcassets/) contain the packaged
artwork. Use the combined build check to inspect the packaged variants and the
Watch launcher to check the beta mark at its system-drawn size. The
[QR generator](../scripts/information-qr.swift) uses
[WebLinks.json](../TeachingTimer/Information/WebLinks.json). The committed
privacy, source and support images decode to the configured URLs. Physical
camera scanning is still unverified.

The [icon renderer](../scripts/render-icon.swift) generates the beta and local
Debug assets from the [orange Watch icon](../TeachingTimer/Assets.xcassets/AppIcon.appiconset/AppIcon.png)
and the [orange iPhone icon](../PhoneSupport/Assets.xcassets/AppIconStore.appiconset/AppIconStore.png).
Both originated with the tracked [mat and clock concept](design/icon-drafts/mat-timer.png). The
[concept record](design/icon-drafts/README.md) retains the seated-figure and
lotus alternatives. Rights clearance requires its own review.

For the final store screenshot set, retain each selected capture's app revision,
build, OS, Watch size, original file/hash and any crop or composition. Historical
investigation screenshots remain dated evidence; do not silently relabel them
as current release captures.

## Runtime-use briefing for Apple — not submitted

Session Clock is a standalone Watch clock for a yoga **teacher**, with wall-clock
hands, scheduled class progress, brief optional vibration counts and Apple's
native media controls. It has no audio playback engine, workout session or
HealthKit data collection.

The saved class schedule is separate from its mindfulness extended-runtime
session. Classes last 60 or 75 minutes; a class retires 30 minutes after its
scheduled end. Stopping the runtime retains class timing.

In the same process, automatic renewal waits for invalidation of a running
session. It handles expiration, loss of frontmost status and narrowly
[qualified expiration cases](../TeachingTimer/RuntimeRenewalRules.swift),
including a possible early handoff during the final 20 seconds after a
warning. On process relaunch, [saved running intent](RUNTIME_RECOVERY.md#saved-intent)
for that class can arm one recovery attempt. Both automatic paths require
active application and SwiftUI scene state and respect an explicit Stop.
An explicit-renewal policy exists in code, but there is no user-facing policy
switch. Manual Start/Resume session remains available. Renewal and 1 Hz wrist-down updates
are not guaranteed.

[Apple's extended-runtime guidance](https://developer.apple.com/documentation/watchkit/using-extended-runtime-sessions)
describes mindfulness as silent meditation, with frontmost execution and a
one-hour limit, and says the category must match intended use. Guidance is pending:

1. Does this teacher-facing timing use qualify for mindfulness? If not, which
   public API is appropriate without inventing a workout or background audio?
2. Is automatic replacement for a continuing class permitted, including the
   described expiration handoff, or should each additional session require an
   explicit user action?

This is a factual inquiry draft, not approval or justification for bypassing
runtime limits. No request or appointment has been submitted from this brief.
