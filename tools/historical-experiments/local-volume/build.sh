#!/bin/sh
# SPDX-License-Identifier: MPL-2.0
set -eu
cd "$(dirname "$0")"
mkdir -p WatchLocalVolumeProbe.app
python3 - <<'PY'
import math, plistlib, struct, wave
from pathlib import Path
app = Path('WatchLocalVolumeProbe.app')
with (app/'Info.plist').open('wb') as f:
    plistlib.dump(dict(CFBundleExecutable='WatchLocalVolumeProbe', CFBundleIdentifier='com.qayshp.WatchLocalVolumeProbe', CFBundleName='WatchLocalVolumeProbe', CFBundleDisplayName='Local Volume Probe', CFBundlePackageType='APPL', CFBundleInfoDictionaryVersion='6.0', CFBundleShortVersionString='1.0', CFBundleVersion='1', WKApplication=True, WKWatchOnly=True, WKBackgroundModes=['audio'], UIDeviceFamily=[4], MinimumOSVersion='26.0', CFBundleSupportedPlatforms=['WatchSimulator']), f)
with wave.open(str(app/'tone.wav'), 'wb') as f:
    f.setnchannels(1); f.setsampwidth(2); f.setframerate(44100)
    # Quiet 440 Hz sine, smoothly pulsed once per second.
    f.writeframes(b''.join(struct.pack('<h', round(2400 * math.sin(2*math.pi*440*i/44100) * (0.55+0.45*math.cos(2*math.pi*i/44100)))) for i in range(88200)))
PY
xcrun swiftc -parse-as-library -swift-version 5 -sdk "$(xcrun --sdk watchsimulator --show-sdk-path)" \
    -target arm64-apple-watchos26.0-simulator Probe.swift -o WatchLocalVolumeProbe.app/WatchLocalVolumeProbe
codesign --force --sign - WatchLocalVolumeProbe.app
