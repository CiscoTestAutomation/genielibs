from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.apphosting.execute import set_stack_mode


class TestSetStackMode(TestCase):

    def test_set_stack_mode(self):
        device = Mock()
        result = set_stack_mode(device, 10, 12)

        self.assertIsNone(result)
        device.execute.assert_not_called()
        device.reload.assert_not_called()
        device.parse.assert_not_called()
        device.api.execute_write_memory.assert_not_called()
