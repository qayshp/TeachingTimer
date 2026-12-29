# Volume Focus · companion volume after returning to the foreground

Rebuild the eight-file Watch project reviewed on December 19, 2026 for
FB25747428. The [original exercise](REPRODUCE.md) compares the iPhone's
AirPlay level before and after a small upward Crown turn on returning
from standalone Now Playing. The [observed zero request](../../docs/APPLE_FEEDBACK.md#december-2-airplay-volume-follow-ups)
came from Teaching Timer. **Whether the reduced project reproduces the
drop on a physical Watch remains open.**

## Export and verify

Use a Git checkout containing `bc111bba3a4c1a682b0a2171436c7da95b38713f`
and Python 3. The [exporter](export.py) uses local Git history only. Run
these commands from the repository root to create a fresh private directory.
The recipient can build from the resulting ZIP with Xcode.

```sh
set -e
umask 077
mkdir -p work/volume-focus-preserve
out=$(mktemp -d work/volume-focus-preserve/export.XXXXXX)
sums="$PWD/tools/volume-focus-reproducer/SHA256SUMS"
python3 -B tools/volume-focus-reproducer/export.py "$out/VolumeFocus.zip"
unzip -q "$out/VolumeFocus.zip" -d "$out"
(cd "$out" && shasum -a 256 -c "$sums")
python3 -B -m unittest -v Tests/test_volume_focus_reproducer.py
```

For an unsigned compilation check on macOS with full Xcode selected,
continue in that shell. This builds a generic watchOS target without
installing or launching the app.

```sh
xcodebuild -project "$out/VolumeFocus/FocusedVolume.xcodeproj" \
  -scheme FocusedVolume -configuration Debug -destination 'generic/platform=watchOS' \
  -derivedDataPath "$out/Derived" CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO \
  CODE_SIGN_IDENTITY= DEVELOPMENT_TEAM= build
```

## Source and limits

The [adapter](https://github.com/qayshp/TeachingTimer/blob/bc111bba3a4c1a682b0a2171436c7da95b38713f/TeachingTimer/CompanionVolumeControl.swift),
MPL license and just the [focus state](https://github.com/qayshp/TeachingTimer/blob/bc111bba3a4c1a682b0a2171436c7da95b38713f/TeachingTimer/VolumeRefreshState.swift)
come from build 76 source. The [host](source/FocusedVolumeApp.swift),
[console diagnostics](source/VolumeControlDiagnostics.swift), property list,
project definition and original instructions are specific to this sample.
Export assembles the complete project, verifies [all eight checksums](SHA256SUMS)
and reads every member back. Missing history or changed content stops export.
Keep the generated ZIP separate from the extracted project. Opening or
signing a project can add local settings.

On December 29, both fresh exports had SHA-256
`15e5e9a8dbce0d5fffb80abe4c94a930f5482622203f7187413ee12309359acc`.
Their member names and bytes matched the reviewed archive and source tree.
Fixed ZIP metadata and uncompressed storage change the outer digest. Xcode
27.3 (27C47) built the unsigned app with the watchOS 27.3 SDK. Offline
tests covered immediate focus, the 250 ms refocus delay and stale request
suppression. The console can confirm calls only.

For an authorized [supervised comparison](../../docs/PHYSICAL_MEDIA_TEST_PLAN.md#timer-volume-comparison),
use a unique bundle ID and your development team on a paired Watch. Keep
output low and verify the route and level on iPhone. Stop on a drop or
unexpected change. The retained widget can appear before setup finishes.
Record time from reopening to the first turn. Keep that turn separate from
the optional page switch or refocus tap.
Neither compilation nor a returned call establishes Crown ownership, a
volume write or audible output.
