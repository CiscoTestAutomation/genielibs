from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.flow.execute import execute_set_fnf_verbose


class TestExecuteSetFnfVerbose(TestCase):

    def test_execute_set_fnf_verbose(self):
        device = Mock()
        result = execute_set_fnf_verbose(device)

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'set platform software trace fed switch active fnf verbose'
        )
