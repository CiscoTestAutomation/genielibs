from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import (
    execute_issu_set_rollback_timer,
)


class TestExecuteIssuSetRollbackTimer(TestCase):

    def test_execute_issu_set_rollback_timer(self):
        device = Mock()
        result = execute_issu_set_rollback_timer(device, 5)

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            'issu set rollback-timer 5'
        )
