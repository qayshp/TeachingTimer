# Portable Now Playing comparison

Create an offline source package for someone without this checkout.
The [included exercise](REPRODUCE.md) compares standalone Now Playing
with the original one-view SwiftUI host in one uninterrupted playback.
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
original bare host (build 1) from `56229de` and the silent player (build 7),
observer, independent timing checks, scoped log parser and MPL 2.0 license
from `4258ab0`. This freezes the comparison before the introduction of
optional host refresh experiments. The two full revisions appear in the
extracted guide. The exporter checks the guide's digest, adds a checksum
list, reads back every archive entry and prints the ZIP's SHA-256 digest.

When changing the exercise, review the exact guide before updating
`GUIDE_SHA256`. If a probe changes, review the allowlist and source pins,
then exercise the resulting archive in a fresh directory. Missing Git
history blocks export. The recipient needs only the original ZIP. It
contains no built apps, audio, screenshots, personal logs or Git metadata.
Never zip the extracted folder after a run. Nothing here sends an attachment.
