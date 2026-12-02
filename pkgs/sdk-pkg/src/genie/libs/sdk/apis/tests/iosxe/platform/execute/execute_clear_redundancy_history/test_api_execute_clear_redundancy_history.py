from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import (
    execute_clear_redundancy_history,
)


class TestExecuteClearRedundancyHistory(TestCase):

    def test_execute_clear_redundancy_history(self):
        device = Mock()
        result = execute_clear_redundancy_history(device)

        self.assertIsNone(result)
        device.execute.assert_called_once_with('clear redundancy history')
