# Portable Now Playing comparison

Create an offline source package for someone without this checkout.
The [included exercise](REPRODUCE.md) compares standalone Now Playing
with the original one-view SwiftUI host in one uninterrupted playback.
An optional second comparison increases playback speed without seeking.
The recipient needs Xcode, a disposable Watch Simulator and Python 3.
No account, music library, paired phone or provisioning profile is needed.

## Export and rehearse

Run from a checkout with the source revisions below in Git history.
Use a new name under ignored `work/` for every export and extraction.

```sh
python3 -m unittest Tests/test_progress_reproducer.py
python3 tools/progress-reproducer/export.py work/new/WatchProgress.zip
unzip -l work/new/WatchProgress.zip
unzip -q work/new/WatchProgress.zip -d work/new
cd work/new/WatchProgress
shasum -a 256 -c SHA256SUMS
sh tools/watch-audio-probe/build.sh work/audio
sh tools/now-playing-progress-probe/build.sh work/host
python3 tools/watch-audio-probe/observe.py --simulator PLAN_ONLY \
  --host system --arm baseline --round-trip --explicit-playback-state \
  --output work/plan
```

The last step writes only a plan. Follow the extracted `README.md` for
the live comparison. The fixture IDs match the development probes. Use a
fresh Simulator to avoid replacing probes involved in other experiments.
Review the three groups of screenshots independently of the automated
player, timing and cleanup checks. Record a failure or non-reproduction
with the model and runtime. Keep every capture private.

## What is in the archive

The exporter reads ten named blobs directly from Git. It takes the
original bare host (build 1) from `56229de` and the silent player (build 9),
observer, independent timing checks, scoped log parser and MPL 2.0 license
from `ea9ccd7`. This keeps the bare host from before the introduction of
optional refresh experiments. The two full revisions appear in the
extracted guide. The exporter checks the guide's digest, adds a checksum
list, reads back every archive entry and prints the ZIP's SHA-256 digest.

When changing the exercise, review the exact guide before updating
`GUIDE_SHA256`. If a probe changes, review the allowlist and source pins,
then exercise the resulting archive in a fresh directory. Missing Git
history blocks export. The recipient needs only the original ZIP. It
contains no built apps, audio, screenshots, personal logs or Git metadata.
Never zip the extracted folder after a run. Nothing here sends an attachment.

## Extraction check · December 29, 2026

Two exports had SHA-256
`0b1c5f4ae021cc53e81dd4a4b012373d80781baa580044b088fea2fe4a652f99`.
We extracted, checked every digest, built, installed and executed the included
commands on an unpaired SE 3 40 mm Simulator, watchOS 27.3 (24S308) and
Xcode 27.3 (27C47). The original one-view host needs no XCTest runner.
The [offline reviewer](../media-lab/README.md#automated-review) in the full
checkout confirmed the title, Pause control and these endpoints in degrees.

| Trial | First group | Second group | Third group |
| --- | --- | --- | --- |
| One playback, standalone → embedded → standalone | 13, 33, 57 | 58, 58, 58 | 133, 153, 179 |
| Embedded at 1× → 1.5× | 33, 33, 33 | 18, 18, 18 | — |
| Standalone at 1× → 1.5× | 38, 48, 57 | 77, 110, 146 | — |

All 21 capture intervals, 208 player heartbeats and three source stops
passed the timing and cleanup checks. Maximum absolute source clock error
was 48.99 ms. Both services logged Playing at about 29.96 s with rate 1.5
in their respective speed runs. The earlier baseline-only exporter
(`b7d8b64`, player `4258ab0`) gave the same nine baseline arc readings.
These observations establish a repeatable Simulator exercise. They do not
establish a physical speed-change result or Apple's implementation.
