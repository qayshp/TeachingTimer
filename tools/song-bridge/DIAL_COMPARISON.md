# Compare Watch dial polling

Use [compare_dial.py](compare_dial.py) on private Watch dial journals.
Choose one observation length before testing. For a 30-second comparison,
keep each trial open beyond 30 seconds, including **Off** and the quiet
period after **On demand** stops polling at its 15-second budget. End each
trial explicitly. Repeat **Continuous** and **On demand** with the same
player, phone state and link conditions. Alternate their order.

From the repository root, set `watchLog` to the private JSONL file and run

```sh
python3 tools/song-bridge/compare_dial.py --watch "$watchLog" --seconds 30
python3 -m unittest discover -s Tests -p 'test_song_dial_analysis.py'
```

One file can contain several trials. For separate Watch launches, pass one
file per launch after `--watch`. Keep only the latest snapshot of each.
The tool rejects identical files and exact prefixes. Without a launch ID
it cannot detect every overlap. Keep captures outside Git.

## Read the report

Each entry in `trials` follows input order. `durationSeconds` runs from
start to stop. A missing stop or short trial is marked `excluded` and
contributes nothing to `byMode`. A later callback cannot extend a trial.
The shared window includes its start and excludes its end.

- `requests` counts sends. `steadyReplies` counts only replies with reason
  `steady`. The first such reply gives `firstSteadySeconds`, or null if
  none arrived. `longestGapSeconds` includes initial and trailing silence.
  With no steady reply the gap is the full window. Quiet time after
  `idleAtSeconds` is intentional. The tool uses the recorded idle event.
- `errors` and `timeouts` count failed requests separately. A `retired`
  callback closes its original request without adding a failure or reading.
  `awaitingCallback` records an unresolved native request at the boundary,
  including one past its deadline. `expired` counts logged losses of freshness.
- `byMode` reports completed trial counts, trials with a steady reply,
  requests per trial and per-minute rates. Where a continuous baseline
  exists, savings equal its mean requests per window minus the other
  mode's mean. A negative value means more requests. Check acquisition
  and gaps alongside savings. A stalled link can also reduce traffic.

These observations measure Watch requests and accepted readings. They
cannot establish energy use, screen visibility or accuracy against playback.
Exit code 0 indicates at least one complete window, 1 means all trials were
excluded, and 2 indicates invalid input. Output omits paths, raw times and
request identifiers.
