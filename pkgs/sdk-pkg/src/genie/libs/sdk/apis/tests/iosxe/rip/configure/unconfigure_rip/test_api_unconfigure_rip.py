from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.rip.configure import unconfigure_rip


class TestUnconfigureRip(TestCase):

    def test_unconfigure_rip(self):
        device = Mock()
        result = unconfigure_rip(device)

        self.assertIsNone(result)
        device.configure.assert_called_once_with('no router rip')
