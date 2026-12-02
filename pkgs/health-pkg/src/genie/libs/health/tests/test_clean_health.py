import os
import multiprocessing
import re
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import yaml

from genie.libs.health.clean import (CleanHealthIntegration, CleanHealthRuntime, load_clean_health,
                                     clean_health_processors)


class TestCleanHealthDatafile(unittest.TestCase):
    def setUp(self):
        self.device = SimpleNamespace(name='uut', os='iosxe', testbed=None)
        from genie.libs.sdk.apis.iosxe.health.health import health_core
        self.device.api = SimpleNamespace(get_api=lambda *_: health_core)

    def test_builtin_selection_uses_health_template_and_stage_selectors(self):
        prepared = load_clean_health(self.device, {
            'checks': ['cpu', 'crashinfo'],
            'health_settings': {'threshold': {'cpu': 75}},
        })
        names = {name for section in prepared['sections'] for name in section}
        self.assertIn('cpu', names)
        self.assertIn('crashinfo', names)
        self.assertIn('crashinfo_pre_check', names)
        self.assertNotIn('memory', names)
        self.assertEqual(prepared['settings']['threshold']['cpu'], 75)
        self.assertEqual(prepared['settings']['devices'], {'uut': 'iosxe'})
        self.assertFalse(prepared['settings']['checks']['core'])
        self.assertTrue(prepared['settings']['checks']['cpu'])
        self.assertIn('type:TestSection', str(prepared['sections']))
        setup = next(section['crashinfo_pre_check'] for section in prepared['sections']
                     if 'crashinfo_pre_check' in section)
        from genie.utils import Dq
        selector = Dq({'actions': setup}).get_values('health_tc_sections')[0]
        self.assertRegex('Connect', selector)
        self.assertRegex('Connect(2)', selector)
        self.assertIsNone(re.search(selector, 'ExecuteCommand'))
        self.assertIsNone(re.search(selector, 'ConnectMock'))
        self.assertEqual(len(clean_health_processors(prepared)), len(names))

    def test_custom_file_keeps_its_actions_and_selectors(self):
        content = '''pyats_health_processors:
  source:
    class: health.Health
    pkg: genie.libs.health
  test_sections:
    - custom:
        - execute:
            device: uut
            command: show version
            health_tc_sections: ["custom.*"]
            processor: post
'''
        with tempfile.TemporaryDirectory() as temp:
            path = os.path.join(temp, 'health.yaml')
            with open(path, 'w') as stream:
                stream.write(content)
            prepared = load_clean_health(self.device, {'health_file': path})
        action = prepared['sections'][0]['custom'][0]['execute']
        self.assertEqual(action['health_tc_sections'], ['custom.*'])
        self.assertEqual(action['command'], 'show version')

    def test_device_maps_are_scoped_to_each_worker_after_settings_overrides(self):
        content = {'pyats_health_processors': {
            'source': {'pkg': 'genie.libs.health', 'class': 'health.Health'},
            'health_settings': {'devices': {'uut': 'iosxe', 'other': 'nxos'},
                                'threshold': {'cpu': 75}},
            'test_sections': [{'custom': [{'api': {
                'common_api': True, 'function': 'get_testcase_name', 'processor': 'post'}}]}]}}
        with tempfile.TemporaryDirectory() as temp:
            path = os.path.join(temp, 'health.yaml')
            with open(path, 'w') as stream:
                yaml.safe_dump(content, stream)
            for health_file in (None, path):
                for name, os_name in [('uut', 'iosxe'), ('other', 'nxos')]:
                    device = SimpleNamespace(name=name, os=os_name, testbed=None)
                    configuration = {'health_settings': {
                        'devices': {'different': 'iosxr', 'uut': 'iosxe'},
                        'threshold': {'cpu': 80}}}
                    configuration.update({'health_file': health_file} if health_file
                                         else {'checks': ['cpu']})
                    with self.subTest(health_file=bool(health_file), worker=name):
                        prepared = load_clean_health(device, configuration)
                        self.assertEqual(prepared['settings']['devices'], {name: os_name})
                        self.assertEqual(prepared['settings']['threshold']['cpu'], 80)
                        self.assertEqual(configuration['health_settings']['devices'],
                                         {'different': 'iosxr', 'uut': 'iosxe'})
            with open(path) as stream:
                self.assertEqual(yaml.safe_load(stream), content)

    def test_custom_file_translates_only_section_selectors_and_preserves_phases(self):
        content = '''pyats_health_processors:
  source:
    class: health.Health
    pkg: genie.libs.health
  test_sections:
    - custom:
        - execute:
            device: uut
            command: type:TestCase
            health_tc_sections: [type:TestCase]
            processor: pre
        - execute:
            device: uut
            command: show version
            health_tc_sections: [type:CommonSetup, "custom.*"]
            processor: post
'''
        with tempfile.TemporaryDirectory() as temp:
            path = os.path.join(temp, 'health.yaml')
            with open(path, 'w') as stream:
                stream.write(content)
            for checks in (None, ['custom']):
                with self.subTest(checks=checks), \
                        self.assertLogs('genie.libs.health.clean', level='INFO') as logs:
                    prepared = load_clean_health(self.device, {
                        'health_file': path, 'checks': checks})
                pre, post = [entry['execute'] for entry in prepared['sections'][0]['custom']]
                self.assertEqual(pre['health_tc_sections'], ['type:TestSection'])
                self.assertEqual(pre['command'], 'type:TestCase')
                self.assertEqual(pre['processor'], 'pre')
                self.assertEqual(post['processor'], 'post')
                self.assertEqual(post['health_tc_sections'][1], 'custom.*')
                self.assertRegex('Connect', post['health_tc_sections'][0])
                self.assertIsNone(re.search(post['health_tc_sections'][0], 'ExecuteCommand'))
                self.assertEqual(len(logs.output), 2)
                self.assertIn('type:TestCase to type:TestSection', logs.output[0])
                self.assertIn('type:CommonSetup to', logs.output[1])

    def test_connected_builtin_baseline_preserves_yaml_phase(self):
        from genie.utils import Dq
        self.device.connected = True
        integration = CleanHealthIntegration(self.device, {'checks': ['core', 'crashinfo']})
        for processor in integration.processors():
            params = processor.keywords['parameters']
            if params['name'].endswith('_pre_check'):
                self.assertEqual(Dq({'data': params['data']}).get_values('processor'), ['post'])

    def test_requires_explicit_checks_and_rejects_unknown_builtins(self):
        with self.assertRaises(ValueError):
            load_clean_health(self.device, {})
        with self.assertRaises(ValueError):
            load_clean_health(self.device, {'checks': ['not-a-check']})

    def test_artifact_checks_use_collection_mode_and_roll_up(self):
        self.device.connected = True
        integration = CleanHealthIntegration(
            self.device, {'checks': ['core', 'crashinfo']})
        processors = integration.processors()
        for processor in processors:
            self.assertTrue(processor.keywords['result_rollup'])
            params = processor.keywords['parameters']
            self.assertTrue(params['affect_result'])
            if params['name'] in ('core', 'crashinfo', 'core_pre_check', 'crashinfo_pre_check'):
                from genie.utils import Dq
                self.assertIn(True, Dq({'data': params['data']}).get_values('collect_to_runinfo'))
                self.assertEqual(Dq({'data': params['data']}).get_values('skip_unsupported'), [])

    def test_disconnected_first_stage_defers_artifacts_until_baseline(self):
        self.device.connected = False
        integration = CleanHealthIntegration(self.device, {'checks': ['core']})
        names = [p.keywords['parameters']['name'] for p in integration.processors()]
        self.assertIn('core_pre_check', names)
        self.assertNotIn('core', names)
        self.device.connected = True
        integration.stage_finished()
        names = [p.keywords['parameters']['name'] for p in integration.processors()]
        self.assertIn('core', names)
        self.assertNotIn('core_pre_check', names)

    def test_settings_can_retain_verified_device_files(self):
        from genie.utils import Dq
        self.device.connected = True
        integration = CleanHealthIntegration(self.device, {
            'checks': ['core', 'crashinfo'],
            'health_settings': {'delete_files': False}})
        integration.stage_finished()
        for processor in integration.processors():
            params = processor.keywords['parameters']
            data = Dq({'data': params['data']})
            if params['name'] == 'core':
                self.assertEqual(data.get_values('delete_core'), [False])
            if params['name'] == 'crashinfo':
                self.assertEqual(data.get_values('delete_files'), [False])
                self.assertEqual(data.get_values('copy_files'), [True])

    def test_existing_platform_core_check_runs_without_unsupported_cleanup(self):
        from genie.utils import Dq
        from genie.libs.sdk.apis.nxos.health.health import health_core
        self.device.os = 'nxos'
        self.device.connected = True
        self.device.api = SimpleNamespace(get_api=lambda *_: health_core)
        integration = CleanHealthIntegration(self.device, {'checks': ['core']})
        integration.stage_finished()
        processors = integration.processors()
        core = next(p for p in processors if p.keywords['parameters']['name'] == 'core')
        data = Dq({'data': core.keywords['parameters']['data']})
        self.assertEqual(data.get_values('delete_core'), [False])
        self.assertEqual(data.get_values('remote_device'), [None])
        self.assertEqual(data.get_values('protocol'), ['scp'])
        self.assertEqual(data.get_values('collect_to_runinfo'), [])

    def test_unsupported_crashinfo_collection_is_skipped_locally(self):
        from genie.libs.sdk.apis.health.health import health_crashinfo
        self.device.connected = True
        self.device.api = SimpleNamespace(get_api=lambda *_: health_crashinfo)
        integration = CleanHealthIntegration(self.device, {'checks': ['crashinfo']})
        names = [p.keywords['parameters']['name'] for p in integration.processors()]
        self.assertNotIn('crashinfo', names)
        self.assertNotIn('crashinfo_pre_check', names)

    def test_clean_crashinfo_directories_do_not_change_the_shared_template(self):
        from genie.utils import Dq
        self.device.connected = True
        integration = CleanHealthIntegration(self.device, {
            'checks': ['crashinfo'],
            'health_settings': {'crashinfo_default_dir': {'iosxe': ['flash:/evidence/']}}})
        processor = next(p for p in integration.processors()
                         if p.keywords['parameters']['name'] == 'crashinfo')
        data = Dq({'data': processor.keywords['parameters']['data']})
        self.assertEqual(data.get_values('default_dir'), ['flash:/evidence/'])

    def test_runtime_isolated_and_writes_per_device_report(self):
        with tempfile.TemporaryDirectory() as temp:
            rt = SimpleNamespace(directory=temp, job=None,
                                 args=SimpleNamespace(), synchro=None,
                                 health_data=None, health_results=None)
            manager = SimpleNamespace(dict=dict, list=list, shutdown=lambda: None)
            with patch('genie.libs.health.clean.runtime', rt), \
                 patch('genie.libs.health.clean.multiprocessing.Manager',
                       return_value=manager):
                state = CleanHealthRuntime(self.device, {
                    'health_tc_sections': ['connect', 'install.*']})
                state.start()
                self.assertIs(rt.job.testbed, self.device.testbed)
                self.assertEqual(rt.args.health_tc_sections, 'connect install.*')
                rt.health_results['health_data'].append({'result': 'passed'})
                state.finish()
                state.start()
                rt.health_results['health_data'].append({'result': 'failed'})
                state.finish()
            self.assertIsNone(rt.job)
            self.assertIsNone(rt.synchro)
            paths = []
            for root, _, files in os.walk(temp):
                paths.extend(os.path.join(root, name) for name in files)
            self.assertEqual(len(paths), 1)
            with open(paths[0]) as stream:
                import json
                self.assertEqual([x['result'] for x in json.load(stream)['health_data']],
                                 ['passed', 'failed'])

    def test_report_failure_restores_runtime_without_failing_clean(self):
        rt = SimpleNamespace(directory='/tmp', job=None, args=None, synchro=None)
        manager = SimpleNamespace(dict=dict, list=list, shutdown=lambda: None)
        with patch('genie.libs.health.clean.runtime', rt), \
                patch('genie.libs.health.clean.multiprocessing.Manager', return_value=manager), \
                patch('genie.libs.health.clean.os.makedirs', side_effect=OSError('full')), \
                patch('genie.libs.health.clean.log') as log:
            state = CleanHealthRuntime(self.device, {})
            state.start()
            state.finish()
            log.exception.assert_called_once()
        self.assertFalse(hasattr(rt, 'health_data'))
        self.assertFalse(hasattr(rt, 'health_results'))
        self.assertIsNone(rt.synchro)

    def test_task_compatibility_is_scoped_to_the_clean_worker(self):
        for existing_tasks in ([], [SimpleNamespace(taskid='Task-1')]):
            with self.subTest(existing_tasks=bool(existing_tasks)), tempfile.TemporaryDirectory() as temp:
                original_tasks = SimpleNamespace(_tasks=existing_tasks)
                original_args = SimpleNamespace()
                rt = SimpleNamespace(directory=temp, tasks=original_tasks,
                                     args=original_args, synchro=None, job=None)
                manager = SimpleNamespace(dict=dict, list=list, shutdown=lambda: None)
                with patch('genie.libs.health.clean.runtime', rt), \
                        patch('genie.libs.health.clean.multiprocessing.Manager', return_value=manager):
                    state = CleanHealthRuntime(self.device, {})
                    state.start()
                    self.assertTrue(rt.tasks._tasks)
                    self.assertEqual(original_tasks._tasks, existing_tasks)
                    self.assertFalse(rt.args.health_webex)
                    self.assertFalse(rt.args.health_notify_webex)
                    if existing_tasks:
                        self.assertIs(rt.tasks, original_tasks)
                    else:
                        self.assertIsNot(rt.tasks, original_tasks)
                        self.assertEqual(rt.tasks._tasks[-1].taskid, 'Clean')
                    state.finish()
                self.assertIs(rt.tasks, original_tasks)
                self.assertIs(rt.args, original_args)
                self.assertFalse(hasattr(original_args, 'health_webex'))

    def test_archives_prepared_data_and_filters_at_run_root(self):
        with tempfile.TemporaryDirectory() as temp:
            rt = SimpleNamespace(directory=temp, job=None, args=None, synchro=None)
            manager = SimpleNamespace(dict=dict, list=list, shutdown=lambda: None)
            configuration = {'checks': ['core'],
                             'health_tc_sections': ['type:CommonSetup'],
                             'health_settings': {'threshold': {'cpu': 75}}}
            with patch('genie.libs.health.clean.runtime', rt), \
                    patch('genie.libs.health.clean.multiprocessing.Manager', return_value=manager):
                integration = CleanHealthIntegration(self.device, configuration)
                integration.start()
                with open(os.path.join(temp, 'pyats_clean_health.yaml')) as stream:
                    entry = yaml.safe_load(stream)['devices']['uut']
                expected = integration.prepared
                self.assertEqual(entry['pyats_health_processors'], {
                    'source': expected['source'], 'health_settings': expected['settings'],
                    'reconnect': expected['reconnect'], 'test_sections': expected['sections']})
                self.assertEqual(entry['health_tc_sections'],
                                 integration.configuration['health_tc_sections'])
                self.assertRegex('Connect', entry['health_tc_sections'][0])
                self.assertNotIn('type:CommonSetup', str(entry))
                self.assertEqual(configuration['health_tc_sections'], ['type:CommonSetup'])
                integration.finish()
            self.assertIsNone(rt.args)

    def test_parallel_workers_preserve_each_devices_datafile(self):
        prepared = load_clean_health(self.device, {'checks': ['cpu']})
        with tempfile.TemporaryDirectory() as temp:
            context = multiprocessing.get_context('fork')
            ready = context.Barrier(2)

            def write_device(name):
                device = SimpleNamespace(name=name)
                with patch('genie.libs.health.clean.runtime', SimpleNamespace(directory=temp)):
                    ready.wait(timeout=10)
                    CleanHealthRuntime(device, {})._archive_datafile(prepared)

            workers = [context.Process(target=write_device, args=(name,)) for name in ('uut', 'other')]
            for worker in workers:
                worker.start()
            for worker in workers:
                worker.join(timeout=15)
                if worker.is_alive():
                    worker.terminate()
                    worker.join()
                    self.fail('Health datafile writer did not finish')
                self.assertEqual(worker.exitcode, 0)
            with open(os.path.join(temp, 'pyats_clean_health.yaml')) as stream:
                devices = yaml.safe_load(stream)['devices']
            self.assertEqual(set(devices), {'uut', 'other'})
            self.assertEqual(devices['uut'], devices['other'])

    def test_standalone_uses_clean_run_directory_with_readonly_runtime_directory(self):
        class StandaloneRuntime(SimpleNamespace):
            @property
            def directory(self):
                return '/previous-working-directory'

        with tempfile.TemporaryDirectory() as temp:
            rt = StandaloneRuntime(job=None, args=None, synchro=None)
            manager = SimpleNamespace(dict=dict, list=list, shutdown=lambda: None)
            with patch('genie.libs.health.clean.runtime', rt), \
                    patch('genie.libs.health.clean.multiprocessing.Manager', return_value=manager):
                integration = CleanHealthIntegration(self.device, {'checks': ['cpu']},
                                                     reporter=SimpleNamespace(runinfo_dir=temp))
                integration.start()
                self.assertTrue(os.path.isfile(os.path.join(temp, 'pyats_clean_health.yaml')))
                integration.finish()
            self.assertEqual(rt.directory, '/previous-working-directory')

    def test_archive_write_failure_does_not_block_clean_or_result_report(self):
        with tempfile.TemporaryDirectory() as temp:
            os.mkdir(os.path.join(temp, 'pyats_clean_health.yaml'))
            rt = SimpleNamespace(directory=temp, job=None, args=None, synchro=None)
            manager = SimpleNamespace(dict=dict, list=list, shutdown=lambda: None)
            with patch('genie.libs.health.clean.runtime', rt), \
                    patch('genie.libs.health.clean.multiprocessing.Manager', return_value=manager):
                integration = CleanHealthIntegration(self.device, {'checks': ['cpu']})
                with self.assertLogs('genie.libs.health.clean', level='ERROR'):
                    integration.start()
                integration.finish()
            self.assertIsNone(rt.synchro)
            reports = [name for _, _, files in os.walk(temp) for name in files]
            self.assertEqual(reports, ['health_results.json'])
