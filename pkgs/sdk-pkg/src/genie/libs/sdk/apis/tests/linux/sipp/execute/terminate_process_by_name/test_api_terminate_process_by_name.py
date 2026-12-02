import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.linux.sipp.execute import terminate_process_by_name
from unicon.core.errors import SubCommandFailure


class TestTerminateProcessByName(unittest.TestCase):

    def test_terminates_named_process(self):
        device = Mock()
        device.execute.return_value = 'killall_status:0\ndone'
        terminate_process_by_name(device, 'sipp', signal_number=9, timeout=20)
        device.execute.assert_called_once_with(
            'killall -9 -- sipp 2>&1; status=$?; '
            'echo "killall_status:$status"; echo done', timeout=20)

    def test_raises_when_killall_fails(self):
        device = Mock()
        device.execute.return_value = 'sipp: no process found\nkillall_status:1\ndone'
        with self.assertRaisesRegex(SubCommandFailure, 'status 1'):
            terminate_process_by_name(device, 'sipp')

    def test_raises_when_status_marker_is_missing(self):
        device = Mock()
        device.execute.return_value = 'done'
        with self.assertRaisesRegex(SubCommandFailure, 'determine killall status'):
            terminate_process_by_name(device, 'sipp')

    def test_rejects_shell_metacharacters(self):
        device = Mock()
        with self.assertRaises(ValueError):
            terminate_process_by_name(device, 'sipp; reboot')
        device.execute.assert_not_called()


if __name__ == '__main__':
    unittest.main()
