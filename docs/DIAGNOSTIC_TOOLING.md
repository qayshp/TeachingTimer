# Reusable experiments

Start with the [physical test plan](PHYSICAL_MEDIA_TEST_PLAN.md) and
[volume recovery evidence](VOLUME_CONTROL_RECOVERY.md). The [December media experiments](../tools/media-lab/RESULTS.md)
cover volume, progress, the Apple reproducer and optional Music estimates. Later physical results take precedence over
earlier open questions. Never infer phone volume from focus or Crown sign.

## Offline first

- Run `python3 scripts/physical-media-run.py catalog` to inspect the historical
  scenarios. Use `prepare --help` for a private notebook. Preparation writes
  commands for review only. Check current bundle IDs, installed builds and
  route before any authorized session. Keep [evidence private](LOCAL_ARTIFACTS.md).
- [Device Hub helpers](../tools/physical-media/README.md) require supervision.
  A dispatched gesture can fail to move the receiver. Prefer the physical
  Crown for decisive tests. [Screen sharing can confound playback](MEDIA_CAPTURE_AUDIO_2026-11-16.md).
- [Crown calibration](CROWN_CALIBRATION_2026-11-15.md) uses the
  [public binding probe](../tools/crown-event-probe/README.md). Compare
  [November 13](VOLUME_TIMELINE_2026-11-13.md) with the
  [successful comparison](VOLUME_COMPARISON_2026-11-14.md).
  [Host isolation](VOLUME_HOST_ISOLATION.md) remains experimental in
  [PR #33](https://github.com/qayshp/TeachingTimer/pull/33).
  Preserve Control A at `f06755f` and Isolated B at `8ef9379`.
- [Volume Focus](../tools/volume-focus-reproducer/README.md) exports the
  reviewed native control and refocus sample independently of the teaching
  app. Follow its supervised test steps only with the owner’s agreement.
- For [local playback history](WATCH_LOCAL_MEDIA_2026-11-15.md), distinguish
  the [local tone and volume probe](../tools/watch-local-volume-probe/README.md)
  from the [current silent player](../tools/watch-audio-probe/README.md)
  and [bare view](../tools/now-playing-progress-probe/README.md).
  The [Safari fixture](../tools/safari-media-probe/README.md) is a historical
  browser comparison. See [#8](https://github.com/qayshp/TeachingTimer/issues/8)
  for the later physical reproduction.
- [Journal benchmark](../tools/journal-writer-probe/README.md) uses the current
  writer and synthetic events. Verify persistence and eviction before comparing
  timings on the same hardware. Host timings cannot measure Watch battery use.

Run [tool checks](AUTOMATION.md) before device work. The original
[Simulator lab](https://github.com/qayshp/TeachingTimer/tree/2e38da3/tools/watch-media-lab)
and [player and observer](https://github.com/qayshp/TeachingTimer/tree/2e38da3/tools/watch-audio-probe)
are available in the isolation snapshot. Keep the lab and its injected state
in a disposable Simulator. Artificial failures establish possibility only.

## Recovering history

December 29, 2026. A full clone of `main` now suffices for the six sets
below. [History-only merge 4edf2dd](https://github.com/qayshp/TeachingTimer/commit/4edf2dd)
has the exact tree of its first parent `a70baae`. It preserves earlier work
without changing the running app. A shallow clone or a downloaded source ZIP
can lack that history. Use `git fetch --unshallow origin main` in a shallow
clone on main, or clone the repository with `--single-branch --branch main`
and no depth limit.

From the Git root with Python 3, Git and tar, run the
[recovery tool](../tools/experiment-archive/restore.py) with no arguments to
verify the pinned commits, ancestry and tree IDs offline. Supplying a name
exports tracked source into a fresh ignored directory under `work/` and prints
its location. No checkout changes, installs or network access are needed.

```sh
python3 tools/experiment-archive/restore.py
early=$(python3 tools/experiment-archive/restore.py early)
cat "$early/README.md"
git diff --exit-code 4edf2dd^1 4edf2dd
```

| Name | Preserved source | What to use it for |
| --- | --- | --- |
| `early` | [Recovered sources and limitations](https://github.com/qayshp/TeachingTimer/tree/cd4b8bc/tools/historical-experiments) | Clock and focus experiments, four media recovery variants, two early Xcode projects, local playback and Simulator controls. Read the [correction](APPLE_MEDIA_UPDATE_2026-10-28.md) before using the October results. |
| `isolation` | [2e38da3](https://github.com/qayshp/TeachingTimer/tree/2e38da3), same tree as `219d636` | [Draft #33](https://github.com/qayshp/TeachingTimer/pull/33), timer volume hosting and the historical [callback comparison](../tools/native-volume-probe/SELECTION.md#reproduce-the-archived-comparison). |
| `countdown` | [2c208df](https://github.com/qayshp/TeachingTimer/tree/2c208df), same tree as `82a694d` | [Draft #58](https://github.com/qayshp/TeachingTimer/pull/58), iPhone opt-in and Watch dial implementation. [Measured trials](../tools/song-bridge/DIAL_COMPARISON.md) and the independent probes are maintained on main. |
| `control-a` | [f06755f](https://github.com/qayshp/TeachingTimer/tree/f06755f) | Original build 67 baseline for the physical comparison. |
| `isolated-b` | [8ef9379](https://github.com/qayshp/TeachingTimer/tree/8ef9379) | Host-isolation change applied to that same baseline. This differs from the older PR #33 head. |
| `diagnostics` | [f448051](https://github.com/qayshp/TeachingTimer/tree/f448051) plus three local identity edits | Recreate the November 26 companion transfer test with a placeholder namespace. Keeps the teaching installation separate. |

The two review snapshots preserve exact source trees at a point in time.
Use the live PRs for individual commits, review and later updates. The
CodeQL architecture experiment `f806b67` and integration trial `1a8e368`
(including scheduled recovery `05b5304`) are also in main's history.
Inspect them with `git show`. Earlier `archive/ee5f68d/*` tags remain
optional provenance. A preserved commit is not a release or approval.

### Recover an intermediate draft

For example, the physical countdown trial used `c0f0b73`. The two tip
snapshots alone would lose earlier versions of the controls, tests and
guides. [Review history](https://github.com/qayshp/TeachingTimer/tree/9eca109/tools/historical-reviews)
preserves all 25 source trees from the two drafts through December 29 using
67 earlier file versions and a separate temporary Git index for reconstruction.
The history-only merge `55bb12c` left its first parent's tree unchanged.
Use the worked example in the archived README for the exact dial source.
It verifies the reconstructed tree ID before writing a tar file.

```sh
export REVIEW_ARCHIVE=9eca10978364c14c6a1498d620fbe988dbe9612d
git show "${REVIEW_ARCHIVE}:tools/historical-reviews/README.md"
```

These are reproducible source states. The original PR branches retain the
commit identities and discussion. An editor's unsaved changes, developer
certificates and private evidence cannot be reconstructed from these trees.

### Rebuild the historical comparisons

With full Xcode selected, the following optional checks each make a new copy.
They build unsigned for generic destinations and inspect the built Watch
revision, names, bundle IDs, complication and companion relationship.

```sh
python3 tools/experiment-archive/restore.py control-a --build
python3 tools/experiment-archive/restore.py isolated-b --build
python3 tools/experiment-archive/restore.py diagnostics --build
```

Use the helper for these checks. The old metadata script can otherwise
read the enclosing checkout's revision. A and B use [unsigned Watch-only
settings](../tools/experiment-archive/VolumeAB.xcconfig). The diagnostics
copy substitutes `org.example.TimerDiagnostics` and `Timer Diagnostics Test`
in the beta configuration, project and Watch companion plist. Its revision
gets an `-identity` suffix. The historical TestFlight configuration here is
a local compiler setting. No upload occurs.

Treat exports as disposable sources, never independent Git checkouts.
For actual device testing, arrange a [supervised comparison](PHYSICAL_MEDIA_TEST_PLAN.md#timer-volume-comparison)
and verify real identities separately. Keep installed A/B apps, private
signing settings, original reports, screenshots and logs with the owner.
Follow [private artifact guidance](LOCAL_ARTIFACTS.md#when-evidence-is-missing).
For future work, commit reusable sources and synthetic tests directly.
Keep a dated snapshot only when a prior variant matters for reproduction.
