import unittest
from unittest.mock import Mock
from unittest.mock import patch

from genie.libs.sdk.libs.abstracted_libs.nxos import ha


class StopFlow(Exception):
    pass


class DummyStep(object):
    def __init__(self):
        self.passed_messages = []

    def passed(self, message):
        self.passed_messages.append(message)

    def failed(self, message):
        raise AssertionError(message)


class DummyStepContext(object):
    def __init__(self, step):
        self.step = step

    def __enter__(self):
        return self.step

    def __exit__(self, exc_type, exc, tb):
        return False


class DummySteps(object):
    def __init__(self):
        self._count = 0
        self.first_step = DummyStep()

    def start(self, _message):
        self._count += 1
        if self._count == 1:
            return DummyStepContext(self.first_step)
        raise StopFlow()


class TestNxosHaEorBootMode(unittest.TestCase):

    def test_is_eor_platform_true(self):
        device = Mock()
        device.hostname = "uut1"
        device.execute.return_value = "Supervisor Module\n"
        self.assertTrue(ha._is_eor_platform(device))

    def test_is_eor_platform_false_for_tor_virtual_sup(self):
        device = Mock()
        device.hostname = "uut1"
        device.execute.return_value = "Virtual Supervisor Module\n"
        self.assertFalse(ha._is_eor_platform(device))

    @patch("genie.libs.sdk.libs.abstracted_libs.nxos.ha.FileUtils.from_device")
    @patch("genie.libs.sdk.libs.abstracted_libs.nxos.ha.Lookup.from_device")
    @patch("genie.libs.sdk.libs.abstracted_libs.nxos.ha._is_eor_platform", return_value=True)
    def test_perform_issu_skips_show_boot_mode_on_eor(
        self,
        _is_eor_platform_mock,
        _lookup_mock,
        _fileutils_mock,
    ):
        obj = object.__new__(ha.HA)
        obj.parameters = {"mode": "lxc"}
        obj.device = Mock()
        obj.device.hostname = "uut1"
        obj.device.execute = Mock()

        steps = DummySteps()

        with self.assertRaises(StopFlow):
            obj._perform_issu(steps=steps, upgrade_image="bootflash:nxos.bin")

        self.assertFalse(obj.device.execute.called)
        self.assertTrue(
            any(
                "Skipping 'show boot mode' check on EOR platform" in msg
                for msg in steps.first_step.passed_messages
            )
        )

    @patch("genie.libs.sdk.libs.abstracted_libs.nxos.ha.FileUtils.from_device")
    @patch("genie.libs.sdk.libs.abstracted_libs.nxos.ha.Lookup.from_device")
    @patch("genie.libs.sdk.libs.abstracted_libs.nxos.ha._is_eor_platform", return_value=False)
    def test_perform_issu_non_eor_boot_mode_match_passes(
        self,
        _is_eor_platform_mock,
        _lookup_mock,
        _fileutils_mock,
    ):
        obj = object.__new__(ha.HA)
        obj.parameters = {"mode": "native"}
        obj.device = Mock()
        obj.device.hostname = "uut1"
        obj.device.execute = Mock(return_value="Current mode is native.\n")

        steps = DummySteps()

        with self.assertRaises(StopFlow):
            obj._perform_issu(steps=steps, upgrade_image="bootflash:nxos.bin")

        obj.device.execute.assert_called_once_with("show boot mode")
        self.assertTrue(
            any(
                "System boot mode native matches user expected boot mode native" in msg
                for msg in steps.first_step.passed_messages
            )
        )

    @patch("genie.libs.sdk.libs.abstracted_libs.nxos.ha.FileUtils.from_device")
    @patch("genie.libs.sdk.libs.abstracted_libs.nxos.ha.Lookup.from_device")
    @patch("genie.libs.sdk.libs.abstracted_libs.nxos.ha._is_eor_platform", return_value=False)
    def test_perform_issu_non_eor_boot_mode_mismatch_fails(
        self,
        _is_eor_platform_mock,
        _lookup_mock,
        _fileutils_mock,
    ):
        obj = object.__new__(ha.HA)
        obj.parameters = {"mode": "native"}
        obj.device = Mock()
        obj.device.hostname = "uut1"
        obj.device.execute = Mock(return_value="Current mode is lxc.\n")

        steps = DummySteps()

        with self.assertRaisesRegex(
            AssertionError,
            "System boot mode lxc does not match user expected boot mode native",
        ):
            obj._perform_issu(steps=steps, upgrade_image="bootflash:nxos.bin")

    @patch("genie.libs.sdk.libs.abstracted_libs.nxos.ha.FileUtils.from_device")
    @patch("genie.libs.sdk.libs.abstracted_libs.nxos.ha.Lookup.from_device")
    @patch("genie.libs.sdk.libs.abstracted_libs.nxos.ha._is_eor_platform", return_value=False)
    def test_perform_issu_non_eor_invalid_command_defaults_to_lxc_passes(
        self,
        _is_eor_platform_mock,
        _lookup_mock,
        _fileutils_mock,
    ):
        obj = object.__new__(ha.HA)
        obj.parameters = {}
        obj.device = Mock()
        obj.device.hostname = "uut1"
        obj.device.execute = Mock(return_value="% Invalid command at '^ ' marker.\n")

        steps = DummySteps()

        with self.assertRaises(StopFlow):
            obj._perform_issu(steps=steps, upgrade_image="bootflash:nxos.bin")

        self.assertTrue(
            any(
                "System boot mode lxc matches user expected boot mode lxc" in msg
                for msg in steps.first_step.passed_messages
            )
        )

    @patch("genie.libs.sdk.libs.abstracted_libs.nxos.ha.FileUtils.from_device")
    @patch("genie.libs.sdk.libs.abstracted_libs.nxos.ha.Lookup.from_device")
    @patch("genie.libs.sdk.libs.abstracted_libs.nxos.ha._is_eor_platform", return_value=False)
    def test_perform_issu_non_eor_invalid_command_non_lxc_fails(
        self,
        _is_eor_platform_mock,
        _lookup_mock,
        _fileutils_mock,
    ):
        obj = object.__new__(ha.HA)
        obj.parameters = {"mode": "native"}
        obj.device = Mock()
        obj.device.hostname = "uut1"
        obj.device.execute = Mock(return_value="% Invalid command at '^ ' marker.\n")

        steps = DummySteps()

        with self.assertRaisesRegex(
            AssertionError,
            "System only supports lxc mode. Invalid user expected boot mode input native",
        ):
            obj._perform_issu(steps=steps, upgrade_image="bootflash:nxos.bin")

class TestNxosHaSystemReady(unittest.TestCase):

    def run_issu(self, mode, disruptive, min_disrupt, ready, cfg_transfer=False, timing=None):
        from pyats.aetest.steps import Steps
        from pyats.aetest.signals import TerminateStepSignal
        from genie.libs.sdk.apis.nxos.platform.verify import verify_system_ready

        obj = object.__new__(ha.HA)
        obj.parameters = {
            'mode': mode, 'disrupt_flag': disruptive, 'min_disrupt': min_disrupt,
            'ctrlplane_downtime': 100, 'cfg_transfer': cfg_transfer,
        }
        obj.parameters.update(timing or {})
        obj.device = Mock()
        obj.device.hostname = 'uut'
        obj.device.filetransfer_attributes = {
            'protocol': 'scp', 'server_address': 'files.example.invalid'}
        obj._reconnect = Mock()
        clock = {'year': '2026', 'month': 'Nov', 'day': '4', 'time': '07:35:44.500'}
        ready_time = '07:40:00' if ready else '07:27:17'

        clock_queries = 0

        def parse(command, **kwargs):
            nonlocal clock_queries
            if command == 'show clock':
                clock_queries += 1
                return clock if clock_queries == 1 else dict(clock, time='07:50:00.000')
            if command == 'show logging logfile':
                return {'logs': [
                    '2026 Nov 4 {} uut %ASCII-CFG-2-CONF_CONTROL: System ready'.format(ready_time)]}
            raise AssertionError('Unexpected parse command: ' + command)

        def execute(command, **kwargs):
            if command == "show logging logfile | include ignore-case 'System ready'":
                return '2026 Nov 4 {} uut %ASCII-CFG-2-CONF_CONTROL: System ready'.format(ready_time)
            if command.startswith('show install all impact'):
                return 'Compatibility check is done:\nnon-disruptive\n\n'
            if command == 'show install all time-stats detail':
                return 'Total time: 2 seconds'
            return 'Finishing the upgrade'

        obj.device.parse.side_effect = parse
        obj.device.execute.side_effect = execute
        obj.device.api.verify_system_ready.side_effect = (
            lambda **kwargs: verify_system_ready(obj.device, **kwargs))
        steps = Steps()
        with patch.object(ha.Lookup, 'from_device') as lookup, \
                patch.object(ha.FileUtils, 'from_device'), \
                patch.object(ha, '_is_eor_platform', return_value=True), \
                patch.object(ha, 'execute_copy_run_to_start'), \
                patch.object(ha, 'get_config_dict', return_value={}), \
                patch.object(ha, 'compare_config_dicts', return_value=None), \
                patch.object(ha.time, 'sleep'), \
                patch('builtins.open', unittest.mock.mock_open(read_data='hostname uut')), \
                patch('genie.libs.sdk.apis.nxos.platform.verify.Timeout') as timer:
            lookup.return_value.parser.show_platform.ShowVersion.return_value.parse.return_value = {
                'platform': {'software': {'system_image_file': 'bootflash:///nxos.bin'}}}
            timer.return_value.iterate.side_effect = [True, False]
            if ready:
                obj._perform_issu(steps, 'bootflash:nxos.bin')
                self.assertEqual(str(steps.result), 'passed')
            else:
                with self.assertRaises(TerminateStepSignal):
                    obj._perform_issu(steps, 'bootflash:nxos.bin')
                self.assertEqual(str(steps.result), 'failed')
        expected_timeout = int((timing or {}).get('system_ready_timeout', 180))
        expected_interval = int((timing or {}).get('system_ready_interval', 30))
        obj.device.api.verify_system_ready.assert_called_once_with(
            start_clock=clock, max_time=expected_timeout, check_interval=expected_interval)
        timer.assert_called_once_with(expected_timeout, expected_interval)
        run_calls = [c for c in obj.device.execute.call_args_list if c.args[0] == 'show run']
        if cfg_transfer:
            post_calls = [c for c in obj.device.execute.call_args_list
                          if c.args[0] == 'show run > uut_post_issu_trig.cfg']
            self.assertEqual(len(post_calls), 1 if ready else 0)
        else:
            self.assertEqual(len(run_calls), 2 if ready else 1)
        calls = obj.device.mock_calls
        clock_index = calls.index(unittest.mock.call.parse('show clock'))
        install_index = next(i for i, c in enumerate(calls)
                             if c[0] == 'execute' and c.args[0].startswith('install all '))
        self.assertEqual(clock_index + 1, install_index)

    def test_all_issu_modes_require_fresh_readiness_before_post_config(self):
        for mode, disruptive, min_disrupt in [
                ('lxc', False, False), ('native', False, False),
                ('lxc', True, False), ('native', True, False),
                ('lxc', True, True), ('native', True, True)]:
            for cfg_transfer in (False, True):
                for ready in (False, True):
                    with self.subTest(mode=mode, disruptive=disruptive,
                                      min_disrupt=min_disrupt, ready=ready,
                                      cfg_transfer=cfg_transfer):
                        self.run_issu(mode, disruptive, min_disrupt, ready, cfg_transfer)

    def test_all_issu_modes_support_custom_readiness_timing(self):
        for mode, disruptive, min_disrupt in [
                ('lxc', False, False), ('native', False, False),
                ('lxc', True, False), ('native', True, False),
                ('lxc', True, True), ('native', True, True)]:
            for ready in (False, True):
                with self.subTest(mode=mode, disruptive=disruptive,
                                  min_disrupt=min_disrupt, ready=ready):
                    self.run_issu(mode, disruptive, min_disrupt, ready,
                                  timing={'system_ready_timeout': 300,
                                          'system_ready_interval': 15})

    def test_readiness_timing_can_be_overridden_independently(self):
        for timing in ({'system_ready_timeout': 300}, {'system_ready_interval': 15}):
            with self.subTest(timing=timing):
                self.run_issu('native', True, False, True, timing=timing)

    def test_all_issu_modes_support_integer_string_timings(self):
        for mode, disruptive, min_disrupt in [
                ('lxc', False, False), ('native', False, False),
                ('lxc', True, False), ('native', True, False),
                ('lxc', True, True), ('native', True, True)]:
            for ready in (False, True):
                with self.subTest(mode=mode, disruptive=disruptive,
                                  min_disrupt=min_disrupt, ready=ready):
                    self.run_issu(mode, disruptive, min_disrupt, ready,
                                  timing={'system_ready_timeout': '300',
                                          'system_ready_interval': '15'})

    def test_invalid_timings_stop_all_modes_before_device_io(self):
        invalid = ((0, 30), ('0', 30), (-1, 30), (180, 0), (180, '0'),
                   (180, -1), (None, 30), (180, None), ('invalid', 30),
                   (180, '1.5'), (180, 1.5), (True, 30))
        with patch.object(ha.Lookup, 'from_device') as lookup, \
                patch.object(ha.FileUtils, 'from_device') as filetransfer:
            for mode, disruptive, min_disrupt in [
                    ('lxc', False, False), ('native', False, False),
                    ('lxc', True, False), ('native', True, False),
                    ('lxc', True, True), ('native', True, True)]:
                for max_time, interval in invalid:
                    with self.subTest(mode=mode, disruptive=disruptive,
                                      min_disrupt=min_disrupt, max_time=max_time, interval=interval):
                        obj = object.__new__(ha.HA)
                        obj.parameters = {
                            'mode': mode, 'disrupt_flag': disruptive, 'min_disrupt': min_disrupt,
                            'system_ready_timeout': max_time, 'system_ready_interval': interval,
                        }
                        obj.device = Mock()
                        steps = Mock()
                        with self.assertRaisesRegex(ValueError, 'must be positive integers'):
                            obj._perform_issu(steps, 'bootflash:nxos.bin')
                        self.assertEqual(obj.device.mock_calls, [])
                        steps.start.assert_not_called()
                        lookup.assert_not_called()
                        filetransfer.assert_not_called()

if __name__ == "__main__":
    unittest.main()
