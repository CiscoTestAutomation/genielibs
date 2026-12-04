from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import (
    execute_config_confirm,
)


class TestExecuteConfigConfirm(TestCase):

    def test_execute_config_confirm(self):
        device = Mock()
        result = execute_config_confirm(device)

        self.assertIsNone(result)
        device.execute.assert_called_once_with('config confirm')
