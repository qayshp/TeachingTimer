#!/bin/sh
# SPDX-License-Identifier: MPL-2.0
# Compile the diagnostic fixtures and UI-inspection helpers without running them.
set -eu
cd "$(dirname "$0")/.."
tool_output=${1:?Pass a NEW output directory}
if [ -e "$tool_output" ]; then
    printf 'Output already exists: %s\n' "$tool_output" >&2
    exit 1
fi
mkdir -p "$tool_output"
tool_output=$(CDPATH= cd -- "$tool_output" && pwd)
for probe in phone-audio-probe native-volume-probe timeline-clock-probe diagnostic-share-probe now-playing-progress-probe watch-audio-probe crown-event-probe watch-local-volume-probe journal-writer-probe; do
    sh "tools/$probe/build.sh" "$tool_output/$probe"
done
sh tools/physical-media/build.sh "$tool_output/physical-media"
python3 tools/physical-media/self-test.py "$tool_output/physical-media/HubControl"
for helper in HubInput ScreenText MediaPixels ControlOutline; do
    xcrun --sdk macosx swiftc -warnings-as-errors "tools/simulator-regression/$helper.swift" -o "$tool_output/$helper"
done
xcrun --sdk macosx swiftc -warnings-as-errors scripts/check-screen-text.swift -o "$tool_output/check-screen-text"
printf 'Simulator fixtures, four inspection helpers and the OCR smoke fixture compiled. Nothing launched.\n'
