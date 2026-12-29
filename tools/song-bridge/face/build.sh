#!/bin/sh
# SPDX-License-Identifier: MPL-2.0
set -eu

output=${1:?Pass a new output directory}
fixture=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
source_dir="$fixture/../../../TeachingTimer"
app="$output/SongFacePreview.app"
if [ -e "$output" ]; then
    printf 'Choose a new output directory.\n' >&2
    exit 1
fi
mkdir -p "$app"
cat >"$app/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
    <key>CFBundleIdentifier</key><string>net.qays.SongFacePreview</string>
    <key>CFBundleName</key><string>Song Face</string>
    <key>CFBundleExecutable</key><string>SongFacePreview</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleShortVersionString</key><string>1.0</string>
    <key>CFBundleVersion</key><string>2</string>
    <key>CFBundleSupportedPlatforms</key><array><string>WatchSimulator</string></array>
    <key>MinimumOSVersion</key><string>26.0</string>
    <key>UIDeviceFamily</key><array><integer>4</integer></array>
    <key>WKApplication</key><true/>
    <key>WKWatchOnly</key><true/>
</dict></plist>
PLIST

set -- "$fixture/Preview.swift" "$source_dir/SongPosition.swift" "$source_dir/SongLabel.swift" "$source_dir/SongTiming.swift" "$fixture/Replay.swift" "$fixture/../SongClock.swift"
for unit in SharedClockPage TimerFaceLayout ClockGeometry WallClockDisplay ClockAdditions \
    SquircleClockViews ClassContext PersistenceDiagnostics RefreshableCompanionVolumeControl \
    CompanionVolumeControl VolumeRefreshState VolumeControlDiagnostics; do
    set -- "$@" "$source_dir/$unit.swift"
done
xcrun --sdk watchsimulator swiftc -warnings-as-errors -parse-as-library -swift-version 5 \
    -strict-concurrency=complete -module-name SongFacePreview \
    -sdk "$(xcrun --sdk watchsimulator --show-sdk-path)" \
    -target "$(uname -m)-apple-watchos26.0-simulator" "$@" -o "$app/SongFacePreview"
codesign --force --sign - "$app"
codesign --verify --deep --strict "$app"
printf 'Simulator-only app: %s\n' "$app"
