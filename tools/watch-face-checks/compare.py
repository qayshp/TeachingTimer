#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Compare two Count labels and three hand positions on small/large disposable Watches."""
import argparse
import json
from pathlib import Path
import platform
import plistlib
import runpy
import shutil
import subprocess
import time
import uuid

from run import BUNDLE, HERE, run

ROOT = HERE.parents[1]
smoke = runpy.run_path(str(ROOT / 'scripts/simulator-smoke.py'))


def build_copy(output):
    source = output / 'Source'
    inputs = ['TeachingTimer', 'TeachingTimerComplications', 'TeachingTimer.xcodeproj',
              'PhoneSupport', 'Configurations', 'scripts/build-metadata.sh', 'docs/PRIVACY.md', 'LICENSE']
    files = subprocess.check_output(['git', 'ls-files', '-z', '--', *inputs], cwd=ROOT).split(b'\0')
    for name in filter(None, files):
        path = Path(name.decode())
        (source / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / path, source / path)
    with (output / 'build.log').open('w') as log:
        subprocess.run(['/usr/bin/patch', '-f', '-p1', '-i', str(HERE / 'hand-layout.patch')],
                       cwd=source, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=20)
        subprocess.run(['xcodebuild', '-project', 'TeachingTimer.xcodeproj', '-scheme', 'TeachingTimer',
                        '-configuration', 'Debug', '-destination', 'generic/platform=watchOS Simulator',
                        '-derivedDataPath', str(output / 'DerivedData'), 'CODE_SIGN_IDENTITY=-',
                        'DEVELOPMENT_TEAM=', 'build'], cwd=source, stdout=log, stderr=subprocess.STDOUT,
                       check=True, timeout=300)
    return output / 'DerivedData/Build/Products/Debug-watchsimulator/TeachingTimer.app'


def simctl(*args, timeout=60):
    return subprocess.check_output(['xcrun', 'simctl', *map(str, args)], text=True, timeout=timeout).strip()


def compare(size, app, output):
    runtimes = json.loads(simctl('list', 'runtimes', '--json'))['runtimes']
    info = plistlib.loads((app / 'Info.plist').read_bytes())
    runtime, model = smoke['select_watch'](runtimes, info['MinimumOSVersion'], platform.machine(), size)
    device = str(uuid.UUID(simctl('create', 'TeachingTimer face comparison ' + size, model['identifier'],
                                 runtime['identifier'])))
    try:
        simctl('boot', device)
        simctl('bootstatus', device, '-b', timeout=180)
        simctl('install', device, app)
        data = Path(simctl('get_app_container', device, BUNDLE, 'data'))
        preferences = data / 'Library/Preferences' / (BUNDLE + '.plist')
        preferences.parent.mkdir(parents=True, exist_ok=True)
        preferences.write_bytes(plistlib.dumps(smoke['fixture'](int(time.time()))))
        run(device, output, comparison=True)
        subprocess.run(['xcrun', 'xcresulttool', 'export', 'attachments', '--path', str(output / 'Results.xcresult'),
                        '--output-path', str(output / 'screens'), '--filter', '*.png'], check=True, timeout=45)
        screens = output / 'screens'
        manifest = json.loads((screens / 'manifest.json').read_text())
        names = [a['suggestedHumanReadableName'].split('_')[0] for group in manifest
                 for a in group['attachments'] if (screens / a['exportedFileName']).is_file()]
        expected = [f'{variant}-{pose}-{state}' for variant in ('original', 'two-line')
                    for pose in ('clear', 'across-count', 'across-session') for state in ('ready', 'counting')]
        if sorted(names) != sorted(expected):
            raise RuntimeError(f'Incomplete hand-position evidence in {screens}')
    finally:
        simctl('delete', device)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='new directory for both sizes')
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    app = build_copy(output)
    for size in ['small', 'large']:
        compare(size, app, output / size)
