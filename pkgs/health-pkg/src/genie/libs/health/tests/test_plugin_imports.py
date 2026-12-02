import os
import subprocess
import sys
import tempfile
import unittest
from argparse import ArgumentParser
from types import SimpleNamespace
from unittest.mock import Mock, patch

from genie.libs.health import plugin


class TestHealthPluginLazyImports(unittest.TestCase):

    def _run_isolated_script(self, script):
        source_root = os.path.dirname(os.path.dirname(os.path.dirname(
            os.path.dirname(os.path.dirname(__file__)))))
        env = os.environ.copy()
        env['PYTHONPATH'] = os.pathsep.join(
            filter(None, [source_root, env.get('PYTHONPATH')]))
        subprocess.run([sys.executable, '-c', script], env=env, check=True)

    def test_import_and_parser_configuration_stay_lightweight(self):
        script = '''
import sys
from argparse import ArgumentParser
from genie.libs.health.plugin import HealthCheckPlugin
parser = HealthCheckPlugin.configure_parser(ArgumentParser())
expected_absent = (
    "genie.testbed", "genie.harness.datafile.loader", "genie.utils.dq",
    "genie.libs.health.health",
)
assert not [name for name in expected_absent if name in sys.modules]
args = parser.parse_args([])
assert args.health_file is None and args.health_checks is None
assert args.health_clear_logging is False and args.health_notify_webex is False
'''
        self._run_isolated_script(script)

    def test_clean_import_does_not_load_the_plugin(self):
        script = '''
import sys
from genie.libs.health.clean import CleanHealthIntegration
assert 'genie.libs.health.plugin' not in sys.modules
'''
        self._run_isolated_script(script)

    def test_telemetry_availability_is_discovered_without_importing_it(self):
        with tempfile.TemporaryDirectory() as directory:
            libs_path = os.path.join(directory, 'genie', 'libs')
            cisco_path = os.path.join(libs_path, 'cisco')
            os.makedirs(cisco_path)
            marker = os.path.join(directory, 'telemetry-imported')
            with open(os.path.join(cisco_path, '__init__.py'), 'w'):
                pass
            with open(os.path.join(cisco_path, 'telemetry.py'), 'w') as telemetry:
                telemetry.write(
                    "with open({!r}, 'a') as marker: marker.write('loaded\\n')\n"
                    "CALLS = []\n"
                    "def add_health_usage_data(data): CALLS.append(data)\n"
                    .format(marker))

            script = '''
import os
import sys
import genie.libs
genie.libs.__path__ = [%r] + list(genie.libs.__path__)
from genie.libs.health import plugin
assert plugin.INTERNAL is True
assert 'genie.libs.cisco.telemetry' not in sys.modules
assert not os.path.exists(%r)
for name in ('genie.libs.health.health', 'genie.testbed',
             'genie.utils.dq', 'genie.harness.datafile.loader'):
    assert name not in sys.modules, name
plugin.add_health_usage_data(['section'])
telemetry = sys.modules['genie.libs.cisco.telemetry']
assert telemetry.CALLS == [['section']]
assert plugin._load_health_telemetry() is telemetry.add_health_usage_data
plugin.add_health_usage_data(['second'])
assert telemetry.CALLS == [['section'], ['second']]
assert open(%r).read().splitlines() == ['loaded']
''' % (libs_path, marker, marker)
            self._run_isolated_script(script)

    def test_missing_telemetry_keeps_internal_false_and_is_optional(self):
        script = '''
import importlib.machinery
import sys
import types
import genie.libs
cisco = types.ModuleType('genie.libs.cisco')
cisco.__path__ = []
cisco.__spec__ = importlib.machinery.ModuleSpec(
    'genie.libs.cisco', loader=None, is_package=True)
cisco.__spec__.submodule_search_locations = []
sys.modules['genie.libs.cisco'] = cisco
from genie.libs.health import plugin
assert plugin.INTERNAL is False
assert plugin.add_health_usage_data(['section']) is None
assert plugin.INTERNAL is False
assert 'genie.libs.cisco.telemetry' not in sys.modules
for name in ('genie.libs.health.health', 'genie.testbed',
             'genie.utils.dq', 'genie.harness.datafile.loader'):
    assert name not in sys.modules, name
'''
        self._run_isolated_script(script)

    def test_telemetry_import_failure_is_cached_and_graceful(self):
        with tempfile.TemporaryDirectory() as directory:
            libs_path = os.path.join(directory, 'genie', 'libs')
            cisco_path = os.path.join(libs_path, 'cisco')
            os.makedirs(cisco_path)
            marker = os.path.join(directory, 'telemetry-import-attempts')
            with open(os.path.join(cisco_path, '__init__.py'), 'w'):
                pass
            with open(os.path.join(cisco_path, 'telemetry.py'), 'w') as telemetry:
                telemetry.write(
                    "with open({!r}, 'a') as marker: marker.write('attempt\\n')\n"
                    "raise ImportError('optional telemetry unavailable')\n"
                    .format(marker))

            script = '''
import os
import sys
import genie.libs
genie.libs.__path__ = [%r] + list(genie.libs.__path__)
from genie.libs.health import plugin
assert plugin.INTERNAL is True
assert 'genie.libs.cisco.telemetry' not in sys.modules
assert plugin.add_health_usage_data(['first']) is None
assert plugin.INTERNAL is False
assert plugin.add_health_usage_data(['second']) is None
assert open(%r).read().splitlines() == ['attempt']
assert 'genie.libs.cisco.telemetry' not in sys.modules
''' % (libs_path, marker)
            self._run_isolated_script(script)

    def test_telemetry_helper_patches_remain_callable(self):
        patched_helper = Mock()
        with patch.object(plugin, 'add_health_usage_data', patched_helper), \
                patch.object(plugin, 'INTERNAL', False):
            self.assertIs(plugin._load_health_telemetry(), patched_helper)
            self.assertTrue(plugin.INTERNAL)
            plugin.add_health_usage_data(['section'])

        patched_helper.assert_called_once_with(['section'])

    def test_parser_flags_and_defaults_are_unchanged(self):
        legacy_parser = plugin.HealthCheckPlugin.configure_parser(ArgumentParser())
        legacy_actions = {action.dest: action for action in legacy_parser._actions}
        self.assertEqual(legacy_actions['health_file'].option_strings,
                         ['-health_file'])
        self.assertEqual(legacy_actions['health_checks'].option_strings,
                         ['-health_checks'])

        parser = plugin.HealthCheckPlugin.configure_parser(ArgumentParser(),
                                                           legacy_cli=False)
        actions = {action.dest: action for action in parser._actions}
        self.assertEqual(actions['health_file'].option_strings,
                         ['--health-file'])
        self.assertEqual(actions['health_checks'].option_strings,
                         ['--health-checks'])
        self.assertIsNone(actions['health_file'].default)
        self.assertEqual(actions['health_checks'].nargs, '*')
        self.assertFalse(actions['health_clear_logging'].default)
        self.assertFalse(actions['health_notify_webex'].default)

    def test_health_export_is_lazy_and_cached(self):
        import genie.libs.health as health_package
        version_before_health_import = health_package.__version__

        self.assertIsInstance(version_before_health_import, str)
        self.assertRegex(version_before_health_import,
                         r'^\d+\.\d+(?:\.\d+)?$')
        from genie.libs.health import Health

        self.assertIs(Health, health_package.Health)
        self.assertIs(health_package.Health, Health)
        self.assertEqual(Health.__module__, 'genie.libs.health.health')
        self.assertEqual(health_package.__version__, version_before_health_import)
        self.assertIn('Health', health_package.__all__)
        self.assertIn('Health', dir(health_package))

    def test_wildcard_import_preserves_default_tokens(self):
        import genie.libs.health as health_package

        namespace = {}
        exec('from genie.libs.health import *', namespace)
        self.assertIs(namespace['DEFAULT_TOKENS'],
                      getattr(health_package,
                              '__abstract_pkg').user_default_token_values)

    def test_disabled_pre_task_returns_before_runtime_imports(self):
        args = plugin.HealthCheckPlugin.configure_parser(ArgumentParser()).parse_args([])
        runtime = type('Runtime', (), {})()
        runtime.args = args
        runtime.testbed = None
        instance = plugin.HealthCheckPlugin.__new__(plugin.HealthCheckPlugin)
        instance.runtime = runtime
        with patch.object(plugin, 'runtime', runtime), \
                patch.object(plugin, '_load_runtime_dependencies') as load:
            instance.pre_task(SimpleNamespace(taskid='task'))
        load.assert_not_called()

        runtime.testbed = object()
        instance.pre_task(SimpleNamespace(taskid='task'))
        load.assert_not_called()

    def test_enabled_pre_task_uses_lazy_runtime_dependencies(self):
        args = plugin.HealthCheckPlugin.configure_parser(ArgumentParser()).parse_args(
            ['-health_file', 'health.yaml'])
        args.health_config = None
        runtime = type('Runtime', (), {})()
        runtime.args = args
        runtime.testbed = object()
        runtime.directory = None
        runtime.synchro = SimpleNamespace(dict=dict)
        yaml = Mock()
        yaml.safe_load.return_value = {}
        loaded = {
            'pyats_health_processors': {'source': {'pkg': 'fake', 'class': 'Health'}},
            'test_sections': [{'section': {'execute': {}}}],
        }
        loader = Mock()
        loader.load.return_value = loaded
        tbloader = Mock(return_value=loader)
        testbed = SimpleNamespace(load=Mock(return_value=object()))
        dq = Mock(return_value=SimpleNamespace(
            get_values=Mock(return_value=loaded['test_sections'])))
        health_obj = SimpleNamespace(health_dispatcher=Mock())
        class_module = SimpleNamespace(Health=Mock(return_value=health_obj))
        with tempfile.TemporaryDirectory() as directory:
            runtime.directory = directory
            with tempfile.NamedTemporaryFile(mode='w', dir=directory) as config, \
                    patch.object(plugin, 'runtime', runtime), \
                    patch.object(plugin, '_load_runtime_dependencies',
                                 return_value=(yaml, testbed, dq, tbloader,
                                               object,
                                               SimpleNamespace(
                                                   health_config=config.name))), \
                    patch('genie.libs.health.processors.importlib.import_module',
                                 return_value=class_module), \
                    patch.object(plugin, '_load_health_telemetry'):
                task = SimpleNamespace(taskid='task', kwargs={})
                instance = plugin.HealthCheckPlugin.__new__(plugin.HealthCheckPlugin)
                instance.runtime = runtime
                instance.pre_task(task)

        tbloader.assert_called_once()
        contexts = task.kwargs['processors']['context']
        self.assertEqual(len(contexts), 1)
        self.assertTrue(contexts[0].keywords['result_rollup'])
        self.assertTrue(contexts[0].keywords['parameters']['affect_result'])


if __name__ == '__main__':
    unittest.main()
