# Privacy and diagnostics

This policy also covers earlier versions named Teaching Timer. The name change does not change how reports are handled.

Session Clock has no developer-operated account service, advertising or analytics
SDK. The app does not automatically upload its journals to the developer. It does
not request location, contacts, microphone, camera or HealthKit data. Apple's
native media controls communicate with system media services and the paired
phone; Apple may separately collect system diagnostics under your Apple settings.

## Optional song countdown

In the Song Dial prototype, **Show on Watch** starts off. If you enable it
and allow Apple Music access, the iPhone checks playback on Watch requests,
including when the companion is in the background. The paired apps exchange
the mode, a random per-launch request identifier and sequence, playback and
app state, and timing values. Checks compare the queue entry locally.
The feature sends no title, artwork, queue identity, audio or volume data.

The iPhone saves the mode. Turn **Show on Watch** off to remove that choice
and stop sharing timing. You can revoke Music access in iPhone Settings.
Song timing is excluded from support reports. The separately signed study
build also keeps a local Watch cache of up to 4,096 request and lifecycle
events, including elapsed time, mode and result codes. It replaces this
file at launch and omits song position, duration and identifying information.

## What stays on the Watch

- Current class timing: exact initial Start, scheduled start, duration and end.
- Session recovery intent, preferences and the most recent count result.
- Three diagnostic journals: session/app events, interface/focus events and
  count scheduling/submission events. These contain timestamps, generated run
  identifiers, app/OS versions, lifecycle state and errors. They can reveal
  when you taught or interacted with the app. They do not record song titles,
  audio content, actual audible volume, heart rate or pose sequences.
- If a saved class or recovery value is unreadable, one recovery copy per store
  is preserved locally. It is separate from the rolling journals.
- An unreadable journal may be preserved byte-for-byte in a separate recovery
  file before a new journal is started. These files are not pruned by the
  journal age or event limits. Repeated recoveries can create multiple copies;
  they remain until separately removed or the app's local container is deleted.

Journals are bounded to seven days as new events are written, and also capped at
10,000 session events, 10,000 interface events and 20,000 landmark events. Heavy
use can reach a cap sooner. This is not a promise of a background deletion at an
exact deadline. Class preferences and unreadable-value backups have separate
lifetimes. End class clears current class timing; it does not erase diagnostics.
Removing the app removes its local container; previously exported copies and
system/backup copies are outside that operation.

Connection diagnostics show recent activation, reachability, request and transfer
events on each device. These bounded in-memory events also go to Apple’s local
system log. They are not added to exported reports; no automatic support upload
is performed.

## Sharing is a separate choice

**Settings → Help → Send diagnostics to iPhone** prepares a filtered report.
The iPhone support app is optional; teaching remains independent on the Watch.
While the Watch app is open, you can request the last 2 hours, last 24 hours
or all retained events from your iPhone. You can also preview up to 20 recent events per
journal and send a selected interval from Watch Help. The phone shows a summary
with the preparation time, time window, event count and Watch build. Watch Connectivity transfers the report
to the paired iPhone. No developer server receives it. The iPhone saves the
latest report locally and excludes it from backup. It stays there until you
replace it, delete it in the app or remove the app.

**Email support** opens a mail composer with our address and the report attached.
You review and send the email. This requires a configured Apple Mail account.
You can also use **Export received report…** to share with another app.
Transferring a report to the phone or opening an email does not send it to us.

The report includes app/build/OS versions, exact event timestamps, class/session
and interface state, count timing and selected error codes. Generated run IDs
are replaced with report-local labels. Unknown events and fields, free-form
errors, raw system uptime, saved preference files and unreadable recovery copies
are omitted. Allowed event fields can include configuration summaries such as
class duration and whether count vibrations were enabled. Reports can still
reveal usage and teaching times; they are not anonymous. Missing or unreadable
history and omitted fields are disclosed.
The report is limited to 2 MiB; an oversized selection is rejected rather than
silently shortened. No system logs, audio or other apps' data are collected.

The Watch caches up to eight prepared reports (16 MiB total), excluded from
backup. When you prepare another report, it removes files older than 24 hours
unless the current view or a pending transfer still needs them.

On iPhone, **Export received report…** creates a protected temporary copy.
The app allows up to eight such copies and tries to delete each one when
sharing finishes or you cancel. On launch and before later exports, the app
checks for unused copies older than 24 hours and tries to remove them.

Cleanup depends on later use of the app. The system may clear temporary files
sooner. Deleting a saved report does not remove the original Watch journals
or copies already shared with another app or recipient.

Developer-tool copying to a trusted Mac was separately verified for the
maintainer's TestFlight build on a developer-enabled Watch; ordinary testers
are not expected to use that route.

Before sharing, inspect and minimize the data. GitHub issues are public: use
cropped screenshots and sanitized excerpts. Arrange a private route with the
maintainer for larger captures. Sending diagnostics to Apple through Feedback
Assistant is a separate action, not an automatic app feature. Copies already
sent to Apple or a recipient follow that recipient's handling policies.

Tap the upper-left gear, then **Settings → Privacy → Full policy on Watch**,
to read this complete policy offline. Help, About and the complete MPL license
are also readable on the Watch.
Website destinations show an address and a QR code for a phone camera. Visiting
GitHub or Mozilla is subject to those websites' policies; no journals or other
app data are included in these addresses or QR codes.

## Private support

Email [teachingtimer@qays.net](mailto:teachingtimer@qays.net) with a short
description; no logs are needed to start. The maintainer receives the sender
address, message and any attachments you choose to send in an iCloud Mail inbox.
These support messages are separate from the Watch's rolling journals and are
kept while needed to handle the request. You can ask about removing a report by
emailing the same address; copies already shared with another recipient or
retained in backups may have separate lifetimes.

Share only necessary details. The maintainer will ask before forwarding raw
private evidence to Apple or another party. Opening email support does not establish attachment delivery. In the Watch app,
**Settings → Help → Contact support** shows the address and QR code for the
reporting steps. The [public issue form](https://github.com/qayshp/TeachingTimer/issues/new/choose)
remains available for sanitized descriptions.
