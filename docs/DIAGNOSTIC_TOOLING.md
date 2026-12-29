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

Run [tool checks](AUTOMATION.md) before device work. The archived
[Simulator lab](https://github.com/qayshp/TeachingTimer/tree/219d636/tools/watch-media-lab)
and [original player and observer](https://github.com/qayshp/TeachingTimer/tree/219d636/tools/watch-audio-probe)
belong to revision `219d636`. Its injected state and private APIs stay outside
the maintained build. Artificial failures establish possibility only.

## Recovering history

Fetch tags with `git fetch origin --tags` and inspect
`git tag -l 'archive/ee5f68d/*'`. Use `git show TAG:path` to inspect historical
files without switching branches. These snapshots preserve research, including
the CodeQL architecture benchmark and scheduled scan fallback. They do not
designate releases. Compare trees and tests before reusing an old implementation,
including when its commit is an ancestor through a history-only merge.
