from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.apphosting.execute import (
    execute_apphosting_cli,
)


class TestExecuteApphostingCli(TestCase):

    def test_execute_apphosting_cli(self):
        device = Mock()
        device.execute.return_value = ''
        result = execute_apphosting_cli(device)

        self.assertTrue(result)
        device.execute.assert_called_once_with(
            'show app-hosting list', timeout=60
        )
