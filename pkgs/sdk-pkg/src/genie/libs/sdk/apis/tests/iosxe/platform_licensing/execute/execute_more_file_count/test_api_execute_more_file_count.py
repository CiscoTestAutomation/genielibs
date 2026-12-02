from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform_licensing.execute import (
    execute_more_file_count,
)


class TestExecuteMoreFileCount(TestCase):

    def test_execute_more_file_count(self):
        device = Mock()
        result = execute_more_file_count(
            device, 'bootflash:test.txt', 'Ready'
        )

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'more bootflash:test.txt | count Ready'
        )
