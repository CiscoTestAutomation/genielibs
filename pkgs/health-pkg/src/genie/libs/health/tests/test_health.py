import sys
import unittest
import yaml
from unittest.mock import Mock, patch

from pyats.aetest.script import TestScript
from genie.libs.health.health import Health, SECTION_CLASS_MAPPING
from genie.libs.health.processors import build_health_processors
from genie.libs.health import health_yamls

from pyats.easypy import runtime
from pyats.results import Errored
from types import SimpleNamespace
from pyats.aetest.tests.scripts import testScript


class TestHealth(unittest.TestCase):

    def test_build_health_processors_uses_existing_dispatcher_and_reports(self):
        settings = {'checks': {'cpu': True}}
        sections = [{'cpu': [{'api': {'function': 'health_cpu'}}]},
                    {'custom': [{'execute': {'command': 'show version'}}]}]
        for options in ({}, {'affect_result': True}, {'affect_result': False}):
            with self.subTest(options=options):
                processors = build_health_processors(
                    {'pkg': 'genie.libs.health', 'class': 'health.Health'},
                    sections, settings, reconnect={'max_time': 30}, **options)
                self.assertEqual(len(processors), 2)
                for processor, name, section in zip(processors, ('cpu', 'custom'), sections):
                    self.assertTrue(processor.keywords['report'])
                    parameters = processor.keywords['parameters']
                    self.assertEqual(parameters['name'], name)
                    self.assertEqual(parameters['data'], section[name])
                    self.assertIs(parameters['health_settings'], settings)
                    self.assertEqual(parameters['reconnect'], {'max_time': 30})
                    affect_result = options.get('affect_result', True)
                    self.assertEqual(processor.keywords['result_rollup'], affect_result)
                    self.assertEqual(parameters['affect_result'], affect_result)

    def test_build_health_processors_rejects_missing_source(self):
        with self.assertRaises(ValueError):
            build_health_processors({}, [], {})

    def test_hidden_sections_are_removed_through_both_reporter_integrations(self):
        from pyats.aetest.reporter.aereport import AEReporter, SectionReporter
        from pyats.kleenex.reporter.reporter import KleenexDeviceReporter

        for integration in ('testscript', 'clean'):
            for phase in ('PreContextProcessor', 'PostContextProcessor'):
                with self.subTest(integration=integration, phase=phase):
                    client = Mock(spec=['remove_section'])
                    if integration == 'testscript':
                        root = AEReporter(client, '/tmp', 'Task-1')
                    else:
                        root = KleenexDeviceReporter(
                            SimpleNamespace(), parent=SimpleNamespace(client=client))
                    reporter = SectionReporter(SimpleNamespace(), parent=root)
                    path = ['Clean', 'Connect', phase]
                    processor = SimpleNamespace(
                        reporter=reporter, uid=SimpleNamespace(list=path))

                    self.assertTrue(Health()._remove_section(processor))
                    client.remove_section.assert_called_once_with(id_list=path)

    def test_hiding_is_optional_without_a_report_client(self):
        processor = SimpleNamespace(reporter=SimpleNamespace(),
                                    uid=SimpleNamespace(list=['cpu']))
        self.assertFalse(Health()._remove_section(processor))

    def test_phase_execution_errors_follow_the_processor_result_policy(self):
        health = Health()
        error = RuntimeError('check execution failed')
        for affect_result in (True, False):
            processor = SimpleNamespace(result_rollup=affect_result)
            with self.subTest(affect_result=affect_result), \
                    patch.object(health, '_pre_post_processors', side_effect=error):
                arguments = {'testbed': object(), 'processor': processor,
                             'section': object(), 'data': [], 'name': 'cpu',
                             'reconnect': None, 'processor_targets': ['post'],
                             'processor_type': 'post'}
                if affect_result:
                    with self.assertRaises(RuntimeError) as raised:
                        health._run_health_processors(**arguments)
                    self.assertIs(raised.exception, error)
                else:
                    with self.assertLogs('genie.libs.health.health', level='ERROR'):
                        self.assertEqual(health._run_health_processors(**arguments),
                                         (True, Errored))

    def test__select_health(self):
        self.maxDiff = None
        hlth = Health()
        section = Mock()
        data = {
            'execute': {
                'device': 'uut',
                'command': 'show running-config',
                'health_sections': []
            }
        }

        search_keywords = ['.*']
        arg_name = 'health_tc_sections'

        for section_type in [
                'CommonSetup', 'CommonCleanup', 'SetupSection',
                'CleanupSection', 'TestSection', 'TestCase'
        ]:
            test_data = data.copy()
            test_data['execute']['health_sections'] = [
                'type:{}'.format(section_type)
            ]
            section = SECTION_CLASS_MAPPING.get(section_type)
            section.uid = 'TestHealth'
            section.parent = testScript
            runtime.args.health_tc_sections = ''
            selected = hlth._select_health(section, test_data, search_keywords,
                                           arg_name)
            self.assertEqual(selected, [{
                'execute': {
                     'device': 'uut',
                     'command': 'show running-config',
                     'health_sections': ['type:{}'.format(section_type)]
                 }
            }])

    def test__select_health_negative(self):
        self.maxDiff = None
        hlth = Health()
        section = Mock()
        data = {
            'execute': {
                'device': 'uut',
                'command': 'show running-config',
            }
        }

        search_keywords = ['.*']
        arg_name = 'health_tc_sections'

        for section_type in [
                'CommonSetup', 'CommonCleanup', 'SetupSection',
                'CleanupSection', 'TestSection', 'TestCase'
        ]:
            test_data = data.copy()
            section = SECTION_CLASS_MAPPING.get(section_type)
            section.uid = 'TestHealth'
            section.parent = testScript
            runtime.args.health_tc_sections = ''
            selected = hlth._select_health(section, test_data, search_keywords,
                                           arg_name)
            self.assertEqual(selected, [{
                'execute': {
                     'device': 'uut',
                     'command': 'show running-config'
                 }
            }])


class TestDeviceConnectivity(unittest.TestCase):

    def test_enable_runs_after_parallel_connectivity_checks(self):
        """Enable connected devices in the parent process after pcall."""
        devices = {}
        for name in ('uut1', 'uut2'):
            device = Mock()
            device.name = name
            device.connected = True
            device.api.verify_device_connection.return_value = True
            devices[name] = device

        testbed = Mock()
        testbed.devices = devices
        data = [
            {'api': {'device': 'uut1'}},
            {'api': {'device': 'uut2'}},
        ]

        def run_connectivity_checks(callback, device, testbed, reconnect):
            results = []
            for name, worker_testbed, worker_reconnect in zip(
                    device, testbed, reconnect):
                results.append(callback(name, worker_testbed,
                                        worker_reconnect))
                self.assertFalse(worker_testbed.devices[name].enable.called)
            return results

        with patch('genie.libs.health.health.pcall',
                   side_effect=run_connectivity_checks):
            connected = Health()._check_all_devices_connected(
                testbed, data, reconnect=None)

        self.assertCountEqual(connected, ['uut1', 'uut2'])
        for device in devices.values():
            device.api.verify_device_connection.assert_called_once_with()
            device.enable.assert_called_once_with()


def _load_pyats_health_yaml():
    """Load and return the parsed pyats_health.yaml as a dict."""
    with open(health_yamls.pyats_health_yaml) as f:
        return yaml.safe_load(f)


def _get_section_actions(health_yaml, section_name):
    """Return the list of action dicts for a named test_section entry."""
    processors = health_yaml.get('pyats_health_processors', health_yaml)
    for section in processors.get('test_sections', []):
        if section_name in section:
            return section[section_name]
    return []


def _collect_api_actions(actions):
    """Recursively collect all 'api' action dicts from a nested action list."""
    found = []
    for item in actions or []:
        if isinstance(item, dict):
            if 'api' in item:
                found.append(item['api'])
            # run_condition wraps actions
            for key in ('run_condition', 'loop'):
                if key in item:
                    sub = item[key]
                    found.extend(_collect_api_actions(sub.get('actions', [])))
    return found


class TestCrashinfoYamlWiring(unittest.TestCase):
    """Verify the crashinfo and crashinfo_pre_check sections in pyats_health.yaml."""

    @classmethod
    def setUpClass(cls):
        cls.health_yaml = _load_pyats_health_yaml()

    def test_crashinfo_wiring(self):
        """crashinfo: exists, targets type:TestCase, processor=post, calls health_crashinfo."""
        actions = _get_section_actions(self.health_yaml, 'crashinfo')
        self.assertTrue(actions, "crashinfo section missing from pyats_health.yaml")
        api_actions = _collect_api_actions(actions)
        self.assertTrue(api_actions, "No api actions found in crashinfo section")
        for api in api_actions:
            self.assertIn('type:TestCase', api.get('health_tc_sections', []))
            self.assertEqual(api.get('processor'), 'post')
            self.assertEqual(api.get('function'), 'health_crashinfo')

    def test_crashinfo_pre_check_wiring(self):
        """crashinfo_pre_check: exists, targets type:CommonSetup, processor=post,
        failed_result_status=passx, calls health_crashinfo."""
        actions = _get_section_actions(self.health_yaml, 'crashinfo_pre_check')
        self.assertTrue(actions, "crashinfo_pre_check section missing from pyats_health.yaml")
        api_actions = _collect_api_actions(actions)
        self.assertTrue(api_actions, "No api actions found in crashinfo_pre_check section")
        for api in api_actions:
            self.assertIn('type:CommonSetup', api.get('health_tc_sections', []))
            self.assertEqual(api.get('processor'), 'post')
            self.assertEqual(api.get('failed_result_status'), 'passx')
            self.assertEqual(api.get('function'), 'health_crashinfo')

    def test_crashinfo_pre_check_no_save_negative(self):
        """crashinfo_pre_check must NOT have a save: block — pre-existing filenames
        must not pollute health_value in reports."""
        api_actions = _collect_api_actions(
            _get_section_actions(self.health_yaml, 'crashinfo_pre_check'))
        for api in api_actions:
            self.assertNotIn('save', api, "crashinfo_pre_check must not have a 'save:' block")
