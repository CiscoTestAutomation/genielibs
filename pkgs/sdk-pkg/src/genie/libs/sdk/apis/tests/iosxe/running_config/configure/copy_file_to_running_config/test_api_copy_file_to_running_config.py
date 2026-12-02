from unittest import TestCase
from unittest.mock import Mock

from unicon.core.errors import SubCommandFailure

from genie.libs.sdk.apis.iosxe.running_config.configure import (
    copy_file_to_running_config,
)


class TestCopyFileToRunningConfig(TestCase):

    def test_returns_copy_output(self):
        device = Mock()
        device.name = 'uut'
        device.execute.return_value = '256 bytes copied in 0.1 secs'

        result = copy_file_to_running_config(
            device, 'tftp://192.0.2.1//configs/', 'test.cfg'
        )

        self.assertEqual(result, '256 bytes copied in 0.1 secs')

    def test_raises_on_tftp_file_error_in_cli_output(self):
        device = Mock()
        device.name = 'uut'
        device.execute.return_value = (
            'Accessing tftp://192.0.2.1//configs/test.cfg...\n'
            '%Error opening tftp://192.0.2.1//configs/test.cfg '
            '(No such file or directory)'
        )

        with self.assertRaisesRegex(SubCommandFailure, 'No such file'):
            copy_file_to_running_config(
                device, 'tftp://192.0.2.1//configs/', 'test.cfg'
            )

    def test_raises_when_unicon_reports_failure(self):
        device = Mock()
        device.name = 'uut'
        device.execute.side_effect = SubCommandFailure('copy failed')

        with self.assertRaisesRegex(SubCommandFailure, 'copy failed'):
            copy_file_to_running_config(
                device, 'tftp://192.0.2.1//configs/', 'test.cfg'
            )
