# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Exercise the actual release workflow gates without GitHub, Xcode or credentials."""
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import textwrap
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
RELEASE = (ROOT / '.github/workflows/testflight-release.yml').read_text()
WATCH = (ROOT / '.github/workflows/check.yml').read_text()
SPEC = importlib.util.spec_from_file_location('reuse_workflow_impact', ROOT / 'scripts/change-impact.py')
impact = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(impact)


def job(workflow, name):
    match = re.search(r'^  ' + re.escape(name) + r':\n(.*?)(?=^  [a-z][\w-]*:|\Z)', workflow, re.M | re.S)
    if match is None:
        raise AssertionError('Missing workflow job: ' + name)
    return match[1]


def field(block, name):
    match = re.search(r'^    ' + re.escape(name) + r':\s*([^\n]*)\n', block, re.M)
    if match is None:
        raise AssertionError('Missing job field: ' + name)
    value = match[1]
    if value in ('>-', '|', '>'):
        following = block[match.end():]
        return ' '.join(re.match(r'(?:      .*\n|\n)*', following)[0].split())
    return value


def step(block, name):
    match = re.search(r'^      - name: ' + re.escape(name) + r'\n(.*?)(?=^      - |\Z)', block, re.M | re.S)
    if match is None:
        raise AssertionError('Missing workflow step: ' + name)
    return match[1]


def shell(block):
    match = re.search(r'^        run: \|\n((?:          .*\n|\n)+)', block, re.M)
    if match is None:
        raise AssertionError('Missing workflow shell')
    return textwrap.dedent(match[1])


class Expression:
    """Small allowlisted GitHub-expression grammar, never Python eval.

    Only the operators/contexts used by these job gates are supported. Unknown
    syntax fails the test so a workflow edit cannot silently evade evaluation.
    """
    token = re.compile(r"\s*(?:('[^']*')|((?:needs|github|inputs|steps)(?:\.[A-Za-z_][\w-]*)+)"
                       r"|(always|cancelled|success|failure)\(\)|(==|!=|&&|\|\||!|\(|\)))")

    def __init__(self, expression, context, statuses=()):
        expression = expression.strip()
        if expression.startswith('${{') and expression.endswith('}}'):
            expression = expression[3:-2].strip()
        self.tokens, self.index, self.status_function = [], 0, False
        position = 0
        while position < len(expression):
            match = self.token.match(expression, position)
            if match is None:
                raise AssertionError('Unsupported workflow expression: ' + expression[position:])
            quoted, reference, function, operator = match.groups()
            if quoted is not None:
                self.tokens.append(('value', quoted[1:-1]))
            elif reference is not None:
                value = context
                for part in reference.split('.'):
                    value = value.get(part, '') if isinstance(value, dict) else ''
                self.tokens.append(('value', value))
            elif function is not None:
                self.status_function = True
                value = {'always': True, 'cancelled': context.get('cancelled', False),
                         'success': all(s == 'success' for s in statuses),
                         'failure': any(s == 'failure' for s in statuses)}[function]
                self.tokens.append(('value', value))
            else:
                self.tokens.append((operator, operator))
            position = match.end()

    def take(self, kind):
        if self.index < len(self.tokens) and self.tokens[self.index][0] == kind:
            value = self.tokens[self.index][1]
            self.index += 1
            return True, value
        return False, None

    def value(self):
        value = self.disjunction()
        if self.index != len(self.tokens):
            raise AssertionError('Unconsumed workflow expression')
        return value

    def disjunction(self):
        value = self.conjunction()
        while self.take('||')[0]:
            other = self.conjunction()
            value = value if value else other
        return value

    def conjunction(self):
        value = self.comparison()
        while self.take('&&')[0]:
            other = self.comparison()
            value = other if value else value
        return value

    def comparison(self):
        value = self.primary()
        for operator in ('==', '!='):
            if self.take(operator)[0]:
                other = self.primary()
                # GitHub compares these string contexts without case sensitivity.
                left = value.casefold() if isinstance(value, str) else value
                right = other.casefold() if isinstance(other, str) else other
                return left == right if operator == '==' else left != right
        return value

    def primary(self):
        if self.take('!')[0]:
            return not self.primary()
        if self.take('(')[0]:
            value = self.disjunction()
            if not self.take(')')[0]:
                raise AssertionError('Missing workflow closing parenthesis')
            return value
        present, value = self.take('value')
        if not present:
            raise AssertionError('Missing workflow expression operand')
        return value


def eligible(workflow, name, context):
    block = job(workflow, name)
    needed = field(block, 'needs').strip('[]').replace(' ', '').split(',')
    statuses = [context.get('needs', {}).get(name, {}).get('result', '') for name in needed]
    expression = Expression(field(block, 'if'), context, statuses)
    value = expression.value()
    # GitHub implicitly applies success() unless an explicit status check is used.
    return bool(value) and (expression.status_function or all(s == 'success' for s in statuses))


def context(paths=('TeachingTimer/ContentView.swift',), event='push', mode=None, ref='refs/heads/main'):
    values = impact.classify_paths(paths)
    if event == 'workflow_dispatch':
        values.update(mac_verify=True, release_verify=True, publish=True, workflow_changed=True)
    outputs = {key: 'true' if value else 'false' for key, value in values.items()}
    needed = {name: {'result': 'skipped'} for name in
              ('changes', 'source', 'verify-reused', 'verify', 'workflow-lint')}
    needed['changes'] = {'result': 'success', 'outputs': outputs}
    if event == 'workflow_dispatch':
        needed['workflow-lint']['result'] = 'success'
    if values['release_verify']:
        needed['source']['result'] = 'success'
        needed['verify-reused' if event == 'push' else 'verify']['result'] = 'success'
    if mode is None:
        mode = '' if event == 'push' else 'publish'
    return {'github': {'event_name': event, 'ref': ref}, 'inputs': {'mode': mode}, 'needs': needed,
            'steps': {'admission': {'outputs': {'admitted': 'true'}}}}


class VerificationReuseRoutingChecks(unittest.TestCase):
    def test_production_and_unknown_pushes_require_only_reused_verification(self):
        for path in ('TeachingTimer/ContentView.swift', 'PhoneSupport/SupportApp.swift', 'new-build-input'):
            with self.subTest(path=path):
                data = context([path])
                self.assertTrue(eligible(RELEASE, 'source', data))
                self.assertTrue(eligible(RELEASE, 'verify-reused', data))
                self.assertFalse(eligible(RELEASE, 'verify', data))
                self.assertTrue(eligible(RELEASE, 'release', data))
                self.assertTrue(eligible(WATCH, 'verify', data))
                self.assertFalse(eligible(WATCH, 'native-tools', data))

    def test_docs_and_tooling_cannot_enter_source_reuse_or_signing_jobs(self):
        for path, full_mac, native_tools in (
            ('README.md', False, False),
            ('scripts/testflight-release.py', False, False),
            ('tools/simulator-regression/ControlOutline.swift', False, True),
            ('scripts/simulator-smoke.py', True, False),
        ):
            with self.subTest(path=path):
                data = context([path])
                for name in ('source', 'verify-reused', 'verify', 'release'):
                    self.assertFalse(eligible(RELEASE, name, data), name)
                self.assertEqual(eligible(WATCH, 'verify', data), full_mac)
                self.assertEqual(eligible(WATCH, 'native-tools', data), native_tools)

    def test_workflow_lint_runs_in_watch_checks_on_push_and_separately_on_dispatch(self):
        files = ['.github/workflows/testflight-release.yml']
        push = context(files, event='push')
        self.assertTrue(eligible(WATCH, 'workflow-lint', push))
        self.assertFalse(eligible(RELEASE, 'workflow-lint', push))
        self.assertTrue(eligible(RELEASE, 'workflow-lint', context(event='workflow_dispatch')))

    def test_manual_modes_require_a_fresh_full_check_and_skip_reuse(self):
        environment = field(job(RELEASE, 'release'), 'environment')
        for mode in ('rehearsal', 'publish', 'store-candidate'):
            with self.subTest(mode=mode):
                data = context(event='workflow_dispatch', mode=mode)
                self.assertTrue(eligible(RELEASE, 'source', data))
                self.assertFalse(eligible(RELEASE, 'verify-reused', data))
                self.assertTrue(eligible(RELEASE, 'verify', data))
                self.assertTrue(eligible(RELEASE, 'release', data))
                self.assertEqual(Expression(environment, data).value(),
                                 'testflight-rehearsal' if mode == 'rehearsal' else 'testflight-maintainer')
                self.assertIn('python3 scripts/change-impact.py --all', job(RELEASE, 'changes'))

    def test_rehearsal_cannot_execute_credential_or_publication_steps(self):
        release = job(RELEASE, 'release')
        credential_steps = ('Install temporary signing credentials', 'Compile API authentication helper',
                            'Publish, monitor processing, and assign only Maintainer pilot')
        for event, mode in (('push', ''), ('workflow_dispatch', 'publish'), ('workflow_dispatch', 'store-candidate'),
                            ('workflow_dispatch', 'rehearsal')):
            with self.subTest(event=event, mode=mode):
                data = context(event=event, mode=mode)
                publishes = event == 'push' or mode in ('publish', 'store-candidate')
                for name in credential_steps:
                    condition = re.search(r'^        if: (.+)$', step(release, name), re.M)[1]
                    self.assertEqual(bool(Expression(condition, data).value()), publishes)
                    blocked = context(event=event, mode=mode)
                    blocked['steps']['admission']['outputs']['admitted'] = 'false'
                    self.assertFalse(Expression(condition, blocked).value())
                rehearsal = step(release, 'Rehearse without credentials or publishing API calls')
                condition = re.search(r'^        if: (.+)$', rehearsal, re.M)[1]
                self.assertEqual(bool(Expression(condition, data).value()), mode == 'rehearsal')
                self.assertEqual(Expression(field(release, 'environment'), data).value(),
                                 'testflight-maintainer' if publishes else 'testflight-rehearsal')

    def test_dispatch_rejects_invalid_mode_or_publish_ref_before_mac_and_at_release(self):
        code = shell(step(job(RELEASE, 'changes'), 'Classify changed files'))
        for ref in ('refs/heads/main', 'refs/heads/codex/feature', 'refs/tags/main'):
            for mode in ('rehearsal', 'publish', 'store-candidate', 'unknown', ''):
                with self.subTest(ref=ref, mode=mode), tempfile.TemporaryDirectory() as folder:
                    output = Path(folder) / 'output'
                    env = dict(os.environ, GITHUB_REF=ref, EVENT_NAME='workflow_dispatch',
                               RELEASE_MODE=mode, GITHUB_OUTPUT=str(output))
                    result = subprocess.run(['bash', '-e', '-c', code], cwd=ROOT,
                                            env=env, capture_output=True, timeout=10)
                    allowed = mode == 'rehearsal' or (
                        ref == 'refs/heads/main' and mode in ('publish', 'store-candidate'))
                    self.assertEqual(result.returncode == 0, allowed, result.stderr)
                    self.assertEqual(output.exists(), allowed)
                    if allowed:
                        self.assertIn('release_verify=true', output.read_text().splitlines())
                    # Even a successful classifier alone cannot bypass the final gate.
                    data = context(event='workflow_dispatch', mode=mode, ref=ref)
                    self.assertEqual(eligible(RELEASE, 'release', data), allowed)
                    data['needs']['verify']['result'] = 'failure'
                    self.assertFalse(eligible(RELEASE, 'release', data))

    def test_missing_push_before_cannot_force_manual_full_publication(self):
        code = shell(step(job(RELEASE, 'changes'), 'Classify changed files'))
        head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
        for before in ('', '0' * 40, 'unavailable', 'f' * 40, head):
            with self.subTest(before=before), tempfile.TemporaryDirectory() as folder:
                output = Path(folder) / 'output'
                env = dict(os.environ, GITHUB_REF='refs/heads/main', EVENT_NAME='push',
                           PUSH_BEFORE=before, GITHUB_SHA=head, GITHUB_OUTPUT=str(output))
                result = subprocess.run(['bash', '-e', '-c', code], cwd=ROOT,
                                        env=env, capture_output=True, timeout=10)
                if before == head:
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn('publish=false', output.read_text().splitlines())
                else:
                    self.assertNotEqual(result.returncode, 0, result.stdout)
                    self.assertFalse(output.exists())

    def test_manual_mac_tool_tests_run_once_per_distinct_source(self):
        verify = job(RELEASE, 'verify')
        self.assertIn('working-directory: source', step(
            verify, 'Verify application models, Simulator and unsigned archives'))
        for name in ('Check out release tools', 'Test release tooling'):
            condition = re.search(r'^        if: (.+)$', step(verify, name), re.M)[1]
            for workflow, extra_check in (('a' * 40, False), ('b' * 40, True)):
                data = {'github': {'workflow_sha': workflow, 'sha': 'a' * 40}}
                self.assertEqual(Expression(condition, data).value(), extra_check)

    def test_release_artifact_names_distinguish_attempts_of_the_same_run(self):
        for name, prefix in [('verify-reused', 'reused-watch-verification'),
                             ('verify', 'testflight-checks'), ('release', 'testflight-release')]:
            self.assertIn('name: ' + prefix + '-${{ github.run_id }}-${{ github.run_attempt }}',
                          job(RELEASE, name))

    def test_workflow_cancellation_blocks_release_even_after_successful_verification(self):
        for event in ('push', 'workflow_dispatch'):
            data = context(event=event)
            self.assertTrue(eligible(RELEASE, 'release', data))
            data['cancelled'] = True
            self.assertFalse(eligible(RELEASE, 'release', data))

    def test_failed_cancelled_skipped_or_missing_required_checks_block_signing(self):
        for event in ('push', 'workflow_dispatch'):
            required = ('changes', 'source', 'verify-reused' if event == 'push' else 'verify')
            for name in required:
                for result in ('failure', 'cancelled', 'skipped', '', 'in_progress'):
                    with self.subTest(event=event, name=name, result=result):
                        data = context(event=event)
                        data['needs'][name]['result'] = result
                        self.assertFalse(eligible(RELEASE, 'release', data))
                data = context(event=event)
                del data['needs'][name]
                self.assertFalse(eligible(RELEASE, 'release', data))

    def test_implicit_dependency_success_blocks_source_and_verification(self):
        for result in ('failure', 'cancelled', 'skipped', ''):
            with self.subTest(result=result):
                data = context()
                data['needs']['changes']['result'] = result
                self.assertFalse(eligible(RELEASE, 'source', data))
                self.assertFalse(eligible(RELEASE, 'verify-reused', data))
                data = context(event='workflow_dispatch')
                data['needs']['source']['result'] = result
                self.assertFalse(eligible(RELEASE, 'verify', data))

    def test_missing_manual_lint_and_inconsistent_verification_paths_block_signing(self):
        for event in ('push', 'workflow_dispatch'):
            required = 'success' if event == 'workflow_dispatch' else 'skipped'
            for result in ('success', 'skipped', 'failure', 'cancelled', '', 'in_progress'):
                with self.subTest(event=event, result=result):
                    data = context(event=event)
                    data['needs']['workflow-lint']['result'] = result
                    self.assertEqual(eligible(RELEASE, 'release', data), result == required)
            other = 'verify' if event == 'push' else 'verify-reused'
            for result in ('success', 'failure', 'cancelled', ''):
                data = context(event=event)
                data['needs'][other]['result'] = result
                self.assertFalse(eligible(RELEASE, 'release', data))

    def test_missing_publish_permission_cannot_release_a_push(self):
        for value in ('false', '', 'invalid'):
            data = context()
            data['needs']['changes']['outputs']['publish'] = value
            self.assertFalse(eligible(RELEASE, 'release', data))

    def test_immutable_source_full_manual_smoke_and_credential_boundaries(self):
        source = job(RELEASE, 'source')
        self.assertIn('source_sha: ${{ steps.source.outputs.sha }}', source)
        self.assertIn('ref: ${{ github.sha }}', source)
        self.assertIn("if sha != os.environ['GITHUB_SHA']:", source)
        for name in ('verify', 'release'):
            self.assertIn('ref: ${{ github.sha }}', job(RELEASE, name))
            self.assertNotIn('ref: ${{ needs.source.outputs.source_sha }}', job(RELEASE, name))
        self.assertNotIn('needs.verify.outputs.', RELEASE)
        self.assertIn('--simulator-smoke --prepare-ci-runtime', job(RELEASE, 'verify'))
        self.assertIn('runs-on: xcode-27', job(RELEASE, 'verify'))
        reuse = job(RELEASE, 'verify-reused')
        self.assertIn('ref: ${{ github.workflow_sha }}', reuse)
        self.assertIn('SOURCE_SHA: ${{ needs.source.outputs.source_sha }}', reuse)
        self.assertIn('--repository-id "$GITHUB_REPOSITORY_ID"', reuse)
        self.assertIn('--sha "$SOURCE_SHA"', reuse)
        self.assertNotIn('secrets.', reuse)
        self.assertNotIn('environment:', reuse)
        self.assertNotIn('continue-on-error:', reuse)
        self.assertNotIn('workflow_run:', RELEASE)
        self.assertNotIn('pull_request_target:', RELEASE)
        self.assertIn('if-no-files-found: error', job(WATCH, 'verify'))
        self.assertIn('verification-${{ github.sha }}-${{ github.run_attempt }}', job(WATCH, 'verify'))


class WorkflowMaintenanceChecks(unittest.TestCase):
    def test_watch_result_requires_explicit_routing_and_matching_job_results(self):
        code = shell(step(job(WATCH, 'required-result'), 'Require all applicable checks'))
        cases = [
            ('true', 'success', True),
            ('false', 'skipped', True),
            ('true', 'skipped', False),
            ('true', 'cancelled', False),
            ('true', 'failure', False),
            ('false', 'success', False),
            ('false', 'failure', False),
            ('', 'skipped', False),
            ('tru', 'skipped', False),
        ]
        for flag_name, result_name in [('WORKFLOW_CHANGED', 'WORKFLOW_LINT_RESULT'),
                                      ('MAC_VERIFY', 'VERIFY_RESULT'),
                                      ('NATIVE_TOOLS_VERIFY', 'NATIVE_TOOLS_RESULT')]:
            for flag, result, expected in cases:
                with self.subTest(flag_name=flag_name, flag=flag, result=result):
                    env = dict(os.environ, CHANGES_RESULT='success', LIGHTWEIGHT_RESULT='success',
                               WORKFLOW_CHANGED='false', WORKFLOW_LINT_RESULT='skipped',
                               MAC_VERIFY='false', VERIFY_RESULT='skipped',
                               NATIVE_TOOLS_VERIFY='false', NATIVE_TOOLS_RESULT='skipped')
                    env.update({flag_name: flag, result_name: result})
                    attempt = subprocess.run(['/bin/bash', '-e', '-c', code], env=env,
                                             capture_output=True, text=True, timeout=10)
                    self.assertEqual(attempt.returncode == 0, expected, attempt.stderr)

    def test_release_summary_explains_push_decisions_and_manual_rehearsal(self):
        code = shell(step(job(RELEASE, 'changes'), 'Summarize release routing'))
        cases = [('push', '', 'README.md', 'false'),
                 ('push', '', 'TeachingTimer/ContentView.swift', 'true'),
                 ('workflow_dispatch', 'rehearsal', 'README.md', 'true')]
        for event, mode, path, expected in cases:
            with self.subTest(event=event, path=path), tempfile.TemporaryDirectory() as directory:
                outputs = context([path], event=event, mode=mode)['needs']['changes']['outputs']
                summary = Path(directory) / 'summary.md'
                env = dict(os.environ, GITHUB_SHA='b' * 40, GITHUB_STEP_SUMMARY=str(summary),
                           EVENT_NAME=event, RELEASE_MODE=mode, APP_CHANGED=outputs['app_changed'],
                           RELEASE_VERIFY=outputs['release_verify'], PUBLISH=outputs['publish'])
                subprocess.run(['/bin/bash', '-e', '-c', code], env=env,
                               capture_output=True, check=True, timeout=10)
                content = summary.read_text()
                self.assertIn('- Source revision: ' + env['GITHUB_SHA'], content)
                self.assertIn('- Release verification selected: ' + expected, content)
                if event == 'push':
                    self.assertIn('- App inputs selected by classifier: ' + expected, content)
                    self.assertIn('- Automatic publication selected: ' + expected, content)
                else:
                    self.assertIn('- Requested mode: rehearsal', content)
                    self.assertNotIn('Automatic publication selected', content)


class VerificationReuseReceiptChecks(unittest.TestCase):
    def test_receipt_outputs_are_exported_only_after_successful_reuse(self):
        code = shell(step(job(RELEASE, 'verify-reused'),
                          'Require completed exact-source Watch checks and evidence'))
        for exit_code in (0, 3):
            with self.subTest(exit_code=exit_code), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                (root / 'scripts').mkdir()
                (root / 'reused-verification').mkdir()
                receipt = dict(runID=123, runAttempt=2, artifactID=456, artifactDigest='sha256:' + 'a' * 64)
                (root / 'reused-verification/receipt.json').write_text(json.dumps(receipt))
                # Even a pre-existing receipt must not be exported when the gate fails.
                (root / 'scripts/reuse-watch-verification.py').write_text(f'raise SystemExit({exit_code})\n')
                output = root / 'github-output'
                env = dict(os.environ, GITHUB_REPOSITORY='owner/repo', GITHUB_REPOSITORY_ID='99',
                           SOURCE_SHA='b' * 40, RUNNER_TEMP=str(root), GITHUB_OUTPUT=str(output))
                result = subprocess.run(['/bin/bash', '-e', '-c', code], cwd=root, env=env,
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, exit_code, result.stderr)
                if exit_code:
                    self.assertFalse(output.exists())
                else:
                    values = dict(line.split('=', 1) for line in output.read_text().splitlines())
                    self.assertEqual(values, dict(run_id='123', run_attempt='2', artifact_id='456',
                                                  artifact_digest=receipt['artifactDigest']))

    def test_signing_preflight_records_exact_identity_and_rejects_missing_fields(self):
        timing = step(job(RELEASE, 'release'), 'Record workflow timings and prepare notes')
        script = re.search(r"python3 - <<'PY'\n(.*?)\nPY", shell(timing), re.S)[1]
        def command(args, **kwargs):
            if args[0] == 'xcodebuild':
                return 'Xcode fixture\n'
            return json.dumps({'jobs': []} if args[-1].endswith('/jobs') else
                              dict(created_at='start', run_started_at='start', html_url='https://example.invalid/run'))
        identity = dict(WATCH_VERIFY_RUN='123', WATCH_VERIFY_ATTEMPT='2',
                        WATCH_VERIFY_ARTIFACT='456', WATCH_VERIFY_DIGEST='sha256:' + 'a' * 64)
        for event in ('push', 'workflow_dispatch'):
            for missing in (None, *identity):
                if event == 'workflow_dispatch' and missing is not None:
                    continue
                with self.subTest(event=event, missing=missing), tempfile.TemporaryDirectory() as directory:
                    env = dict(os.environ, RUNNER_TEMP=directory, TESTING_NOTES='fixture',
                               GITHUB_REPOSITORY='owner/repo', GITHUB_RUN_ID='9',
                               GITHUB_EVENT_NAME=event, GITHUB_SHA='b' * 40, **identity)
                    if missing:
                        env[missing] = ''
                    if event == 'workflow_dispatch':
                        env.update({key: '' for key in identity})
                    notes_dir = Path(directory) / 'testflight-notes'
                    notes_dir.mkdir()
                    (notes_dir / 'notes.json').write_text(json.dumps(dict(sourceSHA='b' * 40, notesSHA256='c' * 64, origin='repository')))
                    target = Path(directory) / 'ci-timing.json'
                    with patch.dict(os.environ, env, clear=True), patch('subprocess.check_output', side_effect=command):
                        if missing:
                            with self.assertRaises(SystemExit):
                                exec(compile(script, 'workflow-timing-preflight', 'exec'), {})
                            self.assertFalse(target.exists())
                            continue
                        exec(compile(script, 'workflow-timing-preflight', 'exec'), {})
                    value = json.loads(target.read_text())['verification']
                    self.assertEqual(value['source'], 'b' * 40)
                    self.assertEqual(value['mode'], 'watch-checks' if event == 'push' else 'manual-full')
                    if event == 'push':
                        self.assertEqual((value['runID'], value['runAttempt'], value['artifactID']), (123, 2, 456))
                        self.assertEqual(value['artifactDigest'], identity['WATCH_VERIFY_DIGEST'])
        release = job(RELEASE, 'release')
        self.assertLess(release.index('- name: Record workflow timings and prepare notes'),
                        release.index('- name: Install temporary signing credentials'))

    def test_publishers_share_a_non_interrupting_lane(self):
        release = job(RELEASE, 'release')
        self.assertIn("inputs.mode == 'rehearsal' && format('testflight-rehearsal-{0}', github.run_id)"
                      " || 'testflight-maintainer-publisher'", release)
        self.assertIn('cancel-in-progress: false', release)
        self.assertLess(release.index('Admit only current automatic releases'),
                        release.index('Install temporary signing credentials'))

    def test_lane_policy_allows_docs_but_skips_superseded_automatic_source(self):
        code = shell(step(job(RELEASE, 'release'), 'Admit only current automatic releases'))
        for event, path, admitted in (('push', None, True), ('push', 'README.md', True),
                                      ('push', 'TeachingTimer/ContentView.swift', False),
                                      ('push', 'new-build-input', False),
                                      ('workflow_dispatch', 'TeachingTimer/ContentView.swift', True)):
            with self.subTest(event=event, path=path), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                def git(*args):
                    return subprocess.check_output(['git', *args], cwd=root, text=True).strip()
                git('init', '-q')
                git('config', 'user.email', 'test@example.invalid')
                git('config', 'user.name', 'Release tests')
                (root / 'scripts').mkdir()
                shutil.copy2(ROOT / 'scripts/change-impact.py', root / 'scripts/change-impact.py')
                git('add', 'scripts')
                git('commit', '-qm', 'Selected immutable release source')
                source = git('rev-parse', 'HEAD')
                if path:
                    changed_file = root / path
                    changed_file.parent.mkdir(exist_ok=True)
                    changed_file.write_text('new main change')
                    git('add', path)
                    git('commit', '-qm', 'Advanced main')
                git('branch', '-M', 'main')
                git('remote', 'add', 'origin', str(root))
                git('update-ref', 'refs/remotes/origin/main', source)
                git('checkout', '-q', '--detach', source)
                output = root / 'github-output'
                summary = root / 'summary'
                env = dict(os.environ, EVENT_NAME=event, SOURCE_SHA=source,
                           GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=str(summary))
                result = subprocess.run(['/bin/bash', '-e', '-c', code], cwd=root, env=env,
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(output.read_text(), f'admitted={str(admitted).lower()}\n')
                self.assertEqual(summary.exists(), not admitted)
                if event == 'push':
                    git('remote', 'remove', 'origin')
                    output.unlink()
                    result = subprocess.run(['/bin/bash', '-e', '-c', code], cwd=root, env=env,
                                            capture_output=True, text=True, timeout=10)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertFalse(output.exists())

        release = job(RELEASE, 'release')
        self.assertIn('group: ${{', release)
        self.assertIn("format('testflight-rehearsal-{0}', github.run_id) || 'testflight-maintainer-publisher'", release)
        self.assertIn('cancel-in-progress: false', release)
        self.assertLess(release.index('- name: Admit only current automatic releases'),
                        release.index('- name: Install temporary signing credentials'))


if __name__ == '__main__':
    unittest.main()
