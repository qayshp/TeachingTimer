# Song Bridge

Development-only test for [an optional estimate on the clock](../../docs/MEDIA_DIAGNOSTICS_2026-12-29.md#diagnostic-tools-and-release-choices).
The teaching app, its media controls and its saved state are independent.

## Timing model

Run the model and synthetic tests from the repository root.

```sh
python3 -m unittest discover -s Tests -p 'test_song_bridge*.py' -v
```

[SongClock](SongClock.swift) uses separate monotonic time origins on the two
devices. A Watch request carries a version and a sequence number. The iPhone
answers with the same request, its app phase, source, read time, status and
optional timing (duration, position, rate). This requires a fresh read after
each request. A fresh reply alone cannot establish that MusicKit's underlying
player data is current.

The Watch requires two advancing readings for the same source and duration
at normal speed. It checks the phone's elapsed interval against the possible
interval between reads, allowing 50 ms of timing error and 200 ms of position
error. These are experimental thresholds. A small seek within that tolerance
can escape detection. A player or queue change that produces the same timing
without a change signal is indistinguishable.

Reject a round trip of 800 ms or longer. Age is bounded from the Watch's send
time, including transit. Hide at 1.8 s, on a failed request, at a discontinuity,
when inactive or offline, or as soon as the song could have ended. Estimate
seconds using the midpoint of the round trip, rounded up. Highlight the final
ten seconds only once even the latest possible read implies ten or fewer.
[Checks](ClockChecks.swift) exercise these rules locally without player access.
