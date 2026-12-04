"""Tests for optional Health integration in the Clean stage lifecycle."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from pyats import aetest
from pyats.results import Passed, Failed, Blocked
from pyats.aetest.signals import AEtestFailedSignal
from genie.conf.base import Testbed
from genie.libs.clean.clean import BaseStage, CleanTestcase


class Stage(BaseStage):
    schema = {}
    exec_order = ['run_stage']

    def run_stage(self):
        pass


class TestCleanHealthLifecycle(unittest.TestCase):
    def setUp(self):
        aetest.executer.goto = []
        self.device = SimpleNamespace(name='uut', os='iosxe', testbed=object(),
                                      clean={'order': ['Stage'], 'Stage': {}})

    def run_clean(self):
        testcase = CleanTestcase(self.device, 3)
        with testcase:
            return testcase()

    @patch('genie.libs.clean.clean.get_image_handler', return_value=None)
    @patch('genie.libs.clean.clean.load_clean_json', return_value={})
    @patch('genie.libs.clean.clean.get_clean_function', return_value=Stage)
    @patch('genie.libs.health.clean.CleanHealthIntegration')
    def test_disabled_by_default(self, integration, *_):
        self.assertTrue(self.run_clean())
        integration.assert_not_called()

    @patch('genie.libs.clean.clean.get_image_handler', return_value=None)
    @patch('genie.libs.clean.clean.load_clean_json', return_value={})
    @patch('genie.libs.clean.clean.get_clean_function', return_value=Stage)
    @patch('genie.libs.health.clean.CleanHealthIntegration')
    def test_enabled_health_starts_finishes_and_restores_stage(self, integration, *_):
        health = integration.return_value
        health.processors.return_value = []
        self.device.clean['health_checks'] = {'checks': ['cpu']}
        before = Stage.__dict__.get('__processors__')
        self.assertTrue(self.run_clean())
        health.start.assert_called_once()
        health.processors.assert_called_once()
        health.stage_finished.assert_called_once()
        health.finish.assert_called_once()
        self.assertIs(Stage.__dict__.get('__processors__'), before)
        self.device.clean.pop('health_checks')
        self.assertTrue(self.run_clean())
        health.processors.assert_called_once()

    @patch('genie.libs.clean.clean.get_image_handler', return_value=None)
    @patch('genie.libs.clean.clean.load_clean_json', return_value={})
    @patch('genie.libs.clean.clean.get_clean_function', return_value=Stage)
    def test_boolean_true_requires_explicit_checks(self, *_):
        self.device.clean['health_checks'] = True
        testcase = CleanTestcase(self.device, 3)
        with self.assertRaisesRegex(ValueError, 'explicitly define'):
            testcase.discover()

    @patch('genie.libs.clean.clean.get_image_handler', return_value=None)
    @patch('genie.libs.clean.clean.load_clean_json', return_value={})
    @patch('genie.libs.clean.clean.get_clean_function')
    @patch('genie.libs.health.clean.CleanHealthIntegration')
    def test_local_and_inherited_stage_processors_run_with_health_and_recovery(
            self, integration, get_stage, *_):
        for inherited in (False, True):
            for recovery in (False, True):
                with self.subTest(inherited=inherited, recovery=recovery):
                    events = []

                    def pre():
                        events.append('pre')

                    def post():
                        events.append('post')

                    @aetest.processors.context
                    def context():
                        events.append('context-pre')
                        try:
                            yield
                        finally:
                            events.append('context-post')

                    @aetest.processors(context, pre=[pre], post=[post])
                    class DecoratedStage(BaseStage):
                        schema = {}
                        exec_order = ['run_stage']

                        def run_stage(self):
                            events.append('body')

                    class InheritedStage(DecoratedStage):
                        pass

                    stage = InheritedStage if inherited else DecoratedStage
                    original = stage.__processors__
                    snapshot = original.copy()
                    get_stage.return_value = stage
                    self.device.clean = {'order': ['custom'], 'custom': {}}
                    self.assertTrue(self.run_clean())
                    baseline = list(events)
                    events.clear()

                    def recover(**kwargs):
                        events.append('recovery')

                    recover.schema = {'golden_image': list}
                    integration.return_value.processors.side_effect = lambda: []
                    self.device.clean.update(order=['custom', 'custom'],
                                             health_checks={'checks': ['cpu']})
                    if recovery:
                        self.device.clean['device_recovery'] = {'golden_image': ['image.bin']}
                    with patch('genie.libs.clean.clean.recovery_processor', recover), \
                            patch('genie.libs.clean.clean.block_section',
                                  lambda **kwargs: events.append('block')):
                        self.assertTrue(self.run_clean())
                    self.assertEqual([event for event in events
                                      if event not in ('recovery', 'block')], baseline * 2)
                    if recovery:
                        self.assertEqual(events.count('recovery'), 2, events)
                        self.assertLess(events.index('block'), events.index('pre'))
                    self.assertIs(stage.__processors__, original)
                    self.assertEqual(original, snapshot)
                    self.assertEqual('__processors__' in stage.__dict__, not inherited)
                    self.assertIs(DecoratedStage.__processors__, original)

    @patch('genie.libs.clean.clean.get_image_handler', return_value=None)
    @patch('genie.libs.clean.clean.load_clean_json', return_value={})
    @patch('genie.libs.clean.clean.get_clean_function')
    @patch('genie.libs.health.clean.CleanHealthIntegration')
    def test_stage_exception_processors_run_and_inherited_collection_is_restored(
            self, integration, get_stage, *_):
        events = []

        def exception(section, exc_type, exc_value, exc_traceback):
            events.append(exc_type)

        @aetest.processors(exception=[exception])
        class DecoratedStage(BaseStage):
            schema = {}
            exec_order = ['run_stage']

            def run_stage(self):
                raise RuntimeError('stage failure')

        class InheritedStage(DecoratedStage):
            pass

        original = InheritedStage.__processors__
        get_stage.return_value = InheritedStage
        integration.return_value.processors.return_value = []
        self.device.clean = {'order': ['custom'], 'custom': {},
                             'health_checks': {'checks': ['cpu']}}
        self.assertFalse(self.run_clean())
        self.assertEqual(events, [RuntimeError])
        self.assertIs(InheritedStage.__processors__, original)
        self.assertNotIn('__processors__', InheritedStage.__dict__)

    @patch('genie.libs.clean.clean.get_image_handler', return_value=None)
    @patch('genie.libs.clean.clean.load_clean_json', return_value={})
    @patch('genie.libs.clean.clean.get_clean_function')
    @patch('genie.libs.health.clean.CleanHealthIntegration')
    def test_stage_constructor_failure_restores_its_processor_collection(
            self, integration, get_stage, *_):
        @aetest.processors(pre=[lambda: None])
        class InvalidStage(Stage):
            def __init__(self):
                raise RuntimeError('constructor failed')

        original = InvalidStage.__processors__
        get_stage.return_value = InvalidStage
        integration.return_value.processors.return_value = []
        self.device.clean['health_checks'] = {'checks': ['cpu']}
        with self.assertRaisesRegex(RuntimeError, 'constructor failed'):
            next(iter(CleanTestcase(self.device, 3)))
        self.assertIs(InvalidStage.__processors__, original)
        integration.return_value.finish.assert_called_once()

    @patch('genie.libs.clean.clean.get_image_handler', return_value=None)
    @patch('genie.libs.clean.clean.load_clean_json', return_value={})
    @patch('genie.libs.clean.clean.get_clean_function')
    @patch('genie.libs.health.clean.CleanHealthRuntime.start')
    @patch('genie.libs.health.clean.CleanHealthRuntime.finish')
    def test_health_failure_runs_after_recovery_and_fails_clean(
            self, _finish, _start, get_stage, *_):
        events = []

        class First(BaseStage):
            schema = {}
            exec_order = ['run_stage']

            def run_stage(self):
                events.append('first')

        class Second(BaseStage):
            schema = {}
            exec_order = ['run_stage']

            def run_stage(self):
                events.append('second')

        def recover(**kwargs):
            events.append('recovery')

        recover.schema = {'golden_image': list}

        def health(_self, testbed, processor, section, data, name, reconnect, **kwargs):
            if kwargs['processor_type'] == 'post' and name == 'cpu':
                events.append('health')
                processor.result = Failed
                return True, Failed
            return True, Passed

        self.device.testbed = Testbed(name='testbed')
        self.device.testbed.raw_config = {}
        self.device.connected = True
        self.device.clean = {
            'order': ['First', 'Second'], 'First': {}, 'Second': {},
            'health_checks': {'checks': ['cpu']},
            'device_recovery': {'golden_image': ['image.bin']}}
        get_stage.side_effect = lambda name, *_: {'First': First, 'Second': Second}[name]
        with patch('genie.libs.clean.clean.recovery_processor', recover), \
                patch('genie.libs.clean.clean.block_section', lambda **kwargs: None), \
                patch('genie.libs.health.health.Health._pre_post_processors', health):
            self.assertEqual(self.run_clean(), Failed)
        self.assertEqual(events, ['first', 'recovery', 'health'])
        self.assertEqual(aetest.executer.goto_result, Blocked)
        for error in (RuntimeError, AEtestFailedSignal):
            with self.subTest(error=error):
                events.clear()
                aetest.executer.goto = []

                def fail_stage(self):
                    events.append('failed-stage')
                    raise error('stage failure')

                with patch.object(First, 'run_stage', fail_stage), \
                        patch('genie.libs.clean.clean.recovery_processor', recover), \
                        patch('genie.libs.clean.clean.block_section', lambda **kwargs: None), \
                        patch('genie.libs.health.health.Health._pre_post_processors', health):
                    self.assertFalse(self.run_clean())
                self.assertEqual(events, ['failed-stage', 'recovery', 'health'])


if __name__ == '__main__':
    unittest.main()
