# Apple feedback status

This page records submitted reports and dated status checks. Raw device logs,
identifiers and private evidence packages stay outside Git.

## December 29 portable progress reproduction

Feedback Assistant showed the December 29, 2026 reply and one
`WatchProgress.zip` attachment on **FB25379883** after reopening the report.
The status remained Open. On an unpaired watchOS 27.3 Simulator, the
standalone ring advanced on either side of a 23-second embedded stall.
Changing the rate from 1× to 1.5× without seeking moved the embedded
ring backward from 33° to 18°. This narrows the [timing question](../tools/media-lab/RESULTS.md).
Apple has not confirmed a cause.

Regenerate the [source package](../tools/progress-reproducer/README.md)
from a full clone and match the documented SHA-256 before comparing
revisions. The reviewed ZIP contained source and instructions only.

## December 29 companion volume sample verification

The [Volume Focus exporter](../tools/volume-focus-reproducer/README.md)
rebuilds the December 19 Xcode project prepared for Apple Developer Support for
**FB25747428**. On December 29 we verified the eight files against the
reviewed ZIP and built them unsigned. The observed [zero request](#december-2-airplay-volume-follow-ups)
came from the teaching app. Reproduction in this reduced project remains
unconfirmed. Keep correspondence, private logs and signed builds out of Git.

## December 26–27 developer connection status

Feedback Assistant showed **Open** for **FB25329139** on December 26, 2026,
and again on December 27. The [November 27 check](#november-27-watch-developer-connection-reply)
still showed **Investigation complete - Unable to diagnose with current
information**. The December 24 check only verified the list entry for this
report. The transition date and whether Apple resumed investigating are unknown.

Apple's latest message remains the November 16 reminder. The November 27
maintainer reply is newer, even though the reminder appears above it. There
is no new request. [Issue #5](https://github.com/qayshp/TeachingTimer/issues/5)
stays open for a coordinated capture on recurrence. The December 10 request
for [FB25850088](#december-10-developer-image-request) concerns a separate
mounted-image metadata failure.

**Logging coverage.** A December 27 review of archived profile events found
the following removal dates for profiles installed November 27 (Pacific time).

| Device | Profile | Recorded removal |
| --- | --- | --- |
| Watch | WatchOS Logging Profile | November 30 |
| iPhone | CoreDevice Host Logging | December 4 |
| Watch | CoreDevice Host Logging | December 11 |

Both CoreDevice profiles had December 4 removal dates scheduled. The December 10
Watch capture still listed CoreDevice. Neither device's December 18 inventory
contained these profiles. Removal records cannot establish precisely when
enhanced logging stopped or rule out a later installation. On December 27,
the Mac's Device Management pane showed no installed profiles.

Before a planned reproduction, [check current profile coverage](WATCH_LOG_COLLECTION.md#capture-another-developer-tunnel-failure-for-apple).
For a live failure, capture immediately, even if coverage is uncertain.

## December 19 review of companion volume timing

Reanalysis of existing physical captures for [#3](https://github.com/qayshp/TeachingTimer/issues/3)
and **FB25747428**. These are additional observations from the incidents below,
not additional reported drops. All times PST. A Watch-side `Endpoint.volume`
result for the paired iPhone does not establish a fresh phone read. The same
companion identifier can span several outputs. Compare both endpoint and route.

- **December 4, USB, build `261130.1109.76`** (`bc111bb`). Watch `mediaremoted`
  recorded 12.5% then 58.85% on USB a millisecond apart at 18:47:52.
  By 18:48:29.898 it logged 100% for USB and the iPhone endpoint.
  The timer's endpoint query returned 12.5% at 18:52:15.061. Embedded Now
  Playing got 100% at 19:10:37.991. The timer then requested 12.6125% at
  19:10:42.073 in the [first evening drop](#december-4-usb-c-volume-drops).
  This strengthens the link to an earlier reading, but cannot identify the
  value used for the Crown calculation.
- **December 4, after USB disconnected.** At 19:52:53.930 the iPhone changed
  from the built-in receiver to speaker and reported 12.5%. Phone transport
  logs show MediaRemote traffic waiting for the peer to wake. The Watch
  logged a wrist raise and the app journal recorded automatic media refresh.
  Embedded Now Playing got 100% at 19:52:58.140. At 19:52:58.465 the Watch
  logged receipt of two volume messages matched by ID to phone sends, 325 ms
  **after** the query result on the same Watch clock. Watch `mediaremoted`
  logged 12.5% then. Both client processes logged 12.5% by 19:52:59.051.
  Message payloads were redacted. The input overlapped a Crown tap and
  app exit, so it cannot establish another failed adjustment.
- **December 18, USB, build `261212.1432.88`** (`299afd3`). The order was
  reversed. Watch `mediaremoted` logged 55.2625% for USB and the iPhone
  endpoint at 19:54:04.210, **3.352 seconds before** the embedded service
  got 100% for that endpoint. No intervening endpoint change was found.
  The Watch already logged 61.3% on USB at 19:54:14.045. When Music switched
  to the built-in speaker at 19:55:54.589, both volume models logged 61.3%
  then 100% in the new output context. This cannot establish a delayed USB
  update or a route-change fix.

Delayed delivery could explain the post-USB query. It does not explain all
the discrepancies after the Watch already had the correct level. The links
between client state, the Crown baseline and the earlier zero commands remain
open. [Next supervised comparison](PHYSICAL_MEDIA_TEST_PLAN.md#volume-reads-around-wake).

## December 18 reversed volume recovery

On physical Watch build **1.0 (261212.1432.88)** (`299afd3`), watchOS 27.2.1
and iOS 27.3, **the timer restored volume twice when embedded Now Playing
could not**. This reverses the usual recovery in [#3](https://github.com/qayshp/TeachingTimer/issues/3).
Playback was Apple Music over USB-C during the third class of the day.

The teacher reported an unexpected reduction around 19:52 PST. Timer writes
stepped down from a preceding iPhone level of 74.35% to 44.99%. The intended
direction and amount are unknown. This sequence shows no zero or abrupt reset.

| PST | Watch evidence | iPhone Music software volume |
| --- | --- | --- |
| 19:53:55 | Embedded Now Playing queried the endpoint and received 100% | Last recorded 44.99% |
| 19:54:03–04 | Timer increased volume | Confirmed 55.26% |
| 19:54:07 | Embedded Now Playing again received 100% | Last recorded 55.26% |
| 19:54:12–14 | Timer increased volume again | Confirmed 61.30% |

The phone comparisons for the two queries use preceding readings, not simultaneous
samples. Both visits to `NanoNowPlayingViewService` recorded Crown input with
the same subtype as the successful timer increases. No corresponding volume
writes from that service were found. A stale reading could explain an apparent
ceiling. The logs do not establish the adjustment baseline, a shared cause
with earlier drops or a role for AirPods used between classes.

The teacher deliberately adjusted volume between screenshots after the incident.
The timer indicators had faded to gray by capture (19:54:06 and :15). The
embedded indicator was full and green at :10. These are different moments.
The December 19 reply to **FB25747428** was verified with all three screenshots
and a redacted paired log excerpt. Full archives remain private.

## December 10 timer Crown nonresponse

The same native control in Beta `261130.1109.76` issued volume writes in the
morning. During the afternoon class, Crown events reached the timer window
even after refresh taps. No timer volume writes appeared. Two zero readings
had no matching zero write on the phone. The embedded Now Playing page read
78.9% shortly after the final screenshot and changed the same USB output.
[Issue #2](https://github.com/qayshp/TeachingTimer/issues/2) records the verified
**FB25329167** reply with three screenshots and two redacted excerpts.
The [subsequent refresh change](VOLUME_CONTROL_RECOVERY.md#retained-control-after-refresh--december-11)
still needs an on-device check.

## December 10 developer-image request

**FB25850088** tracks the Watch mounted-image metadata failure, separately
from tunnel negotiation in **FB25329139**. The December 3 journal copy returned
`12040 → 12044 → 12018 → -402653180` at 9:28 p.m. PST. The earlier Watch
capture predates that failure. The December 10 timeouts lacked this error chain.

Apple requested another reproduction with CoreDevice Framework logging,
the exact time and an immediate `devicectl diagnose` including the Mac and
affected devices. The November 27 phone and Watch profiles had scheduled
removal dates of December 4. Verify current coverage on all three devices
before a planned reproduction. Follow the [capture procedure](WATCH_LOG_COLLECTION.md#capture-another-developer-tunnel-failure-for-apple).

## December 4 USB-C volume drops

Three incidents occurred during Apple Music playback over USB-C. At 2:08 p.m.
PST, matched Watch and iPhone logs show the native timer control sent zero and
the phone applied it from about 79%. Embedded Now Playing restored volume on
the same output. At 7:10 p.m., the timer took the output from 100% to 12.6%
and brought it back only to 23.2% before Now Playing raised it to 96.5%.
At 7:49 p.m., the timer took the output from 91.1% to 22.3%, dipped to 17.7%,
then recovered to 73.8% while the timer page stayed selected.

The Watch journal records the same timer control identity across the incidents.
The evening commands started near an earlier timer model reading and an earlier
timer command, respectively. That supports a stale adjustment baseline. The
logs do not locate that baseline or explain the afternoon zero. The December 4
follow-up and both redacted log excerpts were sent to **FB25747428** and
verified in Feedback Assistant. The original diagnostics are retained privately.
[Issue #3](https://github.com/qayshp/TeachingTimer/issues/3)

A 7:45 p.m. timer screenshot shows a roughly quarter-filled arc. The phone
last reported 91.1% about 13 seconds earlier, with no logged change in between.
The readings were not simultaneous. The arc cannot establish an exact numeric
value or which baseline the next Crown turn used.

## December 3 USB-C recovery

After several hours in the background, Beta `261130.1109.76` refocused the
morning's volume control. The native framework briefly reported volume
unavailable, then returned to 100%. At 4:35 p.m. PST a timer request set
the phone's USB volume to zero. The request identifiers match across devices.
No further timer request appeared before the swipe. The embedded Now Playing
service then sent 31 matched commands, raising volume to 84.8%. A correct
reading before the drop still leaves the adjustment baseline unknown.
[Issue #3](https://github.com/qayshp/TeachingTimer/issues/3) · **FB25747428**

## December 2: AirPlay volume follow-ups

In the earlier December 2 run, the first upward timer Crown turn after a
return from Apple's standalone Now Playing issued an absolute zero-volume
request. Matching Watch and iPhone message identifiers tie the request to the
existing AirPlay endpoint dropping from 0.167244 to 0 while playback continued.
The paired log excerpts were posted to **FB25747428** and verified in Feedback
Assistant. [Issue #3](https://github.com/qayshp/TeachingTimer/issues/3)

A second physical comparison held the song, Apple TV and AirPlay starting
level near 24%. The run that used the timer on the quiet iPhone speaker ended
with an empty AirPlay slider after the first upward turn on reopening. The
maintainer had lowered their wrist and returned to Now Playing before that
turn. The other run raised the level to 30%. Screenshots and Watch journals
document the repeat. The system captures stalled at authorization, leaving
the repeat's native command path unobserved. The result and its limits were
sent to **FB25747428** in a verified text-only reply.
[Matched-level comparison](PHYSICAL_MEDIA_TEST_PLAN.md#matched-airplay-level-repeat)

## December 2 Watch-local progress comparison

The [Watch-local comparison](MEDIA_PROGRESS_INCIDENT_2026-11-19.md#december-2-follow-up-with-watch-local-playback)
reproduced stalled progress in a bare embedded view while standalone Now
Playing advanced. [Issue #8](https://github.com/qayshp/TeachingTimer/issues/8)
records verification of the reply and four screenshots in **FB25379883**.

## December 2: macOS authorization dialog hang

**FB25827309** tracks the administrator dialog that became unresponsive
during device diagnostic collection. On macOS 27.2.1 (26B131) with Xcode 27.2,
two `devicectl device sysdiagnose` calls spawned separate
`/usr/bin/sudo -- /usr/bin/true` preflight checks about two seconds apart.
Both entered authentication in the same `SecurityAgent` process. Stopping the
collection requests left the dialog visible. Stopping the unresponsive agent
cleared the dialog. Neither request produced a device archive.

The live parent-process finding was sent in a verified text-only reply. The
process record, authorization logs and hang sample remain private. Why the
dialog stopped responding remains unknown. **FB25329139** tracks the separate
Watch developer-connection failure.
[Diagnostic collection notes](WATCH_LOG_COLLECTION.md#macos-authorization-during-device-capture)

## November 27: Watch developer connection reply

A verified text-only reply to **FB25329139** records a November 26 remote
installation disconnect on Xcode 27.2 (27B52) and watchOS 27.2.1. The first
install failed with CoreDevice 3002 / IXRemoteErrorDomain 6 and the same signed
app installed on the same Watch 26 seconds later. This occurred during
installation. The original 4000/1001 failure occurred during tunnel negotiation.
Whether the failures share a cause is unknown.

Feedback Assistant still displayed **Investigation complete - Unable to
diagnose with current information** after the reply. CoreDevice logging was
verified on the Mac, iPhone and Watch, and the separate WatchOS Logging Profile
was verified on the Watch. A timestamp-matched Mac/Watch/iPhone capture is
pending. [Capture procedure](WATCH_LOG_COLLECTION.md#capture-another-developer-tunnel-failure-for-apple)

## November 26 volume drop on the 1.0 candidate

**FB25747428** was filed for intermittent timer-volume drops and recovery in
Now Playing. The submitted text and both attachments were verified in Feedback
Assistant. Apple received a selected Watch/iPhone event excerpt and the Watch
sysdiagnose. The matching iPhone sysdiagnose was retained locally.

The recurrence was on Watch build **1.0 (261120.0102.67)** during wired USB-C
playback in Apple Music. The same Watch process and recorded timer control
identity had served an earlier class with AirPlay. After Now Playing raised the
phone to approximately 61%, the first timer request on returning to the timer
put it back at about 23%, close to the timer's previous 22% setting. The paired
captures support a stale timer volume value. The lowest retained timer request
that afternoon was about 17.5%. The [November 13 capture](VOLUME_INCIDENT_2026-11-13.md)
separately establishes a literal zero request and hardware mute.

The report asks how the native timer control retains a volume value across page
changes and which logging might identify the cause. The source of the stale
value remains unverified. The [volume-host experiment](https://github.com/qayshp/TeachingTimer/pull/33)
responded immediately on the iPhone speaker in one supervised trial. Its A/B
comparison on the original USB-C adapter is pending. See [issue #3](https://github.com/qayshp/TeachingTimer/issues/3).

Two text-only follow-ups were verified in Feedback Assistant:

- On November 26 the iPhone reported 17.2% on speaker before switching to
  USB-C, where it reported 65.0%. The Watch timer then read the earlier 17.2%
  and its first recorded request changed the active USB-C output to 17.5%.
  When the phone returned to its speaker, it reported 17.2% again. This
  supports the hypothesis that the native control reused an earlier route's
  volume. The logs leave the source of that value open.
- The November 13 and 26 incidents involved different physical adapters with
  the same Core Audio identifier. Public Linux records show the same serial
  for the AB13X model. Apple documents volume and mute restoration by device
  identifier, so the adapters could share saved settings. Whether that
  contributed to the drops remains unknown. [Linux driver commit](https://github.com/torvalds/linux/commit/ac656d7d7c70f7c352c7652bc2bb0c1c8c2dde08) · [Public boot log](https://github.com/raspberrypi/linux/issues/6953) · [Apple TN3190](https://developer.apple.com/documentation/technotes/tn3190-usb-audio-device-design-considerations#Device-Naming).

A December 19 recheck found a further distinction in the November 26 logs.
At 14:36:08.984 the timer process logged 17.2%. At 14:36:09.691 the embedded
service logged 65.0%, matching the preceding USB reading. These are separate
process model values, not simultaneous screenshots or endpoint query results.

Three later classes with Apple Music and USB-C were trouble-free according to
the owner. The third included normal Crown adjustments after intervening
YouTube Music playback on the phone speaker and AirPods. The controlled A/B on
the affected adapter remains open.

## November 21: Watch developer connection follow-up

**FB25329139** displays **Investigation complete - Unable to diagnose with
current information**. On October 28 Apple requested `xcrun devicectl diagnose`
immediately after a reproduction, ideally with the CoreDevice logging profile.
Apple asked for the Mac and relevant-device sysdiagnoses, with any missing
captures attached separately. Its November 16 follow-up gave two weeks to
respond and directed reporters to file a new report if the problem persists
after closure.

The original attachments already show a `CoreDeviceError` 4000 /
`RemotePairingError` 1001 failure, then success on retry under the same observed
conditions. The next useful evidence is a fresh failure and timestamp-matched
host and device captures. Use the [capture procedure](WATCH_LOG_COLLECTION.md#capture-another-developer-tunnel-failure-for-apple)
and reference FB25329139 in a new report if needed. The November 13 developer
image metadata error is a separate symptom. The November 21 inspection made no
submission or device capture. [Project issue](https://github.com/qayshp/TeachingTimer/issues/5)

## November 19–20 song-progress follow-up

Feedback Assistant confirmed the evidence upload to **FB25379883** at 23:48 PST on November 19. The nine Watch/iPhone screen pairs compare Teaching Timer, a bare `NowPlayingView`, Apple’s workout sample and the standalone Now Playing app. The report also received the validated 159 MB Watch sysdiagnose at 00:01 PST on November 20. The internal cause remains open. [Physical comparison and reproduction procedure](MEDIA_PROGRESS_INCIDENT_2026-11-19.md).

## November 13 silencing evidence

The [new physical incident](VOLUME_INCIDENT_2026-11-13.md) now has matched,
validated Watch and phone sysdiagnoses. Crown-associated input and a native
control action in TeachingTimer issue zero at 19:04:27 PST; the phone applies it
to its USB output. Native Now Playing supplies the recovery increases at
19:04:32–34. The native model had previously read 0.625, and the same retained
timer control later sends normal nonzero changes.

This is sufficient to report an **intermittent suspected native-control value
jump**, with exact times, build/source and capture provenance. It is not proof
of a particular framework defect. Crown direction/delta, ring appearance and a
deterministic trigger remain missing and must be explicit. Apple specifically
recommends [diagnostic logs for bugs without reliable reproduction](https://developer.apple.com/news/?id=vvrgkboh).

A concise draft and focused source/log package were prepared privately beside
the original captures. Submission followed on November 26 as FB25747428.
FB25329167 remains the separate focus-regression report. Shared causation is
unverified.

**November 6 project resolution:** GitHub [issue #4](https://github.com/qayshp/TeachingTimer/issues/4)
is closed as fixed by builds 33–34, supported by the reproduced mechanisms,
passing follow-up recordings and no recent owner-observed physical recurrence.
This does not change FB25329087's last inspected status below or imply that its
prepared follow-up was sent. See the [resolution](ALWAYS_ON_HAND_TRANSITION.md#resolution--november-6).

The subsequent [November 6 issue review](ISSUE_REVIEW_2026-11-06.md) also resolves
GitHub #1 (blank media) and #2 (Crown focus) using the app corrections and
follow-up evidence. FB25305069 and FB25329167 retain their separate last-inspected
statuses below. No Apple messages were sent. A new hosted awake-runtime rejection
is tracked as GitHub #27, without a new Apple report or established root cause.

## November 5 status snapshot

| Report | Scope | Displayed resolution |
| --- | --- | --- |
| **FB25379883** | Frozen native song progress | Open |
| **FB25294079** | Paired Simulator media discovery/control | Open |
| **FB25305069** | Blank embedded native media | Open |
| **FB25347535** | Device Hub Lock documentation | Open |
| **FB25329167** | Native companion-volume Crown focus | Open |
| **FB25329087** | Always-On seconds-hand backstep | Open |
| **FB25329139** | Watch developer connection failures | Investigation complete - Unable to diagnose with current information |

The six Open reports' visible author/date lists contain the existing maintainer
messages; no new technical Apple reply was found. The connection report shows
an **Apple Feedback** message dated **October 28, 2026 at 15:28**, as displayed.
That establishes the message's displayed time, not when its resolution changed.
The November 5 Requests mailbox contains this connection report; no new technical
reply was found in the other six reports after refreshing Feedback Assistant.

The existing Apple request asks for a fresh reproduction, ideally using the
[CoreDevice logging profile](https://developer.apple.com/bug-reporting/profiles-and-logs/?name=CoreDevice),
then `xcrun devicectl diagnose`. Its output should include host and relevant-device
sysdiagnoses; collect missing captures separately. This is an older request
rechecked during today's inspection, not a new response or a completed collection.

No report, follow-up, attachment, new request or device action was made during
this Feedback Assistant inspection. Private UI text captures are retained under
the active review worktree's `work/review-2026-11-05/apple-status/`.

Useful follow-ups remain prepared or newly identified, not submitted by this review:

- **FB25329087:** send the exact-Date precision and fixed-anchor comparisons
  described below, retaining the distinction from physical validation.
- **FB25379883:** add the supervised Beta 35 comparison with standalone Now
  Playing and the recurrence on TestFlight `261104.1939.6` after timeline isolation.
- **FB25305069 / volume-silencing draft:** preserve the maintainer's November 5
  correction that neither blank media nor unexpected silencing has recurred
  since recent changes. That is mitigation evidence, not a root-cause diagnosis.
- **FB25329139:** the missing coordinated host/device capture requires a fresh
  connection failure and relevant physical devices; no substitute capture was
  attempted during the Simulator review.

The subsequent [exact-Date clock investigation](ALWAYS_ON_HAND_TRANSITION.md#november-2-exact-date-precision-diagnosis)
found context Dates one representable step below whole-second boundaries;
Calendar correctly selects the preceding second, while Unix conversion hides
the difference. This narrows the local explanation without establishing a
compositor defect or the cause of every physical report. Build 33's bounded
normalized probe corrected the exercised inputs with no measured backward tick;
build 34 also fixed the moving schedule anchor. Later results support the
project resolution above. The evidence and follow-up draft are local and have
**not been sent** to FB25329087.

## October 26–28 reporting history

| Report | Scope | October 26 action |
| --- | --- | --- |
| **FB25329087** | Seconds hand moves backward across Always-On transitions | Filed with standalone TimelineView probe, recordings, frame analysis, and comparisons. |
| **FB25329139** | Intermittent Watch developer-tunnel failure | Filed with failed/successful installs of the same build, launch verification, and collection history. |
| **FB25329167** | Native companion volume control loses Crown response after widget replacement | Filed with build-12/build-13 source comparisons, Simulator captures, and focused physical logs. |
| **FB25305069** | Embedded native Now Playing remains black after service loss | Updated with view-only recovery trials, automatic refresh, physical observations, and the separate zero-volume event's ordering. |
| **FB25294079** | Paired Simulator cannot discover/control iPhone media | Updated with the bounded Watch-local experiment and the outstanding Simulator-support question. |
| **FB25747428**, then a draft | Unexpected silencing during native volume adjustment | Saved in Feedback Assistant with the October 23 timeline and focused Watch/iPhone excerpts. Filed on November 26 with updated evidence. |

Project follow-up is tracked in [public GitHub issues](ISSUE_TRACKER.md).
No new Apple submission is implied by creating those issues.

On October 28, [FB25305069 received the recovery comparison](APPLE_MEDIA_UPDATE_2026-10-28.md),
including delayed captures and failed recovery candidates. Submission/read-back
and attachment upload completed. The connection report now reads “Investigation complete - Unable to diagnose
with current information”; no change timestamp was established. The other four
submitted reports remain Open, with no new technical reply found.
At 01:04 PDT a correction was submitted: the nine delayed captures actually
contain Not Playing, so the delayed-blank and variant-ranking claims should
be disregarded. Physical incidents remain reported and unresolved.

## Remaining evidence gaps

- **Seconds hand:** the uncorrected minimal probe reproduced in Simulator;
  the physical symptom was similar, but that probe was not tested on hardware.
  The app issue is now resolved; a fresh physical transition-time diagnostic
  would be useful if it recurs. The November 2 watchOS 27.2 comparison is
  complete locally but has not been submitted; see
  [transition investigation](ALWAYS_ON_HAND_TRANSITION.md).
- **Connection:** the Watch was already unlocked, fully awake, and on top of the
  laptop during the October 26 failure. The same build 16 installed on retry,
  with no restart, re-pairing, trust prompt, or settings change. The command
  timeout changed from 120 to 90 seconds; that is not a diagnosed remedy.
  A capture matched to the next failure is still needed. The November 27
  reply and verified logging setup are recorded above.
  See [collection history](WATCH_LOG_COLLECTION.md).
- **Volume focus:** retaining the widget avoided the controlled Simulator
  regression. A [volume-only sample](../tools/native-volume-probe/README.md)
  exists for Simulator. A matched hardware comparison and validation of the
  [retained tap](VOLUME_CONTROL_RECOVERY.md#retained-control-after-refresh--december-11)
  remain open. Ring feedback does not prove paired-iPhone audio response,
  Crown ownership, or a silencing fix. See [focus comparison](SIMULATOR_VOLUME_FOCUS.md).
- **Black media:** original October 24 black/recovery frames are confirmed by
  the image audit; later comparison rankings were withdrawn.
  Current refresh is preventive, not blank-view detection. Two successful
  physical classes do not prove resolution. Capture any recurrence and compare
  standalone Now Playing when practical. See [service recovery](NOW_PLAYING_SERVICE_RECOVERY.md).
- **Simulator discovery:** a known-working paired-media baseline or Apple
  guidance is still needed. The unsuccessful Watch-local test does not prove
  the same cause and cannot validate physical volume behavior.
- **Silencing:** the [October 23 incident](MEDIA_INCIDENT_2026-10-23.md) leaves
  the relationship between the black screenshot and volume drop unresolved.
  The [December 2 evidence](#december-2-airplay-volume-follow-ups) establishes
  a matched absolute zero request in one AirPlay trial and a visible drop in
  the matched-level repeat. The internal volume baseline, command path for
  the repeat and reliably repeatable trigger remain open.

The October 26 reporting work changed documentation only; the submissions did
not change the installed app or device settings. See the
[current project status](../DEVELOPMENT_STATUS.md) for subsequent source/tooling work.

## October 28 roadmap follow-through

- Filed **FB25347535**, “Document Device Hub Lock for Watch Always-On testing,”
  under Developer Tools & Resources → Developer Documentation. Submission and
  the new ID were verified at 02:13 PDT. It quotes the current instruction,
  links both official articles, describes Simulator luminance observations and
  asks Apple to clarify the supported action/limits. The evidence was included in the text and links. An attachment-button attempt
  failed in Feedback Assistant; no attachment was submitted or claimed.
- Cross-referenced it from **FB24696786** and closed that original control-
  availability report at Apple's September 22 request. This closure does not
  claim that the new documentation issue is fixed.
- Updated **FB25305069** at 02:16 PDT after the
  [original-image audit](MEDIA_IMAGE_AUDIT.md): four October 24 black captures
  are confirmed, their recovery images contain native controls, and the later
  comparison's delayed-blank/ranking claims remain withdrawn. One fresh build-21
  sequence rendered Not Playing in all six captures and passed five lifecycle
  checks. That is a bounded success, not physical resolution.
- **FB25329139** read “Investigation complete - Unable to diagnose
  with current information” on October 28. See the
  [December status check](#december-2627-developer-connection-status).

The other active reports have no new technical Apple reply at the last refresh.
A check of report status is not a claim that Apple has accepted a diagnosis.
Private submission/read-back evidence stays under
`work/support/2026-10-28-next-pass/apple/`. Reports used the maintainer's requested
writing-style workflow. Neither a physical Watch nor iPhone was queried or changed.

## October 30 paired-Simulator follow-up

Sent a concise follow-up to **FB25294079** explaining that absent paired media
control blocks meaningful playback-progress, volume and recovery testing. Asked
whether NowPlayingView and companion WKInterfaceVolumeControl are supported
between paired simulators, whether setup is missing, and what alternative Apple
recommends or requires physical devices. Referenced the existing clean-pair/native
local-audio fixture. Submission is visible in the report at 00:51 Pacific; status
remains Open. This is an outgoing follow-up, not an Apple response or new evidence.

## October 30 — frozen native song progress

Filed **FB25379883**, “NowPlayingView progress freezes while Pause and volume
still work,” through Feedback Assistant. Submission was acknowledged at 23:43
PDT; FeedbackCore confirmed all attachment uploads complete at 23:44:02
(task 128032842). Attached the validated incident Watch sysdiagnose and a compact
evidence package containing three app journals, correlation notes, validation
metadata and sparse phone media-log excerpts. Raw files remain private.

The report distinguishes working Pause/volume from incorrect progress, temporary
recovery and recurrence during one song. It labels the 14:58–15:00 recollection
as approximate and 15:01/15:02 page cycles as candidate recoveries, not measured
freeze timestamps. It requests targeted logging/reproduction guidance, links
Simulator blocker FB25294079 and distinguishes blank-page FB25305069. No claim
of deterministic reproduction, root cause or validated build-25 mitigation.
See [incident assessment](MEDIA_PROGRESS_INCIDENT_2026-10-30.md).
