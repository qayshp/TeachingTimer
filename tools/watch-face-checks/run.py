#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Exercise the stopped-class controls in an already seeded Watch Simulator."""

import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import subprocess
import tempfile
import uuid

HERE = Path(__file__).resolve().parent
BUNDLE = 'com.qayshp.TeachingTimer'


def run(device, output, comparison=False, *, build_in=None, run_built_in=None):
    device = str(uuid.UUID(device)).upper()
    # xcodebuild's platform-qualified destination also prevents physical targeting.
    inventory = json.loads(subprocess.check_output(
        ['xcrun', 'simctl', 'list', 'devices', 'booted', '--json'], timeout=20))['devices']
    if not any(d['udid'].upper() == device for runtime, devices in inventory.items()
               if '.watchOS-' in runtime for d in devices):
        raise ValueError('Supply the UDID of a booted, disposable Watch Simulator.')
    subprocess.run(['xcrun', 'simctl', 'get_app_container', device, BUNDLE, 'app'],
                   check=True, stdout=subprocess.DEVNULL, timeout=20)

    output.mkdir(parents=True, exist_ok=False)
    result = output / 'Results.xcresult'
    method = 'testHandPositions' if comparison else 'testAccessibleActions'
    with ExitStack() as resources, (output / 'xcodebuild.log').open('w') as log:
        if run_built_in is not None:
            if not run_built_in.is_dir():
                raise ValueError('Missing the preceding test build: ' + str(run_built_in))
            derived_data = run_built_in
        elif build_in is not None:
            build_in.mkdir(exist_ok=False)
            derived_data = build_in
        else:
            derived_data = resources.enter_context(tempfile.TemporaryDirectory(prefix='WatchFaceChecks-'))
        action = 'test-without-building' if run_built_in is not None else 'test'
        subprocess.run([
            'xcodebuild', '-project', str(HERE / 'WatchFaceChecks.xcodeproj'),
            '-scheme', 'WatchFaceChecks', '-destination', 'platform=watchOS Simulator,id=' + device,
            '-parallel-testing-enabled', 'NO', '-derivedDataPath', derived_data,
            '-resultBundlePath', str(result), '-only-testing:WatchFaceChecks/WatchFaceChecks/' + method,
            'CODE_SIGN_IDENTITY=-', 'DEVELOPMENT_TEAM=', action
        ], check=True, stdout=log, stderr=subprocess.STDOUT, timeout=240)

    summary = json.loads(subprocess.check_output(
        ['xcrun', 'xcresulttool', 'get', 'test-results', 'summary', '--path', str(result)], timeout=30))
    (output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    destinations = [config['device']['deviceId'].upper() for config in summary['devicesAndConfigurations']]
    if (summary['result'], summary['passedTests'], summary['totalTestCount'], destinations) != (
            'Passed', 1, 1, [device]):
        raise RuntimeError(f'{method} did not pass on the requested simulator. See {result}')
    print(f'{method} passed on {device}. See {result}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--simulator', required=True, help='booted disposable Watch Simulator UDID')
    parser.add_argument('--output', type=Path, required=True, help='new directory for logs and result bundle')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--build-in', type=Path, help='build and test in new DerivedData owned by this matrix')
    group.add_argument('--run-built-in', type=Path, help='test the preceding matrix build without recompiling')
    args = parser.parse_args()
    run(args.simulator, args.output.resolve(), build_in=args.build_in, run_built_in=args.run_built_in)
