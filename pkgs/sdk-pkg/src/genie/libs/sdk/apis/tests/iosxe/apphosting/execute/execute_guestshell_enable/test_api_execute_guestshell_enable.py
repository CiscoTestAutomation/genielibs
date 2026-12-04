from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.apphosting.execute import (
    execute_guestshell_enable,
)


class TestExecuteGuestshellEnable(TestCase):

    def test_execute_guestshell_enable(self):
        device = Mock()
        result = execute_guestshell_enable(device, 60)

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'guestshell enable', timeout=60
        )
