from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import execute_more_file


class TestExecuteMoreFile(TestCase):

    def test_execute_more_file(self):
        device = Mock()
        expected_output = (
            '/harddisk/core/Sanity-ASR2X_RP_0_cpp-mcplo-ucode_'
            '20230912-150929-UTC.core.gz'
        )
        device.execute.return_value = expected_output
        filepath = (
            'bootflash:core/Sanity-ASR2X_RP_0-system-report_'
            '20230912-151005-UTC-info.txt'
        )
        result = execute_more_file(device, filepath, 'ucode')

        self.assertEqual(result, expected_output)
        device.execute.assert_called_once_with(
            f'more {filepath} | i ucode'
        )
