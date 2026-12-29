#!/bin/sh
# SPDX-License-Identifier: MPL-2.0
# Compile only the isolated Simulator comparison, never an app target.
set -eu
destination=$1
if [ -e "$destination" ]; then
    printf 'Choose a new output directory: %s\n' "$destination" >&2
    exit 1
fi
source_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repository=$(CDPATH= cd -- "$source_dir/../.." && pwd)
app="$destination/SelectionCheck.app"
mkdir -p "$app"
cp "$source_dir/Info.plist" "$app/Info.plist"
plutil -replace CFBundleIdentifier -string net.qays.TeachingTimer.VolumeProbe.SelectionCheck "$app/Info.plist"
plutil -replace CFBundleDisplayName -string "Selection Check" "$app/Info.plist"
plutil -replace CFBundleName -string "Selection Check" "$app/Info.plist"
plutil -replace CFBundleExecutable -string SelectionCheck "$app/Info.plist"
plutil -insert CFBundleSupportedPlatforms -json '["WatchSimulator"]' "$app/Info.plist"

# Keep the actual SwiftUI tree from SharedClockPage down. Only the app entry
# and page owner are replaced. No source edits or diagnostic flags in product.
set -- "$source_dir/SelectionCheck.swift"
for file in "$repository"/TeachingTimer/*.swift; do
    case "$(basename "$file")" in
        ContentView.swift|TeachingTimerApp.swift) continue ;;
    esac
    set -- "$@" "$file"
done
shasum -a 256 "$@" > "$destination/inputs.sha256"
xcrun --sdk watchsimulator swiftc -warnings-as-errors -parse-as-library -swift-version 5 \
    -strict-concurrency=complete -sdk "$(xcrun --sdk watchsimulator --show-sdk-path)" \
    -module-name SelectionCheck -target "$(uname -m)-apple-watchos26.0-simulator" \
    "$@" -o "$app/SelectionCheck"
codesign --force --sign - "$app"
codesign --verify --deep --strict "$app"
printf 'Simulator selection comparison: %s\n' "$app"
