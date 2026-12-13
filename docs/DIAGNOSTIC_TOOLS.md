# Local diagnostic tools

Python 3.9+ standard library only. Device operations require the selected Xcode's
`xcrun devicectl`; command syntax was checked against Xcode 27.1. These tools do
not alter pairing, restart Device Hub, toggle networks, request administrator
access, or start a system diagnostic. Raw output is private; use ignored `work/`
folders, not public issues/attachments without review.

## Copy the app journals

Get permission before accessing a physical Watch. Confirm the installed
build and target container. The command below defaults to the development
app (`com.qayshp.TeachingTimer`). For the TestFlight Watch app, add
`--bundle net.qays.TeachingTimer.watchkitapp`. Both can be installed.
On a connection failure, preserve the first attempt and follow the
[capture procedure](WATCH_LOG_COLLECTION.md#capture-another-developer-tunnel-failure-for-apple)
before retrying.

```sh
python3 scripts/watch_device.py journals \
  --device 'EXPLICIT_WATCH_IDENTIFIER' \
  --output work/support/NEW-INCIDENT/journals
```

The output directory must not exist, preventing evidence overwrite. Explicitly
supply the Watch ID/name; the script never chooses a device based on proximity.
It records bounded discovery/details queries, then copies and validates Runtime,
Interface and Landmark JSON separately. Discovery/details can be cached and are
not treated as proof that the transfer service works. A failed query does not
prevent trying the small copies. No app launch/install occurs.

Default: one attempt per file, 30 seconds per command, 300 seconds total.
Discovery/details use shorter 10/15-second limits. `--retry` permits just one
extra attempt per unsuccessful copy, preserving both. `--timeout` (1–120 seconds)
and `--budget` (10–900 seconds) allow an explicit bounded window. A command's
local watchdog adds at most three seconds within the total budget. Transfer
attempts have separate result/console files and copied payloads; only validated
copies are promoted to the output root's canonical names.

`operation.json` records UTC start/end, monotonic durations, stages, command
results and per-file outcomes. Detailed CoreDevice error codes remain in each
raw result. Partial success exits 2 and keeps successful files. Missing interface
history can mean that no routine transition was recorded; a failed copy alone
cannot establish that explanation. The original files on the Watch are untouched.

The tool announces that device operations are finished **before offline analysis**.
An interrupted or timed-out command may leave a device operation completing;
inspect saved evidence before retrying. No assertion is made that dimming caused
a failure or that brightness is necessary throughout a transfer.

## Install a prepared signed app

Use this example only for an authorized development install.

```sh
python3 scripts/watch_device.py install \
  --device 'EXPLICIT_WATCH_IDENTIFIER' \
  --app /absolute/path/to/TeachingTimer.app \
  --output work/support/NEW-INSTALL
```

Local checks reject a Simulator app, a mismatched bundle ID, missing build or
executable, and an invalid signature. Installation and installed-app version
verification are separate commands. The default install command timeout is 90
seconds; the overall budget remains 300 seconds. `--retry` allows a second install
only after a failed request and a successful query showing that the requested
version is absent. No retry follows an unknown verification outcome.

If the desired version is present after an unacknowledged install, the tool
reports **version present / install unconfirmed**: an older install of that same
version might already have been there. It neither claims success nor blindly
reinstalls. A successful build on the Mac is never treated as device deployment.

Add `--launch` only when launch is also authorized. The tool first requires
acknowledged installation and matching bundle, version and build. Launch needs its own
successful result and process ID; a launch failure never triggers reinstallation.
The completion message promptly releases the user from holding the Watch awake.
A launch acknowledgement is not independent evidence of visible pixels or sound.

## System logs are separate

Use [the system-log collection guide](WATCH_LOG_COLLECTION.md). Do not start a
new sysdiagnose merely because a download failed: first inventory existing
captures, check their incident coverage, and use the phone-forwarded archive
when appropriate. This tool intentionally cannot start a large system capture.

The three journal copies passed on the developer-enabled Watch in the
[TestFlight owner pilot](TESTFLIGHT_PILOT_RESULTS.md) and again during the
[November 13 collection](WATCH_LOG_COLLECTION.md#november-13-device-services-and-retention).
These results cover the tested developer setup.
Other testers can use the [optional companion](OPTIONAL_COMPANION.md) to send
a filtered report without developer access.

## Validation

```sh
sh scripts/check-tools.sh
```

The subprocess boundary is faked: tests cover complete/partial/corrupt transfers,
bounded retry, timeouts/budget, evidence preservation, install/query disagreement,
and independent launch success/failure. They never contact or modify a real
Watch, phone or simulator. Live connectivity reliability is not established by
these tests; verify the tools against the next authorized physical operation.

## Summarize an incident offline

Point the summary tool at one capture directory (the three canonical journal
filenames), or explicitly supply one file per journal if historical captures
use prefixes:

```sh
python3 scripts/journal_summary.py work/support/NEW-INCIDENT/journals \
  --timezone America/Los_Angeles \
  --start 2026-10-26T12:00:00-07:00 \
  --end 2026-10-26T15:00:00-07:00 \
  --output work/support/NEW-INCIDENT/summary.md
```

Without `--output`, Markdown goes to stdout. Output files must be new; inputs
are never modified. Defaults are the full observed window, UTC display, and at
most 120 compact timeline rows. `--detail` includes individual pulse, focus-call
and routine wrist events; `--limit` can raise the timeline bound. Aggregates
always cover the entire selected window, even when its timeline is truncated.
Timestamp filters require an explicit offset or Z; display uses the requested
IANA timezone, including daylight-saving offsets. Do not combine different
Watch snapshots in one invocation; duplicate journal types are rejected.

The report includes source fingerprints and coverage, build/revision identified
by launch ID, recorded class anchors, runtime invalidations with original reason
names/raw codes, landmark submission/lateness/skip counts, focus request/call/
return/skip totals per native control, page/media events and a correlated timeline.
Source filename and row numbers make timeline claims traceable. A matching launch
may identify a build even if it predates the selected incident window.

For the [embedded media comparison](PHYSICAL_MEDIA_TEST_PLAN.md#timing-the-embedded-controls),
check the separate reload totals for page entry, long dimmed wake and return
from background. `--detail` includes launch-relative time, display state and
media generation when present. Compare those times only within one launch.
The journal does not measure when the ring caught up or a command took effect.

It explicitly distinguishes initial Start timestamps from scheduled class times.
A missing schedule is not guessed from the quarter-hour rule. Last-known runtime
state uses source-file order; backward timestamps are flagged. Cross-file equal
timestamps do not establish causality. It reports quiet intervals and potential
cap truncation without calling them crashes or missing execution. Missing files,
malformed rows, corrupt-file recovery and absent terminal callbacks remain visible.
A missing end callback does not become an inferred haptic cancellation.

A report with valid events exits 0 even when coverage warnings exist; review the
cautions. No valid selected events, invalid arguments, or an unwritable/existing
output exits 2. A window with no events still produces an explanatory report.
Raw JSON is kept intact, and summaries are not automatically sanitized for public
sharing: they can include class timestamps, random session IDs and error context.

Verified against the saved October 25 build-12 home-return snapshot as well as
synthetic tests covering partial data, focus ambiguity, clocks moving backward,
DST, window/build correlation, caps and output preservation. This creates no new
physical observations and does not contact the Watch or phone.
