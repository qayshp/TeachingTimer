#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Run the optional companion UI tests on one newly created, unpaired iPhone."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import plistlib
import re
import runpy
import subprocess
import tempfile
import time
import uuid

HERE = Path(__file__).resolve().parent
SMOKE = runpy.run_path(str(HERE.parents[1] / 'scripts/simulator-smoke.py'))
BUNDLE = 'net.qays.TeachingTimer'


def simctl(*args, timeout=45):
    return subprocess.check_output(['xcrun', 'simctl', *args], text=True, timeout=timeout).strip()


@contextmanager
def phase(output, name):
    def record(message):
        print(message, flush=True)
        with (output / 'steps.log').open('a') as log:
            print(message, file=log)

    start = time.monotonic()
    record(f'Starting {name}')
    try:
        yield
    except Exception as error:
        record(f'{name} failed after {time.monotonic() - start:.1f}s: {error}')
        raise
    else:
        record(f'{name} completed in {time.monotonic() - start:.1f}s')


def select_phone(runtimes, minimum, architecture):
    # Select a standard portrait iPhone. A model-specific runtime of the
    # same version (e.g. iPhone Duo) may not support that form factor.
    choices = []
    for runtime in runtimes:
        if not runtime['isAvailable'] or runtime['platform'] != 'iOS':
            continue
        version = SMOKE['version'](runtime['version'])
        if version < SMOKE['version'](minimum) or architecture not in runtime.get('supportedArchitectures', [architecture]):
            continue
        for device in runtime['supportedDeviceTypes']:
            match = re.fullmatch(r'iPhone (\d+) Pro', device['name'])
            if match:
                choices.append((version, SMOKE['build_order'](runtime['buildversion']), int(match[1]),
                                runtime['identifier'], device['identifier']))
    if not choices:
        raise RuntimeError('No compatible iOS Simulator runtime with a standard iPhone Pro device type')
    return max(choices)[-2:]


def seed_report(device):
    container = Path(simctl('get_app_container', device, BUNDLE, 'data'))
    folder = container / 'Library/Application Support/ReceivedDiagnostics'
    folder.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')
    events = [dict(timestamp=now, event=name, details={}) for name in
              ('class_started', 'runtime_started', 'runtime_will_expire', 'runtime_invalidated')]
    report = dict(schemaVersion=1, generatedAt=now, metadata=dict(build='UI-FIXTURE'),
                  window='lastTwoHours', eventCount=len(events),
                  journals=[dict(source=name, events=events if name == 'runtime' else [])
                            for name in ('runtime', 'interface', 'landmarks')])
    path = folder / 'TeachingTimer-diagnostics.json'
    with path.open('x') as handle:
        json.dump(report, handle)
    return path


def run_case(method, device, data, output, *, build=False):
    result = output / (method + '.xcresult')
    command = [
        'xcodebuild', '-project', str(HERE / 'CompanionChecks.xcodeproj'), '-scheme', 'CompanionChecks',
        '-destination', 'platform=iOS Simulator,id=' + device, '-parallel-testing-enabled', 'NO',
        '-testLanguage', 'en', '-testRegion', 'US', '-derivedDataPath', data, '-resultBundlePath', str(result),
        '-only-testing:CompanionChecks/CompanionChecks/' + method, 'CODE_SIGN_IDENTITY=-', 'DEVELOPMENT_TEAM=',
        'test' if build else 'test-without-building',
    ]
    with phase(output, method), (output / (method + '.log')).open('w') as log:
        subprocess.run(command, check=True, timeout=480 if build else 240, stdout=log, stderr=subprocess.STDOUT)
    summary = json.loads(subprocess.check_output(
        ['xcrun', 'xcresulttool', 'get', 'test-results', 'summary', '--path', str(result)], timeout=30))
    (output / (method + '.json')).write_text(json.dumps(summary, indent=2) + '\n')
    destinations = [item['device']['deviceId'].upper() for item in summary['devicesAndConfigurations']]
    if (summary['result'], summary['passedTests'], summary['totalTestCount'], destinations) != (
            'Passed', 1, 1, [device]):
        raise RuntimeError(f'{method} did not pass on the requested simulator. See {result}')
    print(f'{method} passed on {device}', flush=True)


def run(app, output):
    with (app / 'Info.plist').open('rb') as info:
        metadata = plistlib.load(info)
    if metadata['CFBundleIdentifier'] != BUNDLE or metadata['DTPlatformName'] != 'iphonesimulator':
        raise ValueError('Expected a companion app built for iOS Simulator')
    runtime, model = select_phone(json.loads(simctl('list', 'runtimes', '--json'))['runtimes'],
                                  metadata['MinimumOSVersion'], platform.machine())
    output.mkdir(parents=True, exist_ok=False)
    with phase(output, f'create {model} on {runtime}'):
        device = str(uuid.UUID(simctl('create', 'Session Clock Guide Checks', model, runtime))).upper()
    completed = False
    try:
        # The first install can still be slow after a fresh CI phone reports booted.
        with phase(output, f'boot {device}'):
            simctl('bootstatus', device, '-b', timeout=240)
        with phase(output, 'install'):
            simctl('install', device, str(app), timeout=240)
        with tempfile.TemporaryDirectory(prefix='CompanionChecks-') as data:
            run_case('testGuides', device, data, output, build=True)
            report = seed_report(device)
            run_case('testSavedReport', device, data, output)
            if report.exists():
                raise RuntimeError('Deleted fixture still exists in the app inbox')
            for option, value in [('appearance', 'dark'), ('content_size', 'accessibility-extra-extra-extra-large')]:
                simctl('ui', device, option, value)
                if simctl('ui', device, option) != value:
                    raise RuntimeError(f'Could not set {option} to {value}')
            run_case('testLargeType', device, data, output)
        completed = True
    finally:
        # Always attempt deletion and keep the original test/setup error visible.
        for operation in ('shutdown', 'delete'):
            try:
                with phase(output, operation):
                    simctl(operation, device, timeout=90)
            except (OSError, subprocess.SubprocessError):
                if operation == 'delete' and completed:
                    raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app', type=Path, required=True, help='built iOS Simulator companion .app')
    parser.add_argument('--output', type=Path, required=True, help='new directory for results and logs')
    arguments = parser.parse_args()
    run(arguments.app.resolve(), arguments.output.resolve())
