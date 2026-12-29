# Optional iPhone companion

Issue #26 follow-up. Watch teaching has no dependency on installing the iPhone app.
The published bundle IDs are preserved. TestFlight packaging now embeds the Watch
in a real iOS support app; the Watch declares independent execution and its existing
parent identity. Local Debug/Release retain watch-only packaging.

## Optional song countdown on the prototype branch

In **Song Dial** on iPhone, open **Song countdown → Show on Watch** and
allow Apple Music access. Off is the default. Music permission alone never
switches this on. Select **On demand** for a 15-second window whenever the
bright teaching dial opens or returns, or **Continuous** to keep checking
while the dial is bright and active. Neither mode starts a class, begins
playback or changes the Crown's purpose. A class can start before music.
A reconnect within a glance uses the remaining time. It does not start
another 15 seconds. A late message can keep a new request waiting.

Play a normal-speed song in Music on the paired iPhone. Look for the music
note and estimated minutes and seconds on the dial. The final ten seconds
turn amber. Allow at least two advancing readings. A missing number means
the estimate is unavailable or its window ended. Pause, switching players,
a delayed response or a lost connection can all clear it. Return to the
dial for another on-demand window. Turning off **Show on Watch** blocks
timing on the phone immediately. An in-flight reading can take up to 1.8
seconds to age out. This does not repair the native song progress ring.

The distribution checks require a nonempty Music permission explanation
in the phone package only. Verify that explanation when testing the first
opt-in on hardware. See the [comparison procedure](../tools/song-bridge/DIAL_COMPARISON.md)
and [privacy details](PRIVACY.md#optional-song-countdown).

## Teaching guides

The [iPhone home screen](../PhoneSupport/SupportApp.swift) opens four
[offline guides](../PhoneSupport/TeachingGuides.swift). Before class covers
Always On, quiet counts and Minutes left. Teach your first class distinguishes
glancing at the seconds hand from starting a one-minute count. Music covers
a low-volume check from the teaching spot and recovery if the two volume
indicators disagree. The face guide explains the two independent shortcuts.
Reading the guides does not request a report or change Watch settings.

**Diagnostics** opens the report controls. Home shows a saved report's
preparation time and indicates when a request is pending. **Contact support**
starts a message without attaching anything. To include a report, review it
under Diagnostics and select **Email support**. Older companions, including
build 99, open directly to the report controls.

## Utility face prototype

December 25, 2026, Xcode 27.3. On a fresh iPhone 18 Pro (iOS 27.3, 24C64)
and SE 3 40 mm (watchOS 27.3, 24S308) Simulator pair, the Watch app on iPhone
added Utility with Battery and Now Playing. Its top-left picker omitted
Session Clock. Editing that slot on the simulated Watch worked. The
[manual layout](TEACHING_FACE_GUIDE.md#session-clock-and-native-now-playing-together)
survived reboot. Tapping the mat opened the timer. Tapping the bottom opened
Apple's standalone Now Playing with no track. This checks launch only.

The phone still showed Top Left as Off. Share → Save to Files omitted the
launcher. Opening the unmodified file in Files reported that the face was
unavailable on this watchOS version, including after reboot. Stock Numerals
Duo with no complications and Modular shared directly from Face Gallery
showed the same error. All four attempts decoded the file before Bridge failed
to reach the installed-app service (NSCocoaErrorDomain 4099). Apple received
the stock face, error screenshot and redacted log in FB26129273. This is
Simulator evidence only. The cause is unknown.

Keep setup manual until a paired physical test can export a privacy-reviewed
face with the intended TestFlight or App Store identity, import it and verify
both launches. [Apple's sharing guidance](https://developer.apple.com/documentation/clockkit/sharing-an-apple-watch-face)
requires valid app IDs for in-app installation, a preview and the official
button. A development build cannot establish that the app complication will
transfer. Do not bundle the incomplete Simulator export.

## Checking the iPhone home screen

Build the distribution app for iOS Simulator using the
[build guide](../CONTRIBUTING.md#build-while-editing). From the Git root run

```sh
python3 tools/companion-checks/run.py \
  --app work/PhoneDerivedData/Build/Products/TestFlight-iphonesimulator/TeachingTimerDistribution.app \
  --output work/companion-ui-new
```

The [runner](../tools/companion-checks/run.py) creates an unpaired iPhone Pro
on the newest compatible installed runtime. It accepts no device ID. It uses
a fresh output directory, builds its own Simulator-only XCTest bundle once,
and removes the phone on exit. The [three tests](../tools/companion-checks/CompanionChecks.swift)
run in English. Each result bundle must record one passing test on that phone.

1. Open all four guides, follow the nested first-class link and return twice.
   Check that Song countdown is off and unavailable on Simulator.
   Check that the report request is disabled, open connection details and
   privacy, then verify the Contact support fallback without Mail.
2. Seed a synthetic report. Verify Home and the summary, the report-specific
   email fallback and the center of the Report options row. Check that the
   export action is available. Confirm deletion and verify that Home and the
   inbox file both clear.
3. Switch to dark appearance and the largest accessibility text. Open the
   face instructions, Song countdown privacy text and Diagnostics. Review
   screenshots in the result bundles for wrapping, spacing and scroll position.

Watch checks run this separately from the archive verification on
[companion-related changes](AUTOMATION.md#maintainer-testflight-release).
If CI fails, start with `companion-ui/steps.log` in the verification artifact.
The [first hosted run](https://github.com/qayshp/TeachingTimer/actions/runs/51907171510)
timed out at 90 seconds during installation and again during cleanup, before
XCTest started. Boot and install each have a four-minute limit now. Check
each test's JSON summary and result bundle for actual test results.

On [December 29](https://github.com/qayshp/TeachingTimer/actions/runs/52620100635),
XCTest failed in `app.launch()` before the large-text assertions ran.
SpringBoard recorded the prior app exiting 138 ms after the termination
request. XCTest timed out waiting for it after 60 seconds. The first
two tests now stop the app and check for exit before the runner changes
the inbox or display settings. For a recurrence, compare the runner and
Simulator logs in the result bundle for the same process before changing
layout assertions or time limits.

A local build number of 41 is the project default. Check actual transfer,
email composition and both face launches on an authorized pair. These tests
neither pair a Watch nor send email.

## Flow

The iPhone requests a report only while Watch Connectivity reports the Watch app
reachable. The explicit phone request prepares the selected window (last 2 hours, last 24 hours, or all retained events) of filtered diagnostics on the Watch and queues the transfer. The Watch app must be open to prepare the report.
Watch Settings → Help → Send diagnostics to iPhone prepares a report from read-only
snapshots. Missing companion status is read after connectivity activation; install
changes update it. Sending queues a file, with one outstanding transfer allowed.
Queued files are protected from normal report-cache cleanup. A completed transfer
is not email delivery. The iPhone copies the temporary file before the delegate
returns and saves the latest valid report. It limits input to 2 MiB and checks
the format version, build, time window, journal sources, event count, timestamps
and required event fields against the shared Watch schema. It preserves the
original bytes for email and export.
If the saved report is inaccessible while the iPhone is locked, opening the
app after unlock retries the read. Email support uses
Apple Mail with recipient, subject, body and JSON attachment prefilled. No server
or account is added.

**Report options → Export received report…** creates a temporary file for
other apps. The [phone inbox](../TeachingTimer/DiagnosticRequest.swift)
keeps one saved report separately from up to eight protected export copies.
The app attempts to delete the temporary copy when sharing finishes or is
canceled. On launch and at later exports, it checks for inactive copies older
than 24 hours. Email support attaches the selected report directly from memory.
See [privacy and diagnostics](PRIVACY.md#sharing-is-a-separate-choice).

Received reports and Email support appear before new-request controls. Contact
support can open an email without a report; About & privacy is a secondary page.
If Mail cannot queue the email, the app tells the user. The saved report stays
available for another attempt or export. Deletion requires confirmation and checks
that the report is still the one the user selected. On Watch, Report details holds the full summary
and event previews; Connection details is a separate page.
The receipt message names **Saved report** rather than relying on above/below.
Connection activity is shown newest first on both devices, retaining the latest
20 entries in arrival order even if the wall clock changes.

## Report compatibility

[Watch and phone transport](../TeachingTimer/DiagnosticCompanion.swift)
uses `diagnostics-v2` for a phone request with a UUID. The Watch also accepts
legacy v1 requests. Transferred files still use kind `diagnostics-v1` and
schema 1. A valid late or Watch-initiated report can replace the saved report
without completing a different pending phone request. Verify both the phone
and Watch build during upgrades.

Keep [report filtering](../TeachingTimer/DiagnosticReport.swift),
[shared validation](../TeachingTimer/DiagnosticReportFormat.swift) and
[inbox checks](../Tests/DiagnosticRequestChecks.swift) aligned. Review each
new field for privacy before including it. Test using synthetic reports.

On December 12, source `03c7625` passed three local inbox checks on an
iPhone 18 Pro Simulator, iOS 27.2 (24B8117). An invalid current report
with an older report present showed no report. Removing the invalid file
allowed migration of the seven-event older report. A valid current file
then showed its one event. App sources were unchanged in `299afd3`.
This was a private storage fixture. The portable checks above exercise the
contract without recreating that UI run, WatchConnectivity or Mail delivery.

## Later physical delivery — November 12

The owner prepared a report on the Watch, sent it to the phone and emailed it
to support. Receipt and parsing were independently verified on November 13:
1,225,763 bytes, 1,628 retained events, Watch build `261112.0232.39`, source
`16a38f1d9067`. Fresh raw copies corroborate those events. This adds a successful
Watch-initiated flow on a later build to the earlier phone-requested build-32
delivery. It does not establish every startup, first-composer, interruption or
upgrade case, or independently identify the phone's installed build.
See the [incident record](VOLUME_INCIDENT_2026-11-12.md).

A further November 13 support email contains a valid 1,741-event last-day report
from Watch build `261113.1031.57`, covering all three reported classes. Receipt
and JSON parsing are verified; no fresh raw journal copies were attempted.
See the [evening incident](VOLUME_INCIDENT_2026-11-13.md). The phone's installed
build and the precise preparation path were not independently read.

## November 26 physical Mail and file export check

A separate development build on the physical Watch and iPhone received a
14-event report requested from the phone with **Last 2 hours** selected.
On the first attempt, **Email support** opened with the recipient, subject
and JSON attachment prefilled. The composer was canceled after verification.
**Export received report** staged a byte-identical copy, and the JSON appeared
in Files under **On My iPhone** after saving. This run covered the physical
companion flow on a development build. TestFlight upgrade and interruption
cases remain tracked in [#26](https://github.com/qayshp/TeachingTimer/issues/26).

## Validation gates

- Verify Watch installation and teaching without the iPhone app.
- Install/uninstall companion and observe correct status after activation.
- Exercise explicit Watch send and explicit phone request.
- Receive/parse a physical report, retry interrupted and queued transfers.
- Verify mail cancellation, absent Mail account and independently received bytes.
- Update the existing TestFlight installation and verify retained class/settings.

Apple documents that WCSession.transferFile is unsupported in Simulator:
https://developer.apple.com/documentation/watchconnectivity/wcsession/transferfile(_:metadata:)
Simulator builds and screenshots therefore cannot establish paired delivery.

## Local results — November 8

Xcode 27.2 with iOS 27.2 and watchOS 27.2: companion and Watch Simulator build
and launch passed; phone installation detection reported the paired Watch app
present. A manually seeded synthetic report exercised phone inbox restoration
UI only, not delivery. Unsigned distribution archive and structural checks passed,
including independent execution and unchanged parent/Watch bundle IDs. All 15
Swift suites and 276 Python checks passed. At that checkpoint, physical transfer, configured-Mail composition, receipt and
upgrade preservation were pending. Later physical deliveries are recorded above
and in the November 11 follow-up; general reliability gates remain open.

## Distribution commitment

Apple documents that after adding an iOS companion and publishing it to the
App Store, reverting that product to watch-only is not supported. Independent
Watch execution remains supported. This PR is not an App Store publication.
Reference: https://developer.apple.com/documentation/technotes/tn3157-updating-your-watchos-project-for-swiftui-and-widgetkit

## Maintainer TestFlight pilot — November 8

**1.0 (261108.1359.32)** from PR #29 revision `3f20c2577a828563661a173870b113a68eb32cc0`
was available to the Maintainer pilot. [Release run 42527911603](https://github.com/qayshp/TeachingTimer/actions/runs/42527911603)
verified a clean source checkout, all 15 Swift suites / 277 Python tests, ten
lifecycle launches each on watchOS 27.2 SE 3 40 mm and Ultra 4 49 mm, helper
builds and both archive paths. Signing/export and Apple processing passed;
notes, group membership and `IN_BETA_TESTING` were read back. Availability was
confirmed at 14:20:25 PST, 96.36 seconds after upload completed.

A pre-upload icon check found an alpha channel in the iPhone asset. The initial
run was cancelled before upload, the icon was converted to an opaque format,
and a regression check was added before the successful run. Only one build was
uploaded. The temporary exact-branch environment allowance was removed afterward;
only main remained allowed. At that checkpoint, PR #29 was unmerged and
physical installation, transfer, email receipt and upgrade preservation were
unverified. The later physical result is recorded below.

## Connection and mail follow-up — November 11

During the upgrade, TestFlight on the phone showed `261108.1359.32` while
the Watch About page still showed `261106.1118.29`. Both TestFlight entries
offered Open and launched on different devices. The owner reported matching
versions after reinstalling on the Watch. The cause is unknown. Check both
build labels before diagnosing reachability. Preserve data before considering
a reinstall.

A physical build-32 report reached the support mailbox through the iPhone mail
composer: valid schema-1 JSON, 58,129 bytes and 85 events. This confirms one
end-to-end delivery, not universal reliability. The initial companion request
appeared unresponsive until both apps were force closed. The first mail sheet
was gray; dismissing and preparing a fresh report recovered it.

The request previously acknowledged receipt before checking provider readiness
or queueing the file. It now replies only after preparation and a successful
queue submission, or returns an explicit failure. Queueing is not receipt or
email delivery. A 60-second UI wait expires honestly without cancelling an
already queued file. The phone disables duplicate requests while waiting.
Both apps expose their build and bounded, in-memory connection events; phone
replies include the Watch build. Connection events also go to the system log,
with codes rather than free-form errors. They are not added to exported journals.
The phone rechecks connectivity on foreground activation. The phone time-window
picker does not change Watch defaults or teaching state.

Mail presentation now uses one immutable draft containing the attachment instead
of separate presentation/payload state. This removes an empty-sheet state from
our UI; whether it eliminates the observed gray screen needs physical testing.
Simulator cannot establish file transfer or configured-Mail delivery. The new
queue helper has deterministic tests for each window, preparation failure,
transport refusal, and preparation-before-queue ordering.

## Maintainer follow-up release — November 11

**1.0 (261111.1849.33)** was available to Maintainers from source
`ee83fb446e4b2e70d79a1ce4ed522d8493fb551d`.
[Release run 43144012103](https://github.com/qayshp/TeachingTimer/actions/runs/43144012103)
passed 16 Swift suites, 277 Python tests, repository/QR/helper checks, the booted
SE 3 40 mm and Ultra 4 49 mm lifecycle matrix, and unsigned archive checks.
Signed archive/export/upload passed. Apple processing was VALID; testing notes,
Maintainer group membership and IN_BETA_TESTING were read back. Availability was
confirmed at 19:14:05 PST, approximately 97 seconds after upload completed.
After removal of the temporary branch release allowance, only main was allowed.
No physical installation or new-build delivery test was performed by the agent.
At that November 11 checkpoint, PR #29 was unmerged; it subsequently merged on
November 12. Recheck both installed version labels after updating. Use
[current status](../DEVELOPMENT_STATUS.md) for later releases and installation evidence.

## PR verification environment correction — November 12

PR run 43147024003 failed its immediate running-session relaunch on the older
Xcode 26.6 / watchOS 26.5 default runner: Start at +0.109 seconds, WatchKit error
3 at +0.266 seconds despite active/awake readiness, then persisted manual recovery.
This matches open issue #27. The second failed check was its required-result
aggregator. The release run used Xcode 27.2 / watchOS 27.2 and passed.
PR verification now uses the same xcode-27 environment as release verification;
a CI test guards that alignment and keeps real-runtime failures fatal. This
corrects toolchain drift; it does not establish a fix for issue #27 or remove
watchOS 26 deployment compatibility. Failed evidence is retained privately.
