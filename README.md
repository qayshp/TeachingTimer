# Teaching Timer

A clock for teaching yoga on Apple Watch. Glance at the wall-clock hands,
track the scheduled class finish, or start a one-minute visual count with
optional vibrations. Use the Digital Crown for paired-iPhone volume and swipe
to Apple's Now Playing controls.

Teaching works on the Watch without an app account. Newer builds include an
optional iPhone app for emailing diagnostic reports. There is no workout
tracking, heart-rate collection, advertising, or analytics.

<img src="docs/images/polish-2026-11-05/se3-count.png" alt="SE 3 Simulator showing the outer class perimeter, foreground clock hands and active count" width="240">

*November 5 SE 3 40 mm Simulator capture. The red icon indicates the simulator's
disconnected phone.*

## Public beta status

We stopped recommending public TestFlight build 37 and removed its invitation
from current guidance. The public group offered **1.0 (37)** when checked on
November 26, 2026. Build 37 was uploaded on November 2, 2026 and lacks later
fixes and recovery changes. TestFlight removes each build 90 days after upload,
so build 37 ends around January 31, 2027.

Existing invitation links may still work until the owner disables the link or
expires build 37 in App Store Connect. We will offer a new public beta only
when the release process can publish a fresh build and warn before it expires.
See [current status](DEVELOPMENT_STATUS.md) and the deferred
[public-release automation issue](https://github.com/qayshp/TeachingTimer/issues/53).

The [build 37 guide](docs/TESTER_GUIDE.md) is kept for reference. The
[visual guide](docs/TEACHING_FACE_GUIDE.md) describes current builds. Song
progress can stall, volume can drop or stop responding, and wrist-down updates
depend on watchOS. Keep another timing method available while getting to know
the app. The app targets watchOS 26 or later.

## Current source and newer builds

- **Gear → Settings** opens **Count vibrations**, **Minutes left**, and offline
  **Help**, **Privacy**, and **About**. **Start session** and **Resume session**
  name the action that requests wrist-down updates. **Stop session** keeps
  class timing. **End class** clears it.
- The optional iPhone app can request a diagnostic report from the Watch, or
  receive one from **Settings → Help → Send diagnostics to iPhone**. On the
  phone, **Email support** prepares a message with the report attached.
  [Sharing steps](SUPPORT.md#optional-iphone-diagnostics-companion).
- The **Teaching Timer** complication opens the app from your watch face.
  The [Utility setup](docs/TEACHING_FACE_GUIDE.md#teaching-timer-and-native-now-playing-together)
  pairs it with a second launcher for Apple's standalone Now Playing app.

See [current build and verification status](DEVELOPMENT_STATUS.md) for feature
availability and the [changelog](CHANGELOG.md) for changes by milestone.

## When something goes wrong

- **Frozen song progress or blank media**. Swipe to the timer and back. This can
  update the displayed position. For live progress, try Apple's standalone
  **Now Playing** app on the Watch.
- **Crown volume does not respond**. Tap the timer’s volume display once or
  swipe to media and back.
- **Music keeps playing but the sound drops**. Swipe left to the media page.
  If it shows the iPhone track, raise the volume gently with the Crown. The
  iPhone’s volume buttons are another way to recover.
- **Wrist-down updates slow or stop**. **Resume**, **Start session**, or
  **Resume session** requests a session without changing class timing.

[Email support](SUPPORT.md) with the build, approximate time, symptom, and what
helped. A short description or cropped screenshot is enough. The
[known-issue guide](docs/ISSUE_TRACKER.md) tracks workarounds and open bugs.

## Build and contribute

Start with [project constraints](AGENTS.md), [current source, builds and
verification](DEVELOPMENT_STATUS.md), then [resume work by task](docs/README.md#resume-work).
The [contributor guide](CONTRIBUTING.md#which-checks-to-run) lists setup and
checks for each kind of change, including checks that run without Xcode.

Use Xcode with the watchOS 26 SDK or newer. Open `TeachingTimer.xcodeproj`,
choose **TeachingTimer** and a Watch simulator, and run. Select the newest
compatible runtime under the [Simulator policy](AGENTS.md#simulator-runtime-policy).
For your own physical Watch, configure your development team and bundle
identifiers before signing.

For clean, committed source, run the checks, Simulator builds, and unsigned
archive rehearsals together:

```sh
python3 scripts/verify-build.py work/verification-new
```

The [automation map](docs/AUTOMATION.md) distinguishes CI, interactive Simulator,
and physical tests. Browse the [documentation index](docs/README.md),
[roadmap](docs/ROADMAP.md), and [publishing gates](docs/PUBLISHING_READINESS.md)
for ongoing work.

## Privacy and license

Preferences, class timing, and bounded diagnostic journals stay in the app's
container unless you choose to share a report. Review the
[privacy policy](docs/PRIVACY.md) before sharing. Keep raw diagnostics out of
[public GitHub issues](https://github.com/qayshp/TeachingTimer/issues).

Source, tests, build configuration, documentation, and original assets are
licensed under the [Mozilla Public License 2.0](LICENSE) unless otherwise noted.
