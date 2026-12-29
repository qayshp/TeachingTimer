# Session Clock

**Class pacing on your wrist.** Earlier builds are called Teaching Timer.

A clock for teaching yoga on Apple Watch. Glance at the wall-clock hands,
track the scheduled class finish, or start a one-minute visual count with
optional vibrations. Use the Digital Crown for paired-iPhone volume and swipe
to Apple's Now Playing controls.

Teaching works on the Watch without an app account. Newer builds include an
optional iPhone app for guides and diagnostic reports. There is no workout
tracking, heart-rate collection, advertising, or analytics.

**Prototype on this branch.** [Song countdown](docs/OPTIONAL_COMPANION.md#optional-song-countdown-on-the-prototype-branch)
can show estimated time left in an Apple Music song on the dial. It starts
off and needs permission on the paired iPhone. The number can disappear
during playback. [Physical comparison](tools/song-bridge/DIAL_COMPARISON.md#physical-comparison-on-december-29-2026).

<img src="docs/images/polish-2026-11-05/se3-count.png" alt="SE 3 Simulator showing the outer class perimeter, foreground clock hands and active count" width="240">

*November 5 SE 3 40 mm Simulator capture. The red icon indicates the simulator's
disconnected phone.*

## Public beta status

Public TestFlight enrollment is closed. Build 37 lacks later fixes. See [current availability](DEVELOPMENT_STATUS.md#public-beta-status).

**Interested in testing?** If you teach yoga or other fitness classes and would
like to try a future build, email [teachingtimer@qays.net](mailto:teachingtimer@qays.net).
Tell us which Apple Watch you use. Please try volume controls outside class first.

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
- The [optional iPhone app](docs/OPTIONAL_COMPANION.md) has offline guides for
  setup, pacing a class, music and watch face shortcuts. Open **Diagnostics**
  to request a Watch report or review one sent from **Settings → Help →
  Send diagnostics to iPhone**. **Email support** prepares a draft.
  [Sharing steps](SUPPORT.md#optional-iphone-diagnostics-companion).
- The **Session Clock** complication opens the app from your watch face.
  The [Utility setup](docs/TEACHING_FACE_GUIDE.md#session-clock-and-native-now-playing-together)
  pairs it with a second launcher for Apple's standalone Now Playing app.

See [current build and verification status](DEVELOPMENT_STATUS.md) for feature
availability and the [changelog](CHANGELOG.md) for changes by milestone.

## When something goes wrong

- **Frozen song progress or blank media**. Swipe to the timer and back. This can
  update the displayed position. For live progress, try Apple's standalone
  **Now Playing** app on the Watch.
- **Crown volume does not respond**. Tap the timer’s volume display once or
  swipe to media and back.
- **Music keeps playing but the sound drops**. Stop turning the Crown.
  Either Watch page can show an old level. Check the active output on the
  iPhone and raise the volume gradually there.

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
