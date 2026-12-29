#!/bin/sh
# SPDX-License-Identifier: MPL-2.0
set -eu
cd "$(dirname "$0")"
mkdir -p NativeAudioProbe.app
cp Info.plist NativeAudioProbe.app/Info.plist
cp tone.wav NativeAudioProbe.app/tone.wav
xcrun swiftc -parse-as-library -swift-version 5 -sdk "$(xcrun --sdk iphonesimulator --show-sdk-path)" \
    -target arm64-apple-ios26.0-simulator Probe.swift -o NativeAudioProbe.app/NativeAudioProbe
codesign --force --sign - NativeAudioProbe.app
