from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform_licensing.execute import (
    disable_debug_all,
)


class TestDisableDebugAll(TestCase):

    def test_disable_debug_all(self):
        device = Mock()
        result = disable_debug_all(device)

        self.assertIsNone(result)
        device.execute.assert_called_once_with('no debug all')
