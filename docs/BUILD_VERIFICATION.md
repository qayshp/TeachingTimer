# Build and release evidence

## Local verification

Check the [local tools and SDKs](../CONTRIBUTING.md#start-in-a-git-checkout).
Full verification needs Xcode with both the watchOS and iOS platforms,
including their Simulator SDKs. Run from the root of a clean, committed
checkout and leave it unchanged during the run.
Choose a new output directory under ignored `work/` or outside the checkout.
Creating an unignored output directory in the checkout can itself make the
source dirty. No Apple Developer account or GitHub credentials are needed.

```sh
python3 scripts/verify-build.py work/verification-new
```

This command does not install to physical devices or upload an app. The optional
Simulator smoke check installs and launches only in its disposable Simulators.
The [local check](../DEVELOPMENT_STATUS.md#december-13-fresh-checkout) illustrates
why a build number alone cannot identify the source. The Watch Simulator
build uses local ad-hoc signing. The three device archives
are unsigned. Each archive uses temporary Derived Data in its own output
directory so concurrent rehearsals cannot clean each other's build files.
Build logs stay in that directory even on failure. Verification records the
exact commit, selected Xcode path, Xcode/Swift versions and installed SDKs.
It runs repository and model/tool checks, decodes the website QR assets, builds
the Watch app and the combined iPhone/Watch Simulator target, compiles diagnostic
fixtures/helpers, executes native OCR/outline checks, and rehearses the
development, TestFlight and App Store archives. The last check verifies the
production icon names, display names, embedded Watch targets and both apps'
privacy manifests. The [automation map](AUTOMATION.md#offline-and-ci-checks)
lists the six media, timing and sharing probes. Verification compiles them
without starting playback.

Add `--simulator-smoke` to the command above to create disposable small/large
Watches on the [newest compatible installed runtime](../AGENTS.md) and exercise
fresh-process recovery, intentional Stop, saved state and real class-retirement
deadlines. On each size, XCTest taps Count to start and stop a visual-only
count at default and maximum text sizes. It checks button labels, values
and separate hit targets, then taps volume refresh during the count. The
runner verifies the journal's ordered resign and focus calls on the same
control. Actual Crown ownership remains a physical check.
See the [Watch face checks](../tools/watch-face-checks/README.md) for the
fixture. Spoken VoiceOver, paired playback, Crown volume, and tactile haptics
still require physical checks. CI also supplies `--prepare-ci-runtime` to
prepare the matching runtime on a GitHub-hosted runner. Use `--simulator-smoke`
on its own for local runs.

The early `control-outline-smoke` stage compiles the actual outline helper and
runs 18 independent synthetic cases before the slower Simulator checks. It
verifies both calibrated screen sizes, separate missing-side/blank/text/crossing
negatives, the obsolete Ultra sampling position and invalid dimensions. Each
helper invocation has a five-second deadline plus bounded termination. Both
workflows retain `control-outline-smoke/fixtures/` with PNGs, raw measurements
and results; no Simulator or physical device is used by this stage.

After compiling the Simulator tools, the `screen-text-smoke` stage runs the real
OCR helper on two harmless 324×394 synthetic images containing nine labels.
It checks exact text, corroborated fast recognition, raw confidence and normalized
centers, with a 20-second deadline per image plus bounded termination. This is
an OCR execution check. The booted Watch tests exercise Count and volume refresh through XCTest.
Swipe, menu and Lock scenarios use the separate local Device Hub workflow.

## Reading the evidence

Every step has its own log and status in `verification.json`. Failed commands
and timeouts retain partial output. The Watch Simulator build also produces
`Simulator.xcresult`. Local archive directories retain the app, symbols and
inspection report.

Report schema 2 records `revision`/`sourceDirty` before the run and
`sourceRevisionAfter`/`sourceDirtyAfter` afterward. `complete=true` requires every
requested stage to pass and the source to remain clean at the same commit.
Dirty input, edits during verification or unavailable final Git state leave the
report incomplete and fail the command, even if individual build stages passed.
On GitHub Actions, the report also binds repository ID, workflow reference/SHA,
event/ref, run ID and attempt in its `ci` metadata. A local report without that
identity is useful local evidence, but cannot substitute for trusted hosted
main-push evidence in an automatic release.

GitHub's full verification jobs use the `xcode-27` runner label and explicitly
select `/Applications/Xcode_27.2.app/Contents/Developer`. This path applies to
the hosted runner. Local runs use the selected Xcode. Both the
[Watch checks](../.github/workflows/check.yml) and
[manual TestFlight verification](../.github/workflows/testflight-release.yml)
request 14 days of retention for available logs, metadata, Simulator smoke
results and native fixtures, including on failure. Only Watch checks retain
the separate `Simulator.xcresult` build bundle. These artifacts exclude whole
application archives, signing profiles, private physical-device journals or
physical-device captures. Workflow actions are pinned to commit hashes.

For standalone probe or inspection-helper changes, Watch checks use
`--native-tools-only` for compilation, OCR and outline fixtures. Swift model
tests and changes to the booted Watch harness still run full Mac verification.
These tooling changes alone do not trigger publishing. For automatic
main-branch app candidates, the release workflow reuses the successful Watch
workflow's exact-source schema-2 report and digest-verified artifact, avoiding
the Mac matrix and unsigned archives. Repository/workflow identity, source/run
attempt, clean before/after state and every required stage must match; stale,
incomplete or failed evidence blocks publication. PR evidence is not promoted
to a main release. Manual rehearsals and publishing requests still run fresh
full verification, including the two-size booted smoke. Signed publishing still
creates and checks its own archive from the immutable source.

The November 13 read-only consumer check accepted real hosted evidence, while
the corresponding tooling-only release workflow correctly skipped app work.
An automatic app-candidate publish through reuse was not exercised by that
validation. Later [launcher releases](TESTFLIGHT_PREPARATION.md#november-13-2026--mat-and-clock-complication-release)
completed automatic exact-source reuse, signed upload and Maintainer assignment;
this does not extend the earlier validation to failed publishing attempts. See
[timing evidence, provenance and event limits](CI_EFFICIENCY.md#november-13-validation).

## Inspect a candidate artifact

Use the Watch `.app` itself or an `.xcarchive` containing it. The inspector
locates the embedded Watch app inside a distribution archive. For current
builds, require the launcher extension explicitly. For a signed App Store
candidate archive, also check the phone manifest and Watch signing.

```sh
python3 scripts/inspect-artifact.py PATH_TO_WATCH_APP_OR_ARCHIVE --require-complication
python3 scripts/inspect-artifact.py PATH_TO_SIGNED_STORE_ARCHIVE \
  --require-complication --require-companion-privacy --require-signed
```

Inspection reads the Watch build/version/revision, verifies the binary and
Watch privacy manifest, and checks matching Watch binary/dSYM UUIDs for an
archive. Omit `--require-complication` for historical builds without a launcher.
`--require-companion-privacy` needs an archive containing the iPhone app.
`--require-signed` requires a valid Watch signature and unexpired embedded
Watch profile. The [signed export checks](TESTFLIGHT_PREPARATION.md#rehearsal-and-signed-preparation)
separately verify all three payloads in the IPA.

For build 27 onward, inspection also checks for bundled privacy and license
text, website metadata and QR image files. The separate `information-qr` step
of full verification decodes the source images and compares the addresses.
Neither check tests physical camera readability or website availability.

**Unsigned structural success is not a signed release.** Even the signed gate
does not establish provisioning-device membership, entitlement eligibility,
App Store acceptance or successful installation/launch. TestFlight requires a
separate authorized signing/export/upload/validation workflow. Physical
installation remains a separate explicit action.
