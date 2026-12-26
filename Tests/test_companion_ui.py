# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Exercise the iPhone test runner's boundaries without a Simulator."""
import importlib.util
import json
from pathlib import Path
import plistlib
import subprocess
import tempfile
import unittest
from unittest.mock import call, patch
import uuid


PATH = Path(__file__).resolve().parents[1] / 'tools/companion-checks/run.py'
SPEC = importlib.util.spec_from_file_location('companion_ui', PATH)
ui = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ui)


def runtime(version, model='iPhone 18 Pro', arch='arm64'):
    return dict(platform='iOS', identifier=version, version=version, buildversion='24C64',
                isAvailable=True, supportedArchitectures=[arch],
                supportedDeviceTypes=[dict(name=model, identifier=model)])


class CompanionChecks(unittest.TestCase):
    def test_device_specific_runtime_does_not_displace_compatible_pair(self):
        options = [runtime('27.1'), runtime('27.2', 'iPhone Duo'), runtime('27.2'),
                   runtime('27.3', arch='x86_64'), dict(runtime('28.0'), isAvailable=False)]
        self.assertEqual(ui.select_phone(options, '26.0', 'arm64'), ('27.2', 'iPhone 18 Pro'))
        with self.assertRaises(RuntimeError):
            ui.select_phone(options, '27.3', 'arm64')

    def test_seed_never_overwrites_a_report(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(ui, 'simctl', return_value=folder):
            path = ui.seed_report('synthetic')
            original = path.read_bytes()
            with self.assertRaises(FileExistsError):
                ui.seed_report('synthetic')
            self.assertEqual(path.read_bytes(), original)

    def test_build_failure_propagates_and_removes_only_the_new_phone(self):
        device = str(uuid.uuid4()).upper()
        inventory = json.dumps(dict(runtimes=[runtime('27.3')]))
        with tempfile.TemporaryDirectory() as folder, patch.object(ui.platform, 'machine', return_value='arm64'), \
             patch.object(ui, 'simctl', side_effect=[inventory, device, '', '', '', '']) as control, \
             patch.object(ui, 'run_case', side_effect=subprocess.CalledProcessError(65, 'xcodebuild')):
            app = Path(folder)
            (app / 'Info.plist').write_bytes(plistlib.dumps(dict(
                CFBundleIdentifier=ui.BUNDLE, DTPlatformName='iphonesimulator', MinimumOSVersion='26.0')))
            with self.assertRaises(subprocess.CalledProcessError):
                ui.run(app, app / 'output')
            self.assertEqual(control.call_args_list[-2:], [
                call('shutdown', device, timeout=90), call('delete', device, timeout=90)])

    def test_install_timeout_is_retained_even_if_cleanup_times_out(self):
        device = str(uuid.uuid4()).upper()
        inventory = json.dumps(dict(runtimes=[runtime('27.3')]))
        errors = [subprocess.TimeoutExpired(action, 90) for action in ('install', 'shutdown', 'delete')]
        with tempfile.TemporaryDirectory() as folder, patch.object(ui.platform, 'machine', return_value='arm64'), \
             patch.object(ui, 'simctl', side_effect=[inventory, device, '', *errors]) as control, \
             patch.object(ui, 'run_case') as cases:
            app = Path(folder)
            (app / 'Info.plist').write_bytes(plistlib.dumps(dict(
                CFBundleIdentifier=ui.BUNDLE, DTPlatformName='iphonesimulator', MinimumOSVersion='26.0')))
            with self.assertRaises(subprocess.TimeoutExpired) as raised:
                ui.run(app, app / 'output')
            self.assertIs(raised.exception, errors[0])
            self.assertEqual(control.call_args, call('delete', device, timeout=90))
            cases.assert_not_called()
            log = (app / 'output/steps.log').read_text()
            for error in errors:
                self.assertIn(error.cmd + ' failed', log)

    def test_rejects_empty_skipped_and_wrong_destination_results(self):
        device = str(uuid.uuid4()).upper()
        for passed, total, destination in [(0, 0, device), (0, 1, device), (1, 1, 'other')]:
            result = dict(result='Passed', passedTests=passed, totalTestCount=total,
                          devicesAndConfigurations=[dict(device=dict(deviceId=destination))])
            with self.subTest(result=result), tempfile.TemporaryDirectory() as folder, \
                 patch.object(ui.subprocess, 'run'), patch.object(ui.subprocess, 'check_output', return_value=json.dumps(result)):
                with self.assertRaises(RuntimeError):
                    ui.run_case('testGuides', device, folder, Path(folder))
