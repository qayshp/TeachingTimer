#!/bin/sh
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
set -eu
umask 077

if [ "$#" -eq 1 ]; then
    probe_sdk_name=watchsimulator
    probe_platform=WatchSimulator
elif [ "$#" -eq 4 ] && [ "$2" = --device ]; then
    probe_sdk_name=watchos
    probe_platform=WatchOS
    probe_profile=$3
    probe_signer=$4
else
    printf 'Usage: %s OUTPUT_DIRECTORY [--device DEVELOPMENT_PROFILE SIGNING_IDENTITY]\n' "$0" >&2
    exit 2
fi

probe_source=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
probe_writer="$probe_source/../../TeachingTimer/LandmarkDiagnostics.swift"
probe_output=$1
mkdir -p "$probe_output"
probe_app="$probe_output/JournalWriterProbe.app"
mkdir "$probe_app"
probe_sdk=$(xcrun --sdk "$probe_sdk_name" --show-sdk-path)

compile() {
    xcrun --sdk "$probe_sdk_name" swiftc -O -swift-version 6 -parse-as-library -sdk "$probe_sdk" \
        -target "$1" "$probe_source/JournalWriterProbe.swift" "$probe_writer" -o "$2"
}

cp "$probe_source/Info.plist" "$probe_app/Info.plist"
plutil -insert CFBundleSupportedPlatforms -json "[\"$probe_platform\"]" "$probe_app/Info.plist"
plutil -insert DTPlatformName -string "$probe_sdk_name" "$probe_app/Info.plist"
probe_sdk_version=$(xcrun --sdk "$probe_sdk_name" --show-sdk-version)
plutil -insert DTSDKName -string "$probe_sdk_name$probe_sdk_version" "$probe_app/Info.plist"
plutil -insert JournalWriterSHA256 -string "$(shasum -a 256 "$probe_writer" | cut -d ' ' -f 1)" "$probe_app/Info.plist"

if [ "$probe_sdk_name" = watchsimulator ]; then
    compile "$(uname -m)-apple-watchos26.0-simulator" "$probe_app/JournalWriterProbe"
    codesign --force --sign - "$probe_app"
else
    probe_temp=$(mktemp -d "${TMPDIR:-/tmp}/journal-writer-probe.XXXXXX")
    trap 'rm -rf -- "$probe_temp"' EXIT
    security cms -D -i "$probe_profile" > "$probe_temp/profile.plist"
    probe_team=$(/usr/libexec/PlistBuddy -c 'Print :Entitlements:com.apple.developer.team-identifier' "$probe_temp/profile.plist")
    probe_prefix=$(plutil -extract ApplicationIdentifierPrefix.0 raw "$probe_temp/profile.plist")
    probe_allowed=$(plutil -extract Entitlements.application-identifier raw "$probe_temp/profile.plist")
    probe_bundle=$(plutil -extract CFBundleIdentifier raw "$probe_app/Info.plist")
    probe_identifier="$probe_prefix.$probe_bundle"
    case "$probe_identifier" in
        $probe_allowed) ;;
        *)
            printf 'The development profile does not cover the probe bundle identifier.\n' >&2
            exit 1
            ;;
    esac
    test "$(plutil -extract Entitlements.get-task-allow raw "$probe_temp/profile.plist")" = true
    plutil -create xml1 "$probe_temp/entitlements.plist"
    plutil -insert application-identifier -string "$probe_identifier" "$probe_temp/entitlements.plist"
    /usr/libexec/PlistBuddy -c "Add :com.apple.developer.team-identifier string $probe_team" "$probe_temp/entitlements.plist"
    plutil -insert get-task-allow -bool true "$probe_temp/entitlements.plist"

    compile arm64-apple-watchos26.0 "$probe_temp/arm64"
    compile arm64_32-apple-watchos26.0 "$probe_temp/arm64_32"
    xcrun lipo -create "$probe_temp/arm64" "$probe_temp/arm64_32" -output "$probe_app/JournalWriterProbe"
    cp "$probe_profile" "$probe_app/embedded.mobileprovision"
    codesign --force --sign "$probe_signer" --entitlements "$probe_temp/entitlements.plist" \
        --generate-entitlement-der "$probe_app"
fi

codesign --verify --strict "$probe_app"
printf 'Probe app: %s\n' "$probe_app"
