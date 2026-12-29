#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Create an unsigned rehearsal or a signed distribution export.

Never uploads, installs, launches, or invites testers. --signed allows Xcode's
automatic provisioning and requires unchanged, committed source. Signed exports
are internal-only unless --external-eligible is explicit; external review and
distribution remain separate steps. --app-store-candidate uses the production
configuration and an App Store eligible export. Account agreements must be
accepted by the account owner.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import plistlib
import re
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
CONTAINER_ID = 'net.qays.TeachingTimer'
WATCH_ID = CONTAINER_ID + '.watchkitapp'
COMPLICATION_ID = WATCH_ID + '.complications'


def module(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / file)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


artifact = module('pilot_artifact', 'inspect-artifact.py')
build = module('pilot_build', 'verify-build.py')


def source_state():
    """Read Git state without staging anything; ignored build evidence is allowed."""
    def git(*arguments):
        return subprocess.run(['git', *arguments], cwd=ROOT, check=True, text=True,
                              capture_output=True, timeout=30).stdout.strip()
    return dict(head=git('rev-parse', '--verify', 'HEAD'),
                dirty=bool(git('status', '--porcelain=v1', '--untracked-files=all')))


def verify_signed_source(before, after, archived_revision):
    if after['dirty']:
        raise ValueError('Source became dirty during signed preparation; refusing export')
    if after['head'] != before['head']:
        raise ValueError('Source HEAD changed during signed preparation; refusing export')
    if archived_revision != before['head']:
        raise ValueError('Archive revision does not exactly match the captured clean HEAD; refusing export')


def complication_path(watch):
    extensions = list((watch / 'PlugIns').glob('*.appex'))
    if len(extensions) != 1:
        raise ValueError('Expected exactly one embedded Watch complication extension')
    return extensions[0]


def package_checks(container, watch, complication):
    # Music access is optional and requested only by the paired phone.
    # Check the packaged values in both the archive and the exported IPA.
    key = 'NSAppleMusicUsageDescription'
    purpose = container.get(key)
    return dict(containerIdentifier=container.get('CFBundleIdentifier') == CONTAINER_ID,
                musicPurposeOnPhoneOnly=(isinstance(purpose, str) and bool(purpose.strip())
                                         and '$(' not in purpose and '${' not in purpose
                                         and key not in watch and key not in complication),
                watchIdentifier=watch.get('CFBundleIdentifier') == WATCH_ID,
                complicationIdentifier=complication.get('CFBundleIdentifier') == COMPLICATION_ID,
                complicationExtensionPoint=complication.get('NSExtension', {}).get(
                    'NSExtensionPointIdentifier') == 'com.apple.widgetkit-extension',
                complicationPackageType=complication.get('CFBundlePackageType') == 'XPC!',
                complicationPlatform=complication.get('CFBundleSupportedPlatforms') == ['WatchOS'],
                containerExportComplianceDeclared=container.get('ITSAppUsesNonExemptEncryption') is False,
                watchExportComplianceDeclared=watch.get('ITSAppUsesNonExemptEncryption') is False,
                complicationExportComplianceDeclared=complication.get('ITSAppUsesNonExemptEncryption') is False,
                independentWatch=(watch.get('WKWatchOnly') is True or watch.get('WKRunsIndependentlyOfCompanionApp') is True),
                watchApplication=watch.get('WKApplication') is True,
                noCompanionRequirement=('WKCompanionAppBundleIdentifier' not in watch or
                    (watch.get('WKRunsIndependentlyOfCompanionApp') is True and
                     watch.get('WKCompanionAppBundleIdentifier') == CONTAINER_ID)),
                versionsMatch=all(container.get(k) == watch.get(k) == complication.get(k) and bool(watch.get(k))
                                  for k in ('CFBundleVersion', 'CFBundleShortVersionString')),
                mindfulnessRuntime='mindfulness' in watch.get('WKBackgroundModes', []))


def branding_checks(container, watch, complication, *, store_candidate):
    def icon(info):
        return info.get('CFBundleIcons', {}).get('CFBundlePrimaryIcon', {}).get('CFBundleIconName')

    if store_candidate:
        channel, name, phone_icon, watch_icon = 'store', 'Session Clock', 'AppIconStore', 'AppIcon'
    else:
        channel, name, phone_icon, watch_icon = 'beta', 'Session Clock Beta', 'AppIcon', 'AppIconBeta'
    return {channel + 'DisplayNames': all(info.get('CFBundleDisplayName') == name
                                         for info in (container, watch, complication)),
            channel + 'PhoneIcon': icon(container) == phone_icon,
            channel + 'WatchIcon': icon(watch) == watch_icon}


def profile_checks(profile, identifier, team):
    entitlements = profile.get('Entitlements', {})
    expires = profile.get('ExpirationDate')
    return dict(explicitApplication=entitlements.get('application-identifier') == team + '.' + identifier,
                team=profile.get('TeamIdentifier') == [team],
                debuggingDisabled=entitlements.get('get-task-allow') is False,
                testFlight=entitlements.get('beta-reports-active') is True,
                notDeviceLimited='ProvisionedDevices' not in profile,
                notEnterprise=profile.get('ProvisionsAllDevices') is not True,
                unexpired=bool(expires and expires.replace(tzinfo=timezone.utc) > datetime.now(timezone.utc)))


def entitlement_checks(entitlements, identifier, team):
    return dict(application=entitlements.get('application-identifier') == team + '.' + identifier,
                team=entitlements.get('com.apple.developer.team-identifier') == team,
                debuggingDisabled=entitlements.get('get-task-allow') is False,
                testFlight=entitlements.get('beta-reports-active') is True)


def export_checks(ipa, output, team, store_candidate=False):
    unpacked = output / 'verified-export'
    with zipfile.ZipFile(ipa) as archive:
        for member in archive.infolist():
            if not (unpacked / member.filename).resolve().is_relative_to(unpacked.resolve()):
                raise ValueError('Export contains a path outside its extraction directory')
        archive.extractall(unpacked)
    containers = list((unpacked / 'Payload').glob('*.app'))
    if len(containers) != 1:
        raise ValueError('Expected exactly one exported distribution container')
    container = containers[0]
    watches = list(container.glob('Watch/*.app'))
    if len(watches) != 1:
        raise ValueError('Expected exactly one exported Watch payload')
    watch = watches[0]
    complication = complication_path(watch)
    payloads = [plistlib.loads((app / 'Info.plist').read_bytes())
                for app in (container, watch, complication)]
    checks = package_checks(*payloads)
    checks.update(branding_checks(*payloads, store_candidate=store_candidate))
    if store_candidate:
        checks['companionPrivacyManifestMatchesPolicy'] = artifact.privacy_manifest_matches_policy(
            container, companion=True)
    checks['watchPrivacyManifestMatchesPolicy'] = artifact.privacy_manifest_matches_policy(watch)
    signatures = {}
    profiles = {}
    entitlements = {}
    for kind, app, identifier in [('container', container, CONTAINER_ID), ('watch', watch, WATCH_ID),
                                   ('complication', complication, COMPLICATION_ID)]:
        signatures[kind] = artifact.command('codesign', '--verify', '--deep', '--strict', app).returncode == 0
        decoded = artifact.command('security', 'cms', '-D', '-i', app / 'embedded.mobileprovision')
        if decoded.returncode != 0:
            raise ValueError('Cannot decode ' + kind + ' distribution profile')
        profiles[kind] = profile_checks(plistlib.loads(decoded.stdout), identifier, team)
        signed_entitlements = artifact.command('codesign', '-d', '--entitlements', ':-', app)
        if signed_entitlements.returncode != 0:
            raise ValueError('Cannot inspect ' + kind + ' signed entitlements')
        entitlements[kind] = entitlement_checks(plistlib.loads(signed_entitlements.stdout), identifier, team)
    return dict(checks=checks, signatures=signatures, profiles=profiles, entitlements=entitlements,
                sha256=hashlib.sha256(ipa.read_bytes()).hexdigest(),
                passed=all(checks.values()) and all(signatures.values())
                and all(all(values.values()) for values in profiles.values())
                and all(all(values.values()) for values in entitlements.values()))


def main(argv=None):
    global ROOT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='New output directory; never overwrites')
    parser.add_argument('--signed', action='store_true', help='Permit automatic provisioning and export an IPA (internal-only by default)')
    audience = parser.add_mutually_exclusive_group()
    audience.add_argument('--external-eligible', action='store_true',
                          help='With --signed, permit eligibility for external TestFlight review')
    audience.add_argument('--app-store-candidate', action='store_true',
                          help='Use production branding; signed exports are eligible for App Store review')
    parser.add_argument('--source', type=Path, help='Separate clean application checkout; defaults to this repository')
    parser.add_argument('--build-number', help='Override all payload build numbers without editing committed source')
    parser.add_argument('--signing-config', type=Path, help='Private CI signing configuration; requires --signed')
    args = parser.parse_args(argv)
    if args.external_eligible and not args.signed:
        parser.error('--external-eligible requires --signed')
    external_eligible = args.external_eligible or args.app_store_candidate
    if args.signing_config and not args.signed:
        parser.error('--signing-config requires --signed')
    if args.build_number and not (re.fullmatch(r'[1-9][0-9]{0,8}', args.build_number)
                                  or re.fullmatch(r'[0-9]{6}\.[0-9]{4}\.[1-9][0-9]{0,8}', args.build_number)):
        parser.error('--build-number must be a positive integer or YYMMDD.HHmm.sequence')
    if args.source:
        ROOT = args.source.resolve()
        if not (ROOT / 'TeachingTimer.xcodeproj').is_dir():
            parser.error('--source must contain TeachingTimer.xcodeproj')
        build.ROOT = ROOT
    signing = None
    if args.signing_config:
        signing = json.loads(args.signing_config.read_text())
        if (set(signing.get('profiles', {})) != {CONTAINER_ID, WATCH_ID, COMPLICATION_ID}
                or not re.fullmatch(r'[A-Z0-9]{10}', signing.get('teamID', ''))
                or any(not re.fullmatch(r'[A-Fa-f0-9-]{36}', value) for value in signing['profiles'].values())
                or not Path(signing.get('xcconfig', '')).is_file()):
            parser.error('Invalid CI signing configuration')
    os.umask(0o077)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    archive = output / 'TeachingTimer.xcarchive'
    report = dict(stage='starting', signed=False, uploaded=False, installed=False,
                  appStoreValidation='not performed', journalAccess='not verified',
                  physicalPilot='not performed',
                  requestedAudience=('unsigned_rehearsal' if not args.signed
                                     else 'external_eligible' if external_eligible else 'internal_only'),
                  steps=[])
    def save():
        (output / 'readiness.json').write_text(json.dumps(report, indent=2) + '\n')
    def run(name, command):
        step = build.run_step(name, command, output, timeout=900)
        report['steps'].append(step)
        save()
        if step['status'] != 'passed':
            raise RuntimeError(f'{name} failed; see {output / (name + ".log")}')
    save()
    try:
        if args.signed:
            report['sourceBeforeBuild'] = source_state()
            if report['sourceBeforeBuild']['dirty']:
                raise ValueError('Signed preparation requires a clean committed source tree; '
                                 'commit intended changes first and use an ignored or external output directory')
            save()
        scheme, configuration = ('TeachingTimerAppStore', 'AppStore') if args.app_store_candidate else (
            'TeachingTimerTestFlight', 'TestFlight')
        command = ['xcodebuild', '-project', 'TeachingTimer.xcodeproj', '-scheme', scheme,
                   '-configuration', configuration, '-destination', 'generic/platform=iOS',
                   '-archivePath', str(archive)]
        if args.signed:
            command += ['SOURCE_REVISION=' + report['sourceBeforeBuild']['head']]
            command += ['-xcconfig', signing['xcconfig']] if signing else ['-allowProvisioningUpdates']
        else:
            command += ['CODE_SIGNING_ALLOWED=NO']
            if args.source:
                # Cross-checkout rehearsals need the same full revision identity
                # as publishing; ordinary local rehearsal retains its old behavior.
                command += ['SOURCE_REVISION=' + source_state()['head']]
        if args.build_number:
            command += ['CURRENT_PROJECT_VERSION=' + args.build_number]
        # An archive cleans its scheme's intermediates, even if another archive
        # from the same checkout is using them with a different -archivePath.
        with tempfile.TemporaryDirectory(dir=output, prefix='DerivedData-') as derived:
            run('build', command + ['-derivedDataPath', derived, 'archive'])
        inspection = artifact.inspect(archive, require_complication=True,
                                      require_companion_privacy=args.app_store_candidate)
        (output / 'artifact-inspection.json').write_text(json.dumps(inspection, indent=2) + '\n')
        watch, container = artifact.application_paths(archive)
        if container is None:
            raise ValueError('TestFlight requires the iPhone distribution app with its embedded Watch app')
        container_info = plistlib.loads((container / 'Info.plist').read_bytes())
        watch_info = plistlib.loads((watch / 'Info.plist').read_bytes())
        complication_info = plistlib.loads((complication_path(watch) / 'Info.plist').read_bytes())
        report.update(checks=package_checks(container_info, watch_info, complication_info), version=inspection['version'],
                      build=inspection['build'], revision=inspection['revision'])
        report['checks'].update(branding_checks(container_info, watch_info, complication_info,
                                                store_candidate=args.app_store_candidate))
        report['configuration'] = configuration
        if not all(report['checks'].values()) or not all(inspection['checks'].values()):
            raise ValueError('Archive identity, branding, packaging, resources or symbols failed validation')
        if args.build_number and (inspection['build'] != args.build_number or any(
                info.get('CFBundleVersion') != args.build_number
                for info in (container_info, watch_info, complication_info))):
            raise ValueError('Archive did not retain the requested build number')
        report['stage'] = 'unsigned_archive_verified'
        if args.signed:
            if not inspection['signatureValid'] or not inspection['unexpiredEmbeddedProfile']:
                raise ValueError('Signed Watch archive verification failed')
            report.update(stage='signed_archive_export_pending', signed=True)
            team = plistlib.loads((archive / 'Info.plist').read_bytes())['ApplicationProperties']['Team']
            options = dict(method='app-store-connect', destination='export', signingStyle='automatic',
                           teamID=team, manageAppVersionAndBuildNumber=False,
                           testFlightInternalTestingOnly=not external_eligible, uploadSymbols=True)
            if signing:
                if team != signing['teamID']:
                    raise ValueError('Archive team differs from CI signing configuration')
                options.update(signingStyle='manual', provisioningProfiles=signing['profiles'],
                               signingCertificate='Apple Distribution')
            options_file = output / 'ExportOptions.plist'
            options_file.write_bytes(plistlib.dumps(options))
            # Recheck immediately before export. The build phase records the
            # exact captured HEAD (plus -dirty if it saw edits while archiving).
            report['sourceAfterArchive'] = source_state()
            verify_signed_source(report['sourceBeforeBuild'], report['sourceAfterArchive'], inspection['revision'])
            report['sourceRevisionVerified'] = True
            save()
            run('export', ['xcodebuild', '-exportArchive', '-archivePath', str(archive),
                           '-exportOptionsPlist', str(options_file), '-exportPath', str(output / 'export'),
                           *([] if signing else ['-allowProvisioningUpdates'])])
            packages = list((output / 'export').glob('*.ipa'))
            if len(packages) != 1:
                raise ValueError('Expected one signed IPA export')
            report['export'] = export_checks(packages[0], output, team, args.app_store_candidate)
            if not report['export']['passed']:
                raise ValueError('Export signature, profile, identifier or branding checks failed')
            if args.app_store_candidate:
                report['stage'] = 'signed_app_store_candidate_export_verified'
            else:
                report['stage'] = ('signed_external_testflight_export_verified' if external_eligible
                                   else 'signed_internal_testflight_export_verified')
        save()
        print(json.dumps(report, indent=2))
    except Exception as error:
        report.update(failed=True, error=str(error))
        save()
        raise SystemExit(str(error))


if __name__ == '__main__':
    main()
