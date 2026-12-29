#!/bin/sh
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

# Deterministic model/controller checks. No simulator or Watch is changed.
set -eu
cd "$(dirname "$0")/.."
check_dir=$(mktemp -d "${TMPDIR:-/tmp}/TeachingTimerChecks.XXXXXX")
trap 'rm -rf "$check_dir"' EXIT
suite_count=0
check() {
    check_name=$1
    shift
    # Compile each standalone suite in one frontend pass. Keep assertions,
    # warnings and debug semantics enabled even in whole-module mode.
    swiftc -Onone -whole-module-optimization -warnings-as-errors "$@" -o "$check_dir/$check_name"
    "$check_dir/$check_name"
    suite_count=$((suite_count + 1))
}
check ClassContext TeachingTimer/PersistenceDiagnostics.swift TeachingTimer/ClassContext.swift Tests/ClassContextChecks.swift
check TimeEdges TeachingTimer/PersistenceDiagnostics.swift TeachingTimer/ClassContext.swift TeachingTimer/LandmarkController.swift Tests/TimeEdgeChecks.swift
check WallClockDisplay TeachingTimer/WallClockDisplay.swift TeachingTimer/PersistenceDiagnostics.swift TeachingTimer/ClassContext.swift Tests/WallClockDisplayChecks.swift
check Landmarks TeachingTimer/LandmarkController.swift Tests/LandmarkChecks.swift
check RuntimeJournal TeachingTimer/LandmarkDiagnostics.swift TeachingTimer/RuntimeDiagnostics.swift Tests/RuntimeDiagnosticsChecks.swift
check DiagnosticRequest TeachingTimer/AppIdentity.swift TeachingTimer/DiagnosticReportFormat.swift TeachingTimer/DiagnosticReport.swift TeachingTimer/DiagnosticRequest.swift Tests/DiagnosticRequestChecks.swift
check DiagnosticReport TeachingTimer/DiagnosticReportFormat.swift TeachingTimer/DiagnosticReport.swift Tests/DiagnosticReportChecks.swift
check DiagnosticReportFile TeachingTimer/DiagnosticReportFormat.swift TeachingTimer/DiagnosticReportFile.swift Tests/DiagnosticReportFileChecks.swift
check VolumeDiagnostics TeachingTimer/LandmarkDiagnostics.swift TeachingTimer/RuntimeDiagnostics.swift TeachingTimer/VolumeControlDiagnostics.swift Tests/VolumeControlDiagnosticsChecks.swift
check SongDial tools/song-bridge/SongClock.swift tools/song-bridge/dial/SongMode.swift tools/song-bridge/dial/SongDial.swift Tests/SongDialChecks.swift
check MediaReloadPolicy TeachingTimer/MediaReloadPolicy.swift Tests/MediaReloadPolicyChecks.swift
check VolumeRefresh TeachingTimer/VolumeRefreshState.swift Tests/VolumeRefreshChecks.swift
check RuntimeRenewal -D CONTROLLER_CHECKS TeachingTimer/PersistenceDiagnostics.swift TeachingTimer/ClassContext.swift TeachingTimer/LandmarkDiagnostics.swift TeachingTimer/RuntimeDiagnostics.swift TeachingTimer/RuntimeRenewalRules.swift TeachingTimer/ExtendedRuntimeController.swift Tests/RuntimeRenewalChecks.swift
check LandmarkController -D CONTROLLER_CHECKS TeachingTimer/LandmarkDiagnostics.swift TeachingTimer/LandmarkController.swift Tests/LandmarkControllerChecks.swift
check LandmarkJournal TeachingTimer/LandmarkDiagnostics.swift Tests/LandmarkDiagnosticsChecks.swift
check Layout TeachingTimer/ClockGeometry.swift TeachingTimer/TimerFaceLayout.swift Tests/TimerFaceLayoutChecks.swift
check Geometry TeachingTimer/TimerFaceLayout.swift TeachingTimer/ClockGeometry.swift Tests/ClockGeometryChecks.swift
printf 'All %s Swift suites passed. Temporary binaries removed on exit.\n' "$suite_count"
