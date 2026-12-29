# SPDX-License-Identifier: MPL-2.0
from datetime import datetime, timedelta
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import plistlib
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
WATCH_MANIFEST = (ROOT / 'TeachingTimer/PrivacyInfo.xcprivacy').read_bytes()
spec = importlib.util.spec_from_file_location('pilot', ROOT / 'scripts/prepare-testflight.py')
pilot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pilot)


class TestFlightChecks(unittest.TestCase):
    @staticmethod
    def package(*, store_candidate=False):
        container = dict(CFBundleIdentifier=pilot.CONTAINER_ID, CFBundleVersion='28', CFBundleShortVersionString='1.0',
                         ITSAppUsesNonExemptEncryption=False,
                         CFBundleDisplayName='Session Clock' if store_candidate else 'Session Clock Beta')
        watch = dict(container, CFBundleIdentifier=pilot.WATCH_ID, WKWatchOnly=True,
                     WKApplication=True, WKBackgroundModes=['mindfulness'])
        complication = dict(container, CFBundleIdentifier=pilot.COMPLICATION_ID,
                            CFBundlePackageType='XPC!', CFBundleSupportedPlatforms=['WatchOS'],
                            NSExtension={'NSExtensionPointIdentifier': 'com.apple.widgetkit-extension'})
        container['NSAppleMusicUsageDescription'] = 'Show estimated time left in a song on the Watch.'
        phone_icon = 'AppIconStore' if store_candidate else 'AppIcon'
        watch_icon = 'AppIcon' if store_candidate else 'AppIconBeta'
        for info, icon in ((container, phone_icon), (watch, watch_icon)):
            info['CFBundleIcons'] = {'CFBundlePrimaryIcon': {'CFBundleIconName': icon}}
        return container, watch, complication

    def profile(self):
        return dict(TeamIdentifier=['TEAM'], ExpirationDate=datetime.now() + timedelta(days=30),
                    Entitlements={'application-identifier': 'TEAM.' + pilot.WATCH_ID,
                                  'get-task-allow': False, 'beta-reports-active': True})

    def exported_package(self, root, manifest=WATCH_MANIFEST,
                         *, store_candidate=False, companion_manifest=None):
        ipa = root / 'candidate.ipa'
        container, watch, complication = self.package(store_candidate=store_candidate)
        with zipfile.ZipFile(ipa, 'w') as archive:
            archive.writestr('Payload/TeachingTimerDistribution.app/Info.plist', plistlib.dumps(container))
            if companion_manifest is not None:
                archive.writestr('Payload/TeachingTimerDistribution.app/PrivacyInfo.xcprivacy', companion_manifest)
            archive.writestr('Payload/TeachingTimerDistribution.app/Watch/TeachingTimer.app/Info.plist',
                             plistlib.dumps(watch))
            archive.writestr('Payload/TeachingTimerDistribution.app/Watch/TeachingTimer.app/PlugIns/TeachingTimerComplications.appex/Info.plist',
                             plistlib.dumps(complication))
            if manifest is not None:
                archive.writestr('Payload/TeachingTimerDistribution.app/Watch/TeachingTimer.app/PrivacyInfo.xcprivacy',
                                 manifest)
        return ipa

    def export_command(self, *args):
        """Synthetic tool responses; never inspect a real signing identity."""
        app = Path(args[-1])
        if app.name == 'embedded.mobileprovision':
            app = app.parent
        identifier = (pilot.COMPLICATION_ID if app.suffix == '.appex' else
                      pilot.WATCH_ID if 'Watch' in app.parts else pilot.CONTAINER_ID)
        output = b''
        if args[:4] == ('security', 'cms', '-D', '-i'):
            profile = self.profile()
            profile['Entitlements']['application-identifier'] = 'TEAM.' + identifier
            output = plistlib.dumps(profile)
        elif args[:4] == ('codesign', '-d', '--entitlements', ':-'):
            output = plistlib.dumps({'application-identifier': 'TEAM.' + identifier,
                                      'com.apple.developer.team-identifier': 'TEAM',
                                      'get-task-allow': False, 'beta-reports-active': True})
        else:
            self.assertEqual(args[:4], ('codesign', '--verify', '--deep', '--strict'))
        return subprocess.CompletedProcess(args, 0, output, b'')

    def test_only_separate_distribution_identity_is_accepted(self):
        container, watch, complication = self.package()
        self.assertTrue(all(pilot.package_checks(container, watch, complication).values()))
        watch['CFBundleIdentifier'] = 'com.qayshp.TeachingTimer'
        self.assertFalse(pilot.package_checks(container, watch, complication)['watchIdentifier'])

    def test_optional_companion_requires_independence_and_matching_identity(self):
        container, watch, complication = self.package()
        watch.update(WKWatchOnly=False, WKRunsIndependentlyOfCompanionApp=True,
                     WKCompanionAppBundleIdentifier=pilot.CONTAINER_ID)
        self.assertTrue(all(pilot.package_checks(container, watch, complication).values()))
        watch['WKCompanionAppBundleIdentifier'] = 'wrong.example'
        self.assertFalse(pilot.package_checks(container, watch, complication)['noCompanionRequirement'])
        watch['WKRunsIndependentlyOfCompanionApp'] = False
        self.assertFalse(pilot.package_checks(container, watch, complication)['independentWatch'])

    def test_song_countdown_permission_is_present_only_on_the_phone(self):
        key = 'NSAppleMusicUsageDescription'
        for store in (False, True):
            container, watch, complication = self.package(store_candidate=store)
            for purpose in (None, '', '   ', 1, '$(MISSING)', '${MISSING}', 'Show song timing.'):
                with self.subTest(store=store, purpose=purpose):
                    if purpose is None:
                        container.pop(key)
                    else:
                        container[key] = purpose
                    checks = pilot.package_checks(container, watch, complication)
                    self.assertIs(checks['musicPurposeOnPhoneOnly'], purpose == 'Show song timing.')
            for unexpected in (watch, complication):
                unexpected[key] = container[key]
                self.assertFalse(pilot.package_checks(container, watch, complication)['musicPurposeOnPhoneOnly'])
                del unexpected[key]

    def test_incompatible_package_is_rejected(self):
        container, watch, complication = self.package()
        watch.update(CFBundleVersion='27', WKCompanionAppBundleIdentifier=pilot.CONTAINER_ID,
                     WKWatchOnly=False, WKBackgroundModes=[])
        checks = pilot.package_checks(container, watch, complication)
        for key in ('versionsMatch', 'noCompanionRequirement', 'independentWatch', 'mindfulnessRuntime'):
            self.assertFalse(checks[key], key)

    def test_complication_requires_correct_identity_platform_extension_point_and_versions(self):
        fields = [('CFBundleIdentifier', pilot.WATCH_ID, 'complicationIdentifier'),
                  ('CFBundleSupportedPlatforms', ['iPhoneOS'], 'complicationPlatform'),
                  ('CFBundlePackageType', 'APPL', 'complicationPackageType'),
                  ('NSExtension', {'NSExtensionPointIdentifier': 'wrong.extension'}, 'complicationExtensionPoint'),
                  ('CFBundleVersion', '27', 'versionsMatch'),
                  ('CFBundleShortVersionString', '2.0', 'versionsMatch')]
        for field, value, failed_check in fields:
            with self.subTest(field=field):
                container, watch, complication = self.package()
                complication[field] = value
                checks = pilot.package_checks(container, watch, complication)
                self.assertFalse(checks[failed_check])
                self.assertTrue(all(value for key, value in checks.items() if key != failed_check))

    def test_missing_or_multiple_complication_extensions_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            watch = Path(folder) / 'TeachingTimer.app'
            with self.assertRaisesRegex(ValueError, 'exactly one'):
                pilot.complication_path(watch)
            extension = watch / 'PlugIns/TeachingTimerComplications.appex'
            extension.mkdir(parents=True)
            self.assertEqual(pilot.complication_path(watch), extension)
            (watch / 'PlugIns/Unexpected.appex').mkdir()
            with self.assertRaisesRegex(ValueError, 'exactly one'):
                pilot.complication_path(watch)

    def test_all_payloads_require_explicit_export_compliance_declaration(self):
        for kind in ('container', 'watch', 'complication'):
            for value in (None, True, 0):
                with self.subTest(kind=kind, value=value):
                    container, watch, complication = self.package()
                    payload = {'container': container, 'watch': watch, 'complication': complication}[kind]
                    if value is None:
                        payload.pop('ITSAppUsesNonExemptEncryption')
                    else:
                        payload['ITSAppUsesNonExemptEncryption'] = value
                    checks = pilot.package_checks(container, watch, complication)
                    self.assertFalse(checks[kind + 'ExportComplianceDeclared'])
                    for other in {'container', 'watch', 'complication'} - {kind}:
                        self.assertTrue(checks[other + 'ExportComplianceDeclared'])

    def test_app_store_profile_is_distinct_from_development(self):
        profile = self.profile()
        self.assertTrue(all(pilot.profile_checks(profile, pilot.WATCH_ID, 'TEAM').values()))
        profile['Entitlements']['get-task-allow'] = True
        profile['ProvisionedDevices'] = ['synthetic-device']
        profile['Entitlements'].pop('beta-reports-active')
        checks = pilot.profile_checks(profile, pilot.WATCH_ID, 'TEAM')
        for key in ('debuggingDisabled', 'testFlight', 'notDeviceLimited'):
            self.assertFalse(checks[key], key)

    def test_wrong_expired_and_enterprise_profiles_are_rejected(self):
        profile = self.profile()
        profile.update(ExpirationDate=datetime.now() - timedelta(days=1), ProvisionsAllDevices=True)
        checks = pilot.profile_checks(profile, pilot.CONTAINER_ID, 'OTHER')
        for key in ('explicitApplication', 'team', 'unexpired', 'notEnterprise'):
            self.assertFalse(checks[key], key)

    def test_signed_entitlements_must_match_distribution_not_just_profile(self):
        values = {'application-identifier': 'TEAM.' + pilot.WATCH_ID,
                  'com.apple.developer.team-identifier': 'TEAM',
                  'get-task-allow': False, 'beta-reports-active': True}
        self.assertTrue(all(pilot.entitlement_checks(values, pilot.WATCH_ID, 'TEAM').values()))
        values['get-task-allow'] = True
        self.assertFalse(pilot.entitlement_checks(values, pilot.WATCH_ID, 'TEAM')['debuggingDisabled'])
        self.assertFalse(pilot.entitlement_checks(values, pilot.CONTAINER_ID, 'OTHER')['application'])

    def test_export_checks_all_signed_payloads_and_parses_xml_entitlements(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            ipa = self.exported_package(root)
            with patch.object(pilot.artifact, 'command', side_effect=self.export_command) as command:
                result = pilot.export_checks(ipa, root, 'TEAM')
            self.assertTrue(result['passed'])
            for key in ('betaDisplayNames', 'betaPhoneIcon', 'betaWatchIcon'):
                self.assertTrue(result['checks'][key], key)
            self.assertEqual(result['sha256'], hashlib.sha256(ipa.read_bytes()).hexdigest())
            self.assertEqual(result['signatures'], {'container': True, 'watch': True, 'complication': True})
            self.assertEqual(command.call_count, 9)
            # ':' requests plist output. A bare '-' can return human-readable
            # text on current codesign, which broke the first real export audit.
            entitlement_calls = [call.args for call in command.call_args_list
                                 if call.args[:3] == ('codesign', '-d', '--entitlements')]
            self.assertEqual(len(entitlement_calls), 3)
            self.assertTrue(all(call[3] == ':-' for call in entitlement_calls))

    def test_export_rejects_bad_signature_or_signed_entitlements_on_every_payload(self):
        for kind in ('container', 'watch', 'complication'):
            for failure in ('signature', 'entitlements'):
                with self.subTest(kind=kind, failure=failure), tempfile.TemporaryDirectory() as folder:
                    root = Path(folder)
                    ipa = self.exported_package(root)
                    def command(*args):
                        result = self.export_command(*args)
                        app = Path(args[-1])
                        actual_kind = ('complication' if app.suffix == '.appex' else
                                       'watch' if 'Watch' in app.parts else 'container')
                        if actual_kind != kind:
                            return result
                        if failure == 'signature' and args[1] == '--verify':
                            return subprocess.CompletedProcess(args, 1, b'', b'synthetic invalid signature')
                        if failure == 'entitlements' and args[1] == '-d':
                            values = plistlib.loads(result.stdout)
                            values['get-task-allow'] = True
                            return subprocess.CompletedProcess(args, 0, plistlib.dumps(values), b'')
                        return result
                    with patch.object(pilot.artifact, 'command', side_effect=command):
                        result = pilot.export_checks(ipa, root, 'TEAM')
                    self.assertFalse(result['passed'])
                    # Good profiles must not mask the actual signature failure.
                    self.assertTrue(all(all(values.values()) for values in result['profiles'].values()))

    def test_export_rejects_missing_malformed_or_unreviewed_watch_privacy_manifest(self):
        reviewed = plistlib.loads((ROOT / 'TeachingTimer/PrivacyInfo.xcprivacy').read_bytes())
        wrong_reason = plistlib.loads(plistlib.dumps(reviewed))
        wrong_reason['NSPrivacyAccessedAPITypes'][1]['NSPrivacyAccessedAPITypeReasons'] = ['8FFB.1']
        for manifest in (None, b'not a plist', b'<?xml version="1.0"?><plist><dict>',
                         plistlib.dumps(dict(reviewed, NSPrivacyTracking=True)), plistlib.dumps(wrong_reason)):
            with self.subTest(manifest=manifest), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                ipa = self.exported_package(root, manifest)
                with patch.object(pilot.artifact, 'command', side_effect=self.export_command):
                    result = pilot.export_checks(ipa, root, 'TEAM')
                self.assertFalse(result['passed'])
                self.assertFalse(result['checks']['watchPrivacyManifestMatchesPolicy'])
                self.assertTrue(all(value for key, value in result['checks'].items()
                                    if key != 'watchPrivacyManifestMatchesPolicy'))
                self.assertTrue(all(result['signatures'].values()))
                self.assertTrue(all(all(values.values()) for values in result['profiles'].values()))
                self.assertTrue(all(all(values.values()) for values in result['entitlements'].values()))

    def test_store_export_requires_the_companion_support_privacy_manifest(self):
        valid = (ROOT / 'PhoneSupport/PrivacyInfo.xcprivacy').read_bytes()
        watch_only = (ROOT / 'TeachingTimer/PrivacyInfo.xcprivacy').read_bytes()
        for manifest, expected in ((valid, True), (watch_only, False), (None, False)):
            with self.subTest(expected=expected, missing=manifest is None), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                ipa = self.exported_package(root, store_candidate=True, companion_manifest=manifest)
                with patch.object(pilot.artifact, 'command', side_effect=self.export_command):
                    result = pilot.export_checks(ipa, root, 'TEAM', store_candidate=True)
                self.assertEqual(result['passed'], expected)
                self.assertEqual(result['checks']['companionPrivacyManifestMatchesPolicy'], expected)
                self.assertTrue(all(value for key, value in result['checks'].items()
                                    if key != 'companionPrivacyManifestMatchesPolicy'))

    def test_archive_locates_watch_payload_without_changing_legacy_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            archive = Path(folder) / 'Pilot.xcarchive'
            container = archive / 'Products/Applications/TeachingTimerDistribution.app'
            watch = container / 'Watch/TeachingTimer.app'
            watch.mkdir(parents=True)
            (archive / 'Info.plist').write_bytes(plistlib.dumps({
                'ApplicationProperties': {'ApplicationPath': 'Applications/TeachingTimerDistribution.app'}}))
            self.assertEqual(pilot.artifact.application_paths(archive), (watch.resolve(), container.resolve()))
            (archive / 'Info.plist').unlink()
            self.assertEqual(pilot.artifact.application_paths(archive),
                             ((archive / 'Products/Applications/TeachingTimer.app').resolve(), None))

    def test_archive_rejects_ambiguous_and_escaping_application_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            archive = Path(folder) / 'Pilot.xcarchive'
            container = archive / 'Products/Applications/TeachingTimerDistribution.app'
            for name in ('One.app', 'Two.app'):
                (container / 'Watch' / name).mkdir(parents=True)
            metadata = archive / 'Info.plist'
            metadata.write_bytes(plistlib.dumps({'ApplicationProperties': {
                'ApplicationPath': 'Applications/TeachingTimerDistribution.app'}}))
            with self.assertRaises(ValueError):
                pilot.artifact.application_paths(archive)
            metadata.write_bytes(plistlib.dumps({'ApplicationProperties': {'ApplicationPath': '../../elsewhere'}}))
            with self.assertRaises(ValueError):
                pilot.artifact.application_paths(archive)

    def test_export_refuses_archive_traversal(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            ipa = root / 'bad.ipa'
            with zipfile.ZipFile(ipa, 'w') as archive:
                archive.writestr('../../escape', 'no')
            with self.assertRaises(ValueError):
                pilot.export_checks(ipa, root, 'TEAM')
            self.assertFalse((root / 'escape').exists())


class SignedSourceChecks(unittest.TestCase):
    head = 'a' * 40

    def prepare(self, states, *, signed=True, external_eligible=False, archived_revision=None,
                build_number=None, manual=False, separate_source=False):
        """Exercise orchestration with fake Xcode/inspection; no account access."""
        commands = []
        export_options = []
        inspection = dict(version='1.0', build=build_number or '31', revision=archived_revision or self.head,
                          checks={'fixture': True}, signatureValid=True, unexpiredEmbeddedProfile=True)
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'release'
            extra = []
            if build_number:
                extra += ['--build-number', build_number]
            if separate_source:
                source = Path(folder) / 'source'
                (source / 'TeachingTimer.xcodeproj').mkdir(parents=True)
                extra += ['--source', str(source)]
            if manual:
                config = Path(folder) / 'signing.xcconfig'; config.write_text('CODE_SIGN_STYLE = Manual\n')
                signing = Path(folder) / 'signing.json'
                signing.write_text(json.dumps(dict(teamID='TEAM000001', xcconfig=str(config), profiles={
                    pilot.CONTAINER_ID: '12345678-1234-1234-1234-123456789ABC',
                    pilot.WATCH_ID: '12345678-1234-1234-1234-123456789ABD',
                    pilot.COMPLICATION_ID: '12345678-1234-1234-1234-123456789ABE'})))
                extra += ['--signing-config', str(signing)]
            def run(name, command, destination, timeout):
                commands.append((name, command))
                if name == 'build':
                    derived = Path(command[command.index('-derivedDataPath') + 1])
                    self.assertEqual(derived.parent, destination)
                    self.assertTrue(derived.is_dir())
                    (derived / 'temporary.db').touch()
                    archive = destination / 'TeachingTimer.xcarchive'
                    container = archive / 'Products/Applications/TeachingTimerDistribution.app'
                    watch = container / 'Watch/TeachingTimer.app'
                    watch.mkdir(parents=True)
                    container_info, watch_info, complication_info = TestFlightChecks.package()
                    if build_number:
                        container_info['CFBundleVersion'] = watch_info['CFBundleVersion'] = complication_info['CFBundleVersion'] = build_number
                    (container / 'Info.plist').write_bytes(plistlib.dumps(container_info))
                    (watch / 'Info.plist').write_bytes(plistlib.dumps(watch_info))
                    extension = watch / 'PlugIns/TeachingTimerComplications.appex'
                    extension.mkdir(parents=True)
                    (extension / 'Info.plist').write_bytes(plistlib.dumps(complication_info))
                    (archive / 'Info.plist').write_bytes(plistlib.dumps({'ApplicationProperties': {
                        'ApplicationPath': 'Applications/TeachingTimerDistribution.app', 'Team': 'TEAM000001' if manual else 'TEAM'}}))
                elif name == 'export':
                    export_options.append(plistlib.loads((destination / 'ExportOptions.plist').read_bytes()))
                    (destination / 'export').mkdir()
                    (destination / 'export/candidate.ipa').touch()
                else:
                    self.fail('Unexpected account/build operation: ' + name)
                return dict(name=name, command=command, status='passed')
            with patch.object(pilot, 'ROOT', pilot.ROOT), patch.object(pilot.build, 'ROOT', pilot.build.ROOT), \
                    patch.object(pilot, 'source_state', side_effect=states) as state, \
                    patch.object(pilot.build, 'run_step', side_effect=run), \
                    patch.object(pilot.artifact, 'inspect', return_value=inspection), \
                    patch.object(pilot, 'export_checks', return_value={'passed': True}) as export, \
                    patch.object(pilot.os, 'umask'), redirect_stdout(io.StringIO()):
                error = None
                try:
                    pilot.main([str(output)] + (['--signed'] if signed else [])
                               + (['--external-eligible'] if external_eligible else []) + extra)
                except SystemExit as failure:
                    error = str(failure)
                for name, command in commands:
                    if name == 'build':
                        self.assertFalse(Path(command[command.index('-derivedDataPath') + 1]).exists())
                report = json.loads((output / 'readiness.json').read_text())
                return report, error, commands, state.call_count, export.call_count, export_options

    def test_signed_dirty_preflight_never_starts_account_or_build_operation(self):
        for external in (False, True):
            with self.subTest(external=external):
                report, error, commands, states, exports, options = self.prepare(
                    [{'head': self.head, 'dirty': True}], external_eligible=external)
                self.assertIn('clean committed source', error)
                self.assertTrue(report['failed'])
                self.assertEqual(commands, [])
                self.assertEqual((states, exports), (1, 0))
                self.assertEqual(options, [])

    def test_signed_clean_source_pins_exact_revision_and_checks_again_before_export(self):
        clean = {'head': self.head, 'dirty': False}
        report, error, commands, states, exports, options = self.prepare([clean, clean])
        self.assertIsNone(error)
        self.assertEqual([name for name, _ in commands], ['build', 'export'])
        self.assertIn('SOURCE_REVISION=' + self.head, commands[0][1])
        self.assertEqual((states, exports), (2, 1))
        self.assertTrue(report['sourceRevisionVerified'])
        self.assertEqual(report['sourceBeforeBuild'], report['sourceAfterArchive'])
        self.assertFalse(report['uploaded'])
        self.assertEqual(report['requestedAudience'], 'internal_only')
        self.assertEqual(report['stage'], 'signed_internal_testflight_export_verified')
        self.assertIs(options[0]['testFlightInternalTestingOnly'], True)

    def test_external_eligibility_requires_explicit_signed_mode_and_preserves_export_guards(self):
        clean = {'head': self.head, 'dirty': False}
        report, error, commands, states, exports, options = self.prepare(
            [clean, clean], external_eligible=True)
        self.assertIsNone(error)
        self.assertEqual([name for name, _ in commands], ['build', 'export'])
        self.assertIn('SOURCE_REVISION=' + self.head, commands[0][1])
        self.assertEqual((states, exports), (2, 1))
        self.assertTrue(report['sourceRevisionVerified'])
        self.assertEqual(report['sourceBeforeBuild'], report['sourceAfterArchive'])
        self.assertEqual(report['requestedAudience'], 'external_eligible')
        self.assertEqual(report['stage'], 'signed_external_testflight_export_verified')
        self.assertFalse(report['uploaded'])
        self.assertFalse(report['installed'])
        self.assertEqual(report['appStoreValidation'], 'not performed')
        self.assertEqual(options, [dict(method='app-store-connect', destination='export',
                                       signingStyle='automatic', teamID='TEAM',
                                       manageAppVersionAndBuildNumber=False,
                                       testFlightInternalTestingOnly=False, uploadSymbols=True)])

    def test_external_flag_without_signing_starts_no_build_or_account_operation(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'must-not-be-created'
            errors = io.StringIO()
            with patch.object(pilot, 'source_state') as state, \
                    patch.object(pilot.build, 'run_step') as run, redirect_stderr(errors), \
                    self.assertRaises(SystemExit) as failure:
                pilot.main([str(output), '--external-eligible'])
            self.assertEqual(failure.exception.code, 2)
            self.assertIn('--external-eligible requires --signed', errors.getvalue())
            state.assert_not_called()
            run.assert_not_called()
            self.assertFalse(output.exists())

    def test_signed_export_stops_for_source_changes_or_wrong_archive_revision(self):
        clean = {'head': self.head, 'dirty': False}
        cases = [({'head': self.head, 'dirty': True}, self.head),
                 ({'head': 'b' * 40, 'dirty': False}, self.head),
                 (clean, self.head + '-dirty'), (clean, self.head[:12]), (clean, 'b' * 40)]
        for external in (False, True):
            for after, revision in cases:
                with self.subTest(external=external, after=after, revision=revision):
                    report, error, commands, states, exports, _ = self.prepare(
                        [clean, after], external_eligible=external, archived_revision=revision)
                    self.assertIn('refusing export', error)
                    self.assertTrue(report['failed'])
                    self.assertEqual([name for name, _ in commands], ['build'])
                    self.assertEqual((states, exports), (2, 0))
                    self.assertNotIn('sourceRevisionVerified', report)

    def test_unsigned_rehearsal_still_allows_dirty_source(self):
        report, error, commands, states, exports, options = self.prepare(
            [], signed=False, archived_revision=self.head[:12] + '-dirty')
        self.assertIsNone(error)
        self.assertEqual(report['stage'], 'unsigned_archive_verified')
        self.assertEqual(report['configuration'], 'TestFlight')
        for key in ('betaDisplayNames', 'betaPhoneIcon', 'betaWatchIcon'):
            self.assertTrue(report['checks'][key], key)
        self.assertEqual([name for name, _ in commands], ['build'])
        self.assertIn('CODE_SIGNING_ALLOWED=NO', commands[0][1])
        self.assertNotIn('-allowProvisioningUpdates', commands[0][1])
        self.assertEqual((states, exports), (0, 0))
        self.assertEqual(report['requestedAudience'], 'unsigned_rehearsal')
        self.assertEqual(options, [])

    def test_git_state_detects_tracked_staged_and_untracked_edits_but_ignores_work(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            def git(*args):
                return subprocess.run(['git', '-C', str(root), *args], check=True, capture_output=True, text=True).stdout.strip()
            git('init')
            (root / '.gitignore').write_text('work/\n')
            tracked = root / 'source.swift'
            tracked.write_text('original\n')
            git('add', '.gitignore', 'source.swift')
            git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                '-c', 'commit.gpgsign=false', 'commit', '-m', 'fixture')
            with patch.object(pilot, 'ROOT', root):
                baseline = pilot.source_state()
                self.assertEqual(baseline, {'head': git('rev-parse', 'HEAD'), 'dirty': False})
                (root / 'work').mkdir()
                (root / 'work/build.log').write_text('ignored evidence\n')
                self.assertEqual(pilot.source_state(), baseline)
                tracked.write_text('changed\n')
                self.assertTrue(pilot.source_state()['dirty'])
                git('add', 'source.swift')
                self.assertTrue(pilot.source_state()['dirty'])
                tracked.write_text('original\n')
                git('add', 'source.swift')
                self.assertEqual(pilot.source_state(), baseline)
                (root / 'untracked.swift').write_text('new source\n')
                self.assertTrue(pilot.source_state()['dirty'])

    def test_ci_override_keeps_exact_source_and_all_payload_versions(self):
        clean = {'head': self.head, 'dirty': False}
        report, error, commands, _, _, _ = self.prepare([clean, clean], build_number='42', separate_source=True)
        self.assertIsNone(error)
        self.assertEqual(report['build'], '42')
        self.assertEqual(report['revision'], self.head)
        self.assertIn('CURRENT_PROJECT_VERSION=42', commands[0][1])
        self.assertTrue(report['sourceRevisionVerified'])

    def test_manual_ci_signing_uses_three_profiles_without_interactive_provisioning(self):
        clean = {'head': self.head, 'dirty': False}
        report, error, commands, _, _, options = self.prepare([clean, clean], manual=True)
        self.assertIsNone(error)
        self.assertIn('-xcconfig', commands[0][1])
        self.assertTrue(all('-allowProvisioningUpdates' not in command for _, command in commands))
        self.assertEqual(options[0]['signingStyle'], 'manual')
        self.assertEqual(set(options[0]['provisioningProfiles']), {pilot.CONTAINER_ID, pilot.WATCH_ID, pilot.COMPLICATION_ID})
        self.assertTrue(options[0]['testFlightInternalTestingOnly'])
        self.assertEqual(report['stage'], 'signed_internal_testflight_export_verified')

    def test_separate_checkout_rehearsal_pins_full_source_revision_too(self):
        clean = {'head': self.head, 'dirty': False}
        report, error, commands, _, _, _ = self.prepare([clean], signed=False,
            separate_source=True, build_number='42')
        self.assertIsNone(error)
        self.assertEqual(report['revision'], self.head)
        self.assertIn('SOURCE_REVISION=' + self.head, commands[0][1])
        self.assertEqual(report['stage'], 'unsigned_archive_verified')
