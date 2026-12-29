# First request after Watch launch

December 29, 2026. Ten physical Watch launches shared one running iPhone
probe. Every launch had exactly one phone answer for request 1. The last
phone link record before that answer separated the observed Watch outcomes
in this sample.

| Earlier phone flag | Launches | Timely matching Watch reply | Timeout with no callback in capture | Age of phone record at answer |
| --- | ---: | ---: | ---: | ---: |
| Reachable | 6 | 6 | 0 | 1.86 ms to 201.15 s |
| Unreachable | 4 | 0 | 4 | 33.33 ms to 23.13 s |

Three Watch journals end at the timeout, about 0.8 s after sending. The
fourth records another 92.81 s through stop without a callback. A late
callback beyond any capture remains possible. In three other launches the
phone logged 45 additional answers beyond the last captured Watch send.
Only the initial exchange enters the table. There were no duplicate
captures, duplicate answers, unmatched launches or journal limits reached.

The [phone delegate](Bridge.swift) invokes the reply handler before logging
the answer. The flag can be stale or can change between the Watch send and
the phone log. It cannot establish reachability at either instant or explain
a missing Watch callback. These were repeated launches on a single pair
with different sources, app phases and restart intervals. Two of three
launches with a [settling marker](README.md#compare-the-first-request) and
four of seven without one received a timely reply. Neither the delay nor
the earlier flag is a validated way to decide when to send.

At `432b310` the 40 mm watchOS 27.3 Simulator preview changed first tick
from 203 to 2,214 ms with `--settle-link`. The next four rapid physical
developer launches of that same Watch binary used immediate, delayed,
delayed and immediate starts. They recorded one missing callback in each
mode, then one success in each. First sends were at 317, 2,356, 2,460 and
1,366 ms respectively. These four runs are included in the ten above.
The other six include the earlier Watch implementation at `04747ad` and
the first delayed launch. The phone probe remained at `04747ad`.

## A direct observation changed the interpretation

Three more launches on the same physical pair used the silent test and
`ed2950f` on both devices. The iPhone process stayed alive. It sampled
`isReachable` immediately before invoking the reply handler. The last
notification agreed with that sample in each of these three first exchanges.

| First send | Phone observation | What the Watch logged |
| --- | --- | --- |
| Immediate | Reachable | A matching reply in 193 ms. |
| Immediate, rapid relaunch | Unreachable | The reply did arrive in 300 ms. The Watch had lost and regained reachability in between, so it discarded the reply. The next request succeeded. |
| Two-second delay | Unreachable | The Watch timed out at 804 ms. One [extra message](README.md#one-extra-message-after-a-missed-first-reply) went out 5.249 s after the first. The phone answered both with reachability false. Neither callback appeared. |

In the last trial a warm return restored the displayed link state. The same
process logged a second stop at +206.009 s, **202.753 s after timeout**.
Both slots were still occupied by design. No third send was attempted.
This does not establish that a new request would have failed or that
watchOS dropped a reply. The missing callbacks could also reflect delivery
or scheduling in the app. Six later answers in the first two runs fell
outside the shorter Watch captures and do not affect the first comparison.

A phone can reply while it sees the Watch as unreachable. An earlier link
notification, a fixed startup delay and a second request all failed as
guarantees. Do not use the phone flag to suppress a requested response.
See the [cold launch and lock trials](PHYSICAL.md) for a separate run.

## Repeat locally

From the repository root, use one private version 2 phone journal spanning
the launches and one or more Watch snapshots. Set `phoneLog` to the phone file and `watchLogs` to a directory of
Watch snapshots from the trial. For example, run

```sh
python3 tools/song-bridge/startup.py --phone "$phoneLog" --watch "$watchLogs"/*.jsonl
python3 -m unittest discover -s Tests -p 'test_song_bridge_startup.py'
```

[The tool](startup.py) validates both journals with [the analyzer](analyze.py).
It keeps the longest consistent prefix per Watch launch and excludes
conflicting copies. It requires an ordinary first send and a unique first
phone answer with the same launch and sequence 1. It reports missing,
duplicate and out-of-order evidence separately. Previous link state follows
phone journal order. A missing flag or lost activation is unknown.
`byPriorPhoneReachability` uses the previous notification and
`byPhoneReachabilityAtReply` uses the direct pre-reply reading. Earlier
builds lack the latter. Link age always refers to the prior notification
on the phone clock. Follow-up uses only the Watch clock.

Any logged reply, failure or retirement counts as an observed callback.
A decoded reply agreeing on source, status and phone phase counts
as `matchedReply` if accepted or `retiredMatchedReply` if discarded. A UI timeout alone never counts as a callback. Exit 0 means at
least one launch was included, 1 means none qualified and 2 indicates
invalid input. The report contains aggregates only. Keep raw journals private.
