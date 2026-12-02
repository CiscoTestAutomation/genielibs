from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.flow.execute import execute_set_fnf_debug


class TestExecuteSetFnfDebug(TestCase):

    def test_execute_set_fnf_debug(self):
        device = Mock()
        result = execute_set_fnf_debug(device)

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'set platform software trace fed switch active fnf debug'
        )
