#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Run build/archive checks and preserve logs/metadata even when a step fails."""
import argparse
from datetime import datetime, timezone
import json
import os
import signal
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
NATIVE_TOOL_STEPS = {'xcode', 'developer-directory', 'sdks', 'swift', 'repository',
                     'control-outline-smoke', 'simulator-tools', 'screen-text-smoke'}


def source_state():
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    dirty = bool(subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True).strip())
    return revision, dirty


def ci_identity():
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        return None
    fields = {
        'repository': 'GITHUB_REPOSITORY',
        'repositoryID': 'GITHUB_REPOSITORY_ID',
        'workflowRef': 'GITHUB_WORKFLOW_REF',
        'workflowSHA': 'GITHUB_WORKFLOW_SHA',
        'runID': 'GITHUB_RUN_ID',
        'runAttempt': 'GITHUB_RUN_ATTEMPT',
        'event': 'GITHUB_EVENT_NAME',
        'ref': 'GITHUB_REF',
    }
    return {key: os.environ.get(variable, '') for key, variable in fields.items()}


def run_step(name, command, output, timeout=None):
    # The two-size matrix includes independent lifecycle and accessibility budgets.
    if timeout is None:
        timeout = 1800 if name == 'simulator-smoke' else 1200
    started = time.monotonic()
    record = {'name': name, 'command': command, 'startedAt': datetime.now(timezone.utc).isoformat()}
    with (output / (name + '.log')).open('wb') as log:
        try:
            process = subprocess.Popen(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            try:
                code = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                # Stop the entire build process group, not just the parent shell.
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
                raise
            record['exitCode'] = code
            record['status'] = 'passed' if code == 0 else 'failed'
        except (OSError, subprocess.TimeoutExpired) as error:
            record.update(status='failed', error=type(error).__name__)
    record['elapsedSeconds'] = round(time.monotonic() - started, 3)
    return record


def verification_steps(output):
    steps = [
        ('xcode', ['xcodebuild', '-version']),
        ('developer-directory', ['xcode-select', '-p']),
        ('sdks', ['xcodebuild', '-showsdks']),
        ('swift', ['xcrun', 'swift', '--version']),
        ('repository', ['python3', 'scripts/check-repository.py']),
        ('control-outline-smoke', ['sh', 'scripts/check-control-outline.sh', str(output / 'control-outline-smoke')]),
        ('models', ['sh', 'scripts/check.sh']),
        ('tools', ['sh', 'scripts/check-tools.sh']),
        ('information-qr', ['swift', 'scripts/information-qr.swift', '--check', 'TeachingTimer/Information']),
        ('simulator', ['xcodebuild', '-project', 'TeachingTimer.xcodeproj', '-scheme', 'TeachingTimer',
                       '-configuration', 'Debug', '-destination', 'generic/platform=watchOS Simulator',
                       '-derivedDataPath', str(output / 'DerivedData'),
                       '-resultBundlePath', str(output / 'Simulator.xcresult'), 'CODE_SIGN_IDENTITY=-', 'DEVELOPMENT_TEAM=', 'build']),
        ('companion-simulator', ['xcodebuild', '-project', 'TeachingTimer.xcodeproj', '-scheme', 'TeachingTimerTestFlight',
                                 '-configuration', 'TestFlight', '-destination', 'generic/platform=iOS Simulator',
                                 '-derivedDataPath', str(output / 'CompanionDerivedData'), 'CODE_SIGNING_ALLOWED=NO', 'build']),
        ('simulator-tools', ['sh', 'scripts/check-simulator-tools.sh', str(output / 'simulator-tools')]),
        ('screen-text-smoke', [str(output / 'simulator-tools/check-screen-text'),
                               str(output / 'simulator-tools/ScreenText'), str(output / 'screen-text-smoke')]),
        ('archive', ['sh', 'scripts/check-archive.sh', str(output / 'development-archive')]),
        ('distribution-rehearsal', ['sh', 'scripts/prepare-testflight.sh', str(output / 'distribution-archive')]),
        ('store-rehearsal', ['sh', 'scripts/prepare-testflight.sh', str(output / 'store-archive'),
                             '--app-store-candidate', '--source', '.']),
    ]
    return steps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='New artifact directory; never overwrites')
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument('--simulator-smoke', action='store_true',
                       help='Run recovery/retirement checks on disposable small and large Watches')
    scope.add_argument('--native-tools-only', action='store_true',
                       help='Build standalone Simulator tools and run the OCR and outline fixtures')
    parser.add_argument('--prepare-ci-runtime', action='store_true',
                        help='Prepare the matching Watch runtime on GitHub-hosted runners only')
    args = parser.parse_args()
    if args.prepare_ci_runtime and not args.simulator_smoke:
        parser.error('--prepare-ci-runtime requires --simulator-smoke')
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    revision, dirty = source_state()
    report = {'schemaVersion': 2, 'revision': revision, 'sourceDirty': dirty, 'distributionSigned': False, 'simulatorSigning': 'ad-hoc', 'uploaded': False, 'installed': False,
              'scope': 'Unsigned structural/build checks, not distribution approval or device validation', 'steps': []}
    identity = ci_identity()
    if identity is not None:
        report['ci'] = identity
    steps = verification_steps(output)
    if args.native_tools_only:
        steps = [(name, command) for name, command in steps if name in NATIVE_TOOL_STEPS]
        report['scope'] = 'Standalone Simulator tool builds and native OCR/outline checks'
    if args.simulator_smoke:
        index = next(i for i, (name, _) in enumerate(steps) if name == 'simulator') + 1
        steps.insert(index, ('simulator-smoke', [
            'python3', 'scripts/simulator-smoke.py',
            '--watch-size', 'matrix',
            '--app', str(output / 'DerivedData/Build/Products/Debug-watchsimulator/TeachingTimer.app'),
            '--output', str(output / 'simulator-smoke')]))
    if args.prepare_ci_runtime:
        index = next(i for i, (name, _) in enumerate(steps) if name == 'simulator-smoke')
        steps.insert(index, ('prepare-watch-runtime', [
            'python3', 'scripts/prepare-ci-watch-runtime.py',
            '--output', str(output / 'runtime-preparation')]))
    report['bootedSimulatorRequested'] = args.simulator_smoke
    report['hostedRuntimePreparationRequested'] = args.prepare_ci_runtime
    try:
        if dirty:
            raise SystemExit('Verification requires a clean source checkout; see ' + str(output / 'verification.json'))
        for name, command in steps:
            print('Running ' + name, flush=True)
            result = run_step(name, command, output)
            report['steps'].append(result)
            (output / 'verification.json').write_text(json.dumps(report, indent=2) + '\n')
            if result['status'] != 'passed':
                raise SystemExit('Failed ' + name + '; see ' + str(output / (name + '.log')))
    finally:
        # A successful stage list alone cannot attest the exact source that ran.
        # Preserve failed-stage diagnostics even if final Git inspection fails.
        report['sourceRevisionAfter'] = None
        report['sourceDirtyAfter'] = None
        try:
            report['sourceRevisionAfter'], report['sourceDirtyAfter'] = source_state()
        except (OSError, subprocess.SubprocessError) as error:
            report['sourceVerificationError'] = type(error).__name__
        report['complete'] = (len(report['steps']) == len(steps)
                              and all(s['status'] == 'passed' for s in report['steps'])
                              and not dirty
                              and report['sourceRevisionAfter'] == revision
                              and report['sourceDirtyAfter'] is False)
        (output / 'verification.json').write_text(json.dumps(report, indent=2) + '\n')
    if not report['complete']:
        raise SystemExit('Source must remain clean and unchanged throughout verification; see '
                         + str(output / 'verification.json'))
    scope_label = 'Native Simulator tool checks' if args.native_tools_only else 'Build and unsigned archive checks'
    print(scope_label + ' passed. Artifacts: ' + str(output))

if __name__ == '__main__':
    main()
