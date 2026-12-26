# Working on Session Clock

## Start in a Git checkout

Run commands from the directory containing `TeachingTimer.xcodeproj`. Check
`git status --short --branch` and `git rev-parse HEAD` before building on
someone else's work. Keep unrelated edits intact. Read the
[project instructions](AGENTS.md), [verification status](DEVELOPMENT_STATUS.md)
and [roadmap](docs/ROADMAP.md) for the relevant change. A fresh checkout
needs no private captures, signing credentials or physical devices for the
checks below.

- **Repository and Python checks** run on Linux or macOS with Git, `sh`,
  Bash, Python 3.9+ and Node.js 22+ for the Safari fixture loopback tests. No third-party packages are needed for these tests. The checker reads tracked
  paths from Git, so include new files in the index before the final check.
- **Native checks** use macOS and the selected Xcode. Check `xcodebuild -version`,
  `xcodebuild -showsdks` and `swiftc --version`. The Watch app and complication
  target watchOS 26.0 and the companion targets iOS 26.0. Full verification
  needs both platforms and their Simulator SDKs. See the
  [Watch workflow](.github/workflows/check.yml) for the CI toolchain.
- **Running a Simulator** also requires an installed runtime. Check
  `xcrun simctl list runtimes` and `xcrun simctl list devices available`.
  Follow the [runtime policy](AGENTS.md) for the newest compatible runtime.
  Resolve device IDs locally. Leave historical device lists and UUIDs in
  their original records.

## Which checks to run

Start with the same lightweight checks as CI. They check tracked links and
headings, source notices and syntax, structured files and the Python tools.
Review any platform-dependent skips in the test output.

```sh
python3 scripts/check-repository.py
sh scripts/check-tools.sh
```

| Change | Additional checks |
| --- | --- |
| Guides and tester notes | Check the instructions against their source and review changed external links manually. The link checker covers local targets only. |
| GitHub workflows | Run `actionlint .github/workflows/*.yml` with the version pinned in the Watch workflow, or check the CI lint result. |
| Standalone Simulator probes or inspection helpers | Use `python3 scripts/verify-build.py work/native-new --native-tools-only` for compilation and the OCR and outline fixtures. |
| Swift, tests or app inputs | Run `sh scripts/check.sh` for standalone model and controller tests, then build the affected Simulator targets below. Register any new `Tests/*Checks.swift` suite in that script. |
| iPhone companion or its UI tests | After the phone build, run the [disposable iPhone checks](docs/OPTIONAL_COMPANION.md#checking-the-iphone-home-screen). |
| Candidate or verification workflow | Run the combined verification below. Include the booted smoke check for lifecycle, accessibility or smoke runner changes. |

**Bundled files count as app changes.** Xcode copies [the privacy policy](docs/PRIVACY.md)
and [license](LICENSE) directly. The build also runs
[the metadata script](scripts/build-metadata.sh). Preview how files route
through CI with `python3 scripts/change-impact.py --paths README.md docs/PRIVACY.md`,
substituting all changed paths.

### Build while editing

The first command builds the Watch app and complication. Also run the second
for the iPhone companion, shared code or distribution packaging. It builds the
phone app with the embedded Watch app. Neither command boots a device.

```sh
xcodebuild -project TeachingTimer.xcodeproj -scheme TeachingTimer \
  -configuration Debug -destination 'generic/platform=watchOS Simulator' \
  -derivedDataPath work/WatchDerivedData CODE_SIGN_IDENTITY=- DEVELOPMENT_TEAM= build

xcodebuild -project TeachingTimer.xcodeproj -scheme TeachingTimerTestFlight \
  -configuration TestFlight -destination 'generic/platform=iOS Simulator' \
  -derivedDataPath work/PhoneDerivedData CODE_SIGNING_ALLOWED=NO build
```

### Verify committed source

Every `verify-build.py` run needs a clean, unchanged commit and a **new** output
directory. Choose a fresh path on each attempt. The default run includes both
builds, model and tooling checks, bundled resource checks and unsigned archive
rehearsals for development, TestFlight and the App Store.

```sh
python3 scripts/verify-build.py work/verification-new
```

Append `--simulator-smoke` to that command to create, run and remove disposable
small and large Watch Simulators. Reserve `--prepare-ci-runtime` for hosted CI.
Review `verification.json` in the output directory for the revision, requested
scope, step results and `complete` flag. See the [automation map](docs/AUTOMATION.md)
and [build evidence guide](docs/BUILD_VERIFICATION.md) for coverage and limits.

## Repository layout

- [TeachingTimer](TeachingTimer/) contains the Watch app, shared diagnostic
  models and transport. [TeachingTimerComplications](TeachingTimerComplications/)
  provides the Watch face launcher. [PhoneSupport](PhoneSupport/) handles
  offline iPhone guides, diagnostics and support email.
- [Project](TeachingTimer.xcodeproj/) and [configurations](Configurations/)
  define shared targets and build settings. Keep personal Xcode state local.
- [Tests](Tests/) contains Swift suites, WatchKit doubles and Python tests.
  [Scripts](scripts/) run checks and inspect artifacts. [Tools](tools/)
  contains isolated probes and opt-in interactive runners. Prefer tests of
  behavior and failure handling over assertions about implementation details.
- The [documentation index](docs/README.md) separates maintained guides from
  dated evidence. See [local artifacts](docs/LOCAL_ARTIFACTS.md) for private
  captures, generated output and signed checkpoints.

## Preserve these boundaries

- Class scheduling, mindfulness runtime and landmark counting have separate
  state. Keep teaching independent of the optional iPhone companion.
- Use native media and Crown controls. Avoid HealthKit workarounds, custom
  media controls and Crown gestures. Preserve focus restoration after sheets
  and Now Playing, including the resign and refocus sequence on the retained
  volume control. A returned focus call cannot prove the Crown changed volume.
- Keep both wall-clock hands above controls. Use the one-second timeline
  cadence without a high-frequency sweep. Use the requested timeline date
  when drawing future Always-On frames.
- Schedule counts with absolute `ContinuousClock` deadlines and a per-run ID.
  Cancel old pulses on restart. Preserve spacing after delays and skip obsolete
  groups while keeping the visual arc monotonic and later groups active.

## Source style and compiler diagnostics

Follow [.editorconfig](.editorconfig). Use four spaces for Swift, Python and
shell source, LF line endings, a final newline and no trailing whitespace.
Keep formatting changes focused. Preserve intentional Markdown hard breaks.

The project uses Swift 5 language mode, complete concurrency checking and
warnings as errors. Keep native WatchKit session state on the controller's
main actor. Delegate callbacks carry a private immutable identity token.
Avoid declaring native sessions `Sendable`.

Xcode 27.2 can emit `Metadata extraction skipped, no AppIntents.framework
dependency found`. Session Clock has no App Intents. Keep this tool diagnostic
visible without adding an unused dependency or suppressing other warnings.

## Visual checks

For broad UI changes, start with SE 3 40 mm, then a larger Series and Ultra.
Check class setup and correction, New/End confirmation, active and silent
counts, recovery, Now Playing, Lock, and hands crossing controls and markers
at quarter-hours. Record the actual sizes, OS builds and observations.

In the `TeachingTimer` Debug scheme, use `--maximum-text`, `--accessibility-text`
or `--large-text` to exercise text sizes. Use `--show-now-playing` or
`--show-settings` to open those views. `--show-class-setup` opens a draft.
Add `--show-class-adjustments` to inspect its secondary editor. These flags
do not start a class or bypass confirmation. Normal recovery of saved state
still applies.

- For [icon changes](docs/DISTRIBUTION_METADATA.md#bundled-asset-provenance),
  regenerate beta and Debug assets with `swift scripts/render-icon.swift`.
  Check the packaged icons and the circular Watch launcher mask. Regenerate
  complication templates with `swift scripts/render-complication-glyph.swift`.
- After changing an address in [WebLinks.json](TeachingTimer/Information/WebLinks.json),
  run `swift scripts/information-qr.swift --generate TeachingTimer/Information`.
  Verify QR decoding in the combined check and inspect Settings pages and Back
  navigation in the app. Check browser handoff separately.

## Documentation maintenance

Update affected documentation **in the same change or pull request**. Keep current app
behavior in the [README](README.md), current user guidance in the relevant guides
and support steps in [SUPPORT.md](SUPPORT.md).
Update the [changelog](CHANGELOG.md) and [TestFlight notes](TestFlight/README.md)
for tester-visible changes. Notes-only edits take effect on the next release.

Record significant new verification in [development status](DEVELOPMENT_STATUS.md) and
remaining work in the [roadmap](docs/ROADMAP.md). Link to the relevant test,
commit or run and preserve dated findings with their original scope. Add new
top-level guides to the [documentation index](docs/README.md). Use relative
links and repository-root commands. Keep examples usable without private files
or a particular editor, assistant or checkout path. Explain important decisions
and unsuccessful approaches in their topic guide. Leave the next check and
its acceptance criteria. Use the [milestone review](docs/README.md#milestone-review)
for broader audits.

## Review and release

Use a pull request for outside contributions. Describe the change, reproduction
steps, checks run, results and remaining gaps. Before merging, review the diff
and verify **Required result** in Watch checks and **CodeQL result** for the
proposed revision. Confirm which jobs ran. See [issue #14](https://github.com/qayshp/TeachingTimer/issues/14)
for branch safeguard work.

**A push or merge to `main` can publish a build.** The
[release workflow](.github/workflows/testflight-release.yml) treats app inputs
and unrecognized paths as candidates for automatic signing, upload and
distribution to the internal Maintainer group after verification. Ordinary
guide and tester-note changes alone skip publishing. Confirm release scope
before merging. Use the [release procedure](docs/TESTFLIGHT_PREPARATION.md)
and [readiness checklist](docs/PUBLISHING_READINESS.md) for distribution.

Keep verification, signed export, upload, processing, tester access, external
review and actual installation distinct. Obtain explicit permission for
physical-device installation, launch and testing. Preserve the known-good
teaching checkpoint. Follow the [supervised device plan](docs/PHYSICAL_MEDIA_TEST_PLAN.md)
for paired playback, volume and Crown tests.

Each distributed build needs a unique `CURRENT_PROJECT_VERSION`. The
[automatic number](scripts/testflight_build_number.py) uses
`YYMMDD.HHmm.sequence` from the original run creation time at fixed UTC−08:00
and the GitHub run number. Reruns reuse that number. Manual releases also accept
a positive integer. The build phase records Git revision, dirty state and UTC
build time in `BuildInfo.plist`. Source exports can supply `SOURCE_REVISION`.

For public beta milestones, tag the exact signed source as `v1.0-beta.BUILD`
and publish a concise GitHub prerelease with revision, verified local export
digest, test scope and actual distribution stage. See the
[build 37 record](https://github.com/qayshp/TeachingTimer/releases/tag/v1.0-beta.37).
The public beta is retired from current guidance
([#54](https://github.com/qayshp/TeachingTimer/issues/54)); reopen it only after
public publication and expiry tracking are automated
([#53](https://github.com/qayshp/TeachingTimer/issues/53)).
Apple can repackage downloads, so the digest identifies the local export only.

## Reporting problems

Include the Watch size, OS, app build, steps, expected and observed behavior,
and whether runtime or Count was active. For blank pages or timer-page
silencing, see [interface diagnostics](docs/INTERFACE_DIAGNOSTICS.md).
Use [private support](SUPPORT.md) for sensitive details. Keep raw logs,
credentials, signing material and personal captures out of Git and public
issues. Only reviewed, anonymous Simulator images belong in `docs/images/`.

## License

Contributions use the [Mozilla Public License 2.0](LICENSE). Preserve license
notices and include `SPDX-License-Identifier: MPL-2.0` in the first ten lines of
new project source files. Verify compatibility and keep required notices for
third-party material under its original license.
