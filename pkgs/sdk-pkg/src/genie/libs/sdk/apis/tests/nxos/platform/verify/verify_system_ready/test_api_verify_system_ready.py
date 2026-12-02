import unittest

from unittest.mock import Mock, patch
from genie.conf.base import Device
from genie.libs.sdk.apis.nxos.platform.verify import verify_system_ready
from genie.libs.parser.nxos.show_clock import ShowClock
from genie.libs.parser.nxos.show_logging import ShowLoggingLogfile
from genie.metaparser.util.exceptions import SchemaEmptyParserError
from unicon.core.errors import SubCommandFailure

COMMAND = "show logging logfile | include ignore-case 'System ready'"
START_CLOCK = {
    'year': '2026', 'month': 'Nov', 'day': '4', 'time': '07:35:44.500',
    'timezone': 'UTC', 'day_of_week': 'Wed',
}

def ready_log(timestamp):
    return '{} uut %ASCII-CFG-2-CONF_CONTROL: System ready'.format(timestamp)

class TestVerifySystemReady(unittest.TestCase):

    def setUp(self):
        self.device = Mock()
        patcher = patch('genie.libs.sdk.apis.nxos.platform.verify.Timeout')
        self.timeout_factory = patcher.start()
        self.timeout = self.timeout_factory.return_value
        self.addCleanup(patcher.stop)
        self.timeout.iterate.side_effect = [True, False]

    def verify(self, output, start_clock=START_CLOCK, current_clock=None):
        current_clock = current_clock or dict(START_CLOCK, time='07:50:00.000')
        self.device.parse.side_effect = (
            lambda command, **kwargs: current_clock if command == 'show clock' else output)
        return verify_system_ready(self.device, start_clock=start_clock)

    def test_invalid_timings_are_rejected_before_device_queries(self):
        invalid = ((0, 30), ('0', 30), (-1, 30), (180, 0), (180, '0'),
                   (180, -1), (None, 30), (180, None), ('invalid', 30),
                   (180, '1.5'), (180, 1.5), (True, 30))
        for start_clock in (None, START_CLOCK):
            for max_time, interval in invalid:
                with self.subTest(start_clock=start_clock, max_time=max_time, interval=interval):
                    with self.assertRaisesRegex(ValueError, 'must be positive integers'):
                        verify_system_ready(self.device, start_clock, max_time, interval)
                    self.device.parse.assert_not_called()
                    self.timeout_factory.assert_not_called()

    def test_integer_string_timings_are_normalized(self):
        for supplied, expected in (({'max_time': '300', 'check_interval': '15'}, (300, 15)),
                                   ({'max_time': '300'}, (300, 30)),
                                   ({'check_interval': '15'}, (180, 15)),
                                   ({}, (180, 30))):
            with self.subTest(supplied=supplied):
                self.timeout_factory.reset_mock()
                self.timeout.iterate.side_effect = [True, False]
                self.device.parse.side_effect = lambda command, **kwargs: (
                    dict(START_CLOCK, time='07:50:00.000') if command == 'show clock' else
                    {'logs': [ready_log('2026 Nov 4 07:40:00')]})
                self.assertTrue(verify_system_ready(self.device, START_CLOCK, **supplied))
                self.timeout_factory.assert_called_once_with(*expected)

    def test_rejects_archived_cleanup_log(self):
        self.assertFalse(self.verify({'logs': [ready_log('2026 Nov  4 07:27:17')]}))
        self.assertEqual([c.args[0] for c in self.device.parse.call_args_list],
                         ['show logging logfile', 'show clock'])
        self.timeout.sleep.assert_called_once_with()

    def test_accepts_fresh_log_after_slow_reconnect(self):
        self.assertTrue(self.verify({'logs': [ready_log('2026 Nov  4 07:40:00')]}))
        self.timeout.sleep.assert_not_called()

    def test_rejects_equal_timestamp(self):
        self.assertFalse(self.verify({'logs': [ready_log('2026 Nov 4 07:35:44.500')]}))

    def test_rejects_same_second_before_start(self):
        self.assertFalse(self.verify({'logs': [ready_log('2026 Nov 4 07:35:44')]}))

    def test_accepts_later_fractional_timestamp(self):
        self.assertTrue(self.verify({'logs': [ready_log('2026 Nov 4 07:35:44.501')]}))

    def test_checks_all_entries(self):
        self.assertTrue(self.verify({'logs': [
            ready_log('2026 Nov 4 07:40:00'), ready_log('2026 Nov 4 07:27:17')]}))

    def test_polls_until_fresh_entry(self):
        self.timeout.iterate.side_effect = [True, True]
        self.device.parse.side_effect = [
            {'logs': [ready_log('2026 Nov 4 07:27:17')]},
            dict(START_CLOCK, time='07:50:00.000'),
            {'logs': [ready_log('2026 Nov 4 07:40:00')]},
            dict(START_CLOCK, time='07:50:00.000'),
        ]
        self.assertTrue(verify_system_ready(self.device, START_CLOCK))
        self.assertEqual(self.device.parse.call_count, 4)
        self.timeout.sleep.assert_called_once_with()

    def test_empty_and_malformed_outputs_timeout(self):
        for output in [{}, None, {'logs': []}, {'logs': ['System ready']},
                       {'logs': [ready_log('2026 Nov 32 07:40:00')]},
                       {'logs': ['2026 Nov 4 07:40:00 unrelated message']}]:
            with self.subTest(output=output):
                self.timeout.iterate.side_effect = [True, False]
                self.assertFalse(self.verify(output))

    def test_empty_parser_then_fresh_entry(self):
        self.timeout.iterate.side_effect = [True, True]
        self.device.parse.side_effect = [
            SchemaEmptyParserError('empty'),
            dict(START_CLOCK, time='07:50:00.000'),
            {'logs': [ready_log('2026 Nov 4 07:40:00')]},
            dict(START_CLOCK, time='07:50:00.000'),
        ]
        self.assertTrue(verify_system_ready(self.device, START_CLOCK))
        self.timeout.sleep.assert_called_once_with()

    def test_device_failure_propagates(self):
        self.device.execute.side_effect = SubCommandFailure('command failed')
        with self.assertRaises(SubCommandFailure):
            verify_system_ready(self.device, START_CLOCK)

    def test_year_rollover(self):
        start = dict(START_CLOCK, year='2026', month='Dec', day='31', time='23:59:59.000')
        self.assertTrue(self.verify(
            {'logs': [ready_log('2027 Jan 1 00:00:01')]}, start,
            dict(start, year='2027', month='Jan', day='1', time='00:01:00.000')))

    def test_real_parsers_with_case_insensitive_ready(self):
        clock = ShowClock(device=self.device).parse(
            output='07:35:44.500 UTC Wed Nov 4 2026')
        logs = ShowLoggingLogfile(device=self.device).parse(
            output=ready_log('2026 Nov 4 07:27:17') + '\n' +
            ready_log('2026 Nov 4 07:40:00').replace('System ready', 'SYSTEM READY'))
        self.assertTrue(self.verify(logs, clock))

    def test_reload_without_pretrigger_clock_uses_current_boot(self):
        self.device.parse.side_effect = [
            {'platform': {'kernel_uptime': {
                'days': 0, 'hours': 0, 'minutes': 10, 'seconds': 0}}},
            dict(START_CLOCK, time='07:45:44.500'),
            {'logs': [ready_log('2026 Nov 4 07:27:17')]},
            dict(START_CLOCK, time='07:50:00.000'),
            {'logs': [ready_log('2026 Nov 4 07:40:00')]},
            dict(START_CLOCK, time='07:50:00.000'),
        ]
        self.timeout.iterate.side_effect = [True, True]
        self.assertTrue(verify_system_ready(self.device))
        self.assertEqual([call.args[0] for call in self.device.parse.call_args_list],
                         ['show version', 'show clock', 'show logging logfile',
                          'show clock', 'show logging logfile', 'show clock'])

    def test_rejects_future_dated_cleanup_log_with_pst_clock(self):
        start = dict(START_CLOCK, time='00:06:58.000', timezone='PST')
        current = dict(start, time='00:22:07.000')
        self.assertFalse(self.verify(
            {'logs': [ready_log('2026 Nov 4 07:27:17')]}, start, current))

    def test_accepts_timestamp_equal_to_current_clock(self):
        self.assertTrue(self.verify(
            {'logs': [ready_log('2026 Nov 4 07:50:00.000')]}))

    def test_device_api_lookup(self):
        device = Device(name='uut', os='nxos')
        device.execute = Mock(return_value=ready_log('2026 Nov 4 07:40:00'))
        device.parse = Mock(side_effect=lambda command, **kwargs: (
            dict(START_CLOCK, time='07:50:00.000') if command == 'show clock'
            else {'logs': [ready_log('2026 Nov 4 07:40:00')]}))
        self.assertTrue(device.api.verify_system_ready(start_clock=START_CLOCK))

    def test_real_device_parser_lookup_with_filtered_output(self):
        for attributes in ({'os': 'nxos'},
                           {'os': 'nxos', 'platform': 'n9k', 'model': 'N9K-C93180YC-FX3S'}):
            for ready in (False, True):
                with self.subTest(attributes=attributes, ready=ready):
                    self.timeout.iterate.side_effect = [True, False]
                    device = Device(name='uut', **attributes)
                    device.is_connected = Mock(return_value=True)
                    device.cli = device
                    timestamp = '07:40:00' if ready else '07:27:17'

                    def execute(command):
                        if command == COMMAND:
                            return ready_log('2026 Nov 4 ' + timestamp).upper()
                        if command == 'show clock':
                            return '07:50:00.000 UTC Wed Nov 4 2026'
                        raise AssertionError('Unexpected command: ' + command)

                    device.execute = Mock(side_effect=execute)
                    self.assertEqual(verify_system_ready(device, START_CLOCK), ready)
                    self.assertEqual([c.args[0] for c in device.execute.call_args_list],
                                     [COMMAND, 'show clock'])

    def test_missing_uptime_cannot_pass_from_old_logs(self):
        self.device.parse.return_value = {'platform': {}}
        with self.assertRaises(KeyError):
            verify_system_ready(self.device)

if __name__ == '__main__':
    unittest.main()
