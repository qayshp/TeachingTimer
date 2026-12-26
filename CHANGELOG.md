# Changelog

User-facing beta milestones. Build availability and last confirmed installation
live in [current status](DEVELOPMENT_STATUS.md); these notes do not imply every
build was installed or passed hardware validation.

## Unreleased

- Add four offline guides to the optional iPhone app. The home screen shows
  a saved report's date. Open Diagnostics for report requests, review and export.

- Use Session Clock across the Watch, launcher and iPhone support companion.
  Existing installation identities and support address remain unchanged.
- Clarify how to check volume if either Watch control shows an outdated level.

## December 23, 2026 — public invitation disabled

- Disabled the external invitation. Build 37 will expire naturally.
  [Current availability](DEVELOPMENT_STATUS.md#public-beta-status).

## December 21, 2026 — public beta recommendation withdrawn

- We stopped recommending public TestFlight build 37 (uploaded November 2) and
  removed its invitation from current guidance. The invitation was still active then.
  TestFlight removes build 37 around January 31, 2027. The
  [build 37 guide](docs/TESTER_GUIDE.md) remains for reference. Future public
  publication and expiry warnings are tracked in
  [#53](https://github.com/qayshp/TeachingTimer/issues/53).

## December 12, 2026 — iPhone report handling

- Maintainer **1.0 (261212.1432.88)** checks incoming and saved diagnostic
  events before displaying a report. Cleanup of old export copies is limited
  to the app's own export folders. [Companion checks and limits](docs/OPTIONAL_COMPANION.md#report-compatibility).

## December 11, 2026 — timer volume refresh

- Maintainer **1.0 (261211.2200.87)** keeps the original volume control when
  you tap its speaker. The previous experiment replaced it and could leave the
  Crown unresponsive. Give the tap about a quarter second before turning.
- The brief outline acknowledges the request. If volume still fails or drops,
  use the media page for the iPhone track or the phone's own volume buttons.
  [Physical validation remains open](docs/VOLUME_CONTROL_RECOVERY.md#retained-control-after-refresh--december-11).

## November 30, 2026 — class recovery and diagnostics

Maintainer TestFlight **1.0 (261130.1109.76)** includes these changes.
[Release record](DEVELOPMENT_STATUS.md).

- Watch Music Help explains how to recover when a track keeps playing silently.
  Class options shows when wrist-down updates need a manual start after reopening.
  VoiceOver announces a visual-only count once.
- The Watch retries reading saved journal history after a temporary file error.
  On iPhone, returning to the app retries a saved report that was unavailable
  while locked. If Mail cannot queue a support email, the app offers a retry.

## November 29, 2026 — easier-to-recognize launcher icons

- Regular TestFlight builds use a muted teal mat and clock with a centered β on
  the Watch and a BETA badge on iPhone. The App Store candidate keeps the
  orange icon, including when installed through TestFlight. Local Watch Debug
  builds use a silver icon marked DEV.
- Maintainer build **1.0 (261129.1219.75)** includes the new colors. See the
  [build record](DEVELOPMENT_STATUS.md) for availability by channel.

## November 20, 2026 — App Store candidate packaging

- The signed **1.0 (261120.0102.67)** candidate uses the unbadged app icon and
  displays **Teaching Timer**. The public beta has its own build.
- The optional iPhone app explains what a user-requested diagnostic report can
  contain. Teaching still works directly on the Watch.
- The candidate is in the private Maintainer pilot. Follow
  [publishing readiness](docs/PUBLISHING_READINESS.md) for the outstanding checks.

## November 13, 2026 — clearer report and connection status

- Received-report status points to **Saved report** by name. Connection details
  shows the latest activity first, with stable rows and the latest 20 entries
  retained on both phone and Watch.
- Record a physical recurrence of volume silencing, separate from an unavailable
  control. Visiting media restored volume on the Watch; the app report does not
  establish the initiating volume command. No media/Crown behavior changed.

## November 13, 2026 — consistent Help and support guidance

- Session Help names both **Start session** and **Resume session**, matching
  the available action after reopening or stopping a session.
- Clarify that diagnostic reports omit saved preference files while retaining
  permitted event summaries. Align current menus, optional-phone reporting,
  issue status and historical experiment descriptions across the documentation.
- Add contract checks for phone/Watch report windows and size limits. Class,
  runtime, count and media/Crown behavior are unchanged.
- Maintainer TestFlight **261113.1613.59** is available. See the
  [consistency review](docs/CONSISTENCY_REVIEW_2026-11-13.md) for checks and
  evidence boundaries; [current status](DEVELOPMENT_STATUS.md) owns installation status.

## November 13, 2026 — recognizable complication artwork

- Replace the generic timer symbol with a monochrome rolled mat and clock,
  matching the app icon. The main app icons and teaching controls are unchanged.
- Use template PNGs with transparent cutouts and a smaller inline rendition.
  Automated checks protect image dimensions, scale/alpha metadata and bundling.
- Reviewed corner/circular and inline slots on SE 3 Simulator while awake and
  in Lock, plus the rectangular layout. Maintainer TestFlight **261113.1031.57**
  is available. The owner confirmed Utility can launch both Teaching Timer and
  native Now Playing; see [setup and limits](docs/TEACHING_FACE_GUIDE.md#session-clock-and-native-now-playing-together).

## November 13, 2026 — watch-face launcher

- Add a **Teaching Timer** complication for circular, corner, inline and
  rectangular watch-face slots. Open the app once after installation, then add
  it while editing a compatible watch face.
- Tapping opens the existing Watch app without starting or resetting a class.
  The launcher does not read class data or request repeating timeline updates.
- Maintainer TestFlight **261113.0211.55** is available after signed export and
  Apple processing. SE 3 Simulator corner, circular and rectangular taps pass;
  inline rendering and physical-Watch use were unverified at that initial checkpoint. See
  [current status](DEVELOPMENT_STATUS.md).

## November 12, 2026 — shorter Help and support pages

- Help now opens short topics for music, class timing, counts and sessions.
  Contact support lives in Help; About focuses on version and licensing.
- Reduce Settings and Privacy scrolling. Keep full policy and license available
  offline; distinguish reading a policy on Watch from opening it on iPhone.
- Give Watch report preparation/sending prominent actions; move journal detail,
  event previews and connection diagnostics into secondary pages.
- Keep Watch QR codes fully visible on dedicated scan pages, with raw website
  addresses secondary. Phone links open directly.
- Put received reports and Email support first on iPhone. Report options holds
  export/deletion; deletion requires confirmation and protects a newer arrival.
  Offer ordinary support email without a report and show errors immediately.

## November 12, 2026 — optional phone support and reliable report status

- Watch **Settings → Help → Send diagnostics to iPhone** replaces the Watch
  share sheet. Teaching stays independent of the optional phone app.
- Choose 2 hours, 24 hours or all retained events on either device. Phone
  **Email support** supplies the recipient and attachment for review.
- Show builds, connection details, report age/window and explicit queue/failure
  states. Delayed reports and callbacks cannot complete a newer request.
- Validate incoming and restored report files before offering them for email.
  Present the mail composer together with its attachment.
- Align PR/release toolchains and add companion compilation and report regressions
  to CI. Physical follow-up remains needed; see [status](DEVELOPMENT_STATUS.md).

## November 6, 2026 — private diagnostic-sharing pilot

- Added **Settings → About → Share diagnostics**: choose a time window,
  review a filtered report, then explicitly share a JSON file through the
  native sharing screen. Nothing is sent automatically.
- Show available dates, event counts and incomplete-history warnings. Reports
  have a 2 MiB limit and prepared files use a bounded cache.
- Merged [PR #28](https://github.com/qayshp/TeachingTimer/pull/28) for the owner’s
  internal TestFlight pilot. Simulator file staging is verified; physical
  receipt remains pending. Share after class because a native destination can
  take foreground. See [validation](docs/DIAGNOSTIC_SHARING_VALIDATION.md).

## November 5, 2026 — clearer controls and verification

- Simplified the upper-left class/settings button to an outlined gear with a
  44-point tap target and descriptive accessibility label.
- Show **Start session** or **Resume session** in full on the recovery button.
  Removed **Session off** from Count; the menu explains wrist-down sessions.
- Added strict concurrency/compiler-warning checks and source/shell hygiene.
- Added real disposable Watch Simulator launch/persistence checks to both CI
  verification workflows. New documentation pushes no longer cancel preceding
  main-branch app verification.

## November 4–5, 2026 — merged beta changes

- Made **Session off** readable beside Resume on small Watch screens and at
  larger text sizes, without changing Count or session behavior.
- Added a current [teaching-face visual guide](docs/TEACHING_FACE_GUIDE.md).
- Merged the full-screen dial and media-timeline isolation experiments. The owner
  reports TestFlight `1.0 (261104.1939.6)` installed; song progress still freezes,
  so isolation alone did not resolve [issue #8](https://github.com/qayshp/TeachingTimer/issues/8).
- Adopted the rolled-mat/timer icon, with **BETA** and **DEV** badges for the
  respective builds and an unbadged release icon.
- Verified automatic internal TestFlight releases from main, with Pacific date/time
  build numbers. Non-bundled documentation changes skip app builds and publishing;
  the in-app privacy policy and license remain app inputs.
- The public invitation now offers **View in TestFlight** (checked November 5);
  the first external installation remains to be verified.

## 1.0 (41) — November 3, 2026, maintainer layout pilot

- Restored all 60 full-length ticks behind the top elements. The Class button
  has a translucent black backing and opaque text/outline; ticks under the
  native system time are reduced to quarter strength within an approximate region.
- Kept the full-screen perimeter, foremost hands and existing touch targets.
  Class, runtime, count and native Crown-volume behavior are unchanged.
- Checked five current display sizes, SE 3/Ultra dimmed and maximum-text views,
  and Home/refresh/media-return lifecycle behavior in Simulator.
- Signed, uploaded and processed for the internal Maintainer pilot. Testing
  notes and one-owner group availability are verified; installation remains
  unconfirmed. This build does not include build 38's separate media experiment.

## Layout checkpoint — build 40

- Restored a full-screen dial that follows the display edge around Class/settings
  and the system clock. Only ticks crossing those labels are shortened or omitted.
- Used adjustable corner profiles fitted to current Simulator masks; physical
  display curvature remains an approximation. Both hands remain foremost.
- Kept the inner count track clear of the top labels without moving the outer
  clock down. Status/minutes-left remains inside the count control.
- Checked all five current display sizes, reduced luminance and maximum app text.
  Class, runtime, count timing and native Crown-volume behavior are unchanged.

## Superseded — build 39 layout proposal

- Aligned the dial, class-progress perimeter and count track below a clear header.
  Both hands use the same center and remain above controls.
- Moved status/minutes-left into the count control, keeping the hand hub clear.
- Checked five current Watch sizes, dimmed presentation and maximum app text.
  This is a separate draft from build 38 and is not distributed through TestFlight.
- Replaced by build 40 after the maintainer clarified that preserving the full
  display area around the top controls was preferable to a separate header strip.

## 1.0 (38) — media experiment upload

- Moved the clock timeline inside the teaching page so native media is outside it.
  Live song-progress improvement remains unverified; [PR #18](https://github.com/qayshp/TeachingTimer/pull/18)
  is still an experiment.
- Signed/uploaded November 2. Owner TestFlight group availability awaits browser
  sign-in and readback; upload does not establish installation.

## 1.0 (37) — November 2, 2026

- Prepared the first external-eligible TestFlight build and submitted it for
  Apple's review. The [public invitation](https://testflight.apple.com/join/YA2WSmae)
  was published but not yet accepting testers at that checkpoint; the initial
  limit was 100. See current status for subsequent availability.
- App behavior is unchanged from 36. Known song-progress, volume and other
  reliability limitations remain; private support accepts descriptions/screenshots.
- [Source tag and prerelease record](https://github.com/qayshp/TeachingTimer/releases/tag/v1.0-beta.37)
  preserve the signed revision and local export digest, separately from Apple approval.

## 1.0 (35–36) — November 2, 2026

- Made the full privacy policy and license available offline in Settings, and
  clarified support/journal access for beta testers.
- Improved small/large-screen information-page readability. The owner pilot
  verified TestFlight installation, updating, saved state and limited journal access.
- Supervised Beta 35 testing confirmed timer-volume recovery in four iPhone-speaker
  scenarios. Embedded song progress still stalled even when entry refreshed position.

## 1.0 (31–34) — November 2, 2026

- Deferred runtime starts until app and scene readiness agree, including a Start
  queued behind session invalidation. Intentional Stop and saved class survive.
- Corrected two bounded Simulator seconds-hand mechanisms: precision at whole-second
  boundaries and a moving schedule anchor. Physical dim/wake validation remains open.

## 1.0 (25–29) — October 30–November 2, 2026

- Added Settings for count vibrations and optional minutes-left text, followed by
  offline Help, Privacy and About. No iPhone companion interface is required.
- Retained bounded native-media refresh after eligible inactivity; it refreshes a
  position snapshot but is not a guarantee of continuously accurate song progress.
- Prepared separate development/beta identities and private email support.

For earlier changes, see [historical checkpoints](docs/history/VERIFICATION_THROUGH_BUILD_25.md).
